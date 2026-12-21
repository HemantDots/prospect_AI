import re
from datetime import datetime, timedelta

from app.audit.checks import Result, check
from app.audit.context import SiteContext

ROLE_RE = re.compile(r"\b(director|owner|principal|founder|manager|ceo|dr\.?|practice manager|general manager|partner)\b", re.I)
DATE_RE = re.compile(r"\b(20[12]\d)[-/.](\d{1,2})[-/.](\d{1,2})\b|\b(20[12]\d)\b")


@check("TRU-01")
def about_contact(ctx: SiteContext) -> Result:
    urls = " ".join(p.url.lower() for p in ctx.pages if p.f.ok)
    have = [w for w in ("about", "contact") if w in urls]
    return Result(len(have) / 2, f"found: {', '.join(have) or 'neither'}")


@check("TRU-02")
def named_people(ctx: SiteContext) -> Result:
    persons = any("Person" in p.types() for p in ctx.pages)
    role_hits = sum(len(ROLE_RE.findall(p.text)) for p in ctx.pages if p.f.ok)
    ok = persons or role_hits >= 2
    return Result(1 if ok else 0, f"Person schema={persons}, role mentions={role_hits}")


@check("TRU-03")
def freshness(ctx: SiteContext) -> Result:
    years = []
    for p in ctx.pages:
        if not p.f.ok:
            continue
        for o in p.jsonld[0]:
            for k in ("dateModified", "datePublished"):
                if m := DATE_RE.search(str(o.get(k, ""))):
                    years.append(int(m.group(1) or m.group(4)))
        for m in DATE_RE.finditer(p.text):
            years.append(int(m.group(1) or m.group(4)))
    if not years:
        return Result(0, "no dates found on pages or in schema")
    newest = max(years)
    cutoff = (datetime.now() - timedelta(days=730)).year
    return Result(1 if newest >= cutoff else 0.5, f"newest date seen: {newest}")


@check("TRU-04")
def no_mixed_content(ctx: SiteContext) -> Result:
    h = ctx.home
    if not (h.url.startswith("https://")):
        return Result(0, "site not served over HTTPS")
    mixed = [n.attributes.get("src", "") for n in h.best.css("img[src], script[src], link[href]") if (n.attributes.get("src") or n.attributes.get("href") or "").startswith("http://")]
    return Result(0 if mixed else 1, f"{len(mixed)} http:// asset(s) on an https page")
