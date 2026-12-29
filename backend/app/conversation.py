"""Recording messages and working out replies. Shared by the web app and Telegram."""
import threading
from collections import Counter

from sqlalchemy import select

from . import evidence
from .agent import GRAPH, analyse
from .db import Case, Event, Identifier, Session

# write_lock covers short database work only, so an officer can stop a case while
# a reply is being written. busy holds the cases with a reply in progress. Both live
# in memory: run one server process.
write_lock = threading.RLock()
busy: set[int] = set()


def claim(case_id: int) -> bool:
    """Take the right to answer a case. False means someone else already has it."""
    with write_lock:
        if case_id in busy:
            return False
        busy.add(case_id)
        return True


def pending_messages(events: list[Event]) -> list[Event]:
    done = {e.payload["message_seq"] for e in events if e.type == "analysis"}
    return [e for e in events if e.type == "suspect_message" and e.seq not in done]


def turn_state(db, case: Case, events: list[Event], message: Event) -> dict:
    before = [e for e in events if e.type in ("suspect_message", "agent_message") and e.seq < message.seq]
    return {
        "text": message.payload["text"], "scores": case.scores, "money_demanded": case.money_demanded,
        "language": case.language, "seen_tactics": list(case.tactics),
        "known_kinds": list(db.scalars(select(Identifier.kind).where(Identifier.case_id == case.id))),
        "transcript": [{"from": "suspect" if e.type == "suspect_message" else "you", "text": e.payload["text"]} for e in before],
        "goal_counts": dict(Counter(e.payload["goal"] for e in events if e.type == "agent_message")),
    }


def save_analysis(db, case: Case, seq: int, out: dict) -> None:
    case.scores, case.scam_type = out["scores"], out["scam_type"]
    case.language, case.money_demanded = out["language"], out["money_demanded"]
    merged = {k: list(v) for k, v in case.tactics.items()}
    for t in out["tactics"]:
        merged.setdefault(t, []).append(seq)
    case.tactics = merged
    have = {(i.kind, i.value) for i in db.scalars(select(Identifier).where(Identifier.case_id == case.id))}
    new = [h for h in out["hits"] if (h.kind, h.value) not in have]
    for h in new:
        db.add(Identifier(case_id=case.id, kind=h.kind, value=h.value, link_key=h.link_key,
                          confidence=h.confidence, source=h.source, event_seq=seq, review="pending"))
    evidence.append(db, case, "analysis", {
        "message_seq": seq, "scam_type": out["scam_type"], "tactics": out["tactics"],
        "identifiers": [{"kind": h.kind, "value": h.value, "source": h.source} for h in new]})
    db.flush()


def answer(case_id: int, reply_to_last: bool = False) -> None:
    """Work through every unanswered message. Call only after claim() returned True.

    A burst gets one combined reply. Cases that are not active are analysed but never
    answered. reply_to_last answers a message that was analysed while awaiting approval.
    """
    try:
        while True:
            with write_lock, Session() as db:
                case = db.get(Case, case_id)
                events = evidence.events(db, case_id)
                todo = pending_messages(events)
                active = case.status == "active"
                fresh = bool(todo)
                if not todo and active and reply_to_last:
                    said = [e for e in events if e.type in ("suspect_message", "agent_message")]
                    todo = [e for e in said[-1:] if e.type == "suspect_message"]
                if not todo:
                    # Released under the same lock that records messages, so none can slip between.
                    busy.discard(case_id)
                    return
                reply_to_last = False
                for message in todo[:-1] if active else todo:
                    save_analysis(db, case, message.seq, analyse(turn_state(db, case, events, message)))
                if not active:
                    if case.status == "stopped":
                        evidence.append(db, case, "reply_withheld", {"reason": "The case is stopped"})
                    db.commit()
                    continue
                message = todo[-1]
                state = turn_state(db, case, events, message)
                seq = message.seq
                db.commit()

            out = GRAPH.invoke(state)

            with write_lock, Session() as db:
                case = db.get(Case, case_id)
                if fresh:
                    save_analysis(db, case, seq, out)
                if case.status == "active":
                    evidence.append(db, case, "agent_message", {
                        "text": out["reply"], "goal": out["goal"], "engine": out["engine"], "notes": out["notes"]})
                else:
                    evidence.append(db, case, "reply_withheld", {"reason": "Officer stopped the case first"})
                db.commit()
    finally:
        with write_lock:
            busy.discard(case_id)
