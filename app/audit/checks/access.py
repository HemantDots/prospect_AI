import re
from urllib.robotparser import RobotFileParser

from app.audit.catalog import RETRIEVAL_BOTS
from app.audit.checks import Result, check
from app.audit.context import SiteContext
from app.collector.fetch import looks_like_challenge


def robots_parser(ctx: SiteContext) -> RobotFileParser | None:
    r = ctx.aux.get("robots.txt")
    if not r or r.status != 200:
        return None
    rp = RobotFileParser()
    rp.parse(r.raw_html.splitlines())
    return rp


@check("ACC-01")
def homepage_reachable(ctx: SiteContext) -> Result:
    h = ctx.home.f
    if h.error:
        return Result(0, f"fetch failed: {h.error}")
    ok = h.status == 200 and h.redirects <= 2
    return Result(1 if ok else 0, f"HTTP {h.status} after {h.redirects} redirect(s) → {h.final_url}")


@check("ACC-02")
def robots_allows_retrieval_bots(ctx: SiteContext) -> Result:
    rp = robots_parser(ctx)
    if rp is None:
        return Result(1, "no robots.txt (everything allowed by default)")
    allowed = [b for b in RETRIEVAL_BOTS if rp.can_fetch(b, ctx.url)]
    blocked = sorted(set(RETRIEVAL_BOTS) - set(allowed))
    ctx.extra["robots_blocked"] = blocked
    return Result(len(allowed) / len(RETRIEVAL_BOTS), f"blocked in robots.txt: {', '.join(blocked) or 'none'}")


@check("ACC-03")
def firewall_serves_bots(ctx: SiteContext) -> Result:
    browser = ctx.probes.get("browser")
    if not browser or not browser.ok:
        return Result.na("browser probe itself failed; cannot compare")
    served, blocked = [], []
    for bot in RETRIEVAL_BOTS:
        p = ctx.probes.get(bot)
        if p is None:
            continue
        (blocked if (p.error or looks_like_challenge(p)) else served).append(f"{bot}→{p.status or p.error[:30]}")
    ctx.extra["waf_blocked"] = [b.split("→")[0] for b in blocked]
    return Result.frac(len(served), len(served) + len(blocked), f"blocked: {', '.join(blocked) or 'none'}; served: {len(served)}")


@check("ACC-04")
def no_noindex(ctx: SiteContext) -> Result:
    def per_page(p):
        xrt = p.f.headers.get("x-robots-tag", "").lower()
        metas = " ".join((m.attributes.get("content") or "").lower() for m in p.best.css('meta[name="robots"], meta[name="googlebot"]'))
        bad = [d for d in ("noindex", "nosnippet", "noai") if d in xrt or d in metas]
        if p.is_home and "noindex" in bad:
            ctx.extra["homepage_noindex"] = True
        return (0 if bad else 1), (f"{p.url}: {','.join(bad)}" if bad else "")
    v, notes = ctx.page_avg(per_page)
    return Result(v, "; ".join(notes) or "no noindex/nosnippet found") if v is not None else Result.na("no pages fetched")


@check("ACC-05")
def sitemap_lists_key_pages(ctx: SiteContext) -> Result:
    sm = ctx.aux.get("sitemap.xml")
    if not sm or sm.status != 200 or "<urlset" not in sm.raw_html and "<sitemapindex" not in sm.raw_html:
        return Result(0, "no valid sitemap.xml at site root")
    if "<sitemapindex" in sm.raw_html:
        return Result(0.5, "sitemap index present; child sitemaps not expanded")  # shortcut: index not expanded, expand when ACC-05 false-positives matter
    locs = set(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm.raw_html))
    key = [p.url.rstrip("/") for p in ctx.pages[1:] if p.f.ok]
    missing = [u for u in key if u not in {loc.rstrip("/") for loc in locs}]
    return Result(1 if not missing else 0.5, f"{len(locs)} urls; key pages missing: {len(missing)}")


@check("ACC-06")
def https_and_ttfb(ctx: SiteContext) -> Result:
    h = ctx.home.f
    if not h.ok:
        return Result.na("homepage not fetched")
    https = (h.final_url or h.url).startswith("https://")
    fast = (h.ttfb_ms or 9999) < 1500
    return Result((https + fast) / 2, f"https={https}, ttfb={h.ttfb_ms}ms")
