#!/usr/bin/env python3
"""Full-text search across all transcripts.
  python search.py "nvidia"
  python search.py "interest rate" --context 120
"""
import sys, re, pathlib, argparse, json

TDIR = pathlib.Path(__file__).parent / "transcripts"

def meta(base):
    j = TDIR / f"{base}.json"
    if j.exists():
        d = json.loads(j.read_text()); return d.get("title", base)
    return base

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--context", type=int, default=90)
    a = ap.parse_args()
    pat = re.compile(re.escape(a.query), re.I)
    total = 0; eps = 0
    for f in sorted(TDIR.glob("*.txt")):
        text = f.read_text(errors="replace")
        hits = list(pat.finditer(text))
        if not hits:
            continue
        eps += 1; total += len(hits)
        print(f"\n### {f.stem[:10]}  {meta(f.stem)[:70]}  ({len(hits)} hit{'s' if len(hits)>1 else ''})")
        for m in hits[:3]:
            s = max(0, m.start() - a.context); e = min(len(text), m.end() + a.context)
            snip = re.sub(r"\s+", " ", text[s:e]).strip()
            print(f"  ...{snip}...")
    print(f"\n{total} hits across {eps} episodes.")

if __name__ == "__main__":
    main()
