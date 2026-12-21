.PHONY: setup migrate run worker test lint
setup:        ## install deps + browser
	uv sync --extra dev && uv run playwright install chromium
migrate:      ## apply migrations
	uv run alembic upgrade head
run:          ## web app on :8000
	uv run uvicorn app.main:app --reload --port 8000
worker:       ## background job worker
	uv run python -m app.jobs.worker
test:
	uv run pytest -q
lint:
	uv run ruff check app tests
