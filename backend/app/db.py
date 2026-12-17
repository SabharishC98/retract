from collections.abc import Generator
from pathlib import Path
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from app.config import get_settings

_ROOT_DB = Path(__file__).resolve().parents[2] / "retract.db"


class Base(DeclarativeBase):
    pass


def _build_engine(database_url: str):
    if database_url == "sqlite:///./retract.db":
        database_url = f"sqlite:///{_ROOT_DB.as_posix()}"
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    eng = create_engine(database_url, connect_args=connect_args, future=True)
    if database_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_conn, _):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()
    return eng


engine = _build_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(target_engine=None) -> None:
    from app import models  # noqa: F401
    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)
    if eng.dialect.name == "sqlite":
        insp = inspect(eng)
        migrations = [
            ("messages", "capture_pending", "BOOLEAN NOT NULL DEFAULT 0"),
            ("promises", "status", "VARCHAR(20) NOT NULL DEFAULT 'live'"),
            ("promises", "superseded_by", "INTEGER REFERENCES promises(id)"),
        ]
        with eng.begin() as conn:
            for table, col, col_def in migrations:
                if insp.has_table(table):
                    existing = {c["name"] for c in insp.get_columns(table)}
                    if col not in existing:
                        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}"))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
