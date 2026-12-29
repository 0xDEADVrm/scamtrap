"""Printable draft report. All case text is escaped and links are defanged."""
from datetime import datetime, timedelta, timezone
from html import escape

from . import evidence, network
from .db import Identifier
from sqlalchemy import select

IST = timezone(timedelta(hours=5, minutes=30))
LABELS = {"kyc_update": "KYC update", "upi": "UPI ID", "bank": "Bank account", "ifsc": "IFSC", "url": "Link"}


def label(s: str) -> str:
    return LABELS.get(s, s.replace("_", " ").capitalize())


def ist(ts: str) -> str:
    return datetime.fromisoformat(ts).astimezone(IST).strftime("%d %b %Y, %H:%M:%S IST")


def defang(kind: str, v: str) -> str:
    return v.replace("http", "hxxp", 1).replace(".", "[.]") if kind == "url" else v


CSS = """body{font:15px/1.5 system-ui,'Noto Sans Tamil',sans-serif;max-width:820px;margin:32px auto;padding:0 20px;color:#17202e}
h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px;border-bottom:1px solid #b9c2cf;padding-bottom:4px}
table{border-collapse:collapse;width:100%}td,th{text-align:left;vertical-align:top;padding:6px 10px 6px 0;border-bottom:1px solid #dde2e9}
.note{background:#fff4d6;padding:10px 14px}.mono{font-family:ui-monospace,monospace;overflow-wrap:anywhere}
td:last-child{min-width:70px}.blank{border-bottom:1px solid #17202e;display:inline-block;min-width:240px}@media print{body{margin:0}h2{break-after:avoid}tr{break-inside:avoid}}"""


def render(db, case, sees) -> str:
    e = lambda x: escape(str(x))
    ids = list(db.scalars(select(Identifier).where(Identifier.case_id == case.id).order_by(Identifier.id)))
    evs, check, net = evidence.events(db, case.id), evidence.verify(db, case), network.build(db, sees)
    linked = [i for i in net["identifiers"] if i["shared"] and case.id in i["case_ids"]]
    titles = {c["id"]: c["title"] or f"held by {c['held_by']}" for c in net["cases"]}

    def table(head, rows, empty):
        if not rows:
            return f"<p>{empty}</p>"
        return ("<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
                + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")

    id_rows = [(label(i.kind), f'<span class="mono">{e(defang(i.kind, i.value))}</span>', f"{i.confidence:.0%}",
                e(label(i.review)), f"Entry {i.event_seq}") for i in ids]
    link_rows = [(label(i["kind"]), f'<span class="mono">{e(defang("url", i["value"]) if i["kind"] == "url" else i["value"])}</span>',
                  "<br>".join(f"Case {c}: {e(titles[c])}" for c in i["case_ids"] if c != case.id)) for i in linked]
    delivered = {ev.payload["message_seq"] for ev in evs if ev.type == "delivered"}

    def said(ev):
        if ev.type == "suspect_attachment":
            return f"[Sent a {e(ev.payload['kind'].replace('_', ' '))}. Not saved or read by ScamTrap]"
        lost = case.channel and ev.type == "agent_message" and ev.seq not in delivered
        return e(ev.payload["text"]) + (" <b>[not confirmed as delivered]</b>" if lost else "")
    talk = [(ev.seq, ist(ev.ts), "Agent" if ev.type == "agent_message" else "Suspect", said(ev))
            for ev in evs if ev.type in ("suspect_message", "suspect_attachment", "agent_message")]
    opened = evs[0].payload if evs else {}
    account = (f"<tr><th>Telegram account</th><td>{e(opened['telegram_name'])}, "
               f"{'@' + e(opened['telegram_username']) if opened.get('telegram_username') else 'no username'}, "
               f"user ID {e(opened['telegram_user_id'])}</td></tr>") if case.channel == "telegram" else ""
    integrity = (f"Verified: all {check['events']} log entries match their recorded hashes." if check["ok"]
                 else f"FAILED at entry {check['broken_at']}: {e(check['reason'])}. Do not rely on this copy.")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Draft report, case {case.id}</title><style>{CSS}</style>
<h1>Draft investigation report</h1><p>Case {case.id}: {e(case.title)}<br>Generated {ist(evidence.now())}</p>
<p class="note"><b>Draft, for officer review.</b> Identifiers are leads, not proof of identity. An account, UPI ID or number may belong to a mule or to someone whose details were misused.</p>
<h2>Summary</h2><table>
<tr><th>Suspected scam type</th><td>{label(case.scam_type)}</td></tr>
<tr><th>How the contact began</th><td>{e(case.intake_source)}</td></tr>
{account}
<tr><th>Officer in charge</th><td>{e(case.officer)}</td></tr>
<tr><th>Opened</th><td>{ist(case.created_at)}</td></tr>
<tr><th>Status</th><td>{label(case.status)}</td></tr>
<tr><th>Tactics seen</th><td>{"<br>".join(f"{label(t)} (entries {', '.join(map(str, s))})" for t, s in case.tactics.items()) or "None"}</td></tr></table>
<h2>Identifiers</h2>{table(["Type", "Value", "Extraction confidence", "Officer review", "Source"], id_rows, "None found.")}
<h2>Links to other cases</h2>{table(["Type", "Shared value", "Also seen in"], link_rows, "No shared identifiers.")}
<h2>Transcript</h2>{table(["Entry", "Time", "From", "Message"], talk, "No messages.")}
<h2>Evidence integrity</h2><p>{integrity}</p><p>Method: HMAC-SHA256 chain. Final hash:<br><span class="mono">{e(check['head_hash'])}</span></p>
<h2>Electronic record certificate: details to complete</h2>
<p>A certificate under Section 63(4) of the Bharatiya Sakshya Adhiniyam, 2023 has to be completed and signed in the prescribed form. This page only collects details for it and is not the certificate.</p>
<table><tr><th>Device or system</th><td><span class="blank">&nbsp;</span></td></tr><tr><th>Person in charge</th><td><span class="blank">&nbsp;</span></td></tr>
<tr><th>Hash of the exported file</th><td><span class="blank">&nbsp;</span></td></tr><tr><th>Date and signature</th><td><span class="blank">&nbsp;</span></td></tr></table></html>"""
