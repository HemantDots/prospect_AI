# 04 · Audit scoring (the documented formula)

Implemented in `app/audit/catalog.yaml` (weights, caps, bands) and `app/audit/engine.py`.
Score version = catalog version + hash of the catalog, stored on every audit.

## Principles
- Deterministic: same stored artifacts in, same score out. Nothing fuzzy changes the score.
- Three outcomes per check: a fraction 0–1, **N/A** (removed from the denominator) or **error** (our fault,
  removed from the denominator and never counted against the site).
- Every result carries evidence text, e.g. `blocked: PerplexityBot→403; served: 3`.
- Blocking *training* crawlers (GPTBot, ClaudeBot, CCBot…) is a policy choice: recorded, zero weight. Only
  blocking *retrieval/search* bots (OAI-SearchBot, ChatGPT-User, PerplexityBot, Claude-SearchBot) costs points.

## Catalog (100 points)

| Category | Pts | Checks |
|---|---|---|
| A. Crawl access | 25 | ACC-01 reachable 3 · ACC-02 robots allows retrieval bots 6 · ACC-03 firewall serves bots 7 · ACC-04 no noindex 4 · ACC-05 sitemap 3 · ACC-06 HTTPS+TTFB 2 |
| B. Renderability | 20 | REN-01 raw/rendered ratio 10 · REN-02 no wall 4 · REN-03 essentials in raw HTML 4 · REN-04 ≥150 words 2 |
| C. Structure | 15 | STR-01 one H1 4 · STR-02 no skipped levels 2 · STR-03 unique title+desc 3 · STR-04 page per service 4 · STR-05 alt text 2 |
| D. Structured data | 20 | SCH-01 JSON-LD parses 3 · SCH-02 Organization 4 · SCH-03 matches page 4 · SCH-04 service schema 5 · SCH-05 sameAs 2 · SCH-06 schema in raw 2 |
| E. Trust | 10 | TRU-01 About+Contact 3 · TRU-02 named people 2 · TRU-03 freshness 3 · TRU-04 no mixed content 2 |
| F. Agent usability | 7 | AGT-01 labelled fields 2 · AGT-02 accessible names 2 · AGT-03 no CAPTCHA on contact 2 · AGT-04 tel/mailto 1 |
| G. Machine aids | 3 | MAC-01 llms.txt 1 · MAC-02 sitemap lastmod 2 |

Per-check scoring rules are in the `desc` of each catalog entry and in the check's docstring/evidence.

## Roll-up
```
score = round(100 × Σ weight×earned / Σ weight)   over checks with status == scored
```
Page-level checks average over fetched pages with the homepage counted twice. Category scores use the
same formula over the category's checks.

## Caps
| Condition | Total capped at |
|---|---|
| ACC-01 fails | 10 (in practice the audit is `scan_blocked` or `unreachable` and never scored) |
| All retrieval bots blocked (robots.txt ∪ WAF) | 35 |
| Homepage raw/rendered ratio < 0.2 | 50 |
| Homepage noindex | 40 |

The report shows both: "Raw 71, capped to 35 because AI retrieval bots are blocked."

## Confidence
If N/A + error checks remove more than 30 of the 100 points, the audit is flagged **low confidence**.

## Bands
0–39 Critical · 40–59 Weak · 60–79 Fair · 80–100 Strong

## Lead finding
`impact = weight × (1 − earned)`. Rank by impact, tie-break by the catalog's `explain` rank (how easy it is
to prove and explain to a non-technical reader). Top three become `primary_findings`, each with evidence
and a one-line fix; the first two feed the opening line.

## Scan blocked / unreachable
If the homepage returns 403/429/503 or a bot-challenge page for our identified bot, the audit status is
`scan_blocked`. If no HTTP response arrives at all (DNS failure, connection refused, timeout) it is
`unreachable`: the site is down or broken (also 404 / 5xx), not blocking us. In both cases the score is null and no further pages
are fetched (proposal assumption). The browser-UA probe result is kept as evidence.

## Calibrate before shipping
Run ~100 real sites in the pilot niche, check the spread, hand-verify findings on ~30. Track the
false-finding rate: a wrong claim in an outreach email costs more than a missed one. Re-weight once
visibility data exists (Standard/Premium roadmap).
