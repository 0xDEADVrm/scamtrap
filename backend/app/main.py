from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import auth, config, evidence, network, report, telegram
from .conversation import answer, claim, write_lock
from .db import ACCOUNT_TABLES, Base, Case, Event, Identifier, Session, User, engine, init_db
from .replies import GOALS, PERSONA
from .scenarios import SCENARIOS



@asynccontextmanager
async def lifespan(_):
    bot = telegram.start()
    yield
    if bot:
        bot.stop()


app = FastAPI(title="ScamTrap prototype", lifespan=lifespan, dependencies=[Depends(auth.guard)],
              docs_url=None, redoc_url=None, openapi_url=None)
init_db()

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
    scenario_id: str | None = Field(None, max_length=40)


class Incoming(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=200)


class Review(BaseModel):
    review: Literal["pending", "confirmed", "rejected"]


def signed_in(request: Request) -> User:
    return request.state.user


Me = Annotated[User, Depends(signed_in)]


def get_case(db, case_id: int, me: User) -> Case:
    """A case someone may not see looks the same as one that does not exist."""
    case = db.get(Case, case_id)
    if not case or not auth.sees(me, case):
        raise HTTPException(404, "Case not found")
    return case


def own_case(db, case_id: int, me: User) -> Case:
    case = get_case(db, case_id, me)
    auth.need(auth.runs(me, case), "Only the officer in charge of this case can do that")
    return case


def see(me: User):
    return lambda case: auth.sees(me, case)


def view(db, case: Case, me: User) -> dict:
    ids = db.scalars(select(Identifier).where(Identifier.case_id == case.id).order_by(Identifier.id))
    net = network.build(db, see(me))
    held = {c["id"]: c["held_by"] for c in net["cases"]}
    shared = {(i["kind"], i["value"]): [{"id": c, "held_by": held[c]} for c in i["case_ids"] if c != case.id]
              for i in net["identifiers"] if i["shared"]}
    return {
        "altered": case.id in tampered, "mine": auth.runs(me, case),
        **{k: getattr(case, k) for k in ("id", "title", "intake_source", "officer", "scenario_id", "status",
                                         "created_at", "scam_type", "language", "tactics", "money_demanded", "channel")},
        "events": [{"seq": e.seq, "ts": e.ts, "type": e.type, "payload": e.payload, "hash": e.hash}
                   for e in evidence.events(db, case.id)],
        "identifiers": [{**{k: getattr(i, k) for k in ("id", "kind", "value", "confidence", "source", "event_seq", "review")},
                         "also_in": shared.get((i.kind, i.link_key), [])} for i in ids],
    }


@app.get("/api/session")
def session(request: Request):
    user = auth.current(request.cookies.get(auth.COOKIE))
    return {"user": auth.public(user), "accounts": bool(user) or auth.any_accounts()}


@app.post("/api/login")
def login(body: Credentials, response: Response):
    token, user = auth.sign_in(body.username, body.password)
    response.set_cookie(auth.COOKIE, token, max_age=auth.LONGEST, **auth.cookie_options())
    return {"user": user}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    auth.sign_out(request.cookies.get(auth.COOKIE))
    response.delete_cookie(auth.COOKIE, **auth.cookie_options())
    return {"user": None}


@app.get("/api/status")
def status():
    return {"engine": config.ENGINE, "model": config.MODEL if config.ENGINE == "claude" else None,
            "demo": config.DEMO_MODE, "default_key": config.EVIDENCE_KEY == config.DEFAULT_KEY,
            "persona": PERSONA, "goals": GOALS, "telegram": telegram.state()}


@app.get("/api/scenarios")
def scenarios():
    return SCENARIOS


@app.get("/api/cases")
def list_cases(me: Me):
    with Session() as db:
        return [{"id": c.id, "title": c.title, "status": c.status, "scam_type": c.scam_type, "channel": c.channel,
                 "officer": c.officer} for c in db.scalars(select(Case).order_by(Case.id.desc())) if auth.sees(me, c)]


@app.post("/api/cases", status_code=201)
def create_case(body: NewCase, me: Me):
    auth.need(me.role == "officer", "Only officers open cases")
    with write_lock, Session() as db:
        case = Case(**body.model_dump(), officer=me.name, owner_id=me.id, created_at=evidence.now(), status="active", scam_type="unclassified",
                    scores={}, tactics={}, money_demanded=False, language="en", head_hash="", event_count=0)
        db.add(case)
        db.flush()
        evidence.append(db, case, "case_opened", {"intake_source": body.intake_source, **auth.actor(me)})
        db.commit()
        return view(db, case, me)


