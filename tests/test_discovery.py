from urllib.parse import unquote_plus

import httpx
import respx

from app.discovery import sources
from app.models import Run


def _run(**kw):
    r = Run(industry="dentist", niches=[], region="Chatswood NSW", country="AU", domain_list=[])
    for k, v in kw.items():
        setattr(r, k, v)
    return r


@respx.mock
def test_openstreetmap_source_yields_only_named_sites_with_source_url():
    respx.get("https://nominatim.openstreetmap.org/search").mock(
        return_value=httpx.Response(200, json=[{"boundingbox": ["-33.81", "-33.78", "151.17", "151.20"]}]))
    respx.post("https://overpass-api.de/api/interpreter").mock(return_value=httpx.Response(406))  # main mirror down
    overpass = respx.post("https://overpass.kumi.systems/api/interpreter").mock(return_value=httpx.Response(200, json={"elements": [
        {"type": "node", "id": 1, "tags": {"name": "Rosebank Dental", "amenity": "dentist", "website": "https://rosebank.com.au",
                                           "phone": "+61 2 5550 1842", "addr:street": "Victoria Ave", "addr:city": "Chatswood"}},
        {"type": "way", "id": 2, "tags": {"name": "No Site Dental", "amenity": "dentist"}},
        {"type": "node", "id": 3, "tags": {"amenity": "dentist", "contact:website": "https://anon.com.au"}},
    ]}))
    out = sources.from_openstreetmap(_run())
    q = unquote_plus(overpass.calls[0].request.content.decode())
    assert 'amenity|healthcare' in q and '"dentist",i](-33.81,151.17,-33.78,151.20);out tags 200;' in q
    assert out == [{"name": "Rosebank Dental", "website": "https://rosebank.com.au", "phone": "+61 2 5550 1842",
                    "address": "Victoria Ave Chatswood", "source": "openstreetmap", "source_url": "https://www.openstreetmap.org/node/1"}]


def test_openstreetmap_skips_without_region():
    assert sources.from_openstreetmap(_run(region="")) == []
