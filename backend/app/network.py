"""Links cases that share an identifier and groups them into profiles."""
from collections import defaultdict

from sqlalchemy import select

from .db import Case, Identifier


def build(db, sees=lambda case: True) -> dict:
    """sees(case) says whether the reader may open a case. Other cases appear only when
    they share an identifier with one of the reader's, and then only as a number and
    the name of the officer to ask."""
    cases = {c.id: c for c in db.scalars(select(Case).order_by(Case.id))}
    groups: dict[tuple, list[Identifier]] = defaultdict(list)
    for i in db.scalars(select(Identifier).where(Identifier.review != "rejected").order_by(Identifier.id)):
        # A branch code is shared by thousands of customers, so it never links cases.
        key = (i.kind, i.link_key) if i.kind != "ifsc" else (i.kind, i.link_key, i.case_id)
        groups[key].append(i)

    parent = {c: c for c in cases}

    def root(x):
        while parent[x] != x:
            x = parent[x]
        return x

    identifiers = []
    for key, items in groups.items():
        ids = sorted({i.case_id for i in items})
        for other in ids[1:]:
            parent[root(other)] = root(ids[0])
        identifiers.append({
            "id": ":".join(map(str, key)), "kind": key[0], "value": key[1], "case_ids": ids,
            "shared": len(ids) > 1, "confidence": min(i.confidence for i in items),
            "confirmed": all(i.review == "confirmed" for i in items),
        })

    mine = {c.id for c in cases.values() if sees(c)}
    identifiers = [i for i in identifiers if mine & set(i["case_ids"])]
    shown = mine | {c for i in identifiers for c in i["case_ids"]}

    members = defaultdict(list)
    for c in cases:
        members[root(c)].append(c)
    profiles = []
    for ids in members.values():
        ids = [c for c in ids if c in shown]
        if len(ids) < 2:
            continue
        shared = [i for i in identifiers if i["shared"] and set(i["case_ids"]) <= set(ids)]
        known = [c for c in ids if c in mine]
        profiles.append({
            "id": f"P-{min(ids):03d}", "case_ids": ids, "shared": shared,
            "scam_types": sorted({cases[c].scam_type for c in known} - {"unclassified"}),
            "tactics": sorted({t for c in known for t in cases[c].tactics}),
            "languages": sorted({cases[c].language for c in known}),
        })
    return {
        "cases": [{"id": c.id, "title": c.title, "scam_type": c.scam_type, "status": c.status, "held_by": None}
                  if c.id in mine else {"id": c.id, "title": None, "scam_type": None, "status": None, "held_by": c.officer}
                  for c in cases.values() if c.id in shown],
        "identifiers": identifiers, "profiles": profiles,
    }
