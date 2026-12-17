#!/usr/bin/env python3
"""Fetch the Morning Brew Daily RSS feed and write data/episodes.json (all episodes)."""
import feedparser, json, re, pathlib, sys

FEED = "https://feeds.megaphone.fm/MOBI8777994188"
OUT = pathlib.Path(__file__).parent / "data" / "episodes.json"

def slug(s, n=60):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s[:n]

def main():
    d = feedparser.parse(FEED)
    eps = []
    for e in d.entries:
        audio = next((l.href for l in e.get("links", []) if l.get("rel") == "enclosure"), None)
        if not audio:
            continue
        # stable id from the guid, falling back to the audio filename
        gid = e.get("id") or audio
        eps.append({
            "id": re.sub(r"[^a-zA-Z0-9]+", "", gid)[-24:],
            "title": re.sub(r"<[^>]+>", "", e.get("title", "")).strip(),
            "date": e.get("published", ""),
            "date_parsed": "-".join(f"{x:02d}" for x in e.published_parsed[:3]) if e.get("published_parsed") else "",
            "audio": audio,
            "slug": slug(e.get("title", "")),
            "duration": e.get("itunes_duration", ""),
        })
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(eps, indent=2))
    print(f"wrote {len(eps)} episodes -> {OUT}")
    if eps:
        print("newest:", eps[0]["date_parsed"], eps[0]["title"][:60])
        print("oldest:", eps[-1]["date_parsed"], eps[-1]["title"][:60])

if __name__ == "__main__":
    main()
