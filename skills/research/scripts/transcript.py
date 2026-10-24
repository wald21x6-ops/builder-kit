"""Get a YouTube video's transcript as plain text, free, via yt-dlp in the local engine's venv.

    python transcript.py <youtube-url> [--lang en] [--out file.txt]

Uses the video's own captions (manual first, then auto-generated). If YouTube rate-limits this machine,
the fallback is an Apify transcript actor through the router (about $0.01 a video):
    python scrape.py apify <actor> --input-json '{"urls":["<url>"]}' --max-usd 0.05
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from setup_local import state_home, venv_python  # noqa: E402


def vtt_to_text(vtt: str) -> str:
    lines, last = [], None
    for raw in vtt.splitlines():
        line = raw.strip()
        if not line or line == "WEBVTT" or "-->" in line or line.isdigit() or line.startswith(("Kind:", "Language:")):
            continue
        line = re.sub(r"<[^>]+>", "", line)          # inline timing tags
        if line and line != last:                    # auto-captions repeat each line
            lines.append(line)
            last = line
    return " ".join(lines)


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    url = args[0]
    lang = args[args.index("--lang") + 1] if "--lang" in args else "en"
    out = args[args.index("--out") + 1] if "--out" in args else None
    py = venv_python(state_home() / "venv")
    if not py.exists():
        print("Local engine not installed. Run: python setup_local.py")
        return 3
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [str(py), "-m", "yt_dlp", "--skip-download", "--write-subs", "--write-auto-subs",
               "--sub-langs", f"{lang}.*,{lang}", "--sub-format", "vtt", "-o", str(Path(tmp) / "v.%(ext)s"), url]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        files = sorted(Path(tmp).glob("*.vtt"))
        if not files:
            tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
            print("No captions found or YouTube refused. " + " | ".join(tail))
            print("Fallback: an Apify transcript actor via scrape.py apify (about $0.01 a video).")
            return 4
        manual = [f for f in files if ".auto" not in f.name]
        text = vtt_to_text((manual or files)[0].read_text(encoding="utf-8", errors="replace"))
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"wrote {out} ({len(text.split())} words)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
