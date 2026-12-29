"""Score the built-in rules. Run from backend/: python -m eval.run_eval"""
from app import classify
from app.extract import extract
from eval.dataset import DATA


def main():
    tp = fp = fn = right = false_alarm = 0
    misses = []
    for text, want_type, want_ids in DATA:
        got_ids = {(h.kind, h.value) for h in extract(text)}
        got_type = classify.best_type(classify.scores(text))
        tp, fp, fn = tp + len(got_ids & want_ids), fp + len(got_ids - want_ids), fn + len(want_ids - got_ids)
        right += got_type == want_type
        false_alarm += want_type == "unclassified" != got_type
        if got_ids != want_ids:
            misses.append(f"identifiers: wanted {sorted(want_ids)}, got {sorted(got_ids)} | {text}")
        if got_type != want_type:
            misses.append(f"type: wanted {want_type}, got {got_type} | {text}")
    harmless = sum(t == "unclassified" for _, t, _ in DATA)
    print(f"Messages:              {len(DATA)} (synthetic, single message, rules only)")
    print(f"Identifier precision:  {tp}/{tp + fp} = {tp / (tp + fp):.1%}")
    print(f"Identifier recall:     {tp}/{tp + fn} = {tp / (tp + fn):.1%}")
    print(f"Scam type accuracy:    {right}/{len(DATA)} = {right / len(DATA):.1%}")
    print(f"False alarms:          {false_alarm}/{harmless} harmless messages")
    print("\nMisses:")
    print("\n".join("- " + m for m in misses) or "none")


if __name__ == "__main__":
    main()
