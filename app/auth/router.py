import logging
import smtplib
from email.message import EmailMessage

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import (
    RESET_MAX_AGE,
    SESSION_COOKIE,
    SESSION_MAX_AGE,
    current_user,
    hash_password,
    read_token,
    reset_token,
    session_token,
    verify_password,
)
from app.config import settings
from app.db import get_db
from app.models import ActivityLog, User
from app.web.templates import render

log = logging.getLogger(__name__)
router = APIRouter()


def _send_reset_email(to: str, link: str) -> None:
    if not settings.smtp_host:
        log.warning("SMTP not configured; password reset link for %s: %s", to, link)
        return
    msg = EmailMessage()
    msg["Subject"] = "Reset your Prospect AI password"
    msg["From"], msg["To"] = settings.smtp_from, to
    msg.set_content(f"Use this link within 1 hour to reset your password:\n\n{link}\n")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as s:
        s.starttls()
        if settings.smtp_user:
            s.login(settings.smtp_user, settings.smtp_password)
        s.send_message(msg)


@router.get("/login")
def login_form(request: Request):
    return render(request, "auth/login.html", error="")


@router.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if not user or not verify_password(password, user.password_hash):
        return render(request, "auth/login.html", error="Email or password is incorrect.", status_code=401)
    db.add(ActivityLog(user_id=user.id, action="login"))
    db.commit()
    resp = RedirectResponse("/", status_code=303)
    resp.set_cookie(SESSION_COOKIE, session_token(user.id), max_age=SESSION_MAX_AGE, httponly=True, samesite="lax")
    return resp


@router.post("/logout")
def logout():
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie(SESSION_COOKIE)
    return resp


@router.get("/forgot-password")
def forgot_form(request: Request):
    return render(request, "auth/forgot.html", sent=False)


@router.post("/forgot-password")
def forgot(request: Request, email: str = Form(...), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user:  # same response either way, so the form can't be used to enumerate accounts
        _send_reset_email(user.email, f"{settings.base_url}/reset-password/{reset_token(user.id)}")
    return render(request, "auth/forgot.html", sent=True)


@router.get("/reset-password/{token}")
def reset_form(request: Request, token: str):
    valid = read_token(token, "reset", RESET_MAX_AGE) is not None
    return render(request, "auth/reset.html", token=token, valid=valid, error="")


@router.post("/reset-password/{token}")
def reset(request: Request, token: str, password: str = Form(...), db: Session = Depends(get_db)):
    uid = read_token(token, "reset", RESET_MAX_AGE)
    user = db.get(User, uid) if uid else None
    if not user:
        return render(request, "auth/reset.html", token=token, valid=False, error="")
    if len(password) < 10:
        return render(request, "auth/reset.html", token=token, valid=True, error="Use at least 10 characters.")
    user.password_hash = hash_password(password)
    db.commit()
    return RedirectResponse("/login", status_code=303)


@router.get("/account")
def account_form(request: Request, user: User = Depends(current_user)):
    return render(request, "auth/account.html", user=user, error="", ok=False)


@router.post("/account/password")
def change_password(
    request: Request,
    current: str = Form(...),
    new: str = Form(...),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(current, user.password_hash):
        return render(request, "auth/account.html", user=user, error="Current password is incorrect.", ok=False)
    if len(new) < 10:
        return render(request, "auth/account.html", user=user, error="Use at least 10 characters.", ok=False)
    user.password_hash = hash_password(new)
    db.commit()
    return render(request, "auth/account.html", user=user, error="", ok=True)
