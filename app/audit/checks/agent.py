from app.audit.checks import Result, check
from app.audit.context import SiteContext

CAPTCHA_HINTS = ("recaptcha", "hcaptcha", "turnstile", "g-recaptcha")


@check("AGT-01")
def labelled_fields(ctx: SiteContext) -> Result:
    ok = n = 0
    for p in ctx.pages:
        if not p.f.ok:
            continue
        label_for = {lab.attributes.get("for") for lab in p.best.css("label[for]")}
        for f in p.best.css("input:not([type=hidden]):not([type=submit]), textarea, select"):
            n += 1
            a = f.attributes
            if a.get("id") in label_for or a.get("aria-label") or a.get("aria-labelledby") or f.parent and f.parent.tag == "label":
                ok += 1
    return Result.frac(ok, n, f"{ok}/{n} form fields labelled")


@check("AGT-02")
def accessible_names(ctx: SiteContext) -> Result:
    ok = n = 0
    for p in ctx.pages:
        if not p.f.ok:
            continue
        for el in p.best.css("a[href], button"):
            n += 1
            a = el.attributes
            if el.text(strip=True) or a.get("aria-label") or a.get("title") or el.css_first("img[alt]"):
                ok += 1
    return Result.frac(ok, n, f"{ok}/{n} links/buttons with an accessible name")


@check("AGT-03")
def contact_without_captcha(ctx: SiteContext) -> Result:
    contact = [p for p in ctx.pages if p.f.ok and "contact" in p.url.lower()] or [ctx.home]
    html = (contact[0].f.rendered_html or contact[0].f.raw_html).lower()
    has_form = "<form" in html
    captcha = any(h in html for h in CAPTCHA_HINTS)
    if not has_form:
        return Result.na("no contact form found")
    return Result(0 if captcha else 1, f"contact form {'behind CAPTCHA' if captcha else 'without CAPTCHA'}")


@check("AGT-04")
def tel_mailto(ctx: SiteContext) -> Result:
    tel = any(p.best.css_first('a[href^="tel:"]') for p in ctx.pages if p.f.ok)
    mail = any(p.best.css_first('a[href^="mailto:"]') for p in ctx.pages if p.f.ok)
    return Result((tel + mail) / 2, f"tel:={tel}, mailto:={mail}")
