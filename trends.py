#!/usr/bin/env python3
"""Count how often terms appear per month and chart them (grouped lines, not stacked).
  python trends.py nvidia openai "interest rate" tariffs
Writes charts/trend_<terms>.png and prints a monthly table.
"""
import sys, re, pathlib, json, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TDIR = pathlib.Path(__file__).parent / "transcripts"
CDIR = pathlib.Path(__file__).parent / "charts"; CDIR.mkdir(exist_ok=True)

def main():
    terms = sys.argv[1:]
    if not terms:
        print("usage: trends.py <term> [term ...]"); return
    pats = {t: re.compile(re.escape(t), re.I) for t in terms}
    # month -> term -> count
    data = collections.defaultdict(lambda: collections.defaultdict(int))
    months = set()
    for f in sorted(TDIR.glob("*.txt")):
        month = f.stem[:7]  # YYYY-MM
        months.add(month)
        text = f.read_text(errors="replace")
        for t, p in pats.items():
            data[month][t] += len(p.findall(text))
    months = sorted(months)
    if not months:
        print("No transcripts yet."); return
    # chart: one line per term over months
    fig, ax = plt.subplots(figsize=(12, 5))
    for t in terms:
        ax.plot(months, [data[m][t] for m in months], marker="o", label=t, linewidth=2)
    ax.set_title("Term mentions per month — Morning Brew Daily")
    ax.set_ylabel("mentions"); ax.legend(); ax.grid(alpha=.3)
    step = max(1, len(months)//12)
    ax.set_xticks(range(0, len(months), step)); ax.set_xticklabels(months[::step], rotation=45, ha="right")
    fig.tight_layout()
    out = CDIR / ("trend_" + "_".join(re.sub(r'\W+','',t) for t in terms)[:50] + ".png")
    fig.savefig(out, dpi=150)
    print("chart:", out)
    print("\nmonth    " + "  ".join(f"{t[:10]:>10}" for t in terms))
    for m in months:
        print(f"{m}  " + "  ".join(f"{data[m][t]:>10}" for t in terms))

if __name__ == "__main__":
    main()
