"""The LangGraph turn: analyse -> plan -> respond -> guard."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import classify, config, guard, llm, replies
from .extract import Hit, extract, extract_split, grounded


class State(TypedDict, total=False):
    # in
    text: str
    transcript: list[dict]
    scores: dict
    known_kinds: list[str]
    money_demanded: bool
    language: str
    goal_counts: dict
    seen_tactics: list[str]
    # out
    hits: list[Hit]
    tactics: list[str]
    scam_type: str
    goal: str
    reply: str
    engine: str
    notes: list[str]


def analyse(s: State) -> State:
    merged = classify.merge(s["scores"], classify.signals(s["text"]))
    hits, tactics = extract(s["text"]), classify.tactics(s["text"])
    earlier = [t["text"] for t in s["transcript"] if t["from"] == "suspect"]
    hits += [h for h in extract_split(earlier, s["text"]) if (h.kind, h.value) not in {(x.kind, x.value) for x in hits}]
    return {
        "scores": merged, "scam_type": classify.best_type(classify.totals(merged)), "hits": hits, "tactics": tactics,
        "language": classify.language(s["text"], s["language"]) or s["language"],
        "money_demanded": s["money_demanded"] or "payment_demand" in tactics
        or any(h.kind in ("upi", "bank") for h in hits),
        "known_kinds": sorted(set(s["known_kinds"]) | {h.kind for h in hits}), "notes": [],
    }


PAYMENT_GOALS = {"get_payment_route", "get_alternate_account"}


def may_probe(s: State) -> bool:
    return classify.looks_like_scam(s["scam_type"], {*s.get("seen_tactics", []), *s["tactics"]})


def plan(s: State) -> State:
    known, used = set(s["known_kinds"]), s["goal_counts"]
    if "probing_the_agent" in s["tactics"]:
        goal = "deflect_probe"
    elif not may_probe(s):
        # Never fish for details from someone who may be innocent.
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


def words(s: State, goal: str, answer: str | None = None) -> str:
    return replies.compose(s["language"], goal, s["goal_counts"].get(goal, 0), s["text"], answer)


def respond(s: State) -> State:
    """Pick approved wording. The model may choose the move, never the words."""
    if config.ENGINE != "claude":
        return {"reply": words(s, s["goal"]), "engine": "offline"}
    turn, problem = llm.choose(s["transcript"] + [{"from": "suspect", "text": s["text"]}], s["goal"])
    if turn is None:
        return {"reply": words(s, s["goal"]), "engine": "offline", "notes": s["notes"] + [f"Rules used alone: {problem}"]}
    hits = list(s["hits"])
    seen = {(h.kind, h.value) for h in hits}
    for f in turn.identifiers:
        h = grounded(f.kind, f.value, s["text"])
        if h and (h.kind, h.value) not in seen:
            seen.add((h.kind, h.value))
            hits.append(h)
    scam_type = s["scam_type"] if s["scam_type"] != "unclassified" else turn.scam_type
    goal, notes = turn.aim, s["notes"]
    if goal in PAYMENT_GOALS and s["goal"] not in PAYMENT_GOALS and not (s["money_demanded"] and may_probe({**s, "scam_type": scam_type})):
        goal, notes = s["goal"], notes + ["Model wanted to ask about payment too early; rule kept"]
    return {"reply": words(s, goal, turn.answer), "goal": goal, "engine": "claude", "hits": hits,
            "scam_type": scam_type, "notes": notes}


def guard_reply(s: State) -> State:
    """Backstop in case someone edits the library badly."""
    reason = guard.check(s["reply"])
    if not reason:
        return {}
    return {"reply": replies.pick(s["language"], "stall", 0), "goal": "stall",
            "notes": s["notes"] + [f"Reply replaced: it {reason}"]}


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
