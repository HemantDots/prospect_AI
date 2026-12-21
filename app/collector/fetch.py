"""Tiered fetcher: httpx first, Playwright only when the page is a JS shell.

Every fetch records status, headers, timing and redirects, because the audit checks
need that evidence. Nothing here evades bot protection: a 403/challenge is a finding.
"""
import asyncio
import logging
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from app.config import settings

log = logging.getLogger(__name__)
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
TIMEOUT = httpx.Timeout(20.0, connect=10.0)
JS_SHELL_WORDS = 150  # below this many words in raw HTML we assume a JS-rendered page
PER_DOMAIN_DELAY = 1.0  # seconds between requests to one host


@dataclass
class Fetched:
    url: str
    final_url: str = ""
    status: int | None = None
    headers: dict = field(default_factory=dict)
    raw_html: str = ""
    rendered_html: str = ""
    ttfb_ms: int | None = None
    redirects: int = 0
    error: str = ""
    ua: str = ""

    @property
    def ok(self) -> bool:
        return self.status is not None and 200 <= self.status < 400


def word_count(html: str) -> int:
    if not html:
        return 0
    tree = HTMLParser(html)
    for tag in tree.css("script, style, noscript"):
        tag.decompose()
    return len(tree.body.text(separator=" ").split()) if tree.body else 0


def looks_like_challenge(f: Fetched) -> bool:
    """Cloudflare/Akamai/DataDome interstitials: blocked, not content."""
    if f.status in (403, 429, 503):
        return True
    low = f.raw_html[:4000].lower()
    return any(s in low for s in ("cf-challenge", "just a moment", "attention required", "datadome", "akamai"))


async def fetch_raw(client: httpx.AsyncClient, url: str, ua: str | None = None) -> Fetched:
    ua = ua or settings.user_agent
    f = Fetched(url=url, ua=ua)
    t0 = time.perf_counter()
    try:
        r = await client.get(url, headers={"User-Agent": ua, "Accept": "text/html,*/*;q=0.8"})
        f.ttfb_ms = int((time.perf_counter() - t0) * 1000)
        f.status, f.final_url = r.status_code, str(r.url)
        f.headers = {k.lower(): v for k, v in r.headers.items()}
        f.redirects = len(r.history)
        if "text/html" in f.headers.get("content-type", "") or url.endswith((".txt", ".xml")):
            f.raw_html = r.text
    except httpx.HTTPError as e:
        f.error = f"{type(e).__name__}: {e}"
    return f


async def render(url: str, ua: str | None = None) -> str:
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            page = await browser.new_page(user_agent=ua or settings.user_agent)
            await page.goto(url, wait_until="networkidle", timeout=30000)
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")  # trigger lazy content
            await page.wait_for_timeout(500)
            return await page.content()
        finally:
            await browser.close()


async def fetch_page(client: httpx.AsyncClient, url: str) -> Fetched:
    """Raw fetch; escalate to a rendered copy when the raw HTML is thin. Both are kept."""
    f = await fetch_raw(client, url)
    if f.ok and not looks_like_challenge(f) and word_count(f.raw_html) < JS_SHELL_WORDS:
        try:
            f.rendered_html = await render(f.final_url or url)
        except Exception as e:  # rendering is best-effort; raw result still stands
            log.info("render failed for %s: %s", url, e)
    return f


def key_pages(home_html: str, base_url: str, limit: int = 5) -> list[str]:
    """Homepage nav links that look like About / Contact / Services pages, same host only."""
    host = urlparse(base_url).netloc
    wanted = ("about", "contact", "service", "treatment", "what-we-do", "team", "our-")
    seen, out = set(), []
    for a in HTMLParser(home_html).css("a[href]"):
        href = urljoin(base_url, a.attributes.get("href", "")).split("#")[0]
        p = urlparse(href)
        if p.netloc != host or href in seen or not any(w in p.path.lower() for w in wanted):
            continue
        seen.add(href)
        out.append(href)
        if len(out) >= limit:
            break
    return out


async def collect_site(url: str) -> dict:
    """Everything the audit and profiler need for one site, fetched politely in one pass."""
    if not url.startswith("http"):
        url = "https://" + url
    origin = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
        home = await fetch_page(client, url)
        pages = [home]
        for u in key_pages(home.rendered_html or home.raw_html, home.final_url or url):
            await asyncio.sleep(PER_DOMAIN_DELAY)
            pages.append(await fetch_page(client, u))
        aux = {}
        for name in ("robots.txt", "sitemap.xml", "llms.txt"):
            await asyncio.sleep(PER_DOMAIN_DELAY)
            aux[name] = await fetch_raw(client, f"{origin}/{name}")
        # Probe the homepage once as a browser and once per retrieval bot (see audit/catalog.yaml).
        from app.audit.catalog import RETRIEVAL_BOTS

        probes = {"browser": await fetch_raw(client, url, BROWSER_UA)}
        for bot in RETRIEVAL_BOTS:
            await asyncio.sleep(PER_DOMAIN_DELAY)
            probes[bot] = await fetch_raw(client, url, f"Mozilla/5.0 (compatible; {bot}/1.0)")
    return {"url": url, "origin": origin, "pages": pages, "aux": aux, "probes": probes}
