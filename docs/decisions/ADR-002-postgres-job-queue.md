# ADR-002 · Jobs table in Postgres instead of a broker

**Status:** accepted · 2026-12-21

**Context.** Crawling and auditing take seconds to minutes per company and must run outside web requests.
Options: Celery/Redis, Temporal/Prefect, or a table.

**Decision.** A `jobs` table claimed with `SELECT … FOR UPDATE SKIP LOCKED` by a polling worker. Three
attempts, errors stored on the row.

**Consequences.** No extra infrastructure for the pilot; multiple workers already work. Scheduling,
rate-limit pools and long-running workflows are not covered. Move to Temporal or Prefect when runs exceed
a few thousand companies or when per-domain throttling across workers is needed.
