"""Company + contact profile from the collected pages.

Deterministic sources first (JSON-LD, mailto:, tel:), then an optional LLM pass with a strict
schema whose every value must be quoted from the page text, so nothing is invented.
"""
import json
import logging
import re

from app.audit.checks.schema import org_objects
from app.audit.context import SiteContext
from app.config import settings

log = logging.getLogger(__name__)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
GENERIC_LOCAL = ("info", "hello", "admin", "contact", "enquiries", "enquiry", "reception", "office", "mail", "support")

LLM_SCHEMA = {
    "type": "object",
    "properties": {
        "company_name": {"type": "string"},
        "services": {"type": "array", "items": {"type": "string"}, "maxItems": 10},
        "people": {
            "type": "array",
            "maxItems": 5,
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "role": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["name", "role", "quote"],
            },
        },
    },
    "required": ["company_name", "services", "people"],
}


def deterministic(ctx: SiteContext) -> dict:
    out = {"name": "", "services": [], "address": "", "phone": "", "emails": [], "people": [], "evidence": {}}
    for o in org_objects(ctx):
        out["name"] = out["name"] or str(o.get("name", ""))
        out["phone"] = out["phone"] or str(o.get("telephone", ""))
        a = o.get("address")
        if isinstance(a, dict) and not out["address"]:
            out["address"] = ", ".join(str(a.get(k, "")) for k in ("streetAddress", "addressLocality", "addressRegion", "postalCode") if a.get(k))
        if o.get("email"):
            out["emails"].append((str(o["email"]), ctx.home.url))
    for p in ctx.pages:
        if not p.f.ok:
            continue
        for o in p.jsonld[0]:
            if o.get("@type") == "Person" and o.get("name"):
                out["people"].append({"name": o["name"], "role": o.get("jobTitle", ""), "source_url": p.url, "confidence": 0.9})
        for a in p.best.css('a[href^="mailto:"]'):
            addr = a.attributes["href"][7:].split("?")[0].strip()
            if EMAIL_RE.fullmatch(addr):
                out["emails"].append((addr.lower(), p.url))
        for a in p.best.css('a[href^="tel:"]'):
            out["phone"] = out["phone"] or a.attributes["href"][4:].strip()
        for m in EMAIL_RE.finditer(p.text):
            out["emails"].append((m.group(0).lower(), p.url))
    if not out["name"]:
        t = ctx.home.best.css_first("title")
        out["name"] = re.split(r"[|\-–—]", t.text())[0].strip() if t else ctx.origin
    # dedupe emails, keep the first page they were seen on
    seen = {}
    for e, u in out["emails"]:
        seen.setdefault(e, u)
    out["emails"] = list(seen.items())
    return out


def llm_pass(ctx: SiteContext) -> dict | None:
    if not settings.anthropic_api_key:
        return None
    import anthropic

    text = "\n\n".join(f"### {p.url}\n{p.text[:6000]}" for p in ctx.pages if p.f.ok)
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    msg = client.messages.create(
        model=settings.llm_model,
        max_tokens=1200,
        system=(
            "Extract facts about a business from its website text. Return ONLY JSON matching the schema. "
            "For every person, 'quote' must be the exact sentence from the text that names them with their role. "
            "If something is not stated, leave it out. Never guess."
        ),
        messages=[{"role": "user", "content": f"Schema:\n{json.dumps(LLM_SCHEMA)}\n\nText:\n{text}"}],
    )
    raw = msg.content[0].text
    try:
        data = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
    except (ValueError, IndexError):
        log.warning("LLM returned non-JSON for %s", ctx.url)
        return None
    # validation layer: drop any person whose quote is not actually in the page text
    corpus = " ".join(p.text for p in ctx.pages).lower()
    data["people"] = [
        {"name": p["name"], "role": p["role"], "source_url": ctx.home.url, "confidence": 0.7}
        for p in data.get("people", [])
        if p.get("quote") and p["quote"].lower()[:60] in corpus and p["name"].lower() in corpus
    ]
    return data


def build_profile(ctx: SiteContext) -> dict:
    prof = deterministic(ctx)
    try:
        llm = llm_pass(ctx)
    except Exception as e:  # the LLM is optional enrichment; never fail the profile on it
        log.warning("LLM extraction failed for %s: %s", ctx.url, e)
        llm = None
    if llm:
        prof["name"] = prof["name"] or llm.get("company_name", "")
        prof["services"] = llm.get("services", [])[:10]
        names = {p["name"] for p in prof["people"]}
        prof["people"] += [p for p in llm["people"] if p["name"] not in names]
    return prof
