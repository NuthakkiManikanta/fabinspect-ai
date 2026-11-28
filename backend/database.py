"""SQLite schema and local migration, backup and restore."""
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import sqlite3
from uuid import uuid4

from sqlalchemy import JSON, Boolean, CheckConstraint, Float, ForeignKey, Integer, String, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def utc():
    return datetime.now(timezone.utc).isoformat()


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('ADMIN','OPERATOR','VIEWER')"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    username: Mapped[str] = mapped_column(String, unique=True)
    password_hash: Mapped[str] = mapped_column(String)
    role: Mapped[str] = mapped_column(String)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created: Mapped[str] = mapped_column(String, default=utc)


class Token(Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    expires: Mapped[float] = mapped_column(Float, index=True)


class Batch(Base):
    __tablename__ = "inspection_batches"
    __table_args__ = (CheckConstraint("status IN ('PROCESSING','COMPLETED','INTERRUPTED')"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    operator: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    created: Mapped[str] = mapped_column(String, default=utc, index=True)
    completed: Mapped[str | None] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="PROCESSING")
    submitted: Mapped[int] = mapped_column(Integer)
    counts: Mapped[dict] = mapped_column(JSON, default=dict)
    seconds: Mapped[float | None] = mapped_column(Float)


class Inspection(Base):
    __tablename__ = "inspections"
    __table_args__ = (CheckConstraint("decision IN ('PASS','REJECT','HOLD')"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    batch: Mapped[str | None] = mapped_column(ForeignKey("inspection_batches.id"), index=True)
    operator: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    created: Mapped[str] = mapped_column(String, index=True)
    filename: Mapped[str] = mapped_column(String)
    model: Mapped[str] = mapped_column(String, index=True)
    decision: Mapped[str] = mapped_column(String, index=True)
    latency: Mapped[float | None] = mapped_column(Float)
    payload: Mapped[dict] = mapped_column(JSON)


class Event(Base):
    __tablename__ = "system_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    created: Mapped[str] = mapped_column(String, default=utc, index=True)
    request: Mapped[str] = mapped_column(String, index=True)
    type: Mapped[str] = mapped_column(String)
    severity: Mapped[str] = mapped_column(String)
    model: Mapped[str | None] = mapped_column(String)
    details: Mapped[dict] = mapped_column(JSON)


class Audit(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    created: Mapped[str] = mapped_column(String, default=utc)
    user: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String)
    resource: Mapped[str] = mapped_column(String)
    outcome: Mapped[str] = mapped_column(String)
    request: Mapped[str] = mapped_column(String, index=True)


class Database:
    def __init__(self, path):
        self.path = path
        self.engine = create_engine("sqlite:///" + path.as_posix(), connect_args={"timeout": 10})
        @event.listens_for(self.engine, "connect")
        def configure(conn, _):
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA busy_timeout=10000")
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)

    def initialize(self):
        with self.engine.begin() as conn:
            conn.execute(text("PRAGMA journal_mode=WAL"))
            version = conn.execute(text("PRAGMA user_version")).scalar()
            if version == 0:
                Base.metadata.create_all(conn)
                conn.execute(text("PRAGMA user_version=1"))
            elif version != 1:
                raise RuntimeError("Unsupported schema version")

        self.migrate_inspection_records()
        self.migrate_production_records()

    def migrate_inspection_records(self):
        """Extension version 2 keeps the v1 base schema readable by older tools."""
        with self.engine.connect() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            if connection.exec_driver_sql(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_extensions'"
            ).scalar() and connection.exec_driver_sql(
                "SELECT 1 FROM schema_extensions WHERE version=2"
            ).scalar():
                connection.rollback()
                return
            backup = self.path.with_name(f"{self.path.stem}.pre-phase10-{uuid4().hex[:12]}.sqlite3")
            copy_database(self.path, backup)
            try:
                connection.exec_driver_sql("CREATE TABLE IF NOT EXISTS schema_extensions "
                                           "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
                self.apply_inspection_indexes(connection)
                connection.exec_driver_sql("INSERT INTO schema_extensions VALUES (?, ?)", (2, utc()))
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    @staticmethod
    def apply_inspection_indexes(connection):
        for field in ("mode", "defect_type", "classification_status", "manual_review_required"):
            connection.exec_driver_sql(f"CREATE INDEX IF NOT EXISTS idx_inspection_payload_{field} "
                                       f"ON inspections(json_extract(payload, '$.{field}'))")

    def migrate_production_records(self):
        with self.engine.connect() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            if connection.exec_driver_sql("SELECT 1 FROM schema_extensions WHERE version=3").scalar():
                connection.rollback()
                return
            backup = self.path.with_name(f"{self.path.stem}.pre-phase11-{uuid4().hex[:12]}.sqlite3")
            copy_database(self.path, backup)
            try:
                self.apply_production_schema(connection)
                connection.exec_driver_sql("INSERT INTO schema_extensions VALUES (?, ?)", (3, utc()))
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    @staticmethod
    def apply_production_schema(connection):
        connection.exec_driver_sql("""CREATE TABLE production_sessions (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id), status TEXT NOT NULL,
            rate REAL NOT NULL, cycles INTEGER NOT NULL, created TEXT NOT NULL,
            started TEXT, ended TEXT, failure TEXT)""")
        connection.exec_driver_sql("""CREATE TABLE production_inputs (
            session_id TEXT NOT NULL REFERENCES production_sessions(id), position INTEGER NOT NULL,
            filename TEXT NOT NULL, payload BLOB, PRIMARY KEY(session_id, position))""")
        connection.exec_driver_sql("""CREATE TABLE production_items (
            session_id TEXT NOT NULL, position INTEGER NOT NULL, cycle INTEGER NOT NULL,
            status TEXT NOT NULL, inspection_id TEXT UNIQUE REFERENCES inspections(id),
            PRIMARY KEY(session_id, position, cycle),
            FOREIGN KEY(session_id, position) REFERENCES production_inputs(session_id, position))""")
        connection.exec_driver_sql("""CREATE TABLE production_events (
            id INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES production_sessions(id),
            timestamp TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT)""")
        connection.exec_driver_sql("CREATE INDEX idx_production_owner ON production_sessions(owner, created)")
        connection.exec_driver_sql("CREATE INDEX idx_production_events ON production_events(session_id, id)")

    @contextmanager
    def transaction(self):
        with self.sessions.begin() as session:
            yield session


def copy_database(source, destination):
    source, destination = source.resolve(), destination.resolve()
    if not source.is_file() or destination.exists():
        raise ValueError("Source must exist and destination must be new")
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
            if src.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("Source database failed integrity check")
            if src.execute("PRAGMA user_version").fetchone() != (1,):
                raise ValueError("Unsupported backup schema")
            with destination.open("xb"):
                pass
            try:
                with closing(sqlite3.connect(destination)) as dst:
                    src.backup(dst)
            except BaseException:
                destination.unlink(missing_ok=True)
                raise
    except sqlite3.Error as error:
        raise ValueError("SQLite copy failed") from error


