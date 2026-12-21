"""Job handling on an in-memory SQLite database: no network, no PostgreSQL."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.export.files import rows
from app.jobs import pipeline, worker
from app.models import Company, Job, Run


@pytest.fixture
def db(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "SessionLocal", Session)
    with Session() as s:
        yield s


def _run(db, domains):
    run = Run(name="r", domain_list=[], stats={})
    db.add(run)
    db.flush()
    for d in domains:
        db.add(Company(run_id=run.id, domain=d, name=d))
    db.commit()
    return run


def test_finish_run_waits_only_for_its_own_profiles(db):
    a, b = _run(db, ["a.com"]), _run(db, ["b.com"])
    db.add(Job(kind="profile", payload={"company_id": b.companies[0].id}))  # run b still working
    db.commit()
    pipeline.finish_run(db, a.id)
    assert db.get(Run, a.id).status == "done"


def test_profile_that_gives_up_marks_the_company(db, monkeypatch):
    run = _run(db, ["a.com"])
    cid = run.companies[0].id
    db.add(Job(kind="profile", payload={"company_id": cid}, attempts=worker.MAX_ATTEMPTS - 1))
    db.commit()
    monkeypatch.setitem(pipeline.HANDLERS, "profile", lambda db, p: 1 / 0)
    assert worker.run_one()
    c = db.get(Company, cid)
    db.refresh(c)
    assert c.status == "error" and "ZeroDivisionError" in c.exclusion_reason


def test_export_neutralises_formulas_but_keeps_phones():
    c = Company(name="=HYPERLINK(\"http://evil\")", website="https://x.com", phone="+61 2 5550 1842", services=[], contacts=[], audits=[])
    row = rows([c])[0]
    assert row[0] == "'=HYPERLINK(\"http://evil\")" and row[5] == "+61 2 5550 1842" and row[7] == ""


def test_recover_requeues_jobs_left_running(db):
    db.add(Job(kind="profile", payload={"company_id": 1}, status="running"))
    db.commit()
    worker.recover()
    assert db.query(Job).filter_by(status="queued").count() == 1
