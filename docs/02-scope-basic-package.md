# 02 · Scope: Basic package

Source: proposal v1.0, "Scope of Work" and "Engagement Packages". Investment AU $9,751.50 one-time.

## Features and where they live

### Login
| Requirement | Implementation |
|---|---|
| Sign in with email + password | `POST /login`, bcrypt hash, signed 12-hour session cookie |
| Forgotten password via emailed link | `POST /forgot-password` → 1-hour signed token → `/reset-password/{token}`; link is logged when SMTP is not configured |
| Change password after sign-in | `/account` |
| Sign out | `POST /logout` |

### Find & Profile
| Requirement | Implementation |
|---|---|
| Target market by domain list, industry, niche, region, alone or combined | `Run` model; form on the Find & Profile page; domain list by paste or file upload. Industry/niche + region is searched on OpenStreetMap (free, keyless: Nominatim bounding box → Overpass tagged businesses with a website); Serper and Google Places are optional paid sources used only when their key is set |
| Website tracing | Every source yields a website; `canonical_domain()` keys the company; the homepage fetch confirms it is live |
| Contact profile: verified name, email, phone, industry, services | `app/profile/extract.py` (deterministic + optional LLM), `app/profile/contacts.py` (role ranking, email status) |

### Data Quality
| Requirement | Implementation |
|---|---|
| Duplicate removal | Same canonical domain, or fuzzy name match ≥92 with same phone (`quality/clean.py`) |
| Record validation | Rows without a usable website or name are marked `excluded` with a reason, never deleted |
| Standardised format | E.164/international phone, title-cased names, one schema for every row |
| Segmentation | `Company.segment` (first niche of the run); grouping in export |
| System mapping | Export columns are fixed and documented so a CRM import map can be built once |
| CRM-ready export | `/runs/{id}/export.csv` and `.xlsx` |

### AI-Visibility Audit
| Requirement | Implementation |
|---|---|
| Score out of 100 on the prospect record | `Audit.score`, shown in both tables and the detail page |
| H1/H2 checks, llms.txt, content structure and metadata | STR-01/02, MAC-01, SCH-*, STR-03 among 31 checks |
| Specific gaps highlighted for outreach | `Audit.primary_findings` (top 3 by points lost) with evidence and a one-line fix, plus `opening_line` |
| Prioritise by gap size | Audits page sorts lowest score first and labels priority High / Medium / Low |

### Compliance (Basic subset)
| Requirement | Implementation |
|---|---|
| Activity log: who launched runs and exported data | `ActivityLog`, `/activity` |
| Data deletion on request | Deleting a `Company` cascades to contacts, snapshots and audits (SQL / admin; UI in a later sprint) |

## Key assumptions honoured
- Public sources only. Unpublished details are `not found` or labelled (`email_status = risky`, `guessed` pattern emails).
- Record counts depend on the segment; the UI shows exactly what was found and removed.
- The score follows a documented formula (`docs/04-audit-scoring.md`) and does not claim AI rankings.
- Sites that block automated access are marked **scan blocked** and not accessed further.

## Exclusions (MVP)
- No guaranteed coverage or accuracy.
- No collection from sites whose terms prohibit it; no firewall or CAPTCHA bypass.
- No direct CRM integration; CSV/Excel only.
- Paid services for higher coverage (email verification, enrichment, proxies, higher LLM tiers) are the client's accounts, on approval.

## Receivables from the client
Target market details with 3–5 ideal examples; target countries; export format and CRM; third-party keys
(LLM, and for later packages email sending and telephony).
