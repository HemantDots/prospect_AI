import json
import re

from app.audit.checks import Result, check
from app.audit.context import SiteContext

ORG_TYPES = {"Organization", "LocalBusiness", "Dentist", "MedicalBusiness", "MedicalClinic", "Physician", "HealthAndBeautyBusiness", "ProfessionalService", "LegalService", "HomeAndConstructionBusiness", "Store"}
SERVICE_TYPES = {"Service", "FAQPage", "Person", "Product", "MedicalProcedure", "Offer"}


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def org_objects(ctx: SiteContext) -> list[dict]:
    return [o for p in ctx.pages for o in p.jsonld[0] if set(o.get("@type", []) if isinstance(o.get("@type"), list) else [o.get("@type")]) & ORG_TYPES]


@check("SCH-01")
def jsonld_parses(ctx: SiteContext) -> Result:
    bad = sum(p.jsonld[1] for p in ctx.pages if p.f.ok)
    total = sum(len(p.best.css('script[type="application/ld+json"]')) for p in ctx.pages if p.f.ok)
    if total == 0:
        return Result(0, "no JSON-LD blocks on any page")
    return Result(0 if bad else 1, f"{bad} of {total} JSON-LD blocks invalid")


@check("SCH-02")
def org_schema(ctx: SiteContext) -> Result:
    orgs = org_objects(ctx)
    if not orgs:
        return Result(0, "no Organization/LocalBusiness schema")
    o = orgs[0]
    have = [k for k in ("name", "url", "logo") if o.get(k)]
    return Result(len(have) / 3, f"{o.get('@type')} with {', '.join(have) or 'no required fields'}")


@check("SCH-03")
def schema_matches_page(ctx: SiteContext) -> Result:
    orgs = org_objects(ctx)
    if not orgs:
        return Result.na("no Organization schema to compare")
    o, text = orgs[0], ctx.home.text.lower()
    checks = []
    if o.get("name"):
        checks.append(("name", o["name"].lower() in text))
    if o.get("telephone"):
        checks.append(("phone", _digits(o["telephone"])[-8:] in _digits(text)))
    addr = o.get("address")
    if isinstance(addr, dict) and addr.get("streetAddress"):
        checks.append(("address", addr["streetAddress"].lower() in text))
    if not checks:
        return Result(0, "schema has no name/phone/address to match")
    ok = [n for n, m in checks if m]
    return Result(len(ok) / len(checks), f"matches page: {', '.join(ok) or 'none'} of {', '.join(n for n, _ in checks)}")


@check("SCH-04")
def service_page_schema(ctx: SiteContext) -> Result:
    svc = [p for p in ctx.service_pages if p.f.ok]
    if not svc:
        return Result.na("no service pages found")
    with_schema = [p for p in svc if p.types() & SERVICE_TYPES]
    return Result(len(with_schema) / len(svc), f"{len(with_schema)}/{len(svc)} service pages with Service/FAQ/Person/Product schema")


@check("SCH-05")
def same_as(ctx: SiteContext) -> Result:
    links = set()
    for o in org_objects(ctx):
        s = o.get("sameAs") or []
        links.update(s if isinstance(s, list) else [s])
    return Result(1 if len(links) >= 2 else 0.5 if links else 0, f"{len(links)} sameAs link(s)")


@check("SCH-06")
def schema_in_raw(ctx: SiteContext) -> Result:
    home = ctx.home
    if not home.f.rendered_html:
        return Result.na("no render needed; raw HTML was authoritative")
    raw_blocks = home.raw.css('script[type="application/ld+json"]')
    rendered_blocks = home.rendered.css('script[type="application/ld+json"]')
    if not rendered_blocks:
        return Result.na("no schema at all (see SCH-02)")
    return Result(1 if raw_blocks else 0, f"{len(raw_blocks)} block(s) in raw HTML vs {len(rendered_blocks)} after JS")


def _json(o) -> str:
    return json.dumps(o)[:200]
