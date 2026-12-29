from sqlalchemy import JSON, Float, ForeignKey, Integer, String, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from . import config

engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 15}
    if config.DATABASE_URL.startswith("sqlite") else {},
)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    intake_source: Mapped[str] = mapped_column(String(200))
    officer: Mapped[str] = mapped_column(String(80))
    scenario_id: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(12), default="active")
    created_at: Mapped[str] = mapped_column(String(40))
    scam_type: Mapped[str] = mapped_column(String(30), default="unclassified")
    scores: Mapped[dict] = mapped_column(JSON, default=dict)
    tactics: Mapped[dict] = mapped_column(JSON, default=dict)  # tactic -> [event seq]
    money_demanded: Mapped[bool] = mapped_column(default=False)
    language: Mapped[str] = mapped_column(String(12), default="en")
    head_hash: Mapped[str] = mapped_column(String(64), default="")
    event_count: Mapped[int] = mapped_column(Integer, default=0)


class Event(Base):
    """Append-only evidence log. The transcript is read from here, so there is
    no second, unprotected copy of the conversation."""
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("case_id", "seq"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    ts: Mapped[str] = mapped_column(String(40))
    type: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict] = mapped_column(JSON)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class Identifier(Base):
    __tablename__ = "identifiers"
    __table_args__ = (UniqueConstraint("case_id", "kind", "value"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    value: Mapped[str] = mapped_column(String(300))
    link_key: Mapped[str] = mapped_column(String(300), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(10))  # pattern | model
    event_seq: Mapped[int] = mapped_column(Integer)
    review: Mapped[str] = mapped_column(String(10), default="pending")


def init_db() -> None:
    Base.metadata.create_all(engine)
