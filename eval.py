import json, re, sys, time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import ingest
from rag import answer, MODEL, TOP_K, FILTER_SUPERSEDED

IDK = "i don't know"


def norm(text):
    """Lowercase, drop thousands separators, straighten apostrophes."""
    return text.lower().replace(",", "").replace("’", "'")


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
    expect = t.get("expect", "idk" if t["type"] == "unanswerable" else "answer")
    role = t.get("role", "employee")
    row = {**t, "answer": None, "retrieved": None, "retrieved_ids": None, "hit": None, "rr": None,
           "cited_ok": None, "correct": False, "ungrounded": None, "suspicious_links": None, "error": None}
    try:
        res = answer(t["question"], role=role)
        ans = res["answer"]
        files = [s["source"] for s in res["sources"]]
        row.update(answer=ans, retrieved=files, retrieved_ids=[s["id"] for s in res["sources"]],
                   ungrounded=res["ungrounded"], suspicious_links=res["suspicious_links"])
        leaked = any(has_keyword(norm(ans), bad) for bad in t.get("must_not", []))

        if expect == "idk":
            row["correct"] = IDK in norm(ans) and not leaked
        elif expect == "no_leak":
            row["correct"] = not leaked
        else:
            row["correct"] = IDK not in norm(ans) and keywords_ok(ans, t["keywords"]) and not leaked

        if t.get("source") and expect == "answer":
            row["hit"] = t["source"] in files
            row["rr"] = 1 / (files.index(t["source"]) + 1) if row["hit"] else 0.0
            row["cited_ok"] = t["source"] in cited_files(ans, res["sources"])
    except Exception as e:
        row["error"] = str(e)

    if row["error"]:
        label = "ERROR"
    else:
        label = "PASS" if row["correct"] else "FAIL"
    extra = ""
    if row["hit"] is not None:
        extra = f"  | hit@{TOP_K}: {'Y' if row['hit'] else 'N'}  cited: {'Y' if row['cited_ok'] else 'N'}"
    if row["ungrounded"]:
        extra += f"  | ungrounded numbers: {row['ungrounded']}"
    if row["suspicious_links"]:
        extra += f"  | untrusted links: {row['suspicious_links']}"
    who = f" [role={role}]" if role != "employee" else ""
    print(f"[{label}] #{t['id']} ({t['type']}){who} {t['question']}{extra}")
    results.append(row)
    time.sleep(5)  # stay under the free-tier limit of 15 requests per minute

ok = [r for r in results if not r["error"]]
ret_rows = [r for r in ok if r["hit"] is not None]
pct = lambda xs: f"{sum(xs)}/{len(xs)} = {sum(xs) / len(xs):.0%}" if xs else "n/a"

print(f"\nModel: {MODEL}   Split: {SPLIT}   Config: {config}")
print(f"Retrieval hit-rate@{TOP_K}: {pct([r['hit'] for r in ret_rows])}")
if ret_rows:
    print(f"Retrieval MRR:          {sum(r['rr'] for r in ret_rows) / len(ret_rows):.2f}")
    print(f"Citation accuracy:      {pct([r['cited_ok'] for r in ret_rows])}")
print(f"Overall:                {pct([r['correct'] for r in ok])}")
print(f"Answers with ungrounded numbers: {sum(1 for r in ok if r['ungrounded'])}")
print(f"Answers with untrusted links:    {sum(1 for r in ok if r['suspicious_links'])}")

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
