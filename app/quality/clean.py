"""Validate, standardise and dedupe. Runs before anything is shown or exported."""
import re
from urllib.parse import urlparse

import phonenumbers
from rapidfuzz import fuzz


def canonical_domain(url_or_domain: str) -> str:
    s = url_or_domain.strip().lower()
    if "://" not in s:
        s = "https://" + s
    host = urlparse(s).netloc.split(":")[0]
    return host[4:] if host.startswith("www.") else host


def clean_phone(raw: str, country: str = "AU") -> str:
    try:
        n = phonenumbers.parse(raw, country)
        return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.INTERNATIONAL) if phonenumbers.is_valid_number(n) else ""
    except phonenumbers.NumberParseException:
        return ""


def clean_name(raw: str) -> str:
    s = re.sub(r"\s+", " ", raw or "").strip()
    return s.title() if s.islower() or s.isupper() else s


def is_duplicate(a: dict, b: dict) -> bool:
    if a["domain"] == b["domain"]:
        return True
    return fuzz.token_set_ratio(a.get("name", ""), b.get("name", "")) >= 92 and a.get("phone") and a.get("phone") == b.get("phone")


def dedupe(companies: list[dict]) -> tuple[list[dict], int]:
    kept: list[dict] = []
    for c in companies:
        if any(is_duplicate(c, k) for k in kept):
            continue
        kept.append(c)
    return kept, len(companies) - len(kept)


def validate(c: dict) -> str:
    """Return an exclusion reason or '' when the record is complete enough to keep."""
    if not c.get("domain") or "." not in c["domain"]:
        return "no usable website"
    if not c.get("name"):
        return "no business name"
    return ""
