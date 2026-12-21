import bcrypt
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import User

_signer = URLSafeTimedSerializer(settings.secret_key)
SESSION_COOKIE = "session"
SESSION_MAX_AGE = 60 * 60 * 12  # 12h
RESET_MAX_AGE = 60 * 60  # 1h


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, pw_hash: str) -> bool:
    return bcrypt.checkpw(pw.encode(), pw_hash.encode())


def session_token(user_id: int) -> str:
    return _signer.dumps({"uid": user_id}, salt="session")


def reset_token(user_id: int) -> str:
    return _signer.dumps({"uid": user_id}, salt="reset")


def read_token(token: str, salt: str, max_age: int) -> int | None:
    try:
        return _signer.loads(token, salt=salt, max_age=max_age)["uid"]
    except (BadSignature, SignatureExpired, KeyError):
        return None


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    uid = read_token(request.cookies.get(SESSION_COOKIE, ""), "session", SESSION_MAX_AGE)
    user = db.get(User, uid) if uid else None
    if not user:
        # 303 so browser forms land on the login page instead of a JSON 401
        raise HTTPException(status.HTTP_303_SEE_OTHER, headers={"Location": "/login"})
    return user
