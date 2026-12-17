# Podcast Transcript Explorer

Make a podcast's whole back catalogue searchable. Pull every episode from the show's RSS feed,
transcribe the audio locally, and explore it in a small web app with full-text search, mention
trends over time, and short per-episode recaps.

Works with any podcast — point `fetch_feed.py` at an RSS feed. Built and tested against
Morning Brew Daily.

Content note: transcripts are derivative works of copyrighted episodes. Keep them for your own
research, and don't redistribute a show's transcripts without permission. This repo is code only;
the `.gitignore` keeps audio, transcripts, summaries, and the built data out of version control.

## What's here

- `fetch_feed.py` — RSS feed to `data/episodes.json`
- `transcribe.py` — download audio, transcribe with whisper.cpp, write `transcripts/*.txt`. Resumable.
- `summarize.py` — optional per-episode recaps via AWS Bedrock. Resumable.
- `build_site.py` — turn transcripts and summaries into the site's data (metadata + a word index)
- `search.py`, `trends.py` — command-line search and trend charts
- `site/` — the web app: Search, Trends, and a Browse tab with a transcript reader

## Setup (macOS)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install feedparser requests matplotlib
brew install yt-dlp ffmpeg whisper-cpp
curl -L -o models/ggml-small.en.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en.bin
```

Point it at a show. Find the RSS feed with the iTunes lookup API:
`https://itunes.apple.com/lookup?id=<apple-podcast-id>&entity=podcast`, then set `FEED` in `fetch_feed.py`.

## Run

```bash
python fetch_feed.py
python transcribe.py                 # --limit N to try a few first
python build_site.py
python -m http.server 8777 --bind 127.0.0.1 --directory site   # http://127.0.0.1:8777
```

Transcription runs about as fast as 40x real time on Apple Silicon with the small English model,
so an hour-long episode takes a minute or two. It's resumable: stop and rerun anytime.

Recaps (optional, needs AWS Bedrock access):

```bash
export BEDROCK_MODEL_ID=us.anthropic.claude-sonnet-4-5-20250929-v1:0
export AWS_REGION=us-west-2
python summarize.py
```

## Hosting the web app

`site/` is static. To host it you also publish `site/data/`, which holds the transcripts, so only
do that for a show whose content you may redistribute. Otherwise keep it local.

## License

MIT for the code. Transcribed content is not covered by this license and belongs to its rights holders.
