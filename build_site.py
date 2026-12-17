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
           "this that these those it its as by from we you they he she him her his their them "
           "i me my our your so if then than too very just about into out up down over off "
           "have has had do does did will would can could should may might not no yes dont "
           "what when where who how why which there here all some any more most other another "
           "also like get got going go one two three now today day said say says see "
           "really think know people thing things time lot want need make made making good "
           "big little come first last look right well back even much many kind sort stuff "
           "actually basically gonna wanna yeah okay ok guys brew morning daily episode show "
           "podcast welcome listen week year years week's percent gonna let us he's she's "
           "they're we're you're that's it's there's here's going been thing going talk talking "
           "coming week ahead happening happened happen because would could should around "
           # audio cues + recurring ad-read / production filler (boilerplate, not news)
           "music upbeat playing intro outro applause laughter sound ride let's producer "
           "olivia toby neal linkedin roas mbd com sponsor sponsored promo ads offer code "
           "conditions apply terms campaign networks roas incredible seems instead "
           # show crew, credits, outro and generic filler phrases
           "nina miller neil freiman emily lake technical direction credits headlines "
           "inaudible send email anything else every single seen we've final story stories "
           "number let's talk coming you've it'll we'll segment host "
           "raymond liu devin emery liberty mutual thinking few past wearing".split())

# recurring ad-read sponsors, counted from raw text (brand tokens are STOP-listed out of
# the phrase/word indexes, so they must be tallied separately). display name -> regexes.
SPONSORS = {
    "LinkedIn": [r"linkedin"],
    "Altra": [r"\baltra\b", r"ultra running"],
    "Liberty Mutual": [r"liberty mutual"],
    "Mint Mobile": [r"mint mobile"],
    "Shopify": [r"shopify"],
    "HelloFresh": [r"hello ?fresh"],
    "Squarespace": [r"squarespace"],
    "NetSuite": [r"netsuite"],
    "Robinhood": [r"robinhood"],
    "Rocket Money": [r"rocket money"],
    "Vanta": [r"\bvanta\b"],
}
SPONSOR_PATS = {n: [re.compile(p) for p in pats] for n, pats in SPONSORS.items()}

# whisper mishears the Altra (shoe sponsor) brand as "ultra". fix it in shoe context only,
# so genuine "ultra" (ultra-processed, ultra-rich) is left alone.
def fix_phrase(ph):
    if "running" in ph or "shoe" in ph or ph.endswith(" fit"):
        ph = ph.replace("ultrarunning", "altra").replace("ultra", "altra")
    return ph

def tokens(text):
    for w in re.findall(r"[a-z][a-z'&-]{2,}", text.lower()):
        if w not in STOP:
            yield w

def phrases(text):
    """Adjacent content-word bigrams and trigrams (real phrases the show uses)."""
    toks = re.findall(r"[a-z][a-z'&-]{2,}", text.lower())
    for n in (2, 3):
        for j in range(len(toks) - n + 1):
            gram = toks[j:j+n]
            if all(w not in STOP for w in gram):
                yield " ".join(gram)

def main():
    bases = sorted((p.stem for p in TDIR.glob("*.txt")))  # oldest->newest by YYYY-MM-DD prefix
    episodes = []
    index = collections.defaultdict(lambda: collections.defaultdict(int))
    phrase_idx = collections.defaultdict(lambda: collections.defaultdict(int))
    sponsor_idx = collections.defaultdict(lambda: collections.defaultdict(int))
    for i, b in enumerate(bases):
        text = (TDIR / f"{b}.txt").read_text(errors="replace")
        low = text.lower()
        for name, pats in SPONSOR_PATS.items():
            c = sum(len(p.findall(low)) for p in pats)
            if c:
                sponsor_idx[name][i] = c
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
        for ph, c in collections.Counter(phrases(text)).items():
            phrase_idx[ph][i] = c
    (SITE / "episodes.json").write_text(json.dumps(episodes, separators=(",", ":")))
    # keep the index lean: drop ultra-rare tokens (likely transcription noise)
    lean = {t: p for t, p in index.items() if sum(p.values()) >= 2}
    (SITE / "index.json").write_text(json.dumps({t: p for t, p in lean.items()}, separators=(",", ":")))
    # merge singular/plural and near-duplicate phrases ("data center"/"data centers",
    # "billion dollars"/"billions dollars") into one, keeping the most common surface form.
    def canon(ph):
        return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in ph.split())
    merged = collections.defaultdict(lambda: collections.defaultdict(int))
    surface = collections.defaultdict(lambda: collections.defaultdict(int))
    for ph, p in phrase_idx.items():
        ph = fix_phrase(ph)
        k = canon(ph)
        for i, c in p.items():
            merged[k][i] += c
        surface[k][ph] += sum(p.values())
    phrase_idx = {}
    for k, p in merged.items():
        disp = max(surface[k].items(), key=lambda kv: kv[1])[0]
        phrase_idx[disp] = p

    # phrases: keep the strongest editorial phrases.
    #  - >=3 total mentions and in >=2 episodes (real, not a one-off)
    #  - but NOT in more than 55% of episodes (that's boilerplate: intros, ad reads, catchphrases)
    n_eps = max(1, len(bases))
    ceiling = 0.55 * n_eps
    cand = [(ph, p, sum(p.values()), len(p)) for ph, p in phrase_idx.items()]
    cand = [x for x in cand if x[2] >= 3 and 2 <= x[3] <= ceiling]
    # suppress fragments: drop a 2-word phrase that is mostly just part of a longer 3-word phrase
    # (e.g. "street journal" inside "wall street journal", "york times" inside "new york times")
    tot = {ph: t for ph, p, t, e in cand}
    tris = [ph for ph in tot if ph.count(" ") == 2]
    drop = set()
    for ph in tot:
        if ph.count(" ") == 1:
            for t in tris:
                if (t.startswith(ph + " ") or t.endswith(" " + ph)) and tot[t] >= 0.6 * tot[ph]:
                    drop.add(ph); break
    cand = [x for x in cand if x[0] not in drop]
    # drop the Altra shoe ad-read cluster (it lives in the Sponsors section instead)
    cand = [x for x in cand if "altra" not in x[0]
            and not (("shoe" in x[0]) and ("running" in x[0])) and x[0] != "pair ultra"]
    # drop show-furniture and ad phrases that aren't real topics:
    #   "associate producer(s)" is the sign-off; "toyotathon"/"toyota thon" is a Toyota ad event;
    #   "(take a) quick break" is the ad-break transition
    cand = [x for x in cand if "associate produc" not in x[0]
            and "toyotathon" not in x[0] and not ("toyota" in x[0] and "thon" in x[0])
            and "quick break" not in x[0]]
    cand.sort(key=lambda x: x[2], reverse=True)
    top = {ph: p for ph, p, t, e in cand[:300]}
    (SITE / "phrases.json").write_text(json.dumps(top, separators=(",", ":")))
    # sponsors: ad-read brands, ordered by episode coverage then total reads
    spon = {n: p for n, p in sponsor_idx.items() if sum(p.values()) >= 2}
    spon = dict(sorted(spon.items(), key=lambda kv: (len(kv[1]), sum(kv[1].values())), reverse=True))
    (SITE / "sponsors.json").write_text(json.dumps(spon, separators=(",", ":")))
    print(f"episodes: {len(episodes)} | tokens: {len(lean)} | phrases: {len(top)} | "
          f"sponsors: {len(spon)} | "
          f"range: {episodes[0]['date'] if episodes else '-'} .. {episodes[-1]['date'] if episodes else '-'}")

if __name__ == "__main__":
    main()
