"""Start the GUI: `bbg [video-or-project] [--backend synthetic]`.

Opened from BBG.app (macOS) or the Start menu (Windows, through pythonw)
there is no console: output goes to a log file (BBG_LOG, or `log_path()`),
and anything the user needs to know is shown in a dialog.
"""

from __future__ import annotations

import argparse
import faulthandler
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

ICON = Path(__file__).resolve().parent / "resources" / "bbg.png"

_ALERT = """on run argv
  display alert (item 1 of argv) message (item 2 of argv) as critical buttons {"OK"} default button "OK"
end run"""


def log_path() -> str:
    if os.environ.get("BBG_LOG"):
        return os.environ["BBG_LOG"]
    if sys.platform == "darwin":
        return str(Path.home() / "Library" / "Logs" / "BBG" / "bbg.log")
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return str(Path(base) / "BBG" / "Logs" / "bbg.log")
    return str(Path.home() / ".local" / "state" / "bbg" / "bbg.log")


def setup_logging() -> None:
    """With no console (pythonw on Windows, or BBG.app's launcher), send output to the log.

    pythonw starts Python with no stdout or stderr at all, and anything that
    then prints (a download's progress bar, a traceback) would crash.
    """
    headless = sys.stdout is None or sys.stderr is None
    if headless and not os.environ.get("BBG_LOG"):
        path = Path(log_path())
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > 5_000_000:
            path.replace(path.with_suffix(".log.old"))
        log = open(path, "a", encoding="utf-8", buffering=1)
        log.write(f"\n=== BBG started {time.ctime()}\n")
        sys.stdout = sys.stderr = log
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass
    faulthandler.enable(file=sys.stderr)


def startup_alert(message: str) -> None:
    """Tell the user BBG couldn't start, when Qt itself may be what's broken."""
    print(f"BBG couldn't start: {message}", file=sys.stderr)
    if sys.platform == "darwin":
        subprocess.run(["/usr/bin/osascript", "-", "BBG couldn't start", message],
                       input=_ALERT, text=True, capture_output=True)
    elif sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "BBG couldn't start", 0x10)  # MB_ICONERROR


def install_excepthook() -> None:
    """Unexpected errors: full details to the log, a short message on screen."""
    from PySide6.QtWidgets import QMessageBox

    showing = False

    def hook(exc_type, exc, tb):
        nonlocal showing
        traceback.print_exception(exc_type, exc, tb)
        sys.stderr.flush()
        if showing or issubclass(exc_type, KeyboardInterrupt):
            return
        showing = True
        try:
            QMessageBox.critical(
                None, "BBG",
                f"Something went wrong:\n{exc}\n\n"
                "BBG may carry on working. If it doesn't, quit BBG and open it again.\n\n"
                f"Details are in {log_path()}")
        finally:
            showing = False

    sys.excepthook = hook


def make_application(qt_args: list[str]):
    """The QApplication, which also takes videos opened from Finder.

    On macOS a video dropped on BBG's Dock icon, or opened with Open With →
    BBG, arrives as a file-open event rather than on the command line, and
    can arrive before the window exists: it is queued until `deliver_to`.
    """
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication

    class Application(QApplication):
        def __init__(self, args):
            super().__init__(args)
            self._pending: list[str] = []
            self._target = None

        def event(self, e):
            if e.type() == QEvent.FileOpen:
                path = e.file() or e.url().toLocalFile()
                if path:
                    if self._target is None:
                        self._pending.append(path)
                    else:
                        self._target(path)
                return True
            return super().event(e)

        def deliver_to(self, target) -> None:
            self._target = target
            pending, self._pending = self._pending, []
            for path in pending[-1:]:  # one video at a time: the last one wins
                target(path)

    return Application([sys.argv[0], *qt_args])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bbg")
    ap.add_argument("path", nargs="?", help="a video, or a .bbg project folder")
    ap.add_argument("--backend", choices=["sam3", "sam3-mlx", "sam3-torch", "synthetic"],
                    help="override the project's backend (synthetic: no model, for trying the UI)")
    a, qt_args = ap.parse_known_args(argv)

    # With no console, the log is the only record: write it promptly, and
    # include a traceback even if Python itself crashes.
    setup_logging()
    if sys.platform == "win32":
        # Its own taskbar button and icon, rather than grouping under Python's.
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ParadoxTurnedSolution.BBG")
        except Exception:
            pass

    try:
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QIcon

        from .main_window import MainWindow
    except Exception as e:
        traceback.print_exc()
        startup_alert(f"Part of BBG is missing or broken ({e}). Install BBG again: follow "
                      f"the Install steps in BBG's instructions.\n\nDetails are in {log_path()}")
        return 1

    app = make_application(qt_args)
    app.setApplicationName("BBG")
    app.setApplicationDisplayName("BBG")
    if ICON.exists():
        app.setWindowIcon(QIcon(str(ICON)))  # also the Dock icon on macOS
    install_excepthook()
    win = MainWindow(backend=a.backend)
    win.show()
    if a.path:
        # A video dropped on the shortcut (Windows), or named on the command line.
        QTimer.singleShot(0, lambda: win.open_path(str(Path(a.path).resolve())))
    QTimer.singleShot(0, lambda: app.deliver_to(win.open_path))
    QTimer.singleShot(5000, win.check_updates)  # at most once a day, quietly
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
