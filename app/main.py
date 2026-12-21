import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.auth.router import router as auth_router
from app.config import settings
from app.web.router import router as web_router

logging.basicConfig(level=logging.INFO)
if settings.secret_key in ("dev-only-change-me", "change-me-to-a-long-random-string"):
    raise RuntimeError("set SECRET_KEY in .env")
app = FastAPI(title="Prospect AI", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "web" / "static")), name="static")
app.include_router(auth_router)
app.include_router(web_router)


@app.get("/healthz")
def healthz():
    return {"ok": True}
