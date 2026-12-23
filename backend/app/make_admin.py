"""Usage: python -m app.make_admin someone@example.com"""
import sys

from sqlalchemy import select

from app.db.database import SessionLocal
from app.models.user import User


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == sys.argv[1].lower()))
        if user is None:
            sys.exit("No user with that email.")
        user.role = "admin"
        db.commit()
        print(f"{user.username} is now an admin.")


if __name__ == "__main__":
    main()
