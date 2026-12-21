"""Single polling worker. Run with:  python -m app.jobs.worker"""
import logging
import time
from datetime import UTC, datetime

from sqlalchemy import select, update

from app.db import SessionLocal
from app.jobs.pipeline import HANDLERS
from app.models import Company, Job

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
            if job.kind == "profile" and job.status == "failed":
                db.execute(update(Company).where(Company.id == job.payload["company_id"]).values(status="error", exclusion_reason=job.error[:200]))
        job.finished_at = datetime.now(UTC)
        db.commit()
        return True


def recover() -> None:
    """shortcut: assumes one worker, so every "running" job is a leftover from a crash or a lost connection; add an age check when workers > 1"""
    with SessionLocal() as db:
        db.execute(update(Job).where(Job.status == "running").values(status="queued"))
        db.commit()


if __name__ == "__main__":
    recover()
    log.info("worker started")
    while True:
        try:
            busy = run_one()
        except Exception:  # a dropped DB connection must not end the only worker
            log.exception("worker loop")
            time.sleep(5)
            recover()
            busy = False
        if not busy:
            time.sleep(2)
