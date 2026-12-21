# Working in this repo

- Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL, Jinja2 + HTMX. Dependencies via `uv`. Run `make test` before finishing a change.
- Style: the smallest complete change (ponytail). Reuse what exists in `app/`; no new abstraction, option or dependency without a reason named in the PR.
- The audit score must stay deterministic: checks read only stored artifacts, every result carries evidence, weights live in `app/audit/catalog.yaml` and must sum to 100. Bump `version` there when you change weights or thresholds.
- Never add bot-evasion. A blocked fetch is a finding, not a problem to route around (proposal: "scan blocked").
- Data comes from public pages only. Any extracted contact must be traceable to a source URL; LLM output is validated against page text before it is stored.
- Docs in `docs/` are part of the deliverable. Update the one that describes what you changed.
