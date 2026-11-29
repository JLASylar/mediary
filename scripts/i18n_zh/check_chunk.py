"""check_chunk.py <n> : validate out/c<n>.json against chunks/c<n>.json (run from the i18n directory).

Checks: every id present and non-empty, placeholder multiset equal, HTML tag sequence equal, leading/trailing
whitespace equal, no untranslated Latin-only sentences (warn). Exit 1 on any hard error.
"""
import json
import re
import sys
from collections import Counter

PH = re.compile(r"%\([A-Za-z0-9_]+\)[sdifr]|%[sdifr]|%%|\{[A-Za-z0-9_]*\}|\$\{[^}]+\}")
TAG = re.compile(r"</?[A-Za-z][A-Za-z0-9-]*")
ENT = re.compile(r"&[a-z]+;|&#\d+;")


def check(n):
    src = json.load(open(f"chunks/c{n}.json", encoding="utf-8"))
    out = json.load(open(f"out/c{n}.json", encoding="utf-8"))
    errs, warns = [], []
    for it in src:
        i, s = it["i"], it["s"]
        t = out.get(i)
        if not isinstance(t, str) or (s.strip() and not t.strip()):
            errs.append(f"{i}: missing/empty")
            continue
        srcs = [s] + ([it["p"]] if it.get("p") else [])
        ph_ok = any(Counter(PH.findall(x)) == Counter(PH.findall(t)) for x in srcs)
        if not ph_ok:
            errs.append(f"{i}: placeholders {sorted(PH.findall(s))} != {sorted(PH.findall(t))}")
        if [m.lower() for m in TAG.findall(s)] != [m.lower() for m in TAG.findall(t)]:
            errs.append(f"{i}: html tags differ")
        if Counter(ENT.findall(s)) != Counter(ENT.findall(t)):
            warns.append(f"{i}: entities differ")
        if (s[:1].isspace() != t[:1].isspace()) or (s[-1:].isspace() != t[-1:].isspace()):
            errs.append(f"{i}: leading/trailing whitespace differs")
        plain = PH.sub("", re.sub(r"<[^>]+>", "", t))
        if len(s.split()) >= 3 and not re.search(r"[一-鿿]", plain):
            warns.append(f"{i}: looks untranslated: {t[:60]!r}")
    extra = set(out) - {it["i"] for it in src}
    if extra:
        errs.append(f"extra ids: {sorted(extra)[:5]}")
    print(f"c{n}: {len(src)} items, {len(errs)} errors, {len(warns)} warnings")
    for e in errs[:40]:
        print("ERR", e)
    for w in warns[:40]:
        print("WARN", w)
    return not errs


if __name__ == "__main__":
    sys.exit(0 if all(check(a) for a in sys.argv[1:]) else 1)
