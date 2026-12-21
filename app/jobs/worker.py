"""Single polling worker. Run with:  python -m app.jobs.worker"""
import logging
import time
from datetime import UTC, datetime

from sqlalchemy import select

from app.db import SessionLocal
from app.jobs.pipeline import HANDLERS
from app.models import Job

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("worker")
MAX_ATTEMPTS = 3


def run_one() -> bool:
    with SessionLocal() as db:
        job = db.scalar(select(Job).where(Job.status == "queued").order_by(Job.id).with_for_update(skip_locked=True).limit(1))
        if not job:
            return False
        job.status, job.attempts = "running", job.attempts + 1
        db.commit()
        try:
            HANDLERS[job.kind](db, job.payload)
            job.status = "done"
        except Exception as e:
            db.rollback()
            job = db.get(Job, job.id)
            job.error = f"{type(e).__name__}: {e}"[:2000]
            job.status = "queued" if job.attempts < MAX_ATTEMPTS else "failed"
            log.warning("job %s %s attempt %s: %s", job.id, job.kind, job.attempts, job.error)
            if job.kind == "finish_run" and job.status == "failed":
                job.status, job.attempts = "queued", 0  # finish_run only waits; never give up on it
        job.finished_at = datetime.now(UTC)
        db.commit()
        return True


if __name__ == "__main__":
    log.info("worker started")
    while True:
        if not run_one():
            time.sleep(2)
