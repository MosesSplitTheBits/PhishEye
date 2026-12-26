"""Saves scans in PostgreSQL and reads them back. The email body is never saved."""

import os
from datetime import UTC, datetime
from functools import cache

from sqlalchemy import URL, DateTime, ForeignKey, create_engine, select
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, selectinload

from phisheye.models import ScanResult

# The same code runs on the Mac and on AWS. Only these variables change.
ADDRESS = URL.create(
    "postgresql+psycopg",
    username=os.getenv("DB_USER", "phisheye"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    database=os.getenv("DB_NAME", "phisheye"),
)

# Give up after 3 seconds if the database doesn't answer.
# pool_pre_ping replaces broken connections. hide_parameters keeps email details out of the logs.
engine = create_engine(ADDRESS, connect_args={"connect_timeout": 3}, pool_pre_ping=True, hide_parameters=True)


class Base(DeclarativeBase):
    """Classes that inherit from this are tables, like @Entity in JPA."""


class SavedScan(Base):
    __tablename__ = "scans"

    id: Mapped[int] = mapped_column(primary_key=True)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    sender: Mapped[str]
    subject: Mapped[str]
    score: Mapped[int]
    verdict: Mapped[str]
    findings: Mapped[list["SavedFinding"]] = relationship(order_by="SavedFinding.id")


class SavedFinding(Base):
    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(primary_key=True)
    scan_id: Mapped[int] = mapped_column(ForeignKey("scans.id"), index=True)
    category: Mapped[str]
    check: Mapped[str]
    description: Mapped[str]


@cache
def create_tables():
    """Runs once. If the database is down it fails, and the next call tries again."""
    try:
        Base.metadata.create_all(engine)
    except (IntegrityError, ProgrammingError):  # another server created them at the same moment
        Base.metadata.create_all(engine)


def save_scan(result: ScanResult):
    """The scan and its findings are saved together, or not at all."""
    create_tables()
    findings = [
        SavedFinding(category=f.category, check=f.check, description=clean(f.description)) for f in result.findings
    ]
    scan = SavedScan(
        sender=clean(result.sender),
        subject=clean(result.subject),
        score=result.score,
        verdict=result.verdict,
        findings=findings,
    )
    with Session(engine) as session, session.begin():
        session.add(scan)


def latest_scans(limit: int = 50) -> list[SavedScan]:
    create_tables()
    with Session(engine) as session:
        return list(session.scalars(select(SavedScan).order_by(SavedScan.id.desc()).limit(limit)))


def get_scan(scan_id: int) -> SavedScan | None:
    """One scan with its findings, or None if there is no such scan."""
    create_tables()
    with Session(engine) as session:
        return session.get(SavedScan, scan_id, options=[selectinload(SavedScan.findings)])


def clean(text: str) -> str:
    """PostgreSQL can't store the character \\0, and a hostile email may contain it."""
    return text.replace("\0", "")
