import re
from datetime import datetime

from app.audit.checks import Result, check
from app.audit.context import SiteContext


@check("MAC-01")
def llms_txt(ctx: SiteContext) -> Result:
    f = ctx.aux.get("llms.txt")
    ok = bool(f and f.status == 200 and f.raw_html.lstrip().startswith("#"))
    return Result(1 if ok else 0, "llms.txt present" if ok else "no llms.txt (minor; few engines use it)")


@check("MAC-02")
def sitemap_lastmod(ctx: SiteContext) -> Result:
    sm = ctx.aux.get("sitemap.xml")
    if not sm or sm.status != 200:
        return Result.na("no sitemap (see ACC-05)")
    mods = re.findall(r"<lastmod>\s*(\d{4})-", sm.raw_html)
    if not mods:
        return Result(0, "sitemap has no lastmod")
    plausible = all(2000 <= int(y) <= datetime.now().year for y in mods)
    return Result(1 if plausible else 0, f"{len(mods)} lastmod entries, plausible={plausible}")
