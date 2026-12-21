import re

from app.audit.checks import Result, check
from app.audit.context import SiteContext


@check("STR-01")
def one_h1(ctx: SiteContext) -> Result:
    def per_page(p):
        n = len(p.best.css("h1"))
        return (1 if n == 1 else 0), ("" if n == 1 else f"{p.url}: {n} H1")
    v, notes = ctx.page_avg(per_page)
    return Result(v, "; ".join(notes) or "one H1 on every page") if v is not None else Result.na("no pages fetched")


@check("STR-02")
def heading_order(ctx: SiteContext) -> Result:
    def per_page(p):
        levels = [int(h.tag[1]) for h in p.best.css("h1,h2,h3,h4,h5,h6")]
        skipped = any(b - a > 1 for a, b in zip(levels, levels[1:], strict=False))
        return (0 if skipped else 1), (f"{p.url}: skipped heading level" if skipped else "")
    v, notes = ctx.page_avg(per_page)
    return Result(v, "; ".join(notes) or "no skipped levels") if v is not None else Result.na("no pages fetched")


@check("STR-03")
def unique_title_desc(ctx: SiteContext) -> Result:
    titles, descs, ok, n = [], [], 0, 0
    for p in ctx.pages:
        if not p.f.ok:
            continue
        t = (p.best.css_first("title").text() if p.best.css_first("title") else "").strip()
        m = p.best.css_first('meta[name="description"]')
        d = (m.attributes.get("content") or "").strip() if m else ""
        n += 1
        if t and d and t not in titles and d not in descs:
            ok += 1
        titles.append(t)
        descs.append(d)
    return Result.frac(ok, n, f"{ok}/{n} pages with unique title+description")


@check("STR-04")
def service_pages_exist(ctx: SiteContext) -> Result:
    # services mentioned in homepage headings/nav vs dedicated URLs found
    nav_text = " ".join(a.text().lower() for a in ctx.home.best.css("nav a, header a"))
    mentioned = {w for w in re.findall(r"[a-z]{4,}", nav_text) if w not in ("home", "about", "contact", "blog", "news")}
    if not mentioned:
        return Result.na("no navigation found to infer services")
    svc = ctx.service_pages
    return Result(1 if len(svc) >= 2 else 0.5 if svc else 0, f"{len(svc)} dedicated service page(s) found in nav")


@check("STR-05")
def alt_text(ctx: SiteContext) -> Result:
    imgs = [i for p in ctx.pages if p.f.ok for i in p.best.css("img")]
    with_alt = [i for i in imgs if (i.attributes.get("alt") or "").strip()]
    return Result.frac(len(with_alt), len(imgs), f"{len(with_alt)}/{len(imgs)} images with alt")
