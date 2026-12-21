# 05 · Data model

`app/models.py`. Migrations in `alembic/versions`.

| Table | Purpose | Key fields |
|---|---|---|
| `users` | Platform logins | email (unique), password_hash |
| `runs` | One target-market definition and its results | name, industry, niches[], region, country, business_signal, domain_list[], status, stats{} |
| `companies` | One business per (run, canonical domain) | name, domain, website, industry, services[], address, phone, segment, sources[], status (`new·profiled·excluded·scan_blocked·unreachable·error`), exclusion_reason |
| `contacts` | People at a company | name, role, email, email_status (`valid·risky·invalid·unknown`), email_evidence, phone, source_url, confidence |
| `page_snapshots` | Stored crawl artifacts (re-score without re-fetch) | url, kind (`page·robots·sitemap·llms`), status, headers{}, raw_html, rendered_html, meta{ttfb_ms, redirects, final_url, error, ua} |
| `audits` | One scored audit per company per run of the engine | score, raw_score, band, cap_reason, confidence, category_scores{}, findings[], primary_findings[], opening_line, score_version, status |
| `jobs` | Minimal queue | kind (`discover·profile·finish_run`), payload{}, status, attempts, error |
| `activity_log` | Compliance trail | user_id, action (`login·run.launch·export`), detail{} |

Provenance: every company keeps `sources[] = [{source, url, fetched_at}]`; every contact keeps
`source_url` and `email_evidence`; every audit keeps `score_version` and its full `findings[]` with
evidence, so any number in an export can be traced back.
