"""Manage accounts. Run from backend/. Put --live first for the live chat's accounts.

    python -m app.users demo                   make two demo accounts, or reset their passwords
    python -m app.users add USERNAME --name "Asha K" --role officer
    python -m app.users password USERNAME
    python -m app.users disable USERNAME
    python -m app.users enable USERNAME
    python -m app.users list
    python -m app.users log                    recent sign-ins and account changes
"""
import argparse
import getpass
import os
import secrets
import sys

LIVE_DB = "sqlite:///./live.db"


def ask_password() -> str:
    first = getpass.getpass("Password, at least 12 characters (it stays hidden): ")
    if first != getpass.getpass("Repeat the password: "):
        raise ValueError("The passwords do not match")
    return first


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="python -m app.users", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--live", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    for c in ("demo", "list", "log"):
        sub.add_parser(c)
    for c in ("password", "disable", "enable"):
        sub.add_parser(c).add_argument("username")
    add = sub.add_parser("add")
    add.add_argument("username")
    add.add_argument("--name", required=True)
    add.add_argument("--role", required=True, choices=("officer", "supervisor"))
    a = p.parse_args(argv)
    if a.live:
        os.environ.setdefault("DATABASE_URL", LIVE_DB)

    from sqlalchemy import select

    from . import auth
    from .db import AccessLog, Session, User, init_db
    init_db()
    with Session() as db:
        try:
            if a.cmd == "demo":
                for role in auth.ROLES:
                    password = "-".join(secrets.token_hex(2) for _ in range(4))
                    if db.scalar(select(User).where(User.username == role)):
                        auth.set_password(db, role, password)
                    else:
                        auth.save_user(db, role, f"Demo {role}", role, password)
                    print(f"username: {role:12} password: {password}")
                print("Shown only once. Run this again to replace them.")
            elif a.cmd == "add":
                auth.save_user(db, a.username, a.name, a.role, ask_password())
            elif a.cmd == "password":
                auth.find(db, a.username)
                auth.set_password(db, a.username, ask_password())
            elif a.cmd in ("disable", "enable"):
                auth.set_active(db, a.username, a.cmd == "enable")
            elif a.cmd == "list":
                for u in db.scalars(select(User).order_by(User.username)):
                    print(f"{u.username:20}{u.role:12}{'active' if u.active else 'disabled':10}{u.name}")
            else:
                for r in reversed(list(db.scalars(select(AccessLog).order_by(AccessLog.id.desc()).limit(50)))):
                    print(f"{r.ts}  {r.event:18}{r.username}")
            db.commit()
        except ValueError as e:
            sys.exit(str(e))
    if a.cmd in ("add", "password", "disable", "enable"):
        print("Saved.")


if __name__ == "__main__":
    main()
