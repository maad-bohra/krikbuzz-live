from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

options: dict = {}
if settings.database_url.startswith("postgresql"):
    # prepare_threshold=None keeps Neon's pooled connections (pgbouncer) working.
    options = {"pool_size": 5, "max_overflow": 10, "connect_args": {"prepare_threshold": None}}

engine = create_engine(settings.database_url, pool_pre_ping=True, **options)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db():
    with SessionLocal() as session:
        yield session
