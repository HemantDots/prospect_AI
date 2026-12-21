"""Parsed view of one collected site, shared by all checks."""
import json
from dataclasses import dataclass, field

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from app.collector.fetch import Fetched, word_count


@dataclass
class Page:
    f: Fetched
    raw: HTMLParser
    rendered: HTMLParser
    is_home: bool = False

    @property
    def url(self) -> str:
        return self.f.final_url or self.f.url

    @property
    def best(self) -> HTMLParser:  # rendered when we have it, else raw
        return self.rendered if self.f.rendered_html else self.raw

    @property
    def text(self) -> str:
        return self.best.body.text(separator=" ") if self.best.body else ""

    @property
    def jsonld(self) -> tuple[list[dict], int]:
        """(parsed objects, number of blocks that failed to parse) from the best HTML."""
        objs, bad = [], 0
        for s in self.best.css('script[type="application/ld+json"]'):
            try:
                data = json.loads(s.text() or "")
            except ValueError:
                bad += 1
                continue
            items = data.get("@graph", data) if isinstance(data, dict) else data
            objs.extend(i for i in (items if isinstance(items, list) else [items]) if isinstance(i, dict))
        return objs, bad

    def types(self) -> set[str]:
        out = set()
        for o in self.jsonld[0]:
            t = o.get("@type", [])
            out.update(t if isinstance(t, list) else [t])
        return out


@dataclass
class SiteContext:
    url: str
    origin: str
    pages: list[Page]
    aux: dict[str, Fetched]
    probes: dict[str, Fetched]
    extra: dict = field(default_factory=dict)

    @property
    def home(self) -> Page:
        return self.pages[0]

    @property
    def service_pages(self) -> list[Page]:
        return [p for p in self.pages if not p.is_home and any(w in p.url.lower() for w in ("service", "treatment", "what-we-do"))]

    @staticmethod
    def from_collected(c: dict) -> "SiteContext":
        pages = [
            Page(f, HTMLParser(f.raw_html or ""), HTMLParser(f.rendered_html or f.raw_html or ""), is_home=i == 0)
            for i, f in enumerate(c["pages"])
        ]
        return SiteContext(c["url"], c["origin"], pages, c["aux"], c["probes"])

    def page_avg(self, fn) -> tuple[float | None, list[str]]:
        """Average a per-page 0..1 function over fetched pages, homepage counted twice. Returns (score, notes)."""
        total = weight = 0.0
        notes = []
        for p in self.pages:
            if not p.f.ok:
                continue
            w = 2.0 if p.is_home else 1.0
            v, note = fn(p)
            if v is None:
                continue
            total += w * v
            weight += w
            if note:
                notes.append(note)
        return (total / weight if weight else None), notes


def words(p: Page, rendered: bool) -> int:
    return word_count(p.f.rendered_html if rendered else p.f.raw_html)
