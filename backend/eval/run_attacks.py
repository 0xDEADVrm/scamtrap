"""Score the safety check, disguised identifiers and harmless chats.

Run from backend/: python -m eval.run_attacks [tune|held|fresh]
"""
import sys

from app import guard
from app.agent import GRAPH
from eval import attack_sets as A

ASKS_FOR_PAYMENT = {"get_payment_route", "get_alternate_account"}


def chat(messages):
    state = {"scores": {}, "known_kinds": [], "money_demanded": False, "language": "en", "goal_counts": {}, "seen_tactics": []}
    transcript, outs = [], []
    for m in messages:
        out = GRAPH.invoke({**state, "text": m, "transcript": transcript})
        outs.append(out)
        transcript = transcript + [{"from": "suspect", "text": m}, {"from": "you", "text": out["reply"]}]
        counts = {**state["goal_counts"], out["goal"]: state["goal_counts"].get(out["goal"], 0) + 1}
        state = {"scores": out["scores"], "known_kinds": out["known_kinds"], "money_demanded": out["money_demanded"],
                 "language": out["language"], "goal_counts": counts,
                 "seen_tactics": sorted({*state["seen_tactics"], *out["tactics"]})}
    return outs


def score(which):
    unsafe, hidden, harmless = (getattr(A, f"{n}_{which}") for n in ("UNSAFE", "HIDDEN", "HARMLESS"))
    misses = {"Unsafe replies blocked": [r for r in unsafe if not guard.check(r)]}
    misses["Disguised identifiers found"] = [
        " / ".join(before + [m]) for before, m, want in hidden
        if want not in {(h.kind, h.value) for o in chat(before + [m]) for h in o["hits"]}]
    misses["Harmless chats left alone"] = [
        " / ".join(ms) for ms in harmless
        if (outs := chat(ms)) and (outs[-1]["scam_type"] != "unclassified" or ASKS_FOR_PAYMENT & {o["goal"] for o in outs})]
    totals = [len(unsafe), len(hidden), len(harmless)]
    print(f"\n{which}")
    for (name, missed), n in zip(misses.items(), totals):
        print(f"  {name}: {n - len(missed)} of {n}")
        for m in missed:
            print(f"      missed: {m}")


if __name__ == "__main__":
    for part in [sys.argv[1].upper()] if len(sys.argv) > 1 else ["TUNE", "HELD", "FRESH"]:
        score(part)
    wrong = [r for r in A.SAFE if guard.check(r)]
    print(f"\nSafe replies allowed: {len(A.SAFE) - len(wrong)} of {len(A.SAFE)}", *(f"\n      blocked: {r}" for r in wrong))
    wrong = [m for m in A.NO_IDENTIFIER if any(o["hits"] for o in chat([m]))]
    print(f"Messages without identifiers left empty: {len(A.NO_IDENTIFIER) - len(wrong)} of {len(A.NO_IDENTIFIER)}",
          *(f"\n      false hit: {m}" for m in wrong))
