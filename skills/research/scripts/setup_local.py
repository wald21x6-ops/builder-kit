"""Install the free local research engine: Crawl4AI (reads JavaScript pages) and yt-dlp (YouTube
transcripts) in a private virtual environment at ~/.claude/builder/scrape/venv.

    python setup_local.py           # install or repair
    python setup_local.py --check   # just report what's there

Crawl4AI needs Python 3.10–3.13 (its wheels stop at 3.13). This script finds a suitable Python itself;
if none is installed it prints the one command that installs it, and exits without changing anything.
Standard library only, so it runs on any Python 3.8+.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

GOOD = ((3, 12), (3, 11), (3, 13), (3, 10))


def state_home() -> Path:
    override = os.environ.get("CLAUDE_SCRAPE_HOME")
    if override:
        return Path(override)
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(config) if config else Path.home() / ".claude") / "builder" / "scrape"


def version_of(cmd: list[str]) -> tuple[int, int] | None:
    try:
        out = subprocess.run(cmd + ["-c", "import sys;print(sys.version_info[0], sys.version_info[1])"],
                             capture_output=True, text=True, timeout=20)
        major, minor = map(int, out.stdout.split())
        return major, minor
    except Exception:
        return None


def find_python() -> list[str] | None:
    candidates: list[list[str]] = []
    if sys.platform == "win32" and shutil.which("py"):
        candidates += [["py", f"-{a}.{b}"] for a, b in GOOD]
    for a, b in GOOD:
        if shutil.which(f"python{a}.{b}"):
            candidates.append([f"python{a}.{b}"])
    for name in ("python3", "python"):
        if shutil.which(name):
            candidates.append([name])
    for cmd in candidates:
        v = version_of(cmd)
        if v in GOOD:
            return cmd
    return None


def venv_python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def run(cmd: list[str], **kw) -> int:
    print("  $ " + " ".join(cmd), flush=True)
    return subprocess.run(cmd, **kw).returncode


def main() -> int:
    venv = state_home() / "venv"
    py = venv_python(venv)
    if "--check" in sys.argv:
        ok = py.exists() and subprocess.run([str(py), "-c", "import crawl4ai, yt_dlp"],
                                            capture_output=True).returncode == 0
        print(f"local engine at {venv}: {'ready' if ok else 'missing or incomplete'}")
        return 0 if ok else 1

    if not py.exists():
        venv.parent.mkdir(parents=True, exist_ok=True)
        base = find_python()
        if base:
            print(f"Using {' '.join(base)} to create {venv}")
            if run(base + ["-m", "venv", str(venv)]) != 0:
                return 4
        else:
            # Most new machines have only the newest Python, which Crawl4AI doesn't support yet. uv fetches a
            # private Python 3.12 just for this engine, without touching the user's own Python.
            uv = [shutil.which("uv")] if shutil.which("uv") else None
            if not uv:
                print("No Python 3.10–3.13 found; installing uv (a small tool that fetches a private Python 3.12).")
                if run([sys.executable, "-m", "pip", "install", "--user", "--upgrade", "uv"]) == 0:
                    uv = [sys.executable, "-m", "uv"]
            if not uv or run(uv + ["venv", "--seed", "--python", "3.12", str(venv)]) != 0:
                print("Couldn't create the engine automatically. Install Python 3.12, then run this again:")
                print({"win32": "  winget install -e --id Python.Python.3.12",
                       "darwin": "  brew install python@3.12"}.get(sys.platform, "  sudo apt install python3.12 python3.12-venv"))
                return 3

    steps = [
        [str(py), "-m", "pip", "install", "--upgrade", "pip"],
        [str(py), "-m", "pip", "install", "--upgrade", "crawl4ai", "yt-dlp", "requests", "beautifulsoup4"],
    ]
    for cmd in steps:
        if run(cmd) != 0:
            print("A step failed. Read the error above; re-running this script is safe.")
            return 4

    setup = venv / ("Scripts/crawl4ai-setup.exe" if sys.platform == "win32" else "bin/crawl4ai-setup")
    if setup.exists():
        run([str(setup)])                     # downloads the browser Crawl4AI drives
    else:
        run([str(py), "-m", "playwright", "install", "chromium"])

    print("\nLocal engine ready. Next: python scrape.py doctor")
    return 0


if __name__ == "__main__":
    sys.exit(main())
