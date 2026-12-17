#!/usr/bin/env python3
"""Download each episode's audio and transcribe with whisper.cpp (Metal). Resumable:
skips episodes already transcribed. Deletes audio after a successful transcript to save disk.

  python transcribe.py            # all episodes, newest first
  python transcribe.py --limit 1  # just the newest (test)
  python transcribe.py --keep-audio
"""
import json, pathlib, subprocess, sys, argparse, time, os

ROOT = pathlib.Path(__file__).parent
EPS = json.loads((ROOT / "data" / "episodes.json").read_text())
MODEL = ROOT / "models" / "ggml-small.en.bin"
TDIR = ROOT / "transcripts"; ADIR = ROOT / "audio"
TDIR.mkdir(exist_ok=True); ADIR.mkdir(exist_ok=True)

def have(ep):
    return (TDIR / f"{ep['date_parsed']}_{ep['id']}.txt").exists()

def run(cmd, **kw):
    return subprocess.run(cmd, **kw)

def transcribe(ep, keep_audio):
    base = f"{ep['date_parsed']}_{ep['id']}"
    txt = TDIR / f"{base}.txt"
    wav = ADIR / f"{base}.wav"
    mp3 = ADIR / f"{base}.src"
    # 1. download audio (yt-dlp handles redirects/retries well)
    if not wav.exists():
        r = run(["yt-dlp", "--quiet", "--no-warnings", "-o", str(mp3), ep["audio"]])
        if r.returncode != 0 or not mp3.exists():
            print(f"  DL FAIL {base}"); return False
        # 2. to 16kHz mono wav for whisper.cpp
        run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(mp3),
             "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=False)
        mp3.unlink(missing_ok=True)
        if not wav.exists():
            print(f"  FFMPEG FAIL {base}"); return False
    # 3. transcribe -> plain text
    out = TDIR / base   # whisper-cli adds .txt
    r = run(["whisper-cli", "-m", str(MODEL), "-f", str(wav), "-otxt", "-of", str(out),
             "-np", "-nt"], capture_output=True, text=True)
    if r.returncode != 0 or not txt.exists():
        print(f"  WHISPER FAIL {base}: {r.stderr[-200:]}"); return False
    # metadata sidecar
    (TDIR / f"{base}.json").write_text(json.dumps(
        {k: ep[k] for k in ("id", "title", "date_parsed", "slug", "audio")}, indent=2))
    if not keep_audio:
        wav.unlink(missing_ok=True)
    return True

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--keep-audio", action="store_true")
    a = ap.parse_args()
    todo = [e for e in EPS if not have(e)]
    if a.limit:
        todo = todo[:a.limit]
    done_already = len(EPS) - len([e for e in EPS if not have(e)])
    print(f"{len(EPS)} total | {done_already} done | {len(todo)} to do")
    t0 = time.time()
    for i, ep in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}] {ep['date_parsed']} {ep['title'][:55]}", flush=True)
        ok = transcribe(ep, a.keep_audio)
        el = time.time() - t0
        print(f"  {'ok' if ok else 'skip'} | {el/i:.0f}s/ep avg", flush=True)
    print("done.")

if __name__ == "__main__":
    main()
