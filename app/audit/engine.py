"""Deterministic 0-100 AI technical-readiness score. Same artifacts in, same score out."""
import hashlib
import json
import logging
from dataclasses import asdict, dataclass

from app.audit.catalog import CATALOG, CHECKS
from app.audit.checks import REGISTRY, Result
from app.audit.context import SiteContext
from app.collector.fetch import looks_like_challenge

log = logging.getLogger(__name__)
SCORE_VERSION = CATALOG["version"] + "+" + hashlib.sha1(json.dumps(CATALOG, sort_keys=True).encode()).hexdigest()[:8]
LOW_CONFIDENCE_UNSCORED = 0.30


@dataclass
class Finding:
    id: str
    category: str
    name: str
    weight: int
    earned: float | None
    status: str
    evidence: str
    fix: str
    impact: float  # points lost


def band(score: int) -> str:
    out = "Critical"
    for name, floor in CATALOG["bands"].items():
        if score >= floor:
            out = name
    return out


def roll_up(findings: list[Finding]) -> int | None:
    scored = [f for f in findings if f.status == "scored"]
    max_pts = sum(f.weight for f in scored)
    return round(100 * sum(f.weight * f.earned for f in scored) / max_pts) if max_pts else None


def apply_caps(raw: int, ctx: SiteContext, by_id: dict[str, Finding]) -> tuple[int, str]:
    all_bots_blocked = set(ctx.extra.get("robots_blocked", [])) | set(ctx.extra.get("waf_blocked", []))
    triggers = {
        "ACC-01": by_id["ACC-01"].earned == 0,
        "all_retrieval_bots_blocked": len(all_bots_blocked) >= len(CATALOG["retrieval_bots"]),
        "REN-01-lt-0.2": ctx.extra.get("raw_ratio_home", 1.0) < 0.2,
        "homepage-noindex": ctx.extra.get("homepage_noindex", False),
    }
    score, reason = raw, ""
    for cap in CATALOG["caps"]:
        if triggers.get(cap["when"]) and cap["total"] < score:
            score, reason = cap["total"], cap["reason"]
    return score, reason


def lead_findings(findings: list[Finding], n: int = 3) -> list[Finding]:
    """Biggest points lost first; ties go to the easier-to-prove check (explain rank)."""
    failed = [f for f in findings if f.status == "scored" and f.impact > 0]
    return sorted(failed, key=lambda f: (-f.impact, -CHECKS[f.id]["explain"]))[:n]


def opening_line(company: str, score: int, leads: list[Finding]) -> str:
    """Factual, from structured findings only. The email layer (Standard package) builds on this."""
    if not leads:
        return f"{company}'s website scores {score}/100 for AI-search readiness with no major gaps found."
    gaps = [f.name[0].lower() + f.name[1:] for f in leads[:2]]
    what = " and ".join(gaps)
    both = "Both are" if len(gaps) == 2 else "It is"
    return (
        f"{company}'s website scores {score}/100 for AI-search readiness. "
        f"The biggest gap{'s' if len(gaps) == 2 else ''}: {what}. {both} straightforward to fix."
    )


def run_audit(ctx: SiteContext, company_name: str = "") -> dict:
    home = ctx.home.f
    if not home.ok or looks_like_challenge(home):
        return {"status": "scan_blocked" if looks_like_challenge(home) else "unreachable", "score": None, "raw_score": None, "band": "", "findings": [],
                "primary_findings": [], "category_scores": {}, "cap_reason": "", "confidence": "low",
                "opening_line": "", "score_version": SCORE_VERSION,
                "note": f"homepage returned {home.status or home.error}; site not accessed further"}

    findings: list[Finding] = []
    for cid, spec in CHECKS.items():
        try:
            r: Result = REGISTRY[cid](ctx)
        except Exception as e:  # our bug or fetch gap, never the site's fault
            log.exception("check %s crashed", cid)
            r = Result(None, f"check error: {e}", "error")
        earned = r.earned if r.status == "scored" else None
        findings.append(Finding(cid, cid[:3], spec["name"], spec["weight"], earned, r.status, r.evidence, spec["fix"],
                                round(spec["weight"] * (1 - earned), 2) if earned is not None else 0.0))

    by_id = {f.id: f for f in findings}
    raw = roll_up(findings)
    if raw is None:
        return {"status": "error", "score": None, "raw_score": None, "band": "", "findings": [asdict(f) for f in findings],
                "primary_findings": [], "category_scores": {}, "cap_reason": "", "confidence": "low",
                "opening_line": "", "score_version": SCORE_VERSION}
    score, cap_reason = apply_caps(raw, ctx, by_id)
    unscored_weight = sum(f.weight for f in findings if f.status != "scored")
    cats = {}
    for code, label in CATALOG["categories"].items():
        s = roll_up([f for f in findings if f.category == code])
        cats[label] = s
    leads = lead_findings(findings)
    return {
        "status": "done",
        "score": score,
        "raw_score": raw,
        "band": band(score),
        "cap_reason": cap_reason,
        "confidence": "low" if unscored_weight > 100 * LOW_CONFIDENCE_UNSCORED else "high",
        "category_scores": cats,
        "findings": [asdict(f) for f in findings],
        "primary_findings": [asdict(f) for f in leads],
        "opening_line": opening_line(company_name or ctx.origin, score, leads),
        "score_version": SCORE_VERSION,
    }
