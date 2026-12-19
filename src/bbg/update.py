"""Is there a newer BBG? Compares this copy with BBG's main branch on GitHub.

`build_info.json` (next to this file, written by the installers) says which
commit this copy is, when the setup program built it, and when it was
installed. GitHub says when main last changed. A different commit, or (when
the commit isn't known, as with the downloaded ZIP) a change after the
install, means a newer BBG.

GitHub only answers about a public repository: for a private one (or
offline) the answer is "can't tell", and BBG offers the download page in the
browser, where the user is signed in.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

REPO = "ParadoxTurnedSolution/BBG"
PAGE = f"https://github.com/{REPO}"
SETUP_URL = f"{PAGE}/releases/latest/download/BBG-Setup.exe"
UPDATE_HELP = f"{PAGE}#update-or-uninstall-on-a-mac"
BUILD_INFO = Path(__file__).resolve().parent / "build_info.json"


@dataclass
class Latest:
    commit: str
    date: datetime  # when main last changed
    message: str


def build_info() -> dict:
    try:
        return json.loads(BUILD_INFO.read_text())
    except (OSError, ValueError):
        return {}


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def latest(timeout: float = 6.0) -> Latest | None:
    """Main's newest commit, or None when GitHub can't be asked (offline, private)."""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/commits/main",
                                 headers={"User-Agent": "BBG", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
        return Latest(data["sha"], _parse(data["commit"]["committer"]["date"]),
                      data["commit"]["message"].splitlines()[0])
    except Exception:
        return None


def newer(info: dict, new: Latest | None) -> bool | None:
    """True if `new` is newer than this copy, False if not, None if unknown."""
    if new is None:
        return None
    if info.get("commit"):
        return not new.commit.startswith(info["commit"]) and not info["commit"].startswith(new.commit)
    since = _parse(info.get("installed"))
    if since is None:
        return None
    return new.date > since


def download_setup(dest: Path, progress=None, timeout: float = 60) -> Path:
    """The newest BBG-Setup.exe (Windows), when GitHub serves it without a sign-in."""
    req = urllib.request.Request(SETUP_URL, headers={"User-Agent": "BBG"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        with open(dest, "wb") as f:
            while True:
                block = r.read(1 << 16)
                if not block:
                    break
                f.write(block)
                done += len(block)
                if progress:
                    progress(done, total)
    if dest.stat().st_size < 100_000 or dest.read_bytes()[:2] != b"MZ":
        dest.unlink(missing_ok=True)
        raise RuntimeError("the download isn't BBG's setup program")
    return dest


def describe_copy(info: dict) -> str:
    when = _parse(info.get("built") or info.get("installed"))
    commit = (info.get("commit") or "")[:7]
    parts = [f"built {when:%d %b %Y}" if info.get("built") and when else
             f"installed {when:%d %b %Y}" if when else "date unknown"]
    if commit:
        parts.append(f"commit {commit}")
    return ", ".join(parts)


def can_self_update() -> bool:
    return sys.platform == "win32"
