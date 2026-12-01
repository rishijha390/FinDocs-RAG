import json
from pathlib import Path

latest = max(Path("results").glob("run_*.json"), key=lambda p: p.stat().st_mtime)
data = json.loads(latest.read_text(encoding="utf-8"))
print(f"File: {latest}\n")
for r in data["results"]:
    if not r["correct"]:
        print(f"#{r['id']} ({r['type']}) {r['question']}")
        print(f"   expected doc: {r.get('source')}   keywords: {r.get('keywords')}")
        print(f"   retrieved:    {r.get('retrieved')}")
        print(f"   answer:       {r.get('answer')}")
        print(f"   error:        {r.get('error')}\n")