#!/bin/bash
# BBG installer for Apple Silicon Macs.
#
# Run it from Terminal (the README says how), straight from the download:
#     bash ~/Downloads/BBG-main/install.sh
#
# It checks the Mac, installs Python from python.org if no suitable Python
# is there (asking for the Mac's password), moves BBG to ~/BBG (moving any
# older copy aside), makes BBG its own Python environment inside that
# folder (.venv, so nothing is
# installed system-wide), installs BBG into it, builds BBG.app (which starts
# BBG with no Terminal window), offers to download the SAM 3.1 model, and
# opens BBG. Installing and updating are the same command, and running it
# again from ~/BBG is safe.
#
# For testing elsewhere: BBG_SKIP_MAC_CHECK=1 skips the Mac checks,
# BBG_SKIP_MODEL=1 skips the model download, BBG_EXTRAS overrides "[sam3,gui]",
# BBG_OSASCRIPT overrides osascript (tests), BBG_HOME sets where BBG goes
# (default ~/BBG on a Mac; off when skipping checks), BBG_APP_DIR where BBG.app goes (default /Applications, or ~/Applications if
# that isn't writable; off when skipping checks), BBG_NO_OPEN=1 doesn't open
# BBG at the end (the app's own self-repair uses it).

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$HERE"

bold() { printf '\n\033[1m%s\033[0m\n' "$*"; }
ok() { printf '  \033[32m✓\033[0m %s\n' "$*"; }
warn() { printf '  \033[33m!\033[0m %s\n' "$*"; }
fail() {
  printf '\n\033[31m✗ %s\033[0m\n' "$1"
  shift
  for line in "$@"; do printf '  %s\n' "$line"; done
  printf '\n'
  exit 1
}
trap 'printf "\n\033[31m✗ Something went wrong (see the messages above).\033[0m\n  Check the internet connection and run the same command again.\n  If it fails again, send the messages above to whoever looks after BBG.\n\n"' ERR

MAC_CHECK=1
[ "${BBG_SKIP_MAC_CHECK:-}" = "1" ] && MAC_CHECK=0
EXTRAS="${BBG_EXTRAS:-[sam3,gui]}"

# -- 1. This Mac ---------------------------------------------------------------

bold "1/4  Checking this Mac"
if [ "$MAC_CHECK" = "1" ]; then
  [ "$(uname -s)" = "Darwin" ] || fail "This isn't a Mac." "BBG runs on Apple Silicon Macs only."
  # hw.optional.arm64 is 1 on Apple Silicon even when Terminal runs under Rosetta.
  [ "$(sysctl -in hw.optional.arm64 2>/dev/null || echo 0)" = "1" ] ||
    fail "This Mac doesn't have an Apple chip (M1 or later)." \
      "BBG needs Apple's MLX, which only runs on Apple Silicon. Intel Macs can't run it."
  if [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || echo 0)" = "1" ]; then
    fail "Terminal is running under Rosetta." \
      "Quit Terminal. In Finder, go to Applications → Utilities, select Terminal," \
      "press ⌘I and untick \"Open using Rosetta\". Then open Terminal and run this again."
  fi
  macos="$(sw_vers -productVersion)"
  if [ "${macos%%.*}" -lt 14 ]; then
    fail "macOS $macos is too old: BBG needs macOS 14 (Sonoma) or later." \
      "Update it in Apple menu → System Settings → General → Software Update."
  fi
  ok "Apple Silicon, macOS $macos"
  mem_gb=$(($(sysctl -n hw.memsize) / 1073741824))
  if [ "$mem_gb" -lt 16 ]; then
    warn "This Mac has ${mem_gb} GB of memory. BBG is designed for 16 GB or more: it may be slow."
  else
    ok "${mem_gb} GB of memory"
  fi
fi

# -- 2. Python ------------------------------------------------------------------

