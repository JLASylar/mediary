"""consistency.py [--apply]: same English source (ignoring ctx and domain) translated differently across items.

Without --apply: writes review/inconsistent.json ({source: {translation: [ids]}}) and prints a summary.
With --apply review/decisions.json ({source: chosen translation}): rewrites the out/c*.json files in place.
"""
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
items = json.load(open(os.path.join(ROOT, "src", "all-items.json"), encoding="utf-8"))
files = sorted(f for f in os.listdir(os.path.join(ROOT, "out")) if f.endswith(".json"))
out = {f: json.load(open(os.path.join(ROOT, "out", f), encoding="utf-8")) for f in files}
tr = {k: v for d in out.values() for k, v in d.items()}

if "--apply" in sys.argv:
    dec = json.load(open(os.path.join(ROOT, "review", "decisions.json"), encoding="utf-8"))
    n = 0
    for it in items:
        if it["s"] in dec and not it.get("ctx"):
            for f, d in out.items():
                if it["i"] in d and d[it["i"]] != dec[it["s"]]:
                    d[it["i"]] = dec[it["s"]]
                    n += 1
    for f, d in out.items():
        with open(os.path.join(ROOT, "out", f), "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False, indent=1)
    print("changed", n)
    sys.exit(0)

groups = defaultdict(lambda: defaultdict(list))
for it in items:
    if it["i"] in tr and not it.get("ctx"):
        groups[it["s"]][tr[it["i"]]].append(it["i"])
bad = {s: dict(v) for s, v in groups.items() if len(v) > 1}
os.makedirs(os.path.join(ROOT, "review"), exist_ok=True)
json.dump(bad, open(os.path.join(ROOT, "review", "inconsistent.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("translated", len(tr), "of", len(items), "| sources with >1 translation:", len(bad))
