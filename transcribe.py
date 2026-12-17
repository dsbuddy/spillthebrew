#!/usr/bin/env python3
"""Download each episode's audio and transcribe with whisper.cpp (Metal). Resumable:
skips episodes already transcribed. Deletes audio after a successful transcript to save disk.

Downloads run on a background thread (CPU) while whisper transcribes (GPU), so the next
episode's audio is usually ready the moment the current transcript finishes.

  python transcribe.py                 # all episodes, newest first
  python transcribe.py --limit 1       # just the newest (test)
  python transcribe.py --keep-audio
  WHISPER_MODEL=models/ggml-base.en.bin python transcribe.py   # pick a model
"""
import json, pathlib, subprocess, sys, argparse, time, os, threading, queue

ROOT = pathlib.Path(__file__).parent
EPS = json.loads((ROOT / "data" / "episodes.json").read_text())
MODEL = pathlib.Path(os.environ.get("WHISPER_MODEL", ROOT / "models" / "ggml-base.en.bin"))
TDIR = ROOT / "transcripts"; ADIR = ROOT / "audio"
TDIR.mkdir(exist_ok=True); ADIR.mkdir(exist_ok=True)
PREFETCH = int(os.environ.get("PREFETCH", "2"))  # how many wavs to stage ahead on disk

def have(ep):
    return (TDIR / f"{ep['date_parsed']}_{ep['id']}.txt").exists()

def run(cmd, **kw):
    return subprocess.run(cmd, **kw)

def fetch_wav(ep):
    """Download + convert one episode to a 16kHz mono wav. Returns the wav path, or None."""
    base = f"{ep['date_parsed']}_{ep['id']}"
    wav = ADIR / f"{base}.wav"
    if wav.exists():
        return wav
    mp3 = ADIR / f"{base}.src"
    mp3.unlink(missing_ok=True)  # clear any stale .part from a prior failed run
    pathlib.Path(str(mp3) + ".part").unlink(missing_ok=True)
    r = run(["yt-dlp", "--quiet", "--no-warnings", "--force-overwrites", "-o", str(mp3), ep["audio"]])
    if r.returncode != 0 or not mp3.exists():
        print(f"  DL FAIL {base}", flush=True); return None
    run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(mp3),
         "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=False)
    mp3.unlink(missing_ok=True)
    if not wav.exists():
        print(f"  FFMPEG FAIL {base}", flush=True); return None
    return wav

def whisper(ep, wav, keep_audio):
    base = f"{ep['date_parsed']}_{ep['id']}"
    txt = TDIR / f"{base}.txt"
    out = TDIR / base   # whisper-cli adds .txt
    r = run(["whisper-cli", "-m", str(MODEL), "-f", str(wav), "-otxt", "-of", str(out),
             "-np", "-nt"], capture_output=True, text=True)
    if r.returncode != 0 or not txt.exists():
        print(f"  WHISPER FAIL {base}: {r.stderr[-200:]}", flush=True); return False
    (TDIR / f"{base}.json").write_text(json.dumps(
        {k: ep[k] for k in ("id", "title", "date_parsed", "slug", "audio")}, indent=2))
    if not keep_audio:
        wav.unlink(missing_ok=True)
    return True

def producer(todo, q):
    for ep in todo:
        q.put((ep, fetch_wav(ep)))   # blocks when PREFETCH wavs are already staged
    q.put(None)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--keep-audio", action="store_true")
    a = ap.parse_args()
    if not MODEL.exists():
        sys.exit(f"model not found: {MODEL}")
    todo = [e for e in EPS if not have(e)]
    if a.limit:
        todo = todo[:a.limit]
    done_already = len(EPS) - len(todo)
    print(f"{len(EPS)} total | {done_already} done | {len(todo)} to do | model {MODEL.name}", flush=True)

    q = queue.Queue(maxsize=PREFETCH)
    threading.Thread(target=producer, args=(todo, q), daemon=True).start()

    t0 = time.time(); i = 0
    while True:
        item = q.get()
        if item is None:
            break
        ep, wav = item; i += 1
        print(f"[{i}/{len(todo)}] {ep['date_parsed']} {ep['title'][:55]}", flush=True)
        ok = bool(wav) and whisper(ep, wav, a.keep_audio)
        print(f"  {'ok' if ok else 'skip'} | {(time.time()-t0)/i:.0f}s/ep avg", flush=True)
    print("done.")

if __name__ == "__main__":
    main()