@app.get("/api/cases/{case_id}")
def read_case(case_id: int, me: Me):
    with Session() as db:
        return view(db, get_case(db, case_id, me), me)


@app.post("/api/cases/{case_id}/messages")
def receive(case_id: int, body: Incoming, me: Me):
    """A message typed or replayed on the dashboard. Recorded first, always."""
    if not body.text.strip():
        raise HTTPException(422, "Message is empty")
    with write_lock, Session() as db:
        case = own_case(db, case_id, me)
        if case.channel:
            raise HTTPException(409, "This is a live chat. Only the other person's own messages are recorded")
        evidence.append(db, case, "suspect_message", {"text": body.text})
        db.commit()
        mine = claim(case_id)
    if mine:
        answer(case_id)
    return read_case(case_id, me)


def set_status(db, case: Case, new: str, event: str, me: User) -> dict:
    if case.status != new:
        case.status = new
        evidence.append(db, case, event, auth.actor(me))
        db.commit()
    return view(db, case, me)


@app.post("/api/cases/{case_id}/stop")
def stop(case_id: int, me: Me):
    """Anyone who can see a case may stop it, supervisors included."""
    with write_lock, Session() as db:
        return set_status(db, get_case(db, case_id, me), "stopped", "officer_stopped", me)


@app.post("/api/cases/{case_id}/resume")
def resume(case_id: int, me: Me):
    with write_lock, Session() as db:
        if get_case(db, case_id, me).officer == auth.UNASSIGNED:
            raise HTTPException(409, "An officer must approve this chat first")
        return set_status(db, own_case(db, case_id, me), "active", "officer_resumed", me)


@app.post("/api/cases/{case_id}/approve")
def approve(case_id: int, me: Me):
    """An officer takes responsibility for a live chat. Only then may the agent reply."""
    auth.need(me.role == "officer", "Only an officer can take on a chat")
    with write_lock, Session() as db:
        case = get_case(db, case_id, me)
        if case.officer != auth.UNASSIGNED:
            raise HTTPException(409, "This case already has an officer")
        case.officer, case.owner_id, case.status = me.name, me.id, "active"
        evidence.append(db, case, "officer_approved", auth.actor(me))
        db.commit()
    telegram.approved(case_id)
    return read_case(case_id, me)


@app.post("/api/cases/{case_id}/identifiers/{identifier_id}/review")
def review(case_id: int, identifier_id: int, body: Review, me: Me):
    with write_lock, Session() as db:
        case, item = own_case(db, case_id, me), db.get(Identifier, identifier_id)
        if not item or item.case_id != case_id:
            raise HTTPException(404, "Identifier not found")
        item.review = body.review
        evidence.append(db, case, "identifier_reviewed", {
            "kind": item.kind, "value": item.value, "review": body.review, **auth.actor(me)})
        db.commit()
        return view(db, case, me)


@app.get("/api/cases/{case_id}/verify")
def verify(case_id: int, me: Me):
    with write_lock, Session() as db:
        return evidence.verify(db, get_case(db, case_id, me))


@app.get("/api/cases/{case_id}/report", response_class=HTMLResponse)
def get_report(case_id: int, me: Me):
    with write_lock, Session() as db:
        return report.render(db, get_case(db, case_id, me), see(me))


@app.get("/api/network")
def get_network(me: Me):
    with Session() as db:
        return network.build(db, see(me))


if config.DEMO_MODE:
    @app.post("/api/demo/cases/{case_id}/tamper")
    def tamper(case_id: int, me: Me):
        """Edit a stored message behind the application's back, as an intruder would."""
        with write_lock, Session() as db:
            own_case(db, case_id, me)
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
    def restore(case_id: int, me: Me):
        with write_lock, Session() as db:
            own_case(db, case_id, me)
            if case_id not in tampered:
                raise HTTPException(409, "Nothing to restore")
            event_id, payload = tampered.pop(case_id)
            db.get(Event, event_id).payload = payload
            db.commit()
            return {"restored": True}

    @app.post("/api/demo/reset")
    def reset():
        with write_lock:
            # Recreate the tables so case numbers start at 1 again. Accounts stay.
            tables = [t for t in Base.metadata.sorted_tables if t.name not in ACCOUNT_TABLES]
            Base.metadata.drop_all(engine, tables=tables)
            Base.metadata.create_all(engine)
            tampered.clear()
            return {"reset": True}


DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
