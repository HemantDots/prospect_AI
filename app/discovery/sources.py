"""Candidate companies for a Run. Every source returns dicts: {name, website, phone, address, source, source_url}.

Domain-list upload and OpenStreetMap work with no keys. Serper (Google results) and Google Places
are optional paid upgrades that need the client's keys.
"""
import logging
import re

import httpx

from app.config import settings
from app.models import Run

log = logging.getLogger(__name__)


def from_domain_list(run: Run) -> list[dict]:
    return [{"name": "", "website": d, "phone": "", "address": "", "source": "domain_list", "source_url": ""} for d in run.domain_list if d.strip()]


def from_serper(run: Run) -> list[dict]:
    if not settings.serper_api_key:
        return []
    out = []
    for niche in run.niches or [run.industry]:
        q = f"{niche or run.industry} {run.region}".strip()
        r = httpx.post("https://google.serper.dev/places", json={"q": q, "gl": run.country.lower(), "num": 40},
                       headers={"X-API-KEY": settings.serper_api_key}, timeout=30)
        r.raise_for_status()
        for p in r.json().get("places", []):
            if p.get("website"):
                out.append({"name": p.get("title", ""), "website": p["website"], "phone": p.get("phoneNumber", ""),
                            "address": p.get("address", ""), "source": "serper_places", "source_url": p.get("website", "")})
    return out


def from_google_places(run: Run) -> list[dict]:
    if not settings.google_places_api_key:
        return []
    out = []
    for niche in run.niches or [run.industry]:
        r = httpx.post(
            "https://places.googleapis.com/v1/places:searchText",
            json={"textQuery": f"{niche or run.industry} in {run.region}", "maxResultCount": 20},
            headers={"X-Goog-Api-Key": settings.google_places_api_key,
                     "X-Goog-FieldMask": "places.displayName,places.websiteUri,places.nationalPhoneNumber,places.formattedAddress"},
            timeout=30,
        )
        r.raise_for_status()
        for p in r.json().get("places", []):
            if p.get("websiteUri"):
                out.append({"name": p.get("displayName", {}).get("text", ""), "website": p["websiteUri"],
                            "phone": p.get("nationalPhoneNumber", ""), "address": p.get("formattedAddress", ""),
                            "source": "google_places", "source_url": p["websiteUri"]})
    return out


OSM_KEYS = "^(amenity|healthcare|shop|office|craft|tourism|leisure)$"
# public mirrors: each is down or rate-limited now and then, so the first one that answers with JSON wins
OVERPASS_URLS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
                 "https://overpass.private.coffee/api/interpreter")


def _overpass(query: str, headers: dict) -> list[dict]:
    last = ""
    for url in OVERPASS_URLS:
        try:
            r = httpx.post(url, data={"data": query}, headers=headers, timeout=httpx.Timeout(90, connect=10))
            if r.status_code == 200:
                return r.json().get("elements", [])  # mirrors label JSON as text/html, so parse instead
            last = f"{url}: HTTP {r.status_code}"
        except (httpx.HTTPError, ValueError) as e:  # ValueError: HTML error page with status 200
            last = f"{url}: {e}"
        log.warning("overpass mirror failed: %s", last)
    raise RuntimeError(f"all Overpass mirrors failed; last: {last}")


def from_openstreetmap(run: Run) -> list[dict]:
    """Free, keyless: Nominatim turns the region into a bounding box, Overpass lists tagged businesses in it."""
    if not run.region:
        return []
    ua = {"User-Agent": settings.user_agent}
    r = httpx.get("https://nominatim.openstreetmap.org/search",
                  params={"q": run.region, "countrycodes": run.country.lower(), "format": "json", "limit": 1},
                  headers=ua, timeout=30)
    r.raise_for_status()
    if not r.json():
        return []
    s, n, w, e = r.json()[0]["boundingbox"]
    out = []
    for niche in run.niches or [run.industry]:
        # shortcut: niche word matched as a regex against OSM tag values (e.g. "dentist" ~ amenity=dentist);
        # add a niche→tag map when free text like "dental clinic" misses too often
        word = re.sub(r"\s+", "[ _]", (niche or run.industry).strip().lower())
        if not word:
            continue
        q = f'[out:json][timeout:60];nwr[~"{OSM_KEYS}"~"{word}",i]({s},{w},{n},{e});out tags 200;'
        for el in _overpass(q, ua):
            t = el.get("tags", {})
            site = t.get("website") or t.get("contact:website")
            if site and t.get("name"):
                addr = " ".join(t.get(k, "") for k in ("addr:housenumber", "addr:street", "addr:city", "addr:postcode")).strip()
                out.append({"name": t["name"], "website": site, "phone": t.get("phone") or t.get("contact:phone", ""),
                            "address": addr, "source": "openstreetmap",
                            "source_url": f"https://www.openstreetmap.org/{el['type']}/{el['id']}"})
    return out


SOURCES = (from_domain_list, from_openstreetmap, from_serper, from_google_places)


def discover(run: Run) -> list[dict]:
    found = []
    for src in SOURCES:
        try:
            found += src(run)
        except Exception as e:  # one source failing must not sink the run
            log.warning("source %s failed: %s", src.__name__, e)
    return found
