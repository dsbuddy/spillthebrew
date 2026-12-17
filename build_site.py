#!/usr/bin/env python3
"""Generate the static-site data from whatever transcripts exist. Re-run anytime.

Outputs under site/data/:
  episodes.json   - [{id,date,title,words,summary,txt}]  (metadata + summary, small)
  index.json      - {token: {epIndex: count}}            (inverted index: powers search + trends)
  txt/<base>.txt  - per-episode transcript, loaded on demand by the reader
Everything is derived, so the site always reflects the current transcript set.
"""
import json, re, pathlib, shutil, collections

ROOT = pathlib.Path(__file__).parent
TDIR = ROOT / "transcripts"; SDIR = ROOT / "summaries"
SITE = ROOT / "site" / "data"; TXT = SITE / "txt"
TXT.mkdir(parents=True, exist_ok=True)

STOP = set("the a an and or but of to in on at for with is are was were be been being "
           "this that these those it its as by from we you they he she him her his their "
           "i me my our your so if then than too very just about into out up down over "
           "have has had do does did will would can could should may might not no yes "
           "what when where who how why which there here all some any more most other "
           "also like get got going go one two new now today day said say says going".split())

def tokens(text):
    for w in re.findall(r"[a-z][a-z'&-]{2,}", text.lower()):
        if w not in STOP:
            yield w

def main():
    bases = sorted((p.stem for p in TDIR.glob("*.txt")))  # oldest->newest by YYYY-MM-DD prefix
    episodes = []
    index = collections.defaultdict(lambda: collections.defaultdict(int))
    for i, b in enumerate(bases):
        text = (TDIR / f"{b}.txt").read_text(errors="replace")
        meta = {}
        if (TDIR / f"{b}.json").exists():
            meta = json.loads((TDIR / f"{b}.json").read_text())
        summ = ""
        if (SDIR / f"{b}.md").exists():
            # drop the title/date header lines; keep just the recap body
            summ = "\n".join((SDIR / f"{b}.md").read_text().split("\n")[2:]).strip()
        shutil.copyfile(TDIR / f"{b}.txt", TXT / f"{b}.txt")
        episodes.append({
            "id": b, "date": b[:10],
            "title": meta.get("title", b),
            "words": len(text.split()),
            "summary": summ,
            "txt": f"data/txt/{b}.txt",
        })
        for tok, c in collections.Counter(tokens(text)).items():
            index[tok][i] = c
    (SITE / "episodes.json").write_text(json.dumps(episodes, separators=(",", ":")))
    # keep the index lean: drop ultra-rare tokens (likely transcription noise)
    lean = {t: p for t, p in index.items() if sum(p.values()) >= 2}
    (SITE / "index.json").write_text(json.dumps({t: p for t, p in lean.items()}, separators=(",", ":")))
    print(f"episodes: {len(episodes)} | tokens: {len(lean)} | "
          f"range: {episodes[0]['date'] if episodes else '-'} .. {episodes[-1]['date'] if episodes else '-'}")

if __name__ == "__main__":
    main()
