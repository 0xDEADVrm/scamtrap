from sqlalchemy import JSON, BigInteger, Float, ForeignKey, Integer, String, UniqueConstraint, create_engine, inspect, text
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
    owner_id: Mapped[int | None] = mapped_column(Integer)  # the officer's account
    scenario_id: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(12), default="active")
    created_at: Mapped[str] = mapped_column(String(40))
    channel: Mapped[str | None] = mapped_column(String(12))  # telegram, or None for simulated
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


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(12))
    password: Mapped[str] = mapped_column(String(200))  # salt$scrypt
    active: Mapped[bool] = mapped_column(default=True)


class Login(Base):
    """A signed-in browser. Only a hash of its cookie is stored."""
    __tablename__ = "logins"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created: Mapped[float] = mapped_column(Float(53))
    last_used: Mapped[float] = mapped_column(Float(53))


class AccessLog(Base):
    __tablename__ = "access_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[str] = mapped_column(String(40))
    username: Mapped[str] = mapped_column(String(40))
    event: Mapped[str] = mapped_column(String(30))


ACCOUNT_TABLES = {"users", "logins", "access_log"}


class TelegramChat(Base):
    """Which case a Telegram chat belongs to, and the last reply handed to Telegram."""
    __tablename__ = "telegram_chats"
    __table_args__ = (UniqueConstraint("bot_id", "chat_id"),)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), primary_key=True)
    bot_id: Mapped[int] = mapped_column(BigInteger)
    chat_id: Mapped[int] = mapped_column(BigInteger)
    sent_seq: Mapped[int] = mapped_column(Integer, default=0)


class TelegramOffset(Base):
    """Next update to ask Telegram for. Saved together with the message it follows."""
    __tablename__ = "telegram_offsets"
    bot_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    next_update: Mapped[int] = mapped_column(BigInteger)


def init_db() -> None:
    Base.metadata.create_all(engine)
    # Databases made by earlier versions lack these columns.
    have = {c["name"] for c in inspect(engine).get_columns("cases")}
    for name, kind in (("channel", "VARCHAR(12)"), ("owner_id", "INTEGER")):
        if name not in have:
            with engine.begin() as c:
                c.execute(text(f"ALTER TABLE cases ADD COLUMN {name} {kind}"))