bold "2/4  Python (BBG installs it if it isn't there)"
want_arm=1
[ "$MAC_CHECK" = "0" ] && want_arm=0
python_ok() {
  "$1" -c "import sys, platform
ok = sys.version_info >= (3, 11) and ($want_arm == 0 or platform.machine() == 'arm64')
sys.exit(0 if ok else 1)" 2>/dev/null
}
find_python() {
  PY=""
  for name in python3.14 python3.13 python3.12 python3.11 python3; do
    for candidate in "$(command -v "$name" 2>/dev/null || true)" \
      /Library/Frameworks/Python.framework/Versions/3.1[1-9]/bin/"$name" \
      /opt/homebrew/bin/"$name"; do
      # /usr/bin/python3 is Apple's old 3.9 (or a stub that pops up an install
      # dialog): never use it.
      [ -n "$candidate" ] && [ -x "$candidate" ] && [ "$candidate" != "/usr/bin/python3" ] || continue
      if python_ok "$candidate"; then
        PY="$candidate"
        return 0
      fi
    done
  done
  return 1
}

# Python from python.org: the official installer, checked to be signed by
# the Python Software Foundation before it runs. Installing it needs an
# administrator's password, which macOS asks for in its usual window.
# (Checked 2026-12-19: this file exists, about 75 MB, signed by PSF_SIGNER,
# and every library BBG needs has a ready-made Apple Silicon wheel for it.)
PY_VERSION="3.14.11"
PY_PKG_URL="https://www.python.org/ftp/python/$PY_VERSION/python-$PY_VERSION-macos11.pkg"
PSF_SIGNER="Developer ID Installer: Python Software Foundation (BMM5U3QVKW)"
install_python() {
  local dir pkg
  dir="$(mktemp -d)"
  pkg="$dir/python-$PY_VERSION.pkg"
  echo "  Python isn't installed, so BBG is installing it: downloading Python $PY_VERSION from python.org (75 MB)…"
  curl -fL --progress-bar --retry 3 -o "$pkg" "$PY_PKG_URL" ||
    fail "Python couldn't be downloaded." "Check the internet connection and run the same command again."
  local sig
  if ! sig="$(pkgutil --check-signature "$pkg" 2>&1)" || [[ "$sig" != *"$PSF_SIGNER"* ]]; then
    rm -rf "$dir"
    fail "The Python download isn't signed by the Python Software Foundation, so BBG won't install it." \
      "Run the same command again. If this happens again, tell whoever looks after BBG."
  fi
  echo "  Installing Python. Your Mac asks for your password (the one you log in with)."
  if ! "${BBG_OSASCRIPT:-/usr/bin/osascript}" - "$pkg" >/dev/null 2>&1 <<'OSA'
on run argv
  do shell script "/usr/sbin/installer -pkg " & quoted form of (item 1 of argv) & " -target /" with prompt "BBG needs to install Python, which it runs on." with administrator privileges
end run
OSA
  then
    rm -rf "$dir"
    fail "Python wasn't installed." \
      "Run the same command again, and type your Mac password when asked." \
      "If your account isn't an administrator, ask someone who is to type theirs."
  fi
  rm -rf "$dir"
}

if ! find_python; then
  if [ "$MAC_CHECK" = "1" ]; then
    install_python
    find_python || fail "Python was installed, but BBG can't find it." \
      "Close this Terminal window, open a new one, and run the same command again."
  else
    fail "Python 3.11 or newer isn't installed."
  fi
fi
ok "$("$PY" --version) at $PY"

# -- Into place -----------------------------------------------------------------
# BBG lives in ~/BBG. Run from anywhere else (the unzipped download), this
# script moves its folder there; if an older BBG is there, that is moved
# aside first, so installing and updating are the same command.

