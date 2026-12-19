"""Update checks (bbg.update) and the window's quiet daily check."""

import os
import time
from datetime import datetime, timezone

import pytest

from bbg import update

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _latest(sha="abcdef1234", when="2026-12-20T12:00:00Z"):
    return update.Latest(sha, update._parse(when), "Make BBG better")


def test_newer():
    assert update.newer({"commit": "abcdef1"}, _latest()) is False  # same commit (short id)
    assert update.newer({"commit": "1234567"}, _latest()) is True
    # The downloaded ZIP doesn't know its commit: compare with when it was installed.
    assert update.newer({"installed": "2026-12-21T09:00:00Z"}, _latest()) is False
    assert update.newer({"installed": "2026-12-19T09:00:00Z"}, _latest()) is True
    assert update.newer({}, _latest()) is None
    assert update.newer({"commit": "1234567"}, None) is None  # offline, or a private page
    assert update._parse("2026-12-20T12:00:00Z") == datetime(2026, 12, 20, 12, tzinfo=timezone.utc)


def test_describe_copy():
    assert update.describe_copy({"commit": "abcdef123", "built": "2026-12-19T10:00:00Z"}) == \
        "built 19 Dec 2026, commit abcdef1"
    assert update.describe_copy({"installed": "2026-12-18T10:00:00Z"}) == "installed 18 Dec 2026"


def test_latest_without_network(monkeypatch):
    def refuse(*a, **k):
        raise OSError("no network")

    monkeypatch.setattr(update.urllib.request, "urlopen", refuse)
    assert update.latest() is None


def test_quiet_daily_check(monkeypatch, tmp_path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from bbg.gui.main_window import MainWindow
    from bbg.gui.simple import settings

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(update, "latest", lambda timeout=6.0: _latest())
    monkeypatch.setattr(update, "build_info", lambda: {"installed": "2026-12-01T00:00:00Z"})
    settings().remove("update/last_check")
    win = MainWindow(backend="synthetic")
    win.check_updates()
    t0 = time.monotonic()
    while win.a_update.text() == "Check for updates…" and time.monotonic() - t0 < 10:
        app.processEvents()
        time.sleep(0.02)
    assert win.a_update.text() == "Update BBG (a new version is out)…"
    # Once a day at most.
    called = []
    monkeypatch.setattr(update, "latest", lambda timeout=6.0: called.append(1))
    win.check_updates()
    time.sleep(0.2)
    assert called == []
    win.close()
