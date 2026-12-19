"""Windows integration (shortcuts, the Settings > Apps entry) and running
without a console. The shortcut tests only run on Windows (the CI job)."""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


@windows_only
def test_shortcut_roundtrip(tmp_path):
    from bbg import windows

    target = Path(sys.executable).with_name("pythonw.exe")
    link = tmp_path / "BBG.lnk"
    windows.create_shortcut(link, target, "-m bbg", tmp_path, ROOT / "windows" / "BBG.ico", "BBG")
    info = windows.read_shortcut(link)
    assert info["app_id"] == windows.APP_ID
    assert info["arguments"] == "-m bbg"
    assert info["target"].lower() == str(target).lower()


@windows_only
def test_install_and_uninstall(tmp_path, monkeypatch):
    from bbg import windows

    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setattr(windows, "desktop_dir", lambda: tmp_path / "desktop")
    home = tmp_path / "BBG"
    (home / "windows").mkdir(parents=True)
    shutil.copy(ROOT / "windows" / "BBG.ico", home / "windows")
    made = windows.install(home)
    assert len(made) == 2 and all(Path(p).exists() for p in made)
    st = windows.status()
    assert len(st["shortcuts"]) == 2
    assert all(s["app_id"] == windows.APP_ID for s in st["shortcuts"].values())
    assert st["uninstall_entry"]["InstallLocation"] == str(home.resolve())
    assert "uninstall.ps1" in st["uninstall_entry"]["UninstallString"]
    # Right-click a video: "Remove background with BBG" opens it in BBG.
    assert sorted(st["context_menu"]) == sorted(windows.OPEN_EXTS) and ".jpg" in st["context_menu"]
    cmd = st["context_menu"][".mp4"]
    assert "pythonw.exe" in cmd and cmd.endswith('-m bbg "%1"')
    windows.uninstall()
    st = windows.status()
    assert st["shortcuts"] == {} and st["uninstall_entry"] is None and st["context_menu"] == {}


def test_logging_without_a_console(tmp_path, monkeypatch):
    """pythonw starts Python with no stdout or stderr: output must go to the log."""
    import faulthandler

    from bbg.gui import app

    log = tmp_path / "Logs" / "bbg.log"
    monkeypatch.delenv("BBG_LOG", raising=False)
    monkeypatch.setattr(app, "log_path", lambda: str(log))
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    try:
        app.setup_logging()
        print("hello from a console-less BBG")
        sys.stderr.write("and its errors\n")
        sys.stdout.flush()
    finally:
        out = sys.stdout
        faulthandler.enable(file=sys.__stderr__)
    out.close()
    text = log.read_text(encoding="utf-8")
    assert "=== BBG started" in text and "hello from a console-less BBG" in text and "and its errors" in text


def test_log_path_per_platform(monkeypatch):
    from bbg.gui import app

    monkeypatch.setenv("BBG_LOG", "/x/y.log")
    assert app.log_path() == "/x/y.log"
    monkeypatch.delenv("BBG_LOG")
    path = app.log_path()
    expected = {"darwin": "Library", "win32": "BBG"}.get(sys.platform, ".local")
    assert expected in path and path.endswith("bbg.log")
