"""Keyed hash chain over the event log."""
import hashlib
import hmac
import json
from datetime import datetime, timezone

from sqlalchemy import select

from . import config
from .db import Case, Event


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def digest(case_id, seq, ts, type_, payload, prev_hash) -> str:
    body = json.dumps([case_id, seq, ts, type_, payload, prev_hash],
                      ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hmac.new(config.EVIDENCE_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()


def append(db, case: Case, type_: str, payload: dict) -> Event:
    seq, ts = case.event_count + 1, now()
    h = digest(case.id, seq, ts, type_, payload, case.head_hash)
    ev = Event(case_id=case.id, seq=seq, ts=ts, type=type_, payload=payload, prev_hash=case.head_hash, hash=h)
    db.add(ev)
    case.event_count, case.head_hash = seq, h
    return ev


def events(db, case_id: int) -> list[Event]:
    return list(db.scalars(select(Event).where(Event.case_id == case_id).order_by(Event.seq)))


def verify(db, case: Case) -> dict:
    prev, rows = "", events(db, case.id)

    def bad(seq, why):
        return {"ok": False, "events": len(rows), "broken_at": seq, "reason": why, "head_hash": case.head_hash}

    for i, e in enumerate(rows, 1):
        if e.seq != i:
            return bad(i, "An entry is missing")
        if e.prev_hash != prev:
            return bad(i, "Entry does not follow the one before it")
        if not hmac.compare_digest(e.hash, digest(e.case_id, e.seq, e.ts, e.type, e.payload, prev)):
            return bad(i, "Entry content does not match its recorded hash")
        prev = e.hash
    if len(rows) != case.event_count or prev != case.head_hash:
        return bad(len(rows) + 1, "Entries are missing from the end of the log")
    return {"ok": True, "events": len(rows), "broken_at": None, "reason": None, "head_hash": prev}
