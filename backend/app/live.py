"""Start ScamTrap with a live Telegram chat: python -m app.live

Asks for the bot token without showing it and keeps it in memory only. The first run
also creates an officer account. Live cases
go to their own database, live.db, with a random evidence key in evidence.key.
"""
import getpass
import os
import re
import secrets
from pathlib import Path

from .users import LIVE_DB


def evidence_key(path: Path) -> str:
    if not path.exists():
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_hex(32))
    return path.read_text().strip()


def first_officer() -> None:
    from . import auth
    from .db import Session, init_db
    from .users import ask_password
    init_db()
    if auth.any_accounts():
        return
    print("\nNobody can sign in yet. Create the first officer account.")
    while True:
        try:
            with Session() as db:
                auth.save_user(db, input("Username: "), input("Full name: "), "officer", ask_password())
                db.commit()
            return
        except ValueError as e:
            print(f"{e}. Try again.")


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN") or getpass.getpass("Paste the bot token from BotFather (it stays hidden): ")
    token = token.strip()
    if not re.fullmatch(r"\d+:[\w-]{30,}", token):
        raise SystemExit("That does not look like a bot token. Copy the whole line BotFather gave you, with the colon.")
    os.environ["TELEGRAM_BOT_TOKEN"] = token
    os.environ.setdefault("DATABASE_URL", LIVE_DB)
    os.environ.setdefault("EVIDENCE_KEY", evidence_key(Path("evidence.key")))
    os.environ.setdefault("DEMO_MODE", "false")
    os.environ.setdefault("TEST_NUMBERS", "true")
    first_officer()
    import uvicorn
    print("\nOpen http://127.0.0.1:8000 and send the bot a message from another phone.\nPress Ctrl+C to stop.\n")
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_level="warning")


if __name__ == "__main__":
    main()
