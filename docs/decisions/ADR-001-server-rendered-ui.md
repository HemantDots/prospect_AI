# ADR-001 · Server-rendered UI (Jinja2 + HTMX) for the Basic package

**Status:** accepted · 2026-12-21

**Context.** The proposal commits to "a web application" without naming a framework. The Basic package has
three screens (Find & Profile, Audits, Activity) plus auth. The engineering notes suggested Next.js.

**Decision.** Render pages from FastAPI with Jinja2; use HTMX for the one dynamic element (run progress).
No separate front-end build, no JSON API surface to version.

**Consequences.** Roughly a tenth of the code of a React front end, one deploy unit, and the concept
screens are reproduced faithfully. If Premium's live dashboard needs richer interactivity, a React app can
be added then, reading from the same models through a small API; nothing in Basic blocks that.
