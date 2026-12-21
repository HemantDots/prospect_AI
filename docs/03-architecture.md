# 03 · Architecture

## Shape

One FastAPI process serves the UI; one worker process runs the pipeline from a `jobs` table in Postgres.
Both share `app/` and the same models. No message broker, no separate API for the UI (server-rendered
Jinja2 with HTMX polling for progress). See ADR-001 and ADR-002.

```
browser ──HTTP──► FastAPI (app/main.py)
                   ├─ app/auth       login, reset, account
                   └─ app/web        Find & Profile, Audits, Activity, export
                            │ writes Run + Job(discover)
                            ▼
                     PostgreSQL ◄──── worker (app/jobs/worker.py)
                                        └─ app/jobs/pipeline.py
                                             discover_run ─► app/discovery  (domain list, OpenStreetMap, Serper, Google Places)
                                                          ─► app/quality    (canonical domain, dedupe, validate)
                                             profile_company ─► app/collector (httpx → Playwright, probes)
                                                             ─► app/audit    (SiteContext → 31 checks → engine)
                                                             ─► app/profile  (extract, contacts, verify)
                                             finish_run
```

## Pipeline per run

1. `discover` job: every source returns candidate dicts; domains are canonicalised; `dedupe()` and
   `validate()` run; one `Company` per kept candidate; a `profile` job per company; one `finish_run` job.
2. `profile` job (per company): `collect_site()` fetches the homepage, up to 5 key pages found in the nav,
   `robots.txt`, `sitemap.xml`, `llms.txt`, then probes the homepage once as a browser and once per
   AI retrieval bot UA. Everything is stored as `PageSnapshot` rows. `run_audit()` scores from the stored
   context. If the homepage refused our bot, the company is `scan_blocked` (or `unreachable` when no
   response came at all) and nothing else is fetched. A profile job that fails three times leaves the
   company in status `error` with the message in `exclusion_reason`.
   Otherwise `build_profile()` and `build_contacts()` fill the company and its contacts, and an `Audit`
   row is written.
3. `finish_run`: waits (by failing and re-queuing) until no profile jobs remain, then writes run stats.

## Collector rules
- Identify ourselves (`BOT_NAME (+BOT_CONTACT_URL)`), 1 s between requests to one host, 20 s timeout.
- httpx first; Playwright only when the raw HTML has fewer than 150 words. Both copies are kept because
  the raw-vs-rendered difference is itself a score input (REN-01).
- A 403/429/challenge page is recorded as evidence (ACC-03), never retried with tricks.

## Extraction rules
- Deterministic first: JSON-LD Organization/LocalBusiness/Person, `mailto:`, `tel:`, visible emails.
- LLM pass (optional, `ANTHROPIC_API_KEY`): strict JSON schema; each person must come with a quote that
  is verified to exist in the page text, or the person is dropped.
- Emails: published first. Pattern guesses only when a named person has no published personal address,
  and they are labelled `risky` with evidence "pattern guess".
- Status is `valid` only with a verifier API result; otherwise the best we claim is `risky`.

## Front end
Jinja2 templates in `app/web/templates`, one stylesheet. Layout mirrors the proposal's concept screens:
left sidebar (Find & Profile, Audits; Outreach / Calls / Dashboard shown locked for later packages), run
selector chip in the header, stat cards, table, audit detail with score ring, categories, top findings,
opening line and the full check list.
