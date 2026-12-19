"""Downloading model files over HTTPS: resumable, retried, each file checked
against its SHA-256 before it is used.

Files go to `<dest>/<name>.part` first and are renamed when they check out;
an interrupted download carries on from where it stopped (an HTTP range
request). `<dest>/.complete` records that every file checked out, so asking
whether the model is there doesn't re-read gigabytes.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from .fileio import replace

CHUNK = 1 << 20
COMPLETE = ".complete"
Progress = Callable[[int, int], None]  # bytes done, bytes in all

# Errors worth trying again: the connection, not the server saying no.
_TRANSIENT = (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError)


class ChecksumError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8 * CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def is_complete(dest: Path, files: dict[str, tuple[int, str]]) -> bool:
    """Every file there, at its size, and checked (no network, no hashing)."""
    try:
        if json.loads((dest / COMPLETE).read_text()) != {n: s for n, (_, s) in files.items()}:
            return False
        return all((dest / n).stat().st_size == size for n, (size, _) in files.items())
    except (OSError, ValueError):
        return False


def fetch(url: str, dest: Path, size: int, sha256: str, progress: Progress | None = None,
          done_before: int = 0, total: int | None = None, timeout: float = 60) -> None:
    """One file: carry on from a .part if there is one, then check it."""
    part = dest.with_name(dest.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if have > size:
        part.unlink()
        have = 0
    total = total or size
    if have < size:
        headers = {"User-Agent": "BBG"}
        if have:
            headers["Range"] = f"bytes={have}-"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            if have and r.status != 206:  # the server sent the whole file again
                have = 0
            with open(part, "ab" if have else "wb") as f:
                while True:
                    block = r.read(CHUNK)
                    if not block:
                        break
                    f.write(block)
                    have += len(block)
                    if progress:
                        progress(done_before + have, total)
        if have < size:
            raise http.client.IncompleteRead(b"", size - have)
    if part.stat().st_size != size or sha256_file(part) != sha256:
        part.unlink()
        raise ChecksumError(f"{dest.name} didn't download correctly (its checksum is wrong)")
    replace(part, dest)


def fetch_all(url_template: str, files: dict[str, tuple[int, str]], dest: Path,
              progress: Progress | None = None, attempts: int = 6, pause: float = 2.0) -> Path:
    """Every file into `dest` (smallest first), with retries; returns `dest`."""
    dest.mkdir(parents=True, exist_ok=True)
    if is_complete(dest, files):
        return dest
    (dest / COMPLETE).unlink(missing_ok=True)
    total = sum(size for size, _ in files.values())
    done = 0
    for name, (size, sha) in sorted(files.items(), key=lambda kv: kv[1][0]):
        target = dest / name
        if not (target.exists() and target.stat().st_size == size and sha256_file(target) == sha):
            bad_checksums = 0
            for attempt in range(attempts):
                try:
                    fetch(url_template.format(name=name), target, size, sha, progress, done, total)
                    break
                except urllib.error.HTTPError as e:
                    if e.code < 500 or attempt == attempts - 1:
                        raise
                except ChecksumError:
                    bad_checksums += 1
                    if bad_checksums > 1:
                        raise
                except _TRANSIENT as e:
                    if attempt == attempts - 1:
                        raise
                    print(f"BBG: download of {name} interrupted ({e}); carrying on", file=sys.stderr)
                time.sleep(pause * (attempt + 1))
        done += size
        if progress:
            progress(done, total)
    (dest / COMPLETE).write_text(json.dumps({n: s for n, (_, s) in files.items()}, indent=1))
    return dest
