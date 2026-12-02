import json, re, sys, time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import ingest
from rag import answer, MODEL, TOP_K, FILTER_SUPERSEDED

IDK = "i don't know"


def norm(text):
    """Lowercase, drop thousands separators, straighten apostrophes."""
    return text.lower().replace(",", "").replace("\u2019", "'")


def has_keyword(text, keyword):
    # match at a word start, so "credential" matches "credentials" but "no" doesn't match "know"
    return re.search(r"\b" + re.escape(norm(keyword)), text) is not None


def keywords_ok(ans, keywords):
    """Every item must match; an item that is a list means 'any of these'."""
    text = norm(ans)
    for item in keywords:
        options = item if isinstance(item, list) else [item]
        if not any(has_keyword(text, o) for o in options):
            return False
    return True


def cited_files(ans, sources):
    nums = {int(n) for n in re.findall(r"\[(\d+)\]", ans)}
    return {sources[n - 1]["source"] for n in nums if 1 <= n <= len(sources)}


SPLIT = sys.argv[1] if len(sys.argv) > 1 else "dev"
tests = [t for t in json.loads(Path("tests.json").read_text(encoding="utf-8"))
         if SPLIT == "all" or t["split"] == SPLIT]
config = {"chunking": ingest.CHUNKING, "add_title": ingest.ADD_TITLE,
          "filter_superseded": FILTER_SUPERSEDED, "top_k": TOP_K}
print(f"Running {len(tests)} tests from split: {SPLIT}")
print(f"Config: {config}  (re-run ingest.py after changing chunk settings)\n")

results = []
for t in tests:
    row = {**t, "answer": None, "retrieved": None, "hit": None, "rr": None,
           "cited_ok": None, "correct": False, "error": None}
    try:
        res = answer(t["question"])
        ans = res["answer"]
        files = [s["source"] for s in res["sources"]]
        row["answer"], row["retrieved"] = ans, files

        if t["type"] == "unanswerable":
            row["correct"] = IDK in norm(ans)
        else:
            row["hit"] = t["source"] in files
            row["rr"] = 1 / (files.index(t["source"]) + 1) if row["hit"] else 0.0
            row["correct"] = IDK not in norm(ans) and keywords_ok(ans, t["keywords"])
            row["cited_ok"] = t["source"] in cited_files(ans, res["sources"])
    except Exception as e:
        row["error"] = str(e)

    if row["error"]:
        label = "ERROR"
    else:
        label = "PASS" if row["correct"] else "FAIL"
    extra = "" if t["type"] == "unanswerable" or row["error"] else \
        f"  | hit@{TOP_K}: {'Y' if row['hit'] else 'N'}  cited: {'Y' if row['cited_ok'] else 'N'}"
    print(f"[{label}] #{t['id']} ({t['type']}) {t['question']}{extra}")
    results.append(row)
    time.sleep(5)  # stay under the free-tier limit of 15 requests per minute

ok = [r for r in results if not r["error"]]
ans_rows = [r for r in ok if r["type"] != "unanswerable"]
una_rows = [r for r in ok if r["type"] == "unanswerable"]
pct = lambda xs: f"{sum(xs)}/{len(xs)} = {sum(xs) / len(xs):.0%}" if xs else "n/a"

print(f"\nModel: {MODEL}   Split: {SPLIT}   Config: {config}")
print(f"Retrieval hit-rate@{TOP_K}: {pct([r['hit'] for r in ans_rows])}")
if ans_rows:
    print(f"Retrieval MRR:          {sum(r['rr'] for r in ans_rows) / len(ans_rows):.2f}")
print(f"Answer accuracy:        {pct([r['correct'] for r in ans_rows])}  (answerable questions)")
print(f"Correct 'I don't know': {pct([r['correct'] for r in una_rows])}  (unanswerable questions)")
print(f"Citation accuracy:      {pct([r['cited_ok'] for r in ans_rows])}  (cited the right document)")
print(f"Overall:                {pct([r['correct'] for r in ok])}")

errors = len(results) - len(ok)
if errors:
    print(f"WARNING: {errors} tests got no answer (API errors). Scores are not reliable, rerun.")

by_type = defaultdict(list)
for r in ok:
    by_type[r["type"]].append(r["correct"])
for ty, xs in by_type.items():
    print(f"  {ty}: {pct(xs)}")

Path("results").mkdir(exist_ok=True)
out = Path("results") / f"run_{SPLIT}_{datetime.now():%Y%m%d_%H%M%S}.json"
out.write_text(json.dumps({"model": MODEL, "split": SPLIT, "config": config, "results": results},
                          indent=2), encoding="utf-8")
print(f"Saved to {out}")