"""Ask the labelled questions and print retrieval, answer and refusal scores.

    python -m evals.run             # Claude if ANTHROPIC_API_KEY is set, else the extractive baseline
    python -m evals.run --baseline  # extractive baseline, free

A question counts as correct when the answer cites the expected section and
contains every required fact (e.g. "20" for 20 days). Unanswerable questions
count as correct only when the agent declines and hands off.
"""
import argparse
import json
import os
import statistics
import sys
from pathlib import Path

from qa.answer import ExtractiveAnswerer, get_answerer

HERE = Path(__file__).parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--min-refusal-acc", type=float, default=0.0)
    args = ap.parse_args()
    a = ExtractiveAnswerer() if args.baseline else get_answerer()
    rows = [json.loads(l) for l in (HERE / "questions.jsonl").read_text().splitlines() if l.strip()]

    hit = correct = refused_ok = false_refusals = dropped = tok_in = tok_out = 0
    n_ans = sum(r["expect"] is not None for r in rows)
    n_unans = len(rows) - n_ans
    lat, misses = [], []
    for r in rows:
        exp = r["expect"]
        try:
            out = a.ask(r["q"])
        except Exception as exc:
            misses.append({"q": r["q"], "error": str(exc)})
            continue
        lat.append(out.latency_ms)
        tok_in += a.last_usage[0]
        tok_out += a.last_usage[1]
        dropped += sum(n.startswith("Dropped") for n in out.notes)
        if exp is None:
            ok = not out.answerable
            refused_ok += ok
        else:
            hit += exp in [c.id for c, _ in a.index.search(r["q"], a.k)]
            cites = [c.id for c in out.citations]
            ok = out.answerable and exp in cites and all(m.lower() in out.answer.lower() for m in r.get("must", []))
            correct += ok
            false_refusals += not out.answerable
        if not ok:
            misses.append({"q": r["q"], "want": exp, "answerable": out.answerable, "cites": [c.id for c in out.citations],
                           "answer": out.answer[:120]})

    pin, pout = float(os.getenv("PRICE_IN_PER_MTOK", "4")), float(os.getenv("PRICE_OUT_PER_MTOK", "20"))
    report = {
        "answerer": a.name,
        "questions": len(rows),
        "retrieval_hit_at_5": round(hit / n_ans, 3),
        "answer_accuracy": round(correct / n_ans, 3),
        "correct_refusals": f"{refused_ok}/{n_unans}",
        "false_refusals": false_refusals,
        "citations_dropped_by_check": dropped,
        "median_latency_ms": int(statistics.median(lat)) if lat else None,
        "cost_per_question_usd": round((tok_in * pin + tok_out * pout) / 1_000_000 / len(rows), 5),
    }
    print(json.dumps(report, indent=2))
    if misses:
        print(f"\n{len(misses)} misses:")
        for m in misses:
            print(" -", json.dumps(m))
    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"{a.name}.json").write_text(json.dumps({"report": report, "misses": misses}, indent=2))
    return 0 if refused_ok / max(n_unans, 1) >= args.min_refusal_acc else 1


if __name__ == "__main__":
    sys.exit(main())
