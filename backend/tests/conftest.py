import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/test.db")
os.environ["DEMO_MODE"] = "true"
os.environ["SCAMTRAP_ENGINE"] = "offline"

import pytest
from fastapi.testclient import TestClient

from app import auth
from app.db import Session, User
from app.main import app

PASSWORD = "correct horse battery"
_tokens = {}


def client(username, name=None, role="officer"):
    """A signed-in browser. Accounts are made once, because hashing is slow on purpose."""
    c = TestClient(app, headers={"X-ScamTrap": "1"})
    with Session() as db:
        if not db.query(User).filter_by(username=username).first():
            auth.save_user(db, username, name or username, role, PASSWORD)
            db.commit()
    if not auth.current(_tokens.get(username)):
        _tokens[username] = auth.sign_in(username, PASSWORD)[0]
    c.cookies.set(auth.COOKIE, _tokens[username])
    return c


@pytest.fixture
def api():
    c = client("sitest", "SI Test")
    assert c.post("/api/demo/reset").status_code == 200
    return c


@pytest.fixture
def other(api):
    return client("asha", "SI Asha")


@pytest.fixture
def boss(api):
    return client("boss", "DSP Rao", "supervisor")


@pytest.fixture
def play(api):
    from app.scenarios import SCENARIOS

    def run(scenario_id, n=None):
        s = next(x for x in SCENARIOS if x["id"] == scenario_id)
        case = api.post("/api/cases", json={"title": s["title"], "intake_source": s["intake"],
                                            "scenario_id": scenario_id}).json()
        for line in s["script"][:n]:
            r = api.post(f"/api/cases/{case['id']}/messages", json={"text": line})
            assert r.status_code == 200, r.text
            case = r.json()
        return case
    return run
