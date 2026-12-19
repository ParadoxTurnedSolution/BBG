# BBG — Background Be Gone

BBG removes the background from a video on your Mac or Windows PC. Type what
you want to keep ("dog", "person"), or click on it. BBG follows it through
the whole clip. You fix any moment it got wrong, and save the result with the
background gone or replaced. Everything happens on your computer; nothing is
uploaded.

![BBG's window](docs/screenshot.png)

> **Early version.** BBG hasn't been tried on a real Mac or Windows PC yet:
> it was built and tested on other computers (the Windows installer is tested
> automatically on GitHub's Windows machines). If anything below doesn't go
> as described, write down what the screen says (or take a screenshot).

---

## Contents

1. Install on a Mac: [what you need](#mac-what-you-need), [four steps](#install-on-a-mac-about-15-minutes), [start BBG](#start-bbg-on-a-mac)
2. Install on Windows: [what you need](#windows-what-you-need), [three steps](#install-on-windows-about-20-minutes), [start BBG](#start-bbg-on-windows)
3. [Remove a background](#remove-a-background-step-by-step): step by step
4. Update and uninstall: [Mac](#update-or-uninstall-on-a-mac) · [Windows](#update-or-uninstall-on-windows)
5. If something goes wrong: [Mac](#if-something-goes-wrong-on-a-mac) · [Windows](#if-something-goes-wrong-on-windows) · [either](#if-something-goes-wrong-on-either)
6. [Technical details](#technical-details) (for developers)

---

## Mac: what you need

Check these first: Apple menu (top-left corner of the screen) → **About This Mac**.

| You need | Where to look in About This Mac | |
|---|---|---|
| An **Apple chip**: M1, M2, M3, M4, M5 or later | **Chip** says "Apple M…" | If it says "Intel", BBG can't run on this Mac |
| **macOS 14** (Sonoma) or newer | **macOS** line | Older? Update it: System Settings → General → Software Update |
| **16 GB** of memory or more | **Memory** | Less works, but slowly |

You also need:
- **4 GB of free disk space.**
- **An internet connection** while installing. After that, BBG works offline.
- **Your GitHub sign-in.** BBG's page is private.

## Install on a Mac (about 15 minutes)

### Step 1 — Install Python

BBG is written in Python, so the Mac needs a recent copy of it.

1. Go to **[python.org/downloads](https://www.python.org/downloads/)**.
2. Click the big yellow **Download Python 3.…** button.
3. Open the file it downloads (it's in your **Downloads** folder, called something like `python-3.14.0-macos11.pkg`).
4. Click **Continue**, **Continue**, **Agree**, **Install**. Type your Mac password if it asks, then **Close**.

A Finder window called "Python 3.…" may open at the end. You can close it.

> Already have Python? The installer in step 3 checks it and tells you if it's not new enough.

### Step 2 — Download BBG

1. Go to **[github.com/ParadoxTurnedSolution/BBG](https://github.com/ParadoxTurnedSolution/BBG)** and sign in if GitHub asks.
2. Click the green **<> Code** button, then **Download ZIP**.
3. Look in your **Downloads** folder:
   - If there is a folder called **`BBG-main`**: good, go to step 3.
   - If there is a file called **`BBG-main.zip`**: double-click it, and the `BBG-main` folder appears next to it.

Don't open or move anything inside the folder.

### Step 3 — Run the installer

1. Open **Terminal**: press **⌘ Space**, type **Terminal**, press **Return**.
   A window with a line of text and a blinking cursor opens.
2. Copy this line. (On GitHub, hover over the box and click the copy icon on its right.)

   ```bash
   bash ~/Downloads/BBG-main/install.sh
   ```

3. Click in the Terminal window, paste with **⌘ V**, and press **Return**.

The installer checks your Mac, moves BBG into your home folder (as a folder
called **BBG**), and installs what BBG needs. Text scrolls past for 5 to 10
minutes; that's normal. It shows its progress as **1/4** to **4/4**.

**At 4/4 it asks about the model.** BBG uses Meta's **SAM 3.1** model to
recognise objects (about 1.8 GB, downloaded once). It shows Meta's licence
terms. The model may be used freely, but not for military or weapons
purposes. To accept, type **y** and press **Return**, then wait for the
download.

**It's finished when it says `Done: BBG is installed.`** BBG then opens
by itself. **Close the Terminal window**: BBG doesn't need it, and you won't
need Terminal again (except to update BBG).

If it stops with a red **✗** line, read the message under it: it says what
to do. The most common one is "Python 3.11 or newer isn't installed" (do
step 1, then paste the same line again).

> **Why is there a Terminal step at all?** Apps you download have to be
> signed by Apple's developer programme, or macOS refuses to open them. BBG
> isn't signed yet. Installing through Terminal builds BBG on your own Mac,
> which macOS accepts. After this one step, BBG is an ordinary app.

### Step 4 — Put BBG in the Dock (optional)

Open **Finder**, click **Applications** in the sidebar, find **BBG** (the
icon with a person on a checkerboard), and drag it into the **Dock**. From
then on, one click there starts BBG.

## Start BBG on a Mac

Open BBG like any other app. Any of these works:
- **Spotlight:** press **⌘ Space**, type **BBG**, press **Return**.
- **Finder:** open **Applications** and double-click **BBG**.
- **The Dock:** if you put it there ([step 4](#step-4--put-bbg-in-the-dock-optional)).

No Terminal window appears.

- **The first start takes a little longer** while the model loads.
- **If you skipped the model download** during install, BBG asks now. Click **Yes**.
- **macOS may ask** whether BBG may use your Desktop, Documents or Downloads folder. Click **Allow**: BBG needs to read your videos and save its results next to them.
- **If BBG needs your attention,** it says so in an ordinary message window.
- **If a notification says BBG is repairing itself** (after a macOS or Python update, say), wait a few minutes: BBG opens by itself when it's done.

---

## Windows: what you need

Check these first: **Start** → **Settings** → **System** → **About**.

| You need | Where to look | |
|---|---|---|
| **Windows 10 or 11**, 64-bit, with an **Intel or AMD** processor | **System type** says "64-bit operating system, x64-based processor" | "ARM-based processor" (Snapdragon): BBG can't run on this PC yet |
| **16 GB** of memory or more | **Installed RAM** | Less works, but slowly |
| Graphics that speed BBG up: an **NVIDIA** graphics card, or **Intel Arc** graphics | Press **Ctrl + Shift + Esc** (Task Manager) → **Performance** → **GPU** | Anything else works, but **slowly** (minutes for each second of video) |

You also need:
- **12 GB of free disk space.**
- **An internet connection** while installing. After that, BBG works offline.
- **Your GitHub sign-in.** BBG's page is private.
- **A free Hugging Face account** for the model (step 1 explains).

## Install on Windows (about 20 minutes)

There is no separate Python step: the installer installs Python itself if
the PC doesn't have it.

### Windows step 1 — Get access to the model

On Windows, BBG uses Meta's **SAM 3** model. Meta only lets people with a
(free) Hugging Face account who accepted its terms download it. Do this
first, because approval can take a while:

1. Go to **[huggingface.co/join](https://huggingface.co/join)** and make a free account (or sign in).
2. Open **[huggingface.co/facebook/sam3](https://huggingface.co/facebook/sam3)**, read Meta's terms and accept them. The page says when you have access.
3. Make an access token: **[huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)** → **Create new token** → choose **Read** → **Create token** → **Copy**. Keep it handy (paste it into Notepad): the installer asks for it.

### Windows step 2 — Download BBG

1. Go to **[github.com/ParadoxTurnedSolution/BBG](https://github.com/ParadoxTurnedSolution/BBG)** and sign in if GitHub asks.
2. Click the green **<> Code** button, then **Download ZIP**.
3. **Leave the file as it is**: `BBG-main.zip` in your **Downloads** folder. Don't open or unzip it; the installer does that.

### Windows step 3 — Run the installer

1. Open **PowerShell**: click **Start**, type **PowerShell**, and press **Enter**.
   A window with a line of text and a blinking cursor opens.
2. Copy this line. (On GitHub, hover over the box and click the copy icon on its right.)

<!-- install-windows: the CI tests run this exact line -->
```powershell
$z = Get-ChildItem "$((New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path)\BBG-main*.zip" | Sort-Object LastWriteTime | Select-Object -Last 1; if (-not $z) { Write-Host 'BBG-main.zip is not in your Downloads folder: do step 2 again.' -ForegroundColor Red } else { $t = "$env:TEMP\BBG-setup"; Remove-Item $t -Recurse -Force -ErrorAction SilentlyContinue; Expand-Archive $z.FullName $t; powershell -NoProfile -ExecutionPolicy Bypass -File "$t\BBG-main\install.ps1" }
```

3. Click in the PowerShell window, paste with **right-click** (or **Ctrl + V**), and press **Enter**.

The installer checks your PC, installs Python if needed (if Windows asks
whether to allow it, click **Yes**), copies BBG into place, and installs what
BBG needs, including the version of PyTorch that suits your graphics. Text
scrolls past for 10 to 20 minutes; that's normal. It shows its progress as
**1/5** to **5/5**.

**At 5/5 it asks about the model.** It shows Meta's licence terms. The model
may be used freely, but not for military or weapons purposes. To accept, type
**y** and press **Enter**. If it then asks for a token, paste the one from
step 1 with **right-click** and press **Enter**. The token doesn't show as
you paste it; that's normal. Then wait for the download (about 3.4 GB).

**It's finished when it says `Done: BBG is installed.`** BBG then opens by
itself. **Close the PowerShell window**: BBG doesn't need it, and you won't
need PowerShell again (except to update BBG).

If it stops with a red **X** line, read the message under it: it says what
to do.

> **Why PowerShell?** Windows warns about programs from the internet that
> aren't signed by a registered publisher, and BBG isn't signed yet. The
> PowerShell line installs BBG without those warnings. After this one step,
> BBG is an ordinary app.

## Start BBG on Windows

Open BBG like any other app:
- **Start menu:** click **Start**, type **BBG**, press **Enter**.
- **Desktop:** double-click the **BBG** icon.
- **Taskbar:** to keep it there, open BBG, then right-click its icon on the taskbar and choose **Pin to taskbar**.

No console window appears.

- **The first start takes a little longer** while the model loads.
- **If you skipped the model download** during install, BBG asks now: click **Yes**, and paste your Hugging Face token (step 1) if it asks.
- **If BBG needs your attention,** it says so in an ordinary message window.

---

## Remove a background, step by step

On a Mac, **⌥ Option-click** below means hold the Option (⌥) key while
clicking. On Windows it means **Alt-click**.

1. **Open your video.** Click **Open video…** at the top left and choose the clip.
   - BBG makes a folder next to the video, named after it (e.g. `holiday.bbg`), where it keeps its work.
   - If you open the same video later, BBG asks whether to continue where you left off.

2. **Tell BBG what to keep.** Either:
   - **Type it.** In the **Find** box on the right, type a short word or two ("dog", "person", "red car") and press **Return** (Enter). Everything that matches gets a coloured outline and appears in the **Objects** list.
   - **Click it.** Click on the thing in the picture. Click again on parts it missed. **⌥ Option-click** (Alt-click) on parts it shouldn't have included.
   - **Draw round it.** Press and drag a box around it.

   To start a *second* object by clicking, press **+ New** first. Otherwise your click adds to the object that's selected in the list.

3. **Press ▶ Track** (top). BBG follows every object through the whole clip. A bar at the bottom shows the progress and the time left. You can keep watching; **Cancel** stops it.

4. **Check the result.** Use the controls under the picture:

   | Control | What it does |
   |---|---|
   | **◀ ▶** (or the ← → keys) | Step one frame back or forward |
   | **▶ Play** (or Space) | Play the clip |
   | **⚑◀ ▶⚑** | Jump to the moments BBG marked as doubtful (red marks on the timeline) |
   | The **timeline** | One coloured bar per object, showing where it is in the clip. Click anywhere on it to jump there |

5. **Fix any mistakes.** Go to a frame where an outline is wrong. Select the object in the list, then click on the parts it missed (⌥ Option-click or Alt-click for parts it shouldn't have). Press **▶ Track** again. Only the part of the clip near your fix is redone.
   - **Undo fix** removes your correction on the current frame.
   - If an object shows up twice in the list (e.g. "dog 1" and "dog 2" for the same dog), select one, click **Merge into…** and choose the other. Then Track again.

6. **Choose what stays.** The tick box next to each object decides whether it stays in the final video. Untick anything you want removed with the background.

7. **Choose the background** (right-hand side). The **Result** view shows how it will look.

   | Background | Result |
   |---|---|
   | **Transparent** | No background at all, for putting the clip over something else in an editing app |
   | **Colour** | A plain colour (click **Choose…**). Green is the default |
   | **Image** | A picture of your choice (click **Choose…**) |
   | **Blur** | The original background, blurred |
   | **Video** | Another video (click **Choose…**) |

   **Edges:** *Grow / shrink* moves the outline outwards or inwards. *Feather* softens it. *Smoothing* calms flickering edges.

8. **Save the result.** Click **Export…**, choose a format, and click **OK**. The new video is saved next to the original unless you choose somewhere else.

   | If you want to… | Choose |
   |---|---|
   | Edit it further in Final Cut, Premiere, DaVinci Resolve or iMovie | **ProRes 4444 with alpha** (big files, keeps transparency) |
   | Use it in Apple apps (Keynote, Final Cut, Motion) with smaller files (Mac only) | **HEVC with alpha** |
   | Post or send it, with the new background | **H.264** (plays everywhere) or **HEVC** (smaller). Pick a background other than *Transparent* first |
   | Put it on a website | **VP9 with alpha (.webm)** |
   | Get every frame as a picture | **PNG sequence** |
   | Get the black-and-white cut-out shape only | **Matte only** |

BBG saves its work as you go. The `.bbg` folder next to your video can be
deleted once you're happy with the export; it can be large.

---

## Update or uninstall on a Mac

**To update**, do the same as installing:

1. Download BBG again ([step 2](#step-2--download-bbg)), so that a fresh `BBG-main` folder is in Downloads.
2. In Terminal, paste the same line as before and press **Return**:

   ```bash
   bash ~/Downloads/BBG-main/install.sh
   ```

3. When it says **Done**, there is a folder called **BBG-old-** followed by a
   date in your home folder: that's the previous version. Once the new one
   works, drag it to the Trash.

The model isn't downloaded again, and your projects (the `.bbg` folders next
to your videos) are untouched. The BBG app in Applications is replaced with
the new version, so Spotlight and the Dock open the new one.

**To uninstall:**

1. Quit BBG. Drag **BBG** from **Applications** to the Trash (and out of the Dock, if it's there).
2. Drag the **BBG** folder (in your home folder) to the Trash, and any **BBG-old-…** folders.
3. To free the model's 1.8 GB too, paste this into Terminal and press **Return**:

   ```bash
   rm -rf ~/.cache/huggingface/hub/models--mlx-community--sam3.1-bf16
   ```

4. Delete any `.bbg` folders next to your videos. BBG's log is in your home folder's Library → Logs → BBG; that can go too.

## Update or uninstall on Windows

**To update**, do the same as installing: download BBG again ([Windows step
2](#windows-step-2--download-bbg)), then paste the same line into PowerShell.
Close BBG first. The model isn't downloaded again, the old version is
removed, and your projects (the `.bbg` folders next to your videos) are
untouched.

**To uninstall**, use Windows' own Settings:
- **Windows 11:** Start → Settings → **Apps** → **Installed apps** → **BBG (Background Be Gone)** → **⋯** → **Uninstall**.
- **Windows 10:** Start → Settings → **Apps** → **BBG (Background Be Gone)** → **Uninstall**.

A window opens and asks two questions: whether to remove BBG (press
**Enter**), and whether to delete the downloaded model too (type **y** to
free 3.4 GB). It removes BBG, its Start menu and Desktop icons, and its log.
Your videos and the `.bbg` folders next to them are left alone.

---

## If something goes wrong on a Mac

| What happens | What to do |
|---|---|
| Terminal says **`No such file or directory`** | The `BBG-main` folder isn't in Downloads. Do [step 2](#step-2--download-bbg) again, and double-click the ZIP if there is one. If your browser saved it as `BBG-main 2`, delete the old `BBG-main` folder and rename the new one |
| **"There is already a folder called BBG in your home folder, and it isn't BBG"** | You have a folder of your own called BBG. Rename it (click its name in Finder, press Return, type a new name), then paste the install line again |
| **"Python 3.11 or newer isn't installed"** | Do [step 1](#step-1--install-python), then paste the install line again |
| **"This Mac doesn't have an Apple chip"** | BBG can't run on Intel Macs |
| **"Terminal is running under Rosetta"** | Follow the instructions it prints, then try again |
| **"Something went wrong"** while installing | Usually the internet connection. Paste the same line again |
| The model download says **401**, **403**, or asks you to **log in** | Create a free account at [huggingface.co](https://huggingface.co), open the [model's page](https://huggingface.co/mlx-community/sam3.1-bf16) and accept its terms if asked, then make a token (your picture → Settings → Access Tokens → Create, type "Read"). Paste `cd ~/BBG && .venv/bin/hf auth login` into Terminal, paste the token when asked, then `.venv/bin/bbg-cli download-model` |
| **CERTIFICATE_VERIFY_FAILED** in Terminal | In Finder, open Applications → Python 3.… and double-click **Install Certificates.command**. Then try again |
| **"BBG can't find its files"** when opening BBG | The BBG folder in your home folder was moved, renamed or deleted. Put it back, or install again ([step 2](#step-2--download-bbg) and [step 3](#step-3--run-the-installer)) |
| **"BBG couldn't repair itself"** | Install again ([step 2](#step-2--download-bbg) and [step 3](#step-3--run-the-installer)). Your projects and the model are kept |
| macOS says BBG **"can't be opened"**, or is from an **"unidentified developer"** | Open System Settings → Privacy & Security, scroll down, and click **Open Anyway** next to BBG. (This shouldn't happen, because the installer builds BBG on your Mac) |
| You clicked **Don't Allow** when macOS asked about a folder | System Settings → Privacy & Security → Files and Folders → BBG: switch the folder on |
| Nothing happens when you open BBG | Wait half a minute (the first start is slow). Then see the log: in Finder, choose **Go → Go to Folder…**, paste `~/Library/Logs/BBG`, press Return |

## If something goes wrong on Windows

| What happens | What to do |
|---|---|
| **"BBG-main.zip is not in your Downloads folder"** | Do [Windows step 2](#windows-step-2--download-bbg) again. Keep the file's name starting with `BBG-main` |
| **"running scripts is disabled on this system"** | Copy the install line exactly as it is above, with nothing added, and paste that. Don't double-click `install.ps1` |
| **"This PC has an ARM processor"** | BBG can't run on ARM (Snapdragon) PCs yet |
| **"Python 3.11 or newer isn't installed, and it couldn't be installed automatically"** | Follow the three steps it shows. On the Python installer's first screen, tick **Add python.exe to PATH** |
| **"The NVIDIA driver is too old"** | Update it (the NVIDIA App, or [nvidia.com/drivers](https://www.nvidia.com/drivers)), then paste the install line again |
| **"No graphics PyTorch can use were found"** | BBG still works, on the processor, but slowly. Nothing to fix |
| **"BBG is open. Close it"** | Close BBG, then paste the install line again |
| **"Only … GB free"** | Free some space (empty the Recycle Bin, remove large files), then paste the line again |
| **"Something went wrong"** while installing | Usually the internet connection. Paste the same line again |
| The model download says **401**, **403**, or **gated**, or asks for a token | Do [Windows step 1](#windows-step-1--get-access-to-the-model) (accept the terms, and wait for access), then open BBG: it asks for the token |
| **"Windows protected your PC"** | Shouldn't happen with the PowerShell line. If it does: click **More info**, then **Run anyway** |
| Nothing happens when you open BBG | Wait half a minute (the first start is slow). Then see the log: paste `%LOCALAPPDATA%\BBG\Logs` into File Explorer's address bar and press Enter |

## If something goes wrong on either

| What happens | What to do |
|---|---|
| BBG is **very slow**, or the computer is struggling | Quit other apps (especially web browsers with many tabs). Choose **Fast** next to *Quality* before pressing Track |
| An outline is **wrong in a few places** | Fix it on the worst frame and Track again ([step 5](#remove-a-background-step-by-step)) |
| **Shadows or reflections** aren't kept | BBG keeps the object itself, not its shadow |
| Anything else | BBG keeps a log of what it did: `bbg.log`, in `~/Library/Logs/BBG` on a Mac, `%LOCALAPPDATA%\BBG\Logs` on Windows. Send it to whoever looks after BBG, with a screenshot of any message |

---

## Technical details

Everything below is for developers.

### Status

The v1 pipeline and GUI are built. It has **not yet run with the real model
weights** on either platform: that is Phase 0 of [SCOPE.md](SCOPE.md)
([spike/](spike/README.md)). The screenshot above uses the synthetic test
backend, not SAM.

| Part | State | How it was checked |
|---|---|---|
| Video in/out: exact frame index, VFR, rotation, backwards decoding | done | tests, against the FFmpeg CLI |
| Export: ProRes 4444 / WebM with alpha, PNG, matte, H.264/HEVC flattened, audio passthrough | done | tests decode the output and check alpha, timing and audio |
| HEVC with alpha (`hevc_videotoolbox`) | written | **untested**: needs macOS |
| Tracking: keyframes, nearest-keyframe ownership, partial re-tracking, re-detection of typed phrases, flags, merge | done | tests with the synthetic backend (J > 0.95 against ground truth) |
| SAM 3.1 backend, macOS (mlx-vlm 0.7.11) | done | `tests/test_sam3_backend.py` (slow; 3 tests, passing) runs mlx-vlm's real SAM 3.1 code with random weights in a shallow, narrow config: phrase detection, clicks with refinement, session start, object order on add, bounded tracker memory, the full tracker loop. **Mask quality and speed: not measured** |
| SAM 3 backend, Windows and Linux (transformers 5.27.1, PyTorch) | done | `tests/test_sam3_torch_backend.py` (3 tests, in the normal suite) runs transformers' real SAM 3 code with random weights in a small config, the same checks. **Mask quality and speed: not measured**; no GPU tested |
| GUI (PySide6) | done | offscreen end-to-end test: select, track, view modes, export |
| `install.sh`, `BBG.app` (macOS) | done | shellcheck; bundle and launcher tests with a stubbed `osascript`; install flows run on Linux. **Not yet run on a Mac**: whether the menu bar and Dock say "BBG" (rather than "Python") is untested |
| `install.ps1`, shortcuts, Settings > Apps entry, `uninstall.ps1` (Windows) | done | the Windows CI job runs the README's install line on a GitHub Windows machine (CPU PyTorch, no model), checks the shortcuts and Apps entry, starts BBG with `pythonw` and reads its log, updates with the same line, and uninstalls. **No GPU, and no real model, on that machine** |
| Windows-safe files: non-ASCII paths, briefly locked files | done | `tests/test_fileio.py`, in the Windows CI job |
| Phase 0 spike harness | done | dry run with the synthetic backend |

### Developer install

macOS (Apple Silicon) or Linux:

```bash
git clone https://github.com/ParadoxTurnedSolution/BBG.git && cd BBG
```

```bash
python3.12 -m venv .venv && source .venv/bin/activate && pip install -e ".[sam3,gui,dev]"
```

Windows (PowerShell), with a GPU build of PyTorch first (PyPI's Windows
torch is CPU-only; pick the CUDA build your driver supports, e.g. `cu126` for a CUDA 12 driver or `cu132` for CUDA 13.2,
or `xpu` for Intel Arc):

```powershell
py -3.12 -m venv .venv; .venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126; .venv\Scripts\python -m pip install -e ".[sam3,gui,dev]"
```

The `sam3` extra installs MLX and mlx-vlm on macOS, and PyTorch and
transformers elsewhere.

### Without the model

```bash
bbg-cli demo /tmp/bbg-demo
```

```bash
bbg --backend synthetic /tmp/bbg-demo/demo.mp4
```

The synthetic backend segments the generated test clips by colour ("ball",
"box", "dog"). It exists for tests and for trying the interface; it can't
segment real footage.

### Command line

```bash
bbg-cli track clip.mov --phrase person --click 812,430@120 --report track.json
bbg-cli export clip.bbg out.mov --format prores4444
bbg-cli export clip.bbg out.mp4 --format h264 --background blur
bbg-cli export clip.bbg out.mp4 --format hevc --background image:beach.jpg --keep "person 1"
```

Formats: `prores4444`, `hevc_alpha` (macOS), `webm`, `png` (with alpha);
`matte`; `h264`, `hevc` (need a background). Click and box coordinates are
source pixels, `@frame` optional. `--backend sam3` (the default) is SAM 3.1
on MLX on a Mac and SAM 3 on PyTorch elsewhere; `sam3-mlx` and `sam3-torch`
choose explicitly.

### How it works

```
src/bbg/
  video/reader.py    exact frame index from a packet scan; forwards and chunked-backwards decode
  video/writer.py    export formats, source timestamps, audio passthrough
  backends/          the Segmenter interface; SAM 3.1 on MLX (macOS); SAM 3 on PyTorch (Windows,
                     Linux); the synthetic test backend
  selection.py       phrase / click / box / find-similar on one frame → objects with keyframes
  tracking.py        planning (who owns each frame) and the tracking loop, re-detection, flags
  masks/             on-disk mask cache; guided upsampling, grow/shrink, feather, temporal smoothing
  export.py          kept objects over a background, full resolution
  project.py         the .bbg project folder, merging objects
  fileio.py          image files and atomic replaces that also work on Windows
  windows.py         Start menu / Desktop shortcuts and the Settings > Apps entry
  gui/               PySide6 window; the engine thread that owns the model
  cli.py, metrics.py, memory.py, synthetic.py
spike/               Phase 0 measurement harness
install.sh           the macOS installer (also updates and repairs)
macos/               BBG.app: launcher, Info.plist, icon (make_icon.py draws all icons), make-app.sh
install.ps1          the Windows installer (also updates)
windows/             uninstall.ps1, BBG.ico
```

**Memory stays flat with clip length.**
- Frames are decoded a few at a time.
- Masks go to disk as soon as they're made: one PNG per object per frame, at most 1024 px on the long side.
- The tracker keeps only the frames its memory can still reach. mlx-vlm 0.7.11 prunes the rest itself; transformers keeps everything, so the PyTorch backend prunes it (`_Session._prune`). Both backends' tests check it.

**Re-tracking is local.**
- Every frame is tracked from its nearest keyframe of that object.
- The project records which keyframe (and which version of its mask) produced each frame.
- After a correction, only frames whose owner changed are re-tracked.

**Edges.**
- The model's mask (1024 px) is upsampled to full resolution with a fast guided filter, so its edge lands on the picture's edge.
- It is then sharpened to a clean edge, and grow/shrink and feather are applied.

**Two model backends.**
- macOS: SAM 3.1 through mlx-vlm on MLX (Metal), `mlx-community/sam3.1-bf16`.
- Windows and Linux: SAM 3 through transformers on PyTorch, `facebook/sam3` (gated on Hugging Face). transformers has SAM 3 but not 3.1, which adds joint multi-object tracking, so many objects track more slowly.
- The PyTorch backend uses NVIDIA (CUDA), then Intel Arc (XPU), then the CPU, in bfloat16 on a GPU.
- MLX does run on Windows (with NVIDIA, through CUDA), but only on the CPU on other graphics, which is far too slow; PyTorch covers both.
- The detector and the tracker share each frame's backbone pass in both backends.

**BBG.app (macOS): no Terminal window.**
- `install.sh` builds it with `macos/make-app.sh` into `/Applications`, or `~/Applications` if this account can't write there. Built on the user's Mac, it isn't quarantined, so Gatekeeper doesn't stop it.
- Its executable, `macos/launcher.sh`:
  - reads BBG's folder from `Contents/Resources/bbg-home`;
  - logs to `~/Library/Logs/BBG/bbg.log`, and reports problems as `osascript` alerts;
  - if the environment no longer matches its folder or Python, re-runs `install.sh` quietly (announced with a notification), then starts BBG.
- To make macOS count the process as BBG (menu bar name, Dock icon) rather than Python, the bundle carries a copy of the framework Python's `Python.app/Contents/MacOS/Python`. The launcher runs it with `__PYVENV_LAUNCHER__` pointing at the environment's python, which is how Python's own launcher selects an environment. It checks that copy works first and falls back to the environment's python. Untested on a Mac.

**Windows: no console window.**
- `install.ps1` (Windows PowerShell 5.1):
  - finds Python 3.11–3.14, or installs 3.12 with winget;
  - copies BBG to `%LOCALAPPDATA%\Programs\BBG`;
  - installs the PyTorch build for the graphics: the newest CUDA build the NVIDIA driver supports (read from `nvidia-smi`), `xpu` for Intel Arc, else CPU;
  - runs `python -m bbg.windows install`.
- The README's install line unpacks the ZIP with `Expand-Archive`, which avoids Explorer's doubled `BBG-main\BBG-main` folder.
- The shortcuts run `pythonw.exe -m bbg` (no console) and carry the AppUserModelID the app also sets for itself, so a pinned shortcut and the window share one taskbar button. The Settings > Apps entry (per-user, `HKCU`) runs `windows\uninstall.ps1`.
- Started by `pythonw`, Python has no stdout or stderr; `bbg.gui.app.setup_logging` sends both to `%LOCALAPPDATA%\BBG\Logs\bbg.log`.
- Masks and images are read and written through `bbg.fileio`. OpenCV's own file functions can't open non-ASCII paths on Windows, and Windows refuses to replace a file another thread has open.
- Inside the app (both platforms), uncaught exceptions go to the log and to a dialog, and `faulthandler` logs hard crashes.

### Tests

```bash
QT_QPA_PLATFORM=offscreen pytest
```

```bash
pytest -m slow
```

The first is the fast suite:
- the synthetic backend;
- the GUI, offscreen;
- the PyTorch SAM 3 backend, if torch, torchvision and transformers are installed.

The second runs mlx-vlm's real SAM 3.1 code with random weights. On Linux, install `mlx[cpu]` first: MLX's Linux CPU build is single-threaded, so these tests take about 35 minutes there. On a Mac they run on Metal.

CI (`.github/workflows/tests.yml`):
- **Linux:** the fast suite.
- **Windows:** the fast suite, then the installer end to end.
- **macOS:** on request.

`mlx-vlm` and `transformers` are pinned: the backends call their SAM internals, and each backend's docstring lists what it relies on.

### Licences

- **BBG's code:** Apache-2.0 ([LICENSE](LICENSE)).
- **SAM weights** (3.1 on macOS, 3 elsewhere): Meta's SAM License, not Apache-2.0. They are downloaded at first run, after a prompt, and never shipped with BBG. `facebook/sam3` is gated: the user's Hugging Face account must accept Meta's terms.
- **The SAM code in mlx-vlm and transformers:** both projects are permissively licensed (MIT and Apache-2.0), but their SAM ports derive from Meta's SAM 3 code.
- **PyTorch:** BSD-3-Clause. Its CUDA builds include NVIDIA's redistributable CUDA libraries, under NVIDIA's licence.
- **FFmpeg:** PyAV's prebuilt wheels bundle an FFmpeg build that includes GPL encoders (x264, x265). Before distributing a packaged app, either meet the GPL for that bundle or build PyAV against an LGPL FFmpeg.

### Known limitations

- **No real-weight results yet.** Mask quality, speed and peak memory are unmeasured on either platform until Phase 0.
- **Windows runs SAM 3, not 3.1.** Same results per object, slower with many objects. The weights need a Hugging Face sign-in.
- **On Windows, only NVIDIA and Intel Arc graphics are used.** AMD graphics, and ARM (Snapdragon) PCs, aren't supported: AMD runs on the CPU, slowly, and ARM PCs are refused by the installer.
- **Short phrases only.** SAM is built for short phrases. For "the man on the left", type "man" and untick the others.
- **Duplicate objects.** Re-detection can create a duplicate when a tracked object re-emerges somewhere its track didn't follow: it appears as e.g. "ball 2". Both are kept by default, so the output is right. Use *Merge into…* to tidy the list.
- **Fast quality is approximate.** It tracks every other frame and averages the skipped frames from their neighbours. Fast motion will lag on those frames.
- **Shadows and reflections aren't included.** They aren't part of the object (SCOPE §13).
- **Installing needs Terminal (Mac) or PowerShell (Windows) once.** A downloaded app opens without that only if it is signed: on macOS with an Apple Developer ID and notarisation, on Windows with a code-signing certificate. Until then the installers build BBG locally instead.
