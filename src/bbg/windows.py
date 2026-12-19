"""Windows integration: Start menu and Desktop shortcuts, and the Apps entry.

install.ps1 and uninstall.ps1 run this with BBG's own Python:

    python -m bbg.windows install --home DIR [--no-desktop]
    python -m bbg.windows uninstall
    python -m bbg.windows status        # what is installed, as JSON (tests)

The shortcuts start BBG with pythonw.exe, so no console window opens. They
carry BBG's AppUserModelID, the one the app also sets for itself
(`bbg.gui.app`): without it the window would belong to Python's own taskbar
group, apart from a pinned shortcut. The Apps entry ("Installed apps" in
Settings) points at uninstall.ps1. Right-clicking a video offers "Remove
background with BBG" (under "Show more options" on Windows 11), and so
does right-clicking a photo. All of it
is per-user, so no administrator rights are needed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

APP_ID = "ParadoxTurnedSolution.BBG"
SHORTCUT = "BBG.lnk"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\BBG"
VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm")
PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".heic")
OPEN_EXTS = VIDEO_EXTS + PHOTO_EXTS  # right-click > Remove background with BBG
VERB_TEXT = "Remove background with BBG"


def verb_key(ext: str) -> str:
    """The right-click entry for one kind of video (whatever app plays it)."""
    return rf"Software\Classes\SystemFileAssociations\{ext}\shell\BBG"


def _refresh_shell() -> None:
    try:
        from win32com.shell import shell, shellcon

        shell.SHChangeNotify(shellcon.SHCNE_ASSOCCHANGED, shellcon.SHCNF_IDLIST, None, None)
    except Exception:
        pass


def start_menu_dir() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def desktop_dir() -> Path:
    """The real Desktop, wherever it is (OneDrive often moves it)."""
    from win32com.shell import shell, shellcon

    return Path(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0))


def create_shortcut(path: Path, target: Path, arguments: str, workdir: Path, icon: Path,
                    description: str, app_id: str = APP_ID) -> None:
    import pythoncom
    from win32com.propsys import propsys, pscon
    from win32com.shell import shell

    link = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
                                      shell.IID_IShellLink)
    link.SetPath(str(target))
    link.SetArguments(arguments)
    link.SetWorkingDirectory(str(workdir))
    link.SetIconLocation(str(icon), 0)
    link.SetDescription(description)
    store = link.QueryInterface(propsys.IID_IPropertyStore)
    store.SetValue(pscon.PKEY_AppUserModel_ID, propsys.PROPVARIANTType(app_id))
    store.Commit()
    path.parent.mkdir(parents=True, exist_ok=True)
    link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(path), 0)


def read_shortcut(path: Path) -> dict:
    import pythoncom
    from win32com.propsys import propsys, pscon
    from win32com.shell import shell

    link = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
                                      shell.IID_IShellLink)
    link.QueryInterface(pythoncom.IID_IPersistFile).Load(str(path))
    store = link.QueryInterface(propsys.IID_IPropertyStore)
    return {"target": link.GetPath(shell.SLGP_RAWPATH)[0], "arguments": link.GetArguments(),
            "app_id": store.GetValue(pscon.PKEY_AppUserModel_ID).GetValue()}


def _folder_size_kb(folder: Path) -> int:
    total = 0
    for root, _, files in os.walk(folder):
        for f in files:
            try:
                total += (Path(root) / f).stat().st_size
            except OSError:
                pass
    return total // 1024


def install(home: Path, desktop: bool = True) -> list[str]:
    import winreg

    from . import __version__

    home = home.resolve()
    pythonw = home / ".venv" / "Scripts" / "pythonw.exe"
    icon = home / "windows" / "BBG.ico"
    made = []
    places = [start_menu_dir()] + ([desktop_dir()] if desktop else [])
    for folder in places:
        path = folder / SHORTCUT
        create_shortcut(path, pythonw, "-m bbg", home, icon, "BBG - Background Be Gone")
        made.append(str(path))
    uninstall = f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{home / "windows" / "uninstall.ps1"}"'
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        for name, value in [("DisplayName", "BBG (Background Be Gone)"),
                            ("DisplayVersion", __version__),
                            ("Publisher", "BBG"),
                            ("InstallLocation", str(home)),
                            ("DisplayIcon", str(icon)),
                            ("UninstallString", uninstall),
                            ("QuietUninstallString", uninstall + " -Quiet")]:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, _folder_size_kb(home))
    command = f'"{pythonw}" -m bbg "%1"'
    for ext in OPEN_EXTS:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, verb_key(ext)) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, VERB_TEXT)
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, str(icon))
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, verb_key(ext) + r"\command") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)
    _refresh_shell()
    return made


def uninstall() -> list[str]:
    import winreg

    removed = []
    for folder in (start_menu_dir(), desktop_dir()):
        path = folder / SHORTCUT
        if path.exists():
            path.unlink()
            removed.append(str(path))
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
        removed.append("HKCU\\" + UNINSTALL_KEY)
    except FileNotFoundError:
        pass
    for ext in OPEN_EXTS:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, verb_key(ext) + r"\command")
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, verb_key(ext))
            removed.append("HKCU\\" + verb_key(ext))
        except FileNotFoundError:
            pass
    _refresh_shell()
    return removed


def status() -> dict:
    import winreg

    out = {"shortcuts": {}, "uninstall_entry": None, "context_menu": {}}
    for folder in (start_menu_dir(), desktop_dir()):
        path = folder / SHORTCUT
        if path.exists():
            out["shortcuts"][str(path)] = read_shortcut(path)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            out["uninstall_entry"] = {name: winreg.QueryValueEx(key, name)[0]
                                      for name in ("DisplayName", "InstallLocation", "UninstallString")}
    except FileNotFoundError:
        pass
    for ext in OPEN_EXTS:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, verb_key(ext) + r"\command") as key:
                out["context_menu"][ext] = winreg.QueryValueEx(key, "")[0]
        except FileNotFoundError:
            pass
    return out


def main(argv: list[str] | None = None) -> int:
    if sys.platform != "win32":
        print("bbg.windows only runs on Windows", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(prog="python -m bbg.windows")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("install")
    s.add_argument("--home", required=True, type=Path)
    s.add_argument("--no-desktop", action="store_true")
    sub.add_parser("uninstall")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "install":
        for path in install(a.home, desktop=not a.no_desktop):
            print(path)
    elif a.cmd == "uninstall":
        for path in uninstall():
            print(path)
    else:
        print(json.dumps(status(), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
