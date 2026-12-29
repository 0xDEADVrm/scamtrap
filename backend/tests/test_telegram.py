import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app import telegram

TOKEN = "123:" + "a" * 35


class FakeTelegram:
    """Speaks enough of the Bot API over real HTTP to test the connection."""
    def __init__(self):
        self.updates, self.sent, self.next, self.fail, self.on_send = [], [], 100, None, None
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                token, method = self.path.split("/")[1:]
                code, out = 200, None
                if token != "bot" + TOKEN:
                    code = 401
                elif method == "getMe":
                    out = {"id": 123, "username": "decoy_test_bot"}
                elif method == "getUpdates":
                    out = [u for u in fake.updates if u["update_id"] >= body.get("offset", 0)]
                    if not out:
                        time.sleep(0.02)
                elif method == "sendMessage":
                    if fake.on_send:
                        fake.on_send()
                    if fake.fail:
                        code = fake.fail
                    else:
                        fake.sent.append(body)
                        out = {"message_id": 9000 + len(fake.sent)}
                data = json.dumps({"ok": True, "result": out} if code == 200 else {"ok": False, "error_code": code}).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def say(self, text=None, chat=7, kind="private", **extra):
        m = {"message_id": self.next, "date": 1798500000, "chat": {"id": chat, "type": kind},
             "from": {"id": chat, "first_name": "Test", "username": "tester"}, **extra}
        if text:
            m["text"] = text
        self.next += 1
        self.updates.append({"update_id": self.next, "message": m})


def until(check, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if got := check():
            return got
        time.sleep(0.02)
    raise AssertionError("timed out")


@pytest.fixture
def tg():
    f = FakeTelegram()
    yield f
    f.server.shutdown()


@pytest.fixture
def connect(api, tg, monkeypatch):
    bots = []

    def run(token=TOKEN, delay=0.1):
        b = telegram.Bot(token, tg.url, delay)
        monkeypatch.setattr(telegram, "_bot", b)
        t = threading.Thread(target=b.run, daemon=True)
        t.start()
        bots.append((b, t))
        return b
    yield run
    for b, t in bots:
        b.stop()
        t.join(5)
        b.pool.shutdown(wait=True)


def types(c):
    return [e["type"] for e in c["events"]]


def wait_case(api, check, case_id=1):
    def look():
        r = api.get(f"/api/cases/{case_id}")
        return r.json() if r.status_code == 200 and check(r.json()) else None
    return until(look)


def approve(api, case_id=1):
    r = api.post(f"/api/cases/{case_id}/approve")
    assert r.status_code == 200, r.text


def test_nothing_is_sent_before_approval(api, tg, connect):
    connect()
    tg.say("/start")
    tg.say("You are under digital arrest. Pay Rs 5000 to skt.traders@demoupi")
    c = wait_case(api, lambda c: "analysis" in types(c))
    assert c["status"] == "waiting" and c["identifiers"][0]["value"] == "skt.traders@demoupi"
    time.sleep(0.4)
    assert tg.sent == [] and len(api.get("/api/cases").json()) == 1
    assert api.post("/api/cases/1/resume").status_code == 409
    approve(api)
    c = wait_case(api, lambda c: "delivered" in types(c))
    assert len(tg.sent) == 1 and tg.sent[0]["chat_id"] == 7
    assert c["officer"] == "SI Test" and api.get("/api/cases/1/verify").json()["ok"]
    assert "user ID 7" in api.get("/api/cases/1/report").text


def test_burst_gets_one_reply_and_every_message_is_kept(api, tg, connect):
    connect(delay=0.5)
    tg.say("hello")
    wait_case(api, lambda c: "analysis" in types(c))
    approve(api)
    wait_case(api, lambda c: "delivered" in types(c))
    for t in ("call 5551112223", "pay a.b@demoupi", "udane"):
        tg.say(t)
    c = wait_case(api, lambda c: types(c).count("delivered") == 2)
    assert types(c).count("suspect_message") == 4 and len(tg.sent) == 2
    assert {i["value"] for i in c["identifiers"]} == {"+915551112223", "a.b@demoupi"}


def test_stop_before_sending_holds_the_reply(api, tg, connect):
    connect(delay=0.6)
    tg.say("hello")
    wait_case(api, lambda c: "analysis" in types(c))
    approve(api)
    api.post("/api/cases/1/stop")
    time.sleep(1)
    assert tg.sent == []
    tg.say("answer me")
    wait_case(api, lambda c: types(c).count("suspect_message") == 2 and "reply_withheld" in types(c))
    assert tg.sent == []


def test_two_people_get_separate_cases(api, tg, connect):
    connect()
    tg.say("hello", chat=7)
    tg.say("hi", chat=8)
    wait_case(api, lambda c: "analysis" in types(c), 2)
    approve(api, 2)
    wait_case(api, lambda c: "delivered" in types(c), 2)
    assert [m["chat_id"] for m in tg.sent] == [8]


def test_restart_neither_repeats_nor_loses_messages(api, tg, connect):
    b = connect()
    tg.say("hello")
    wait_case(api, lambda c: "analysis" in types(c))
    b.stop()
    tg.say("are you there")  # arrives while ScamTrap is off
    time.sleep(0.2)
    connect()
    c = wait_case(api, lambda c: types(c).count("analysis") == 2)
    assert types(c).count("suspect_message") == 2


def test_groups_are_ignored_and_media_is_noted(api, tg, connect):
    connect()
    tg.say("hello", chat=-5, kind="group")
    tg.say(photo=[{"file_id": "x"}])
    c = wait_case(api, lambda c: "suspect_attachment" in types(c))
    assert len(api.get("/api/cases").json()) == 1 and "suspect_message" not in types(c)
    assert "Sent a photo" in api.get("/api/cases/1/report").text


def test_blocked_bot_is_reported(api, tg, connect):
    connect()
    tg.say("hello")
    wait_case(api, lambda c: "analysis" in types(c))
    tg.fail = 403
    approve(api)
    c = wait_case(api, lambda c: "delivery_failed" in types(c))
    assert "blocked" in c["events"][-1]["payload"]["reason"]
    assert "not confirmed as delivered" in api.get("/api/cases/1/report").text


def test_dashboard_cannot_add_words_to_a_live_chat(api, tg, connect):
    connect()
    tg.say("hello")
    wait_case(api, lambda c: "analysis" in types(c))
    approve(api)
    assert api.post("/api/cases/1/messages", json={"text": "fake"}).status_code == 409


def test_bad_token_stops_and_is_never_logged(api, tg, connect, caplog):
    bad = "999:" + "b" * 35
    b = connect(token=bad)
    until(lambda: "refused" in b.detail)
    b._base = "http://127.0.0.1:1/bot" + bad + "/"
    b.halt.clear()
    t = threading.Thread(target=b.run, daemon=True)
    t.start()
    until(lambda: "No connection" in b.detail)
    b.halt.set()
    t.join(5)
    assert bad not in caplog.text and bad not in str(api.get("/api/status").json())


def test_new_chat_is_open_to_officers_until_one_takes_it(api, other, boss, tg, connect):
    connect()
    tg.say("hello")
    wait_case(api, lambda c: "analysis" in types(c))
    assert len(other.get("/api/cases").json()) == 1
    assert boss.post("/api/cases/1/approve").status_code == 403
    assert other.post("/api/cases/1/approve").status_code == 200
    assert api.get("/api/cases/1").status_code == 404 and api.post("/api/cases/1/approve").status_code == 404
    wait_case(other, lambda c: "delivered" in types(c))
