"""Build a SiteContext from HTML strings so checks and the engine run with no network."""
import pytest

from app.audit.context import SiteContext
from app.collector.fetch import Fetched


def fetched(url, html="", status=200, headers=None, rendered="", error="", ttfb=300, redirects=0):
    return Fetched(url=url, final_url=url, status=status, headers=headers or {"content-type": "text/html"},
                   raw_html=html, rendered_html=rendered, ttfb_ms=ttfb, redirects=redirects, error=error, ua="test")


def site(home_html, pages=None, robots="", sitemap="", llms="", bot_status=200, **home_kw):
    origin = "https://example.com"
    home = fetched(origin + "/", home_html, **home_kw)
    extra = [fetched(origin + path, html) for path, html in (pages or {}).items()]
    aux = {
        "robots.txt": fetched(origin + "/robots.txt", robots, 200 if robots else 404),
        "sitemap.xml": fetched(origin + "/sitemap.xml", sitemap, 200 if sitemap else 404),
        "llms.txt": fetched(origin + "/llms.txt", llms, 200 if llms else 404),
    }
    from app.audit.catalog import RETRIEVAL_BOTS
    probes = {"browser": fetched(origin + "/", home_html)}
    probes |= {b: fetched(origin + "/", "" if bot_status != 200 else home_html, bot_status) for b in RETRIEVAL_BOTS}
    return SiteContext.from_collected({"url": origin + "/", "origin": origin, "pages": [home] + extra, "aux": aux, "probes": probes})


GOOD_HOME = """<!doctype html><html lang="en"><head><title>Rosebank Dental | Chatswood</title>
<meta name="description" content="Implants, orthodontics and cosmetic dentistry in Chatswood NSW">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"Dentist","name":"Rosebank Dental","url":"https://example.com",
"logo":"https://example.com/logo.png","telephone":"+61 2 5550 1842","address":{"@type":"PostalAddress","streetAddress":"12 Victoria Avenue","addressLocality":"Chatswood","addressRegion":"NSW","postalCode":"2067"},
"sameAs":["https://facebook.com/rosebank","https://linkedin.com/company/rosebank"],"dateModified":"2026-03-02"}</script></head>
<body><header><nav><a href="/about">About</a><a href="/services/implants">Implants</a><a href="/services/orthodontics">Orthodontics</a><a href="/contact">Contact</a></nav></header>
<main><h1>Rosebank Dental, Chatswood</h1><h2>Our services</h2><p>We offer dental implants, orthodontics and cosmetic treatment. Our practice at 12 Victoria Avenue, Chatswood NSW welcomes new patients.
Dr Alice Fenn is the principal dentist and practice owner. Call <a href="tel:+61255501842">(02) 5550 1842</a> or email <a href="mailto:a.fenn@example.com">a.fenn@example.com</a>.</p>
<img src="https://example.com/a.jpg" alt="Reception"><form><label for="n">Name</label><input id="n"><button>Send</button></form>
<p>""" + ("Friendly, modern dentistry with a focus on comfort and long-term oral health for every patient. " * 20) + """</p></main></body></html>"""

SERVICE_PAGE = """<html><head><title>Dental implants | Rosebank</title><meta name="description" content="Implant dentistry in Chatswood">
<script type="application/ld+json">{"@type":"Service","name":"Dental implants"}</script></head><body><h1>Dental implants</h1><h2>What to expect</h2><p>""" + ("Implant treatment explained in plain language. " * 40) + """</p></body></html>"""

SHELL_HOME = """<html><head><title>App</title></head><body><div id="root"></div><script src="/bundle.js"></script></body></html>"""
RENDERED_HOME = "<html><head><title>App</title></head><body><main><h1>Northstar Skincare</h1><p>" + ("Rendered client-side content about skincare services. " * 60) + "</p></main></body></html>"


@pytest.fixture
def good_site():
    return site(GOOD_HOME, pages={"/about": GOOD_HOME.replace("Rosebank Dental | Chatswood", "About | Rosebank").replace('content="Implants', 'content="About us'),
                                  "/services/implants": SERVICE_PAGE, "/contact": GOOD_HOME.replace("Rosebank Dental | Chatswood", "Contact | Rosebank").replace('content="Implants', 'content="Contact')},
                robots="User-agent: *\nAllow: /\n",
                sitemap="<urlset><url><loc>https://example.com/</loc><lastmod>2026-03-01</lastmod></url><url><loc>https://example.com/about</loc></url><url><loc>https://example.com/services/implants</loc></url><url><loc>https://example.com/contact</loc></url></urlset>",
                llms="# Rosebank Dental\n")


@pytest.fixture
def blocked_site():
    return site(GOOD_HOME, robots="User-agent: OAI-SearchBot\nDisallow: /\nUser-agent: PerplexityBot\nDisallow: /\n", bot_status=403)


@pytest.fixture
def js_shell_site():
    return site(SHELL_HOME, rendered=RENDERED_HOME)
