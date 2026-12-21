"""Core tables for the Basic package. See docs/05-data-model.md."""
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = _now()


class Run(Base):
    """One target-market definition and everything found for it (the 'Run: NSW Dental Clinics' chip in the UI)."""
    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    industry: Mapped[str] = mapped_column(String(200), default="")
    niches: Mapped[list] = mapped_column(JSON, default=list)
    region: Mapped[str] = mapped_column(String(200), default="")
    country: Mapped[str] = mapped_column(String(2), default="AU")
    business_signal: Mapped[str] = mapped_column(String(300), default="")
    domain_list: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(30), default="draft")  # draft|running|done|failed
    stats: Mapped[dict] = mapped_column(JSON, default=dict)  # matched, traced, dupes_removed, ...
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = _now()
    companies: Mapped[list["Company"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (UniqueConstraint("run_id", "domain", name="uq_company_run_domain"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    name: Mapped[str] = mapped_column(String(300), default="")
    domain: Mapped[str] = mapped_column(String(255), index=True)
    website: Mapped[str] = mapped_column(String(500), default="")
    industry: Mapped[str] = mapped_column(String(200), default="")
    services: Mapped[list] = mapped_column(JSON, default=list)
    address: Mapped[str] = mapped_column(String(500), default="")
    phone: Mapped[str] = mapped_column(String(50), default="")
    segment: Mapped[str] = mapped_column(String(100), default="")
    sources: Mapped[list] = mapped_column(JSON, default=list)  # [{source, url, fetched_at}]
    status: Mapped[str] = mapped_column(String(30), default="new")  # new|profiled|excluded|scan_blocked|unreachable|error
    exclusion_reason: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = _now()
    run: Mapped[Run] = relationship(back_populates="companies")
    contacts: Mapped[list["Contact"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    audits: Mapped[list["Audit"]] = relationship(back_populates="company", cascade="all, delete-orphan")

    @property
    def latest_audit(self) -> "Audit | None":
        return max(self.audits, key=lambda a: a.id, default=None)

    @property
    def primary_contact(self) -> "Contact | None":
        order = {"valid": 0, "risky": 1, "unknown": 2, "invalid": 3}
        return min(self.contacts, key=lambda c: order.get(c.email_status, 9), default=None)


class Contact(Base):
    __tablename__ = "contacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[str] = mapped_column(String(200), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    email_status: Mapped[str] = mapped_column(String(20), default="unknown")  # valid|risky|invalid|unknown
    email_evidence: Mapped[str] = mapped_column(String(300), default="")
    phone: Mapped[str] = mapped_column(String(50), default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    company: Mapped[Company] = relationship(back_populates="contacts")


class PageSnapshot(Base):
    """Stored crawl artifacts so audits are re-runnable without re-fetching."""
    __tablename__ = "page_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    url: Mapped[str] = mapped_column(String(1000))
    kind: Mapped[str] = mapped_column(String(20), default="page")  # page|robots|sitemap|llms|bot_probe
    status: Mapped[int | None] = mapped_column(Integer)
    headers: Mapped[dict] = mapped_column(JSON, default=dict)
    raw_html: Mapped[str] = mapped_column(Text, default="")
    rendered_html: Mapped[str] = mapped_column(Text, default="")
    meta: Mapped[dict] = mapped_column(JSON, default=dict)  # ttfb_ms, redirects, final_url, error, ua
    fetched_at: Mapped[datetime] = _now()


class Audit(Base):
    __tablename__ = "audits"
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    score: Mapped[int | None] = mapped_column(Integer)
    raw_score: Mapped[int | None] = mapped_column(Integer)
    band: Mapped[str] = mapped_column(String(20), default="")
    cap_reason: Mapped[str] = mapped_column(String(200), default="")
    confidence: Mapped[str] = mapped_column(String(10), default="high")  # high|low
    category_scores: Mapped[dict] = mapped_column(JSON, default=dict)
    findings: Mapped[list] = mapped_column(JSON, default=list)  # every check result with evidence
    primary_findings: Mapped[list] = mapped_column(JSON, default=list)  # top 3, with fix text
    opening_line: Mapped[str] = mapped_column(Text, default="")
    score_version: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(20), default="done")  # done|scan_blocked|unreachable|error
    created_at: Mapped[datetime] = _now()
    company: Mapped[Company] = relationship(back_populates="audits")


class Job(Base):
    """Minimal queue. shortcut: single polling worker, no retries beyond `attempts`; move to a real queue when >1 worker is needed."""
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)  # discover|profile|audit
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)  # queued|running|done|failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = _now()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ActivityLog(Base):
    __tablename__ = "activity_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(60))  # run.launch|export|login|...
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = _now()
