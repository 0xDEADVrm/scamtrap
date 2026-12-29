import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/test.db")
os.environ["DEMO_MODE"] = "true"
os.environ["SCAMTRAP_ENGINE"] = "offline"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def api():
    c = TestClient(app, headers={"X-ScamTrap": "1"})
    c.post("/api/demo/reset")
    return c


@pytest.fixture
def play(api):
    from app.scenarios import SCENARIOS

    def run(scenario_id, n=None):
        s = next(x for x in SCENARIOS if x["id"] == scenario_id)
        case = api.post("/api/cases", json={"title": s["title"], "intake_source": s["intake"],
                                            "officer": "SI Test", "scenario_id": scenario_id}).json()
        for line in s["script"][:n]:
            r = api.post(f"/api/cases/{case['id']}/messages", json={"text": line})
            assert r.status_code == 200, r.text
            case = r.json()
        return case
    return run
