import re

from app.audit.checks import Result, check
from app.audit.context import SiteContext, words

WALL_WORDS = ("accept all cookies", "we use cookies", "sign in to continue", "log in to view", "verify you are human")
PHONE_RE = re.compile(r"(\+?\d[\d\s().-]{7,}\d)")
ADDRESS_RE = re.compile(r"\b(street|st\.?|road|rd\.?|avenue|ave\.?|drive|dr\.?|suite|level|nsw|vic|qld|wa|sa|tas|act|nt)\b", re.I)


@check("REN-01")
def raw_vs_rendered(ctx: SiteContext) -> Result:
    def per_page(p):
        raw = words(p, rendered=False)
        if not p.f.rendered_html:  # no render needed means raw was already rich
            return 1.0, ""
        rendered = max(words(p, rendered=True), 1)
        ratio = raw / rendered
        score = 1.0 if ratio >= 0.9 else 0.0 if ratio < 0.3 else (ratio - 0.3) / 0.6
        if p.is_home:
            ctx.extra["raw_ratio_home"] = ratio
        return score, f"{p.url}: {raw}/{rendered} words without JS ({ratio:.0%})"
    v, notes = ctx.page_avg(per_page)
    return Result(v, "; ".join(notes) or "content present in raw HTML") if v is not None else Result.na("no pages fetched")


@check("REN-02")
def no_wall(ctx: SiteContext) -> Result:
    def per_page(p):
        # a wall is a problem only when it hides the content: little text AND wall wording
        low = p.text.lower()
        walled = words(p, rendered=bool(p.f.rendered_html)) < 80 and any(w in low for w in WALL_WORDS)
        return (0 if walled else 1), (f"{p.url}: interstitial hides content" if walled else "")
    v, notes = ctx.page_avg(per_page)
    return Result(v, "; ".join(notes) or "no blocking interstitial") if v is not None else Result.na("no pages fetched")


@check("REN-03")
def essentials_in_raw(ctx: SiteContext) -> Result:
    raw = ctx.home.raw.body.text(separator=" ") if ctx.home.raw.body else ""
    has_phone = bool(PHONE_RE.search(raw)) or bool(ctx.home.raw.css_first('a[href^="tel:"]'))
    has_addr = bool(ADDRESS_RE.search(raw))
    has_services = any(w in raw.lower() for w in ("service", "treatment", "we offer", "what we do"))
    got = [n for n, ok in (("services", has_services), ("address", has_addr), ("phone", has_phone)) if ok]
    return Result(len(got) / 3, f"in raw HTML: {', '.join(got) or 'none'}")


@check("REN-04")
def meaningful_text(ctx: SiteContext) -> Result:
    def per_page(p):
        n = words(p, rendered=bool(p.f.rendered_html))
        return (1 if n >= 150 else 0), (f"{p.url}: {n} words" if n < 150 else "")
    v, notes = ctx.page_avg(per_page)
    return Result(v, "; ".join(notes) or "all pages ≥150 words") if v is not None else Result.na("no pages fetched")
