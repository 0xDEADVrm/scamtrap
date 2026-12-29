"""Live chat through a Telegram bot, using long polling (no public address needed).

Someone must write to the bot first. Each new chat waits until a named officer
approves it; until then messages are recorded and assessed, never answered.
The bot token is part of every request address, so errors are logged by type only.
"""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy import select

from . import config, evidence
from .auth import UNASSIGNED
from .conversation import answer, claim, pending_messages, write_lock
from .db import Case, Session, TelegramChat, TelegramOffset

log = logging.getLogger("scamtrap")
logging.getLogger("httpx").setLevel(logging.WARNING)  # it logs full addresses
MEDIA = ("photo", "document", "voice", "audio", "video", "video_note", "sticker", "contact", "location")
_bot: "Bot | None" = None


class ApiError(Exception):
    def __init__(self, code: int, retry_after: int = 0):
        super().__init__(f"Telegram error {code}")
        self.code, self.retry_after = code, retry_after


class Bot:
    def __init__(self, token: str, api: str = "", delay: float | None = None):
        self._base = f"{api or config.TELEGRAM_API}/bot{token}/"
        self.delay = config.REPLY_DELAY if delay is None else delay
        self.http = httpx.Client(timeout=40)
        self.id, self.name = 0, ""
        self.status, self.detail = "connecting", ""
        self.halt = threading.Event()
        self.pool = ThreadPoolExecutor(8, thread_name_prefix="telegram")
        self.waiting: set[int] = set()  # cases with a reply already scheduled
        self.sending: dict[int, threading.Lock] = {}

    def call(self, method: str, **params):
        r = self.http.post(self._base + method, json=params)
        try:
            data = r.json()
        except ValueError:
            raise ApiError(r.status_code) from None
        if not data.get("ok"):
            raise ApiError(data.get("error_code", r.status_code), data.get("parameters", {}).get("retry_after", 0))
        return data["result"]

    # ---- receiving

    def run(self) -> None:
        wait = 1
        while not self.halt.is_set():
            try:
                if not self.id:
                    me = self.call("getMe")
                    self.name, self.id = me["username"], me["id"]
                    self.catch_up()
                updates = self.poll()
                self.status, self.detail, wait = "connected", "", 1
                for u in updates:
                    self.take(u)
            except ApiError as e:
                self.status = "error"
                if e.code in (401, 404):
                    self.detail = "Telegram refused the bot token"
                    return
                self.detail = "Another copy is using this bot" if e.code == 409 else f"Telegram error {e.code}"
                self.halt.wait(e.retry_after or wait)
                wait = min(wait * 2, 30)
            except httpx.HTTPError as e:
                self.status, self.detail = "error", "No connection to Telegram, retrying"
                log.warning("telegram: %s", type(e).__name__)
                self.halt.wait(wait)
                wait = min(wait * 2, 30)
            except Exception as e:  # keep listening whatever one message does
                self.status, self.detail = "error", "A message could not be saved, retrying"
                log.error("telegram: %s", type(e).__name__)
                self.halt.wait(wait)
                wait = min(wait * 2, 30)

    def poll(self) -> list[dict]:
        with Session() as db:
            row = db.get(TelegramOffset, self.id)
        params = {"offset": row.next_update} if row else {}
        return self.call("getUpdates", timeout=25, allowed_updates=["message"], **params)

    def catch_up(self) -> None:
        """Answer messages that were recorded just before a restart."""
        with Session() as db:
            ids = list(db.scalars(select(TelegramChat.case_id).where(TelegramChat.bot_id == self.id)))
            for i in ids:
                if pending_messages(evidence.events(db, i)):
                    self.schedule(i)

    def take(self, update: dict) -> None:
        """Save one update. The message and the new position are saved together, so a
        crash can neither lose a message nor record it twice."""
        with write_lock, Session() as db:
            row = db.get(TelegramOffset, self.id)
            if row and update["update_id"] < row.next_update:
                return
            if row:
                row.next_update = update["update_id"] + 1
            else:
                db.add(TelegramOffset(bot_id=self.id, next_update=update["update_id"] + 1))
            case_id = self.record(db, update.get("message") or {})
            db.commit()
        if case_id:
            self.schedule(case_id)

    def record(self, db, m: dict) -> int | None:
        """Returns the case to answer, or None when there is nothing to answer."""
        chat, sender = m.get("chat", {}), m.get("from", {})
        text = (m.get("text") or m.get("caption") or "").strip()
        media = next((k for k in MEDIA if k in m), None)
        if chat.get("type") != "private" or sender.get("is_bot") or text == "/start" or not (text or media):
            return None
        link = db.scalar(select(TelegramChat).where(TelegramChat.bot_id == self.id, TelegramChat.chat_id == chat["id"]))
        case = db.get(Case, link.case_id) if link else self.open_case(db, chat["id"], sender)
        meta = {"telegram_message_id": m["message_id"], "telegram_time": m["date"]}
        if media:
            evidence.append(db, case, "suspect_attachment", {"kind": media, **meta})
        if not text:
            return None
        evidence.append(db, case, "suspect_message", {"text": text, **meta})
        return case.id

    def open_case(self, db, chat_id: int, sender: dict) -> Case:
        name = " ".join(filter(None, (sender.get("first_name"), sender.get("last_name")))) or "Unknown"
        case = Case(title=f"Telegram: {name}"[:120], intake_source=f"They wrote first, to @{self.name} on Telegram",
                    officer=UNASSIGNED, scenario_id=None, status="waiting", channel="telegram",
                    created_at=evidence.now(), scam_type="unclassified", scores={}, tactics={}, money_demanded=False,
                    language="en", head_hash="", event_count=0)
        db.add(case)
        db.flush()
        db.add(TelegramChat(case_id=case.id, bot_id=self.id, chat_id=chat_id, sent_seq=0))
        evidence.append(db, case, "case_opened", {
            "intake_source": case.intake_source, "officer": UNASSIGNED, "channel": "telegram",
            "telegram_user_id": sender.get("id"), "telegram_username": sender.get("username"), "telegram_name": name})
        db.flush()
        return case

    # ---- answering

    def schedule(self, case_id: int, reply_to_last: bool = False) -> None:
        with write_lock:
            if case_id in self.waiting and not reply_to_last:
                return
            self.waiting.add(case_id)
        self.pool.submit(self.work, case_id, reply_to_last)

    def work(self, case_id: int, reply_to_last: bool) -> None:
        try:
            with Session() as db:
                active = db.get(Case, case_id).status == "active"
            if active and self.halt.wait(self.delay):
                return  # shutting down; catch_up() answers after the restart
            with write_lock:
                self.waiting.discard(case_id)
            while not claim(case_id):
                if self.halt.wait(0.1):
                    return
            answer(case_id, reply_to_last)
            self.deliver(case_id)
        except Exception as e:
            log.error("telegram: case %s: %s", case_id, type(e).__name__)
        finally:
            with write_lock:
                self.waiting.discard(case_id)

    def deliver(self, case_id: int) -> None:
        with write_lock:
            lock = self.sending.setdefault(case_id, threading.Lock())
        with lock:
            while self.deliver_next(case_id):
                pass

    def deliver_next(self, case_id: int) -> bool:
        with write_lock, Session() as db:
            case, link = db.get(Case, case_id), db.get(TelegramChat, case_id)
            m = next((e for e in evidence.events(db, case_id)
                      if e.type == "agent_message" and e.seq > link.sent_seq), None)
            if not m:
                return False
            # Marked before sending: after a crash a reply may be missing, never sent twice.
            link.sent_seq, seq, text, chat_id = m.seq, m.seq, m.payload["text"], link.chat_id
            stopped = case.status != "active"
            if stopped:
                evidence.append(db, case, "reply_withheld", {"message_seq": seq, "reason": "Officer stopped the case first"})
            db.commit()
        if stopped:
            return True
        event, payload = self.send(chat_id, text)
        with write_lock, Session() as db:
            evidence.append(db, db.get(Case, case_id), event, {"message_seq": seq, **payload})
            db.commit()
        return True

    def send(self, chat_id: int, text: str) -> tuple[str, dict]:
        for attempt in range(2):
            try:
                r = self.call("sendMessage", chat_id=chat_id, text=text, link_preview_options={"is_disabled": True})
                return "delivered", {"telegram_message_id": r["message_id"]}
            except ApiError as e:
                if e.code == 429 and attempt == 0 and e.retry_after <= 30:
                    time.sleep(e.retry_after)
                    continue
                reason = "The other person blocked the bot" if e.code == 403 else f"Telegram error {e.code}"
                return "delivery_failed", {"reason": reason}
            except httpx.HTTPError:
                # It may or may not have arrived, so it is not sent again.
                return "delivery_failed", {"reason": "Connection lost, delivery unknown"}
        return "delivery_failed", {"reason": "Telegram is limiting messages"}

    def stop(self) -> None:
        self.halt.set()
        self.pool.shutdown(wait=False, cancel_futures=True)


def start() -> Bot | None:
    global _bot
    if not config.TELEGRAM_TOKEN:
        return None
    _bot = Bot(config.TELEGRAM_TOKEN)
    threading.Thread(target=_bot.run, name="telegram-poll", daemon=True).start()
    return _bot


def approved(case_id: int) -> None:
    if _bot:
        _bot.schedule(case_id, reply_to_last=True)


def state() -> dict | None:
    return {"status": _bot.status, "bot": _bot.name, "detail": _bot.detail} if _bot else None
