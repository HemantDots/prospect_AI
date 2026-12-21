"""The Basic-package pipeline: discover → clean → (collect → audit → profile) per company."""
import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.audit.context import SiteContext
from app.audit.engine import run_audit
from app.collector.fetch import collect_site
from app.discovery.sources import discover
from app.models import Audit, Company, Contact, Job, PageSnapshot, Run
from app.profile.contacts import build_contacts
from app.profile.extract import build_profile
from app.quality.clean import canonical_domain, clean_name, clean_phone, dedupe, validate

log = logging.getLogger(__name__)


def discover_run(db: Session, run_id: int) -> None:
    run = db.get(Run, run_id)
    run.status = "running"
    db.commit()
    raw = discover(run)
    cands = []
    for r in raw:
        d = canonical_domain(r["website"])
        cands.append({**r, "domain": d, "name": clean_name(r["name"]), "phone": clean_phone(r["phone"], run.country)})
    kept, dupes = dedupe(cands)
    incomplete = 0
    for c in kept:
        reason = validate(c) if c["source"] != "domain_list" else ("" if c["domain"] else "no usable website")
        incomplete += bool(reason)
        db.add(Company(run_id=run.id, name=c["name"], domain=c["domain"], website=c["website"] if "://" in c["website"] else f"https://{c['domain']}",
                       industry=run.industry, phone=c["phone"], address=c["address"],
                       sources=[{"source": c["source"], "url": c["source_url"], "fetched_at": datetime.now(UTC).isoformat()}],
                       status="excluded" if reason else "new", exclusion_reason=reason))
    run.stats = {"found": len(raw), "duplicates_removed": dupes, "incomplete_removed": incomplete, "matched": len(kept) - incomplete, "traced": 0, "irrelevant_removed": 0}
    db.commit()
    for c in run.companies:
        if c.status == "new":
            db.add(Job(kind="profile", payload={"company_id": c.id}))
    db.add(Job(kind="finish_run", payload={"run_id": run.id}))
    db.commit()


def profile_company(db: Session, company_id: int) -> None:
    c = db.get(Company, company_id)
    collected = asyncio.run(collect_site(c.website))
    ctx = SiteContext.from_collected(collected)
    for f in collected["pages"] + list(collected["aux"].values()):
        db.add(PageSnapshot(company_id=c.id, url=f.url, kind="page" if f in collected["pages"] else f.url.rsplit("/", 1)[-1].split(".")[0],
                            status=f.status, headers=f.headers, raw_html=f.raw_html, rendered_html=f.rendered_html,
                            meta={"ttfb_ms": f.ttfb_ms, "redirects": f.redirects, "final_url": f.final_url, "error": f.error, "ua": f.ua}))
    result = run_audit(ctx, c.name)
    if result["status"] in ("scan_blocked", "unreachable"):
        c.status = result["status"]
        db.add(Audit(company_id=c.id, status=result["status"], score_version=result["score_version"], findings=[], opening_line=result.get("note", "")))
        db.commit()
        return
    prof = build_profile(ctx)
    c.name = c.name or clean_name(prof["name"])
    c.services = prof["services"]
    c.address = c.address or prof["address"]
    c.phone = c.phone or clean_phone(prof["phone"], c.run.country)
    c.segment = (c.run.niches or [c.run.industry])[0] if c.run else ""
    c.status = "profiled"
    db.query(Contact).filter(Contact.company_id == c.id).delete()
    for ct in build_contacts(prof, c.domain, c.phone):
        db.add(Contact(company_id=c.id, **ct))
    db.add(Audit(company_id=c.id, **{k: v for k, v in result.items() if k != "note"}))
    db.commit()


def finish_run(db: Session, run_id: int) -> None:
    run = db.get(Run, run_id)
    ids = [c.id for c in run.companies]
    pending = db.query(Job).filter(Job.kind == "profile", Job.status.in_(("queued", "running")),
                                   Job.payload["company_id"].as_integer().in_(ids)).count()
    if pending:  # not everyone is done yet; the worker re-queues us
        raise RuntimeError("profiles still running")
    run.stats = {**run.stats, "traced": sum(1 for c in run.companies if c.status == "profiled"),
                 "scan_blocked": sum(1 for c in run.companies if c.status == "scan_blocked"),
                 "unreachable": sum(1 for c in run.companies if c.status == "unreachable")}
    run.status = "done"
    db.commit()


HANDLERS = {"discover": lambda db, p: discover_run(db, p["run_id"]),
            "profile": lambda db, p: profile_company(db, p["company_id"]),
            "finish_run": lambda db, p: finish_run(db, p["run_id"])}
