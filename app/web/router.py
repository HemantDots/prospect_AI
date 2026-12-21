from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth.security import current_user
from app.db import get_db
from app.export.files import to_csv, to_xlsx
from app.models import ActivityLog, Company, Job, Run, User
from app.web.templates import render

router = APIRouter(dependencies=[Depends(current_user)])


def _runs(db: Session) -> list[Run]:
    return list(db.scalars(select(Run).order_by(Run.id.desc())))


def _run_with_companies(db: Session, run_id: int) -> Run | None:
    return db.scalar(select(Run).where(Run.id == run_id).options(selectinload(Run.companies).selectinload(Company.contacts),
                                                                 selectinload(Run.companies).selectinload(Company.audits)))


@router.get("/")
def home(request: Request, run_id: int | None = None, db: Session = Depends(get_db)):
    runs = _runs(db)
    run = _run_with_companies(db, run_id or (runs[0].id if runs else 0)) if runs else None
    companies = sorted((c for c in (run.companies if run else []) if c.status != "excluded"), key=lambda c: c.name)
    return render(request, "find.html", runs=runs, run=run, companies=companies, active="find")


@router.post("/runs")
async def create_run(
    request: Request,
    name: str = Form(...),
    industry: str = Form(""),
    niches: str = Form(""),
    region: str = Form(""),
    country: str = Form("AU"),
    business_signal: str = Form(""),
    domains: str = Form(""),
    domain_file: UploadFile | None = File(None),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    uploaded = (await domain_file.read()).decode("utf-8", "ignore") if domain_file and domain_file.filename else ""
    domain_list = sorted({d.strip() for d in (domains + "\n" + uploaded).replace(",", "\n").splitlines() if d.strip()})
    run = Run(name=name.strip(), industry=industry.strip(), niches=[n.strip() for n in niches.split(",") if n.strip()],
              region=region.strip(), country=country.strip().upper()[:2] or "AU", business_signal=business_signal.strip(),
              domain_list=domain_list, status="queued", created_by=user.id)
    db.add(run)
    db.flush()
    db.add(Job(kind="discover", payload={"run_id": run.id}))
    db.add(ActivityLog(user_id=user.id, action="run.launch", detail={"run_id": run.id, "name": run.name}))
    db.commit()
    return RedirectResponse(f"/?run_id={run.id}", status_code=303)


@router.get("/runs/{run_id}/status")
def run_status(request: Request, run_id: int, db: Session = Depends(get_db)):
    run = _run_with_companies(db, run_id)
    done = sum(1 for c in run.companies if c.status in ("profiled", "scan_blocked", "excluded"))
    return render(request, "partials/run_status.html", run=run, done=done, total=len(run.companies))


@router.get("/audits")
def audits(request: Request, run_id: int | None = None, db: Session = Depends(get_db)):
    runs = _runs(db)
    run = _run_with_companies(db, run_id or (runs[0].id if runs else 0)) if runs else None
    companies = [c for c in (run.companies if run else []) if c.latest_audit and c.latest_audit.score is not None]
    companies.sort(key=lambda c: c.latest_audit.score)  # biggest gap first = warmest lead
    return render(request, "audits.html", runs=runs, run=run, companies=companies, active="audits")


@router.get("/audits/{company_id}")
def audit_detail(request: Request, company_id: int, db: Session = Depends(get_db)):
    c = db.scalar(select(Company).where(Company.id == company_id).options(selectinload(Company.contacts), selectinload(Company.audits)))
    if not c:
        return RedirectResponse("/audits", status_code=303)
    return render(request, "audit_detail.html", runs=_runs(db), run=c.run, c=c, audit=c.latest_audit, active="audits")


@router.get("/runs/{run_id}/export.{fmt}")
def export(run_id: int, fmt: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    run = _run_with_companies(db, run_id)
    if not run or fmt not in ("csv", "xlsx"):
        return RedirectResponse("/", status_code=303)
    db.add(ActivityLog(user_id=user.id, action="export", detail={"run_id": run_id, "format": fmt}))
    db.commit()
    body = to_csv(run.companies) if fmt == "csv" else to_xlsx(run.companies)
    media = "text/csv" if fmt == "csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    fname = f"prospect-ai-{run.name.lower().replace(' ', '-')}.{fmt}"
    return Response(body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{fname}"'})


@router.get("/activity")
def activity(request: Request, db: Session = Depends(get_db)):
    logs = list(db.scalars(select(ActivityLog).order_by(ActivityLog.id.desc()).limit(200)))
    users = {u.id: u.email for u in db.scalars(select(User))}
    return render(request, "activity.html", runs=_runs(db), run=None, logs=logs, users=users, active="activity")
