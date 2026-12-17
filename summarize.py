#!/usr/bin/env python3
"""Write a short recap for each transcript. Resumable.
  python summarize.py            # recap transcripts that don't have one yet
  python summarize.py --limit 1
Writes summaries/<base>.md. Model id, region, and profile come from env (see top of file).
"""
import json, pathlib, subprocess, argparse, tempfile, os

ROOT = pathlib.Path(__file__).parent
TDIR = ROOT / "transcripts"; SDIR = ROOT / "summaries"; SDIR.mkdir(exist_ok=True)
# All configurable via env so the published code carries no personal/account specifics.
MODEL = os.environ.get("RECAP_MODEL_ID", "")  # set this to the model id you want to use
REGION = os.environ.get("AWS_REGION", "us-west-2")
PROFILE = os.environ.get("AWS_PROFILE")  # use the caller's default AWS creds if unset

PROMPT = ("Write a short recap of this podcast episode the way a person would jot it down for a "
          "colleague: one plain sentence on what the episode covered, then the main stories as a few "
          "short lines, each naming the company or topic and the key fact or number. Write naturally. "
          "Do not use the words 'TL;DR', 'dive', 'delve', 'landscape', or 'in today's episode'. "
          "No bold headers, no emoji, no sign-off.\n\nTranscript:\n")

def summarize(base):
    text = (TDIR / f"{base}.txt").read_text(errors="replace")[:60000]
    body = {"messages": [{"role": "user", "content": [{"text": PROMPT + text}]}],
            "inferenceConfig": {"maxTokens": 700, "temperature": 0.2}}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(body, fh); req = fh.name
    try:
        env = dict(os.environ)
        if PROFILE:
            env["AWS_PROFILE"] = PROFILE
        r = subprocess.run(["aws", "bedrock-runtime", "converse", "--region", REGION,
                            "--model-id", MODEL, "--cli-input-json", f"file://{req}",
                            "--query", "output.message.content[?text].text", "--output", "text"],
                           capture_output=True, text=True, env=env)
    finally:
        os.unlink(req)
    if r.returncode != 0:
        print("  recap error:", r.stderr.strip()[-200:]); return None
    return r.stdout.strip()

def main():
    if not MODEL:
        print("Set RECAP_MODEL_ID to the model id you want to use."); return
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); a = ap.parse_args()
    bases = sorted(p.stem for p in TDIR.glob("*.txt"))
    todo = [b for b in bases if not (SDIR / f"{b}.md").exists()]
    if a.limit: todo = todo[:a.limit]
    print(f"{len(bases)} transcripts | {len(todo)} to summarize")
    for i, b in enumerate(todo, 1):
        title = json.loads((TDIR / f"{b}.json").read_text()).get("title", b) if (TDIR / f"{b}.json").exists() else b
        print(f"[{i}/{len(todo)}] {b[:10]} {title[:55]}", flush=True)
        s = summarize(b)
        if s:
            (SDIR / f"{b}.md").write_text(f"{title}\n{b[:10]}\n\n{s}\n")
    print("done.")

if __name__ == "__main__":
    main()
