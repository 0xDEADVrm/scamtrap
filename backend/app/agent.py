"""The LangGraph turn: analyse -> plan -> respond -> guard."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import classify, config, guard, llm, replies
from .extract import Hit, extract, grounded


class State(TypedDict, total=False):
    # in
    text: str
    transcript: list[dict]
    scores: dict
    known_kinds: list[str]
    money_demanded: bool
    language: str
    goal_counts: dict
    # out
    hits: list[Hit]
    tactics: list[str]
    scam_type: str
    goal: str
    reply: str
    engine: str
    notes: list[str]


def analyse(s: State) -> State:
    total = dict(s["scores"])
    for k, v in classify.scores(s["text"]).items():
        total[k] = total.get(k, 0) + v
    hits, tactics = extract(s["text"]), classify.tactics(s["text"])
    return {
        "scores": total, "scam_type": classify.best_type(total), "hits": hits, "tactics": tactics,
        "language": classify.language(s["text"], s["language"]) or s["language"],
        "money_demanded": s["money_demanded"] or "payment_demand" in tactics
        or any(h.kind in ("upi", "bank") for h in hits),
        "known_kinds": sorted(set(s["known_kinds"]) | {h.kind for h in hits}), "notes": [],
    }


def plan(s: State) -> State:
    known, used = set(s["known_kinds"]), s["goal_counts"]
    if "probing_the_agent" in s["tactics"]:
        goal = "deflect_probe"
    elif s["scam_type"] == "unclassified" and not s["money_demanded"]:
        goal = "clarify" if used.get("clarify", 0) < 2 else "disengage"
    elif not s["money_demanded"]:
        # Never raise money before the suspect does.
        goal = "get_callback" if "phone" not in known and used.get("get_callback", 0) < 2 else "understand_demand"
    else:
        wanted = [
            ("get_payment_route", not known & {"upi", "bank"}),
            ("get_alternate_account", "bank" not in known),
            ("get_proof_link", "url" not in known),
            ("get_callback", "phone" not in known),
        ]
        goal = next((g for g, need in wanted if need and used.get(g, 0) < 2), "stall")
    return {"goal": goal}


def respond(s: State) -> State:
    built_in = replies.pick(s["language"], s["goal"], s["goal_counts"].get(s["goal"], 0))
    if config.ENGINE != "claude":
        return {"reply": built_in, "engine": "offline"}
    turn, problem = llm.respond(s["transcript"] + [{"from": "suspect", "text": s["text"]}],
                                s["language"], s["goal"])
    if turn is None:
        return {"reply": built_in, "engine": "offline", "notes": s["notes"] + [f"Built-in reply used: {problem}"]}
    hits = list(s["hits"])
    seen = {(h.kind, h.value) for h in hits}
    for f in turn.identifiers:
        h = grounded(f.kind, f.value, s["text"])
        if h and (h.kind, h.value) not in seen:
            seen.add((h.kind, h.value))
            hits.append(h)
    scam_type = s["scam_type"] if s["scam_type"] != "unclassified" else turn.scam_type
    return {"reply": turn.reply, "engine": "claude", "hits": hits, "scam_type": scam_type}


def guard_reply(s: State) -> State:
    reason = guard.check(s["reply"])
    if not reason:
        return {}
    return {"reply": replies.pick(s["language"], s["goal"], s["goal_counts"].get(s["goal"], 0)),
            "engine": "offline", "notes": s["notes"] + [f"Draft blocked: it {reason}"]}


def build():
    g = StateGraph(State)
    nodes = [("analyse", analyse), ("plan", plan), ("respond", respond), ("guard", guard_reply)]
    prev = START
    for name, fn in nodes:
        g.add_node(name, fn)
        g.add_edge(prev, name)
        prev = name
    g.add_edge(prev, END)
    return g.compile()


GRAPH = build()
