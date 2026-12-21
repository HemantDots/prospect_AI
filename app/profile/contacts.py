"""Pick the decision maker and label their email valid / risky / invalid."""
import logging
import re

import dns.resolver
import httpx

from app.config import settings
from app.profile.extract import GENERIC_LOCAL

log = logging.getLogger(__name__)
ROLE_PRIORITY = ("owner", "founder", "director", "principal", "practice manager", "general manager", "ceo", "manager", "partner", "dr")


def role_rank(role: str) -> int:
    r = role.lower()
    return next((i for i, k in enumerate(ROLE_PRIORITY) if k in r), len(ROLE_PRIORITY))


def has_mx(domain: str) -> bool:
    try:
        return bool(dns.resolver.resolve(domain, "MX", lifetime=5))
    except Exception:
        return False


def verify_email(email: str) -> tuple[str, str]:
    """Returns (status, evidence). Without a verifier key we can only get to 'risky'."""
    if not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", email):
        return "invalid", "bad syntax"
    local, domain = email.rsplit("@", 1)
    if not has_mx(domain):
        return "invalid", "domain has no MX record"
    if settings.zerobounce_api_key:
        try:
            r = httpx.get("https://api.zerobounce.net/v2/validate", params={"api_key": settings.zerobounce_api_key, "email": email}, timeout=15)
            st = r.json().get("status", "")
            if st == "valid":
                return "valid", "ZeroBounce: valid"
            if st in ("catch-all", "unknown"):
                return "risky", f"ZeroBounce: {st}"
            return "invalid", f"ZeroBounce: {st}"
        except Exception as e:
            log.warning("verifier failed for %s: %s", email, e)
    if local.lower() in GENERIC_LOCAL:
        return "risky", "role address (MX ok, not person-verified)"
    return "risky", "syntax + MX ok; no SMTP verification configured"


def candidate_emails(people: list[dict], published: list[tuple[str, str]], domain: str) -> list[dict]:
    """Published addresses first. Pattern guesses only when a confirmed person has none, and they are labelled as guesses."""
    out = [{"email": e, "source_url": u, "guessed": False} for e, u in published if e.endswith("@" + domain) or not published]
    personal = [c for c in out if c["email"].split("@")[0] not in GENERIC_LOCAL]
    if personal or not people:
        return out
    # shortcut: pattern guess uses first@ and first.last@ only; add pattern learning when a verifier key is present
    first, *rest = people[0]["name"].lower().split()
    last = rest[-1] if rest else ""
    guesses = [f"{first}@{domain}"] + ([f"{first}.{last}@{domain}"] if last else [])
    return out + [{"email": g, "source_url": "", "guessed": True} for g in guesses]


def build_contacts(profile: dict, domain: str, phone: str) -> list[dict]:
    people = sorted(profile["people"], key=lambda p: role_rank(p.get("role", "")))
    contacts = []
    for cand in candidate_emails(people, profile["emails"], domain):
        status, ev = verify_email(cand["email"])
        if cand["guessed"]:
            status = "risky" if status != "invalid" else "invalid"
            ev = "pattern guess; " + ev
        person = people[0] if people else {"name": "", "role": "", "confidence": 0.0}
        contacts.append({
            "name": person["name"], "role": person["role"], "email": cand["email"], "email_status": status,
            "email_evidence": ev, "phone": phone, "source_url": cand["source_url"] or person.get("source_url", ""),
            "confidence": person.get("confidence", 0.0) * (0.6 if cand["guessed"] else 1.0),
        })
    if not contacts and people:  # named person, no email at all
        p = people[0]
        contacts.append({"name": p["name"], "role": p["role"], "email": "", "email_status": "unknown", "email_evidence": "no email published",
                         "phone": phone, "source_url": p.get("source_url", ""), "confidence": p.get("confidence", 0.0)})
    return contacts