TARGET="${BBG_HOME:-}"
[ -z "$TARGET" ] && [ "$MAC_CHECK" = "1" ] && TARGET="$HOME/BBG"
if [ -n "$TARGET" ] && [ "$HERE" != "$TARGET" ]; then
  bold "Moving BBG to $TARGET"
  if [ -e "$TARGET" ]; then
    if [ -f "$TARGET/install.sh" ] && [ -d "$TARGET/src/bbg" ]; then
      OLD="$TARGET-old-$(date +%Y%m%d-%H%M%S)"
      mv "$TARGET" "$OLD"
      ok "Your previous BBG was moved to $OLD (drag it to the Trash once this works)"
    else
      fail "There is already a folder called $(basename "$TARGET") in your home folder, and it isn't BBG." \
        "Rename or move that folder, then run this again:" \
        "    bash \"$HERE/install.sh\""
    fi
  fi
  mv "$HERE" "$TARGET"
  cd "$TARGET"
  HERE="$(pwd -P)"
  ok "BBG is now in $HERE"
fi

# -- 3. BBG ---------------------------------------------------------------------

bold "3/4  Installing BBG and its libraries (a few minutes, about 1 GB)"
# An environment only works where it was made: .venv/.bbg-home records where.
if [ -d .venv ] && { [ "$(cat .venv/.bbg-home 2>/dev/null)" != "$HERE" ] ||
  ! .venv/bin/python -c "import sys" 2>/dev/null; }; then
  warn "BBG's folder moved, or Python changed, since the last install: making a fresh environment"
  rm -rf .venv
fi
[ -x .venv/bin/python ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade --quiet pip
.venv/bin/python -m pip install --upgrade -e ".$EXTRAS"
echo "$HERE" >.venv/.bbg-home
# When this copy was installed, for Help > Check for updates.
.venv/bin/python - <<'PY'
import json, pathlib, time
p = pathlib.Path("src/bbg/build_info.json")
try:
    info = json.loads(p.read_text())
except Exception:
    info = {}
info["installed"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
p.write_text(json.dumps(info, indent=1))
PY
if [ "$MAC_CHECK" = "1" ]; then
  # Files from a downloaded ZIP are "quarantined" by macOS. This folder is now trusted.
  xattr -dr com.apple.quarantine "$HERE" 2>/dev/null || true
fi
ok "BBG $(.venv/bin/python -c 'import bbg; print(bbg.__version__)') installed in $HERE/.venv"

# The app people open: in /Applications if this account may write there
# (admin accounts can, without a password), else in ~/Applications.
APP_DIR="${BBG_APP_DIR:-}"
if [ -z "$APP_DIR" ] && [ "$MAC_CHECK" = "1" ]; then
  if [ -w /Applications ]; then APP_DIR=/Applications; else APP_DIR="$HOME/Applications"; fi
fi
APP=""
if [ -n "$APP_DIR" ]; then
  APP="$(bash "$HERE/macos/make-app.sh" "$HERE" "$APP_DIR")"
  ok "BBG app made: $APP"
fi

# -- 4. The model -----------------------------------------------------------------

bold "4/4  The SAM 3.1 model"
if [ "${BBG_SKIP_MODEL:-}" = "1" ]; then
  warn "Skipped (BBG_SKIP_MODEL=1)"
elif .venv/bin/python -c "from bbg.backends.sam3_mlx import model_cached; import sys; sys.exit(0 if model_cached() else 1)" 2>/dev/null; then
  ok "Already downloaded"
else
  echo "  BBG needs Meta's SAM 3.1 model (about 1.8 GB, downloaded once)."
  .venv/bin/bbg-cli download-model ||
    warn "The model wasn't downloaded. BBG will offer to download it when it starts."
fi

trap - ERR
bold "Done: BBG is installed."
if [ -n "$APP" ] && [ "${BBG_NO_OPEN:-}" != "1" ]; then
  echo "  BBG is opening now. You can close this Terminal window: BBG doesn't need it."
  echo "  From now on, open BBG like any other app: press ⌘ Space, type BBG, press Return."
  open "$APP" 2>/dev/null || true
elif [ -n "$APP" ]; then
  echo "  Open BBG like any other app: $APP"
fi
echo
