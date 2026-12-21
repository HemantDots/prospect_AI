# Prospect AI

AI-powered lead generation: find the companies that match a target market, build a clean and verified
contact profile for each, audit every prospect's website for AI-search readiness, and hand over a
CRM-ready dataset where every row carries a specific, provable reason to make contact.

This repository implements the **Basic package** from the Dotsquares proposal (v1.0). Standard (email
campaigns) and Premium (AI voice calling, dashboard) build on top of it; see [docs/07-roadmap.md](docs/07-roadmap.md).

## What the Basic package does

| Stage | What happens | Code |
|---|---|---|
| Find | Target market by industry, niche, region and/or an uploaded domain list; candidates from OpenStreetMap (free, no key), plus Google Places / Serper when keys are set | `app/discovery/` |
| Clean | Canonical domains, deduplication, phone and name normalisation, incomplete records excluded | `app/quality/` |
| Collect | Polite tiered crawl of the homepage and up to 5 key pages, robots/sitemap/llms.txt, per-bot probes; raw and rendered HTML stored | `app/collector/` |
| Audit | 31 deterministic checks, 0–100 score with caps, bands, confidence, top-3 findings with evidence and a fix | `app/audit/` |
| Profile | Company facts and decision maker from JSON-LD, mailto/tel and an optional schema-constrained LLM pass; emails labelled valid / risky / invalid | `app/profile/` |
| Deliver | Web UI (Find & Profile, Audits, Activity log) and CSV / Excel export | `app/web/`, `app/export/` |

## Quick start

```bash
make setup                                   # uv sync + Playwright Chromium
sudo -u postgres psql -f scripts/create_db.sql   # once: role + database
cp .env.example .env                         # set SECRET_KEY at minimum
make migrate                                 # create tables
uv run python scripts/create_user.py you@company.com "Your Name"
make run                                     # http://localhost:8000
make worker                                  # in a second terminal
```

Full instructions: [docs/06-setup-and-run.md](docs/06-setup-and-run.md).

## Documentation

- [01 Project overview](docs/01-project-overview.md) — what we are building and for whom
- [02 Scope: Basic package](docs/02-scope-basic-package.md) — features, assumptions, exclusions, receivables
- [03 Architecture](docs/03-architecture.md) — pipeline, modules, request flow
- [04 Audit scoring](docs/04-audit-scoring.md) — the documented formula behind the score
- [05 Data model](docs/05-data-model.md)
- [06 Setup and run](docs/06-setup-and-run.md)
- [07 Roadmap](docs/07-roadmap.md) — Standard and Premium packages
- [Decisions](docs/decisions/) — ADRs
- [Reference](docs/reference/) — source deck, proposal, architecture notes and UI concept screens

## Development

```bash
make test     # pytest, no network or database needed
make lint     # ruff
```
