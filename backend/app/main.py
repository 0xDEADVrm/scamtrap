import threading
from collections import Counter
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import config, evidence, network, report
from .agent import GRAPH, analyse
from .db import Base, Case, Event, Identifier, Session, engine, init_db
from .replies import GOALS, PERSONA
from .scenarios import SCENARIOS

app = FastAPI(title="ScamTrap prototype")
init_db()

# write_lock covers short database work only, so an officer can stop a case while
# a reply is being written. busy holds the cases with a reply in progress. Both live
# in memory: run one server process.
write_lock = threading.RLock()
busy: set[int] = set()
tampered: dict[int, tuple[int, dict]] = {}


@app.middleware("http")
async def same_site_only(request: Request, call_next):
    # A custom header cannot be sent by another website without permission.
    if request.method not in ("GET", "HEAD") and request.headers.get("x-scamtrap") != "1":
        return JSONResponse({"detail": "Missing X-ScamTrap header"}, 403)
    return await call_next(request)


class NewCase(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    intake_source: str = Field(min_length=3, max_length=200)
    officer: str = Field(min_length=1, max_length=80)
    scenario_id: str | None = Field(None, max_length=40)


class Incoming(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class Review(BaseModel):
    review: Literal["pending", "confirmed", "rejected"]


def get_case(db, case_id: int) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    return case


def view(db, case: Case) -> dict:
    ids = db.scalars(select(Identifier).where(Identifier.case_id == case.id).order_by(Identifier.id))
    shared = {(i["kind"], i["value"]): [c for c in i["case_ids"] if c != case.id]
              for i in network.build(db)["identifiers"] if i["shared"]}
    return {
        "altered": case.id in tampered,
        **{k: getattr(case, k) for k in ("id", "title", "intake_source", "officer", "scenario_id", "status",
                                         "created_at", "scam_type", "language", "tactics", "money_demanded")},
        "events": [{"seq": e.seq, "ts": e.ts, "type": e.type, "payload": e.payload, "hash": e.hash}
                   for e in evidence.events(db, case.id)],
        "identifiers": [{**{k: getattr(i, k) for k in ("id", "kind", "value", "confidence", "source", "event_seq", "review")},
                         "also_in": shared.get((i.kind, i.link_key), [])} for i in ids],
    }


@app.get("/api/status")
def status():
    return {"engine": config.ENGINE, "model": config.MODEL if config.ENGINE == "claude" else None,
            "demo": config.DEMO_MODE, "default_key": config.EVIDENCE_KEY == config.DEFAULT_KEY,
            "persona": PERSONA, "goals": GOALS}


@app.get("/api/scenarios")
def scenarios():
    return SCENARIOS


@app.get("/api/cases")
def list_cases():
    with Session() as db:
        return [{"id": c.id, "title": c.title, "status": c.status, "scam_type": c.scam_type}
                for c in db.scalars(select(Case).order_by(Case.id.desc()))]


@app.post("/api/cases", status_code=201)
def create_case(body: NewCase):
    with write_lock, Session() as db:
        case = Case(**body.model_dump(), created_at=evidence.now(), status="active", scam_type="unclassified",
                    scores={}, tactics={}, money_demanded=False, language="en", head_hash="", event_count=0)
        db.add(case)
        db.flush()
        evidence.append(db, case, "case_opened", {"intake_source": body.intake_source, "officer": body.officer})
        db.commit()
        return view(db, case)


@app.get("/api/cases/{case_id}")
def read_case(case_id: int):
    with Session() as db:
        return view(db, get_case(db, case_id))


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


@app.post("/api/cases/{case_id}/messages")
def receive(case_id: int, body: Incoming):
    """Record first, always. If a reply is already being written, the request that
    is writing it also handles this message, so a burst gets one combined answer."""
    if not body.text.strip():
        raise HTTPException(422, "Message is empty")
    with write_lock, Session() as db:
        case = get_case(db, case_id)
        evidence.append(db, case, "suspect_message", {"text": body.text})
        db.commit()
        if case_id in busy:
            return view(db, case)
        busy.add(case_id)
    try:
        while True:
            with write_lock, Session() as db:
                case = get_case(db, case_id)
                events = evidence.events(db, case_id)
                todo = pending_messages(events)
                if not todo:
                    # Released under the same lock that records messages, so none can slip between.
                    busy.discard(case_id)
                    return view(db, case)
                active = case.status == "active"
                for message in todo[:-1] if active else todo:
                    save_analysis(db, case, message.seq, analyse(turn_state(db, case, events, message)))
                if not active:
                    evidence.append(db, case, "reply_withheld", {"reason": "The case is stopped"})
                    db.commit()
                    continue
                message = todo[-1]
                state = turn_state(db, case, events, message)
                seq = message.seq
                db.commit()

            out = GRAPH.invoke(state)

            with write_lock, Session() as db:
                case = get_case(db, case_id)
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


def set_status(case_id: int, new: str, event: str):
    with write_lock, Session() as db:
        case = get_case(db, case_id)
        if case.status != new:
            case.status = new
            evidence.append(db, case, event, {"officer": case.officer})
            db.commit()
        return view(db, case)


@app.post("/api/cases/{case_id}/stop")
def stop(case_id: int):
    return set_status(case_id, "stopped", "officer_stopped")


@app.post("/api/cases/{case_id}/resume")
def resume(case_id: int):
    return set_status(case_id, "active", "officer_resumed")


@app.post("/api/cases/{case_id}/identifiers/{identifier_id}/review")
def review(case_id: int, identifier_id: int, body: Review):
    with write_lock, Session() as db:
        case, item = get_case(db, case_id), db.get(Identifier, identifier_id)
        if not item or item.case_id != case_id:
            raise HTTPException(404, "Identifier not found")
        item.review = body.review
        evidence.append(db, case, "identifier_reviewed", {
            "kind": item.kind, "value": item.value, "review": body.review, "officer": case.officer})
        db.commit()
        return view(db, case)


@app.get("/api/cases/{case_id}/verify")
def verify(case_id: int):
    with write_lock, Session() as db:
        return evidence.verify(db, get_case(db, case_id))


@app.get("/api/cases/{case_id}/report", response_class=HTMLResponse)
def get_report(case_id: int):
    with write_lock, Session() as db:
        return report.render(db, get_case(db, case_id))


@app.get("/api/network")
def get_network():
    with Session() as db:
        return network.build(db)


if config.DEMO_MODE:
    @app.post("/api/demo/cases/{case_id}/tamper")
    def tamper(case_id: int):
        """Edit a stored message behind the application's back, as an intruder would."""
        with write_lock, Session() as db:
            get_case(db, case_id)
            if case_id in tampered:
                raise HTTPException(409, "Already altered")
            ev = db.scalar(select(Event).where(Event.case_id == case_id, Event.type == "suspect_message")
                           .order_by(Event.seq))
            if not ev:
                raise HTTPException(409, "Send a message first")
            tampered[case_id] = (ev.id, ev.payload)
            ev.payload = {**ev.payload, "text": ev.payload["text"] + " (altered)"}
            db.commit()
            return {"altered_entry": ev.seq}

    @app.post("/api/demo/cases/{case_id}/restore")
    def restore(case_id: int):
        with write_lock, Session() as db:
            if case_id not in tampered:
                raise HTTPException(409, "Nothing to restore")
            event_id, payload = tampered.pop(case_id)
            db.get(Event, event_id).payload = payload
            db.commit()
            return {"restored": True}

    @app.post("/api/demo/reset")
    def reset():
        with write_lock:
            # Recreate the tables so case numbers start at 1 again.
            Base.metadata.drop_all(engine)
            Base.metadata.create_all(engine)
            tampered.clear()
            return {"reset": True}


DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
