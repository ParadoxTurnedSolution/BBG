"""How long a job will take, from speeds measured on this computer.

After each tracking run and each save, BBG remembers how long it took (per
frame and object, and per frame and megapixel); the next estimate uses that.
Until something has been measured there is no tracking estimate: speeds
differ too much between a graphics card and a processor to guess.
"""

from __future__ import annotations

from ..tracking import plan
from .simple import settings

SAVE_DEFAULT = 0.02  # seconds per frame per megapixel: a guess until measured


def _get(key: str) -> float | None:
    try:
        v = float(settings().value(key) or 0)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def _blend(key: str, value: float) -> None:
    old = _get(key)
    settings().setValue(key, value if old is None else 0.5 * old + 0.5 * value)


def track_key(backend: str, device: str) -> str:
    return f"speed/track/{backend}/{device}"


def remember_tracking(backend: str, device: str, frames: int, seconds: float, objects: int) -> None:
    if frames >= 5 and seconds > 0:
        _blend(track_key(backend, device), seconds / frames / max(1, objects))


def remember_saving(frames: int, seconds: float, width: int, height: int) -> None:
    if frames >= 5 and seconds > 0:
        _blend("speed/save", seconds / frames / max(0.01, width * height / 1e6))


def estimate(project, backend: str, device: str) -> tuple[float | None, int]:
    """(seconds, frames to track) for Remove background: tracking whatever
    isn't yet, then saving the part used. Seconds is None while this
    computer's tracking speed is unknown and there is tracking to do."""
    jobs = plan(project)
    to_track = sum(j.n_frames for j in jobs)
    work = sum(j.n_frames * max(1, len(j.objects)) for j in jobs)
    first, last = project.frame_range()
    mp = project.info.width * project.info.height / 1e6
    save = (last - first + 1) * mp * (_get("speed/save") or SAVE_DEFAULT)
    if not jobs:
        return save, 0
    per = _get(track_key(backend, device))
    return (None if per is None else work * per + save), to_track


def describe(seconds: float | None) -> str:
    if seconds is None:
        return ""
    if seconds < 60:
        return "under a minute"
    minutes = seconds / 60
    if minutes < 90:
        return f"about {round(minutes)} minute{'s' if round(minutes) != 1 else ''}"
    h, m = divmod(round(minutes), 60)
    return f"about {h} hour{'s' if h != 1 else ''}" + (f" {m} minutes" if m else "")
