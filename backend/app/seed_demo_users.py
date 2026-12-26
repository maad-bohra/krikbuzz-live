"""Usage: python -m app.seed_demo_users   (creates the demo logins listed in the README; safe to run twice)"""
from sqlalchemy import select

from app.core.security import hash_password
from app.db.database import SessionLocal
from app.models.user import User

DEMO_USERS = [
    ("demo_fan", "demo.fan@krikbuzz.dev", "FanDemo2026", "fan"),
    ("demo_admin", "demo.admin@krikbuzz.dev", "AdminDemo2026", "admin"),
]


def seed(db) -> list[str]:
    created = []
    for username, email, password, role in DEMO_USERS:
        if db.scalar(select(User.id).where(User.email == email)) is None:
            db.add(User(username=username, email=email, password_hash=hash_password(password), role=role))
            created.append(username)
    db.commit()
    return created


if __name__ == "__main__":
    with SessionLocal() as session:
        made = seed(session)
    print("Created: " + ", ".join(made) if made else "Demo users already exist.")
