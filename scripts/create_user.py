"""Create or reset a login.  uv run python scripts/create_user.py you@company.com 'Your Name'"""
import getpass
import sys

from sqlalchemy import select

from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import User

email, name = sys.argv[1].lower(), (sys.argv[2] if len(sys.argv) > 2 else "")
pw = getpass.getpass("Password (min 10 chars): ")
assert len(pw) >= 10, "too short"
with SessionLocal() as db:
    u = db.scalar(select(User).where(User.email == email)) or User(email=email)
    u.name, u.password_hash = name or u.name, hash_password(pw)
    db.add(u)
    db.commit()
    print("ok:", email)
