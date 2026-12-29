import time

import pytest
from conftest import PASSWORD, client
from fastapi.testclient import TestClient

from app import auth, users
from app.db import Login, Session
from app.main import app

H = {"X-ScamTrap": "1"}


def anonymous():
    return TestClient(app, headers=H)


def login(username, password, c=None):
    return (c or anonymous()).post("/api/login", json={"username": username, "password": password})


@pytest.fixture(autouse=True)
def forget_failures():
    auth._failures.clear()
    yield
    auth._failures.clear()


def test_every_route_needs_sign_in(api):
    c, checked = anonymous(), 0
    for path, methods in app_routes():
        if path in auth.OPEN_PATHS:
            continue
        for m in methods:
            url = path.replace("{case_id}", "1").replace("{identifier_id}", "1")
            assert c.request(m, url).status_code == 401, (m, path)
            checked += 1
    assert checked >= 16


def app_routes():
    return [(r.path, r.methods - {"HEAD"}) for r in app.routes if getattr(r, "path", "").startswith("/api/")]


def test_sign_in_and_out(api, other):
    c = anonymous()
    assert c.get("/api/session").json() == {"user": None, "accounts": True}
    r = login("asha", PASSWORD, c)
    flags = r.headers["set-cookie"].lower()
    assert "httponly" in flags and "samesite=strict" in flags
    old = c.cookies[auth.COOKIE]
    assert c.get("/api/session").json()["user"] == {"username": "asha", "name": "SI Asha", "role": "officer"}
    c.post("/api/logout")
    c.cookies.set(auth.COOKIE, old)
    assert c.get("/api/cases").status_code == 401  # the old cookie is dead, not just deleted


def test_wrong_password_and_unknown_user_look_the_same(api, other):
    a, b = login("asha", "wrong password 1"), login("nobody", "wrong password 1")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_lockout(api, other):
    for _ in range(5):
        assert login("asha", "wrong password 1").status_code == 401
    assert login("asha", PASSWORD).status_code == 429
    auth._failures["asha"] = [time.time() - auth.LOCK - 1]
    assert login("asha", PASSWORD).status_code == 200


def test_sessions_expire_and_background_refresh_does_not_extend(api, other):
    c = anonymous()
    login("asha", PASSWORD, c)
    key = auth._token_hash(c.cookies[auth.COOKIE])

    def age(**kw):
        with Session() as db:
            row = db.get(Login, key)
            for k, v in kw.items():
                setattr(row, k, time.time() - v)
            db.commit()

    def used():
        with Session() as db:
            return time.time() - db.get(Login, key).last_used
    age(last_used=600)
    assert c.get("/api/cases", headers={"X-Background": "1"}).status_code == 200 and used() > 500
    assert c.get("/api/cases").status_code == 200 and used() < 60
    age(last_used=auth.IDLE + 1)
    assert c.get("/api/cases").status_code == 401
    age(last_used=0, created=auth.LONGEST + 1)
    assert c.get("/api/cases").status_code == 401


def test_disabling_or_changing_password_signs_out(api):
    c = client("temp1", "SI Temp")
    assert c.get("/api/cases").status_code == 200
    users.main(["disable", "temp1"])
    assert c.get("/api/cases").status_code == 401 and login("temp1", PASSWORD).status_code == 401
    users.main(["enable", "temp1"])
    login("temp1", PASSWORD, c)
    with Session() as db:
        auth.set_password(db, "temp1", "another long password")
        db.commit()
    assert c.get("/api/cases").status_code == 401 and login("temp1", "another long password").status_code == 200


def test_officers_cannot_reach_each_others_cases(api, other, play):
    i = play("digital_arrest")["id"]
    assert other.get("/api/cases").json() == []
    ident = api.get(f"/api/cases/{i}").json()["identifiers"][0]["id"]
    for path in ("", "/report", "/verify"):
        assert other.get(f"/api/cases/{i}{path}").status_code == 404
    for path, body in (("/messages", {"text": "x"}), ("/stop", {}), ("/resume", {}), ("/approve", {}),
                       (f"/identifiers/{ident}/review", {"review": "confirmed"})):
        assert other.post(f"/api/cases/{i}{path}", json=body).status_code == 404, path
    assert other.post(f"/api/demo/cases/{i}/tamper").status_code == 404


def test_links_across_officers_hide_everything_but_the_holder(api, other, play):
    a, w = play("digital_arrest")["id"], play("wrong_number")["id"]
    b = other.post("/api/cases", json={"title": "Secret title", "intake_source": "desk"}).json()["id"]
    c = other.post(f"/api/cases/{b}/messages", json={"text": "invest now, pay skt.traders@demoupi"}).json()
    assert c["identifiers"][0]["also_in"] == [{"id": a, "held_by": "SI Test"}]
    net = other.get("/api/network").json()
    assert {"id": a, "title": None, "scam_type": None, "status": None, "held_by": "SI Test"} in net["cases"]
    assert w not in [x["id"] for x in net["cases"]]
    assert {i["value"] for i in net["identifiers"]} == {"skt.traders@demoupi"}
    assert net["profiles"][0]["case_ids"] == [a, b] and "digital_arrest" not in net["profiles"][0]["scam_types"]
    page = api.get(f"/api/cases/{a}/report").text
    assert "held by SI Asha" in page and "Secret title" not in page


def test_supervisor_reads_and_stops_but_does_not_run(api, boss, play):
    i = play("digital_arrest", 4)["id"]
    c = boss.get(f"/api/cases/{i}").json()
    assert not c["mine"] and boss.get(f"/api/cases/{i}/report").status_code == 200
    assert boss.post("/api/cases", json={"title": "t", "intake_source": "desk"}).status_code == 403
    assert boss.post(f"/api/cases/{i}/messages", json={"text": "x"}).status_code == 403
    ident = c["identifiers"][0]["id"]
    assert boss.post(f"/api/cases/{i}/identifiers/{ident}/review", json={"review": "confirmed"}).status_code == 403
    c = boss.post(f"/api/cases/{i}/stop").json()
    assert c["events"][-1]["payload"] == {"officer": "DSP Rao", "username": "boss"}
    assert boss.post(f"/api/cases/{i}/resume").status_code == 403
    assert api.post(f"/api/cases/{i}/resume").json()["status"] == "active"


def test_account_rules(api):
    with Session() as db:
        for args in (("x y", "N", "officer", PASSWORD), ("ok1", "Unassigned", "officer", PASSWORD),
                     ("ok1", "N", "admin", PASSWORD), ("ok1", "N", "officer", "short"), ("SITEST", "N", "officer", PASSWORD)):
            with pytest.raises(ValueError):
                auth.save_user(db, *args)
