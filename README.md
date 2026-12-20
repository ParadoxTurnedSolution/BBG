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

1. Install on a Mac: [what you need](#mac-what-you-need), [two steps](#install-on-a-mac-about-15-minutes), [start BBG](#start-bbg-on-a-mac)
2. Install on Windows: [what you need](#windows-what-you-need), [the setup program](#install-on-windows-about-20-minutes) (or [with PowerShell](#or-install-with-powershell)), [start BBG](#start-bbg-on-windows)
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

### Step 1 — Download BBG

1. Go to **[github.com/ParadoxTurnedSolution/BBG](https://github.com/ParadoxTurnedSolution/BBG)** and sign in if GitHub asks.
2. Click the green **<> Code** button, then **Download ZIP**.
3. Look in your **Downloads** folder:
   - If there is a folder called **`BBG-main`**: good, go to step 2.
   - If there is a file called **`BBG-main.zip`**: double-click it, and the `BBG-main` folder appears next to it.

Don't open or move anything inside the folder.

### Step 2 — Run the installer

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

**At 2/4 it may ask for your Mac password.** BBG runs on Python. If your Mac
doesn't have a recent Python, the installer downloads the official one from
python.org and installs it. macOS then shows a small window asking for your
password: type the one you log in to your Mac with and click **OK**.

**At 4/4 it asks about the model.** BBG uses Meta's **SAM 3.1** model to
recognise objects (about 1.8 GB, downloaded once). It shows Meta's licence
terms. The model may be used freely, but not for military or weapons
purposes. To accept, type **y** and press **Return**, then wait for the
download.

**It's finished when it says `Done: BBG is installed.`** BBG then opens
by itself. **Close the Terminal window**: BBG doesn't need it, and you won't
need Terminal again (except to update BBG).

If it stops with a red **✗** line, read the message under it: it says what
to do. Usually it's the internet connection: paste the same line again.

> **Why is there a Terminal step at all?** Apps you download have to be
> signed by Apple's developer programme, or macOS refuses to open them. BBG
> isn't signed yet. Installing through Terminal builds BBG on your own Mac,
> which macOS accepts. After this one step, BBG is an ordinary app.

### Step 3 — Put BBG in the Dock (optional)

Open **Finder**, click **Applications** in the sidebar, find **BBG** (the
icon with a person on a checkerboard), and drag it into the **Dock**. From
then on, one click there starts BBG.

## Start BBG on a Mac

Open BBG like any other app. Any of these works:
- **Spotlight:** press **⌘ Space**, type **BBG**, press **Return**.
- **Finder:** open **Applications** and double-click **BBG**.
- **The Dock:** if you put it there ([step 3](#step-3--put-bbg-in-the-dock-optional)).
- **With a video:** drag the video onto BBG's icon in the Dock, or right-click the video and choose **Open With → BBG**. BBG opens with that video.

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

## Install on Windows (about 20 minutes)

There is no separate Python step: the installer installs Python itself if
the PC doesn't have it.

1. Download **[BBG-Setup.exe](https://github.com/ParadoxTurnedSolution/BBG/releases/latest/download/BBG-Setup.exe)**
   (sign in to GitHub if it asks). If the browser says it "isn't commonly
   downloaded", choose **Keep**.
2. Double-click **BBG-Setup.exe** in your Downloads folder.
   - **"Windows protected your PC"** appears because BBG isn't signed by a
     registered publisher yet. Click **More info**, then **Run anyway**.
3. Click **Next**, choose **I accept the agreement** (BBG's licence and
   Meta's SAM License for the model), then **Install**.
4. A PowerShell window opens and shows each step, **1/5** to **5/5**, for 10
   to 20 minutes. Leave it open. If Windows asks whether to allow Python to
   be installed, click **Yes**.

**It's finished when the setup window says "BBG is installed".** BBG opens
by itself, and from then on it's in the Start menu and on the Desktop. If
something goes wrong, the PowerShell window stays open and says what to do.

## Or: install with PowerShell

The same installer, started by pasting one line, for when the setup program
won't run.

### Windows step 1 — Download BBG

1. Go to **[github.com/ParadoxTurnedSolution/BBG](https://github.com/ParadoxTurnedSolution/BBG)** and sign in if GitHub asks.
2. Click the green **<> Code** button, then **Download ZIP**.
3. **Leave the file as it is**: `BBG-main.zip` in your **Downloads** folder. Don't open or unzip it; the installer does that.

### Windows step 2 — Run the installer

1. Open **PowerShell**: click **Start**, type **PowerShell**, and press **Enter**.
   A window with a line of text and a blinking cursor opens.
2. Copy this line. (On GitHub, hover over the box and click the copy icon on its right.)

<!-- install-windows: the CI tests run this exact line -->
```powershell
$z = Get-ChildItem "$((New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path)\BBG-main*.zip" | Sort-Object LastWriteTime | Select-Object -Last 1; if (-not $z) { Write-Host 'BBG-main.zip is not in your Downloads folder: do step 1 again.' -ForegroundColor Red } else { $t = "$env:TEMP\BBG-setup"; Remove-Item $t -Recurse -Force -ErrorAction SilentlyContinue; Expand-Archive $z.FullName $t; powershell -NoProfile -ExecutionPolicy Bypass -File "$t\BBG-main\install.ps1" }
```

3. Click in the PowerShell window, paste with **right-click** (or **Ctrl + V**), and press **Enter**.

The installer checks your PC, installs Python if needed (if Windows asks
whether to allow it, click **Yes**), copies BBG into place, and installs what
BBG needs, including the version of PyTorch that suits your graphics. Text
scrolls past for 10 to 20 minutes; that's normal. It shows its progress as
**1/5** to **5/5**.

**At 5/5 it asks about the model.** BBG uses Meta's **SAM 3** model to
recognise objects (about 3.4 GB, downloaded once from ModelScope; no account
needed). It shows Meta's licence terms. The model may be used freely, but not
for military or weapons purposes. To accept, type **y** and press **Enter**,
then wait for the download. If it's interrupted, running BBG or the installer
again carries on from where it stopped.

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
- **With a video:** right-click the video and choose **Remove background with BBG** (on Windows 11, click **Show more options** first). Or drag the video onto the BBG icon on the Desktop. BBG opens with that video.

No console window appears.

- **The first start takes a little longer** while the model loads.
- **If you skipped the model download** during install, BBG asks now: click **Yes**. The bar at the bottom right shows how long is left.
- **If BBG needs your attention,** it says so in an ordinary message window.

---

## Remove a background, step by step

Three steps. The blue bar above the picture always says what to do next.

![Choose a video, say what to keep, press Remove background](docs/welcome.png)

1. **Choose a video.** Drag it onto BBG's window, or click **Choose a video…**.
   - BBG makes a folder next to the video, named after it (e.g. `holiday.bbg`), where it keeps its work.
   - If you open the same video later, BBG asks whether to carry on where you left off. The first screen also offers to carry on with the last video.

2. **Say what to keep.** Either:
   - **Type it.** In the box on the right, type a word or two ("dog", "person", "red car") and press **Return** (Enter). Everything that matches is coloured in and appears in the list.
   - **Click it.** Click on the thing in the picture. Click again on any part it missed. **⌥ Option-click** on a Mac (**Alt-click** on Windows) takes away a part it shouldn't have included.
   - **Draw round it.** Press and drag a box around it.

   Only ticked objects are kept: untick anything that should go with the
   background. To start a *second* object by clicking, press **+ New** first;
   otherwise a click adds to the object selected in the list.

3. **Press Remove background…** (the blue button, bottom right). BBG asks what the video is for:

   | Choose | You get |
   |---|---|
   | **To watch or share** | An MP4 that plays everywhere. MP4 can't be see-through, so the background is replaced: by the original background, blurred (the default), or a colour, a picture or another video |
   | **To edit in a video editor** | A see-through ProRes 4444 `.mov`, for Final Cut Pro, Premiere Pro, DaVinci Resolve and the like. The files are large |
   | **For a web page** | A see-through WebM |
   | **As a GIF** | A short looping animation (no sound, 480 pixels wide at most), see-through where the background was |

   For sharing and GIFs you can also choose a **Shape**: **Vertical 9:16**
   (TikTok, Reels, Shorts), **Square** or **Portrait 4:5** (Instagram). BBG
   crops to it and moves the crop smoothly to keep what you kept in view.
   For sharing, **Size** keeps the file under 100, 25 (WhatsApp, email) or
   10 MB.

   The window says how long it will take (once BBG has measured this
   computer's speed on a first job). Click **Remove background**. BBG follows
   what you chose through the video, then saves it next to the original, as
   e.g. `holiday (no background).mp4`. A window shows how long is left;
   **Cancel** stops it. You can use other apps meanwhile: when a long job is
   done, BBG's taskbar button flashes (its Dock icon bounces on a Mac) and a
   notification appears. Then click **Show in Finder** (**Show in File
   Explorer**) or **Play it**.

BBG saves its work as you go. The `.bbg` folder next to your video can be
deleted once you're happy with the result; it can be large.

### Remove objects instead (keep everything else)

At the top right, switch from **Keep what I pick** to **Remove what I pick**.
Now whatever you pick (type it, click it or draw round it, as before) is
what goes, and everything else stays. Press **Remove objects…** and choose
what fills the space:

| Choose | You get |
|---|---|
| **Erased: filled in from the rest of the video** (MP4) | The object disappears: BBG fills its place with what's behind it, taken from other moments of the video where that spot is visible (it lines the frames up, so a moving camera is fine). Where the background is never seen (something that never moves) it's painted in from around it, which looks softer |
| **Blurred, to hide them** (MP4) | The object is blurred out: faces, number plates |
| **A colour / a picture** (MP4) | The object's shape filled with it |
| **To edit in a video editor** / **For a web page** / **As a GIF** | A see-through hole where the object was, to fill in your own way |

Erasing works best when the object moves about, or the camera does. Pick
anything else that moves (another person, say) as an object too, even if
you untick it: BBG then never copies it into the gap. **Edges → Grow** a
little if a faint outline of the object is left.

For photos, the same switch works; there are no other frames, so an
erased object is painted in from around it. For folders, choose
**remove?** at the top of the folder window. On the command line:
`bbg-cli export clip.bbg out.mp4 --format h264 --mode remove --background erase`,
or `bbg-cli batch FOLDER --phrase person --remove`.

### Photos

Open or drag in a photo (JPEG, PNG, WebP, TIFF, or an iPhone's HEIC) just
like a video. Say what to keep the same way, then press **Remove
background…** and choose **See-through (PNG)**, for editing, slides and
websites, or **On a new background (JPEG)**, to share. There's nothing to
track, so it's quick. On Windows you can also right-click a photo and choose
**Remove background with BBG**; on a Mac, **Open With → BBG**.

### A whole folder of videos

On the first screen, click **Or remove the background from every video in a
folder** (or choose **File → Remove background from a folder…**). Choose the
folder, type what to keep (several things with commas: `person, dog`), say
what the videos are for, and click **Start**. BBG does each video in turn:
it looks for what you typed (on the first frame, then further in if it isn't
there yet), follows it, and saves the result next to each video (or in a
folder you choose). A video it can't read, or where it finds nothing, is
listed at the end; the others carry on.

On the command line: `bbg-cli batch FOLDER --phrase person --format h264
--background blur`.

### Use only part of the video (optional)

Go to the first frame you want and click **⟦ Start here** (or press **I**),
then to the last and click **End here ⟧** (or press **O**). The rest of the
timeline is shaded. Tracking and saving then cover only that part, which
is much quicker on a long video, and the saved video (with its sound) starts
at your start mark. **Use all** goes back to the whole video.

### Check it before saving (optional)

Press **▶ Track** (top). BBG follows every object through the whole clip,
then shows the **Result**. Use the controls under the picture to look through it:

| Control | What it does |
|---|---|
| **◀ ▶** (or the ← → keys) | Step one frame back or forward |
| **▶ Play** (or Space) | Play the clip |
| **⚑◀ ▶⚑** | Jump to the moments BBG marked as doubtful (red marks on the timeline) |
| The **timeline** | One coloured bar per object, showing where it is in the clip. Click anywhere on it to jump there |
| **Show:** Selection / Result / Matte | What's kept in colour / the finished picture / black and white |

**Undo and redo:** **Edit → Undo** (**Ctrl+Z**, **⌘Z** on a Mac) takes back
the last change to what's kept (a find, a click, a box, a delete, a merge,
a tick, a rename, the marks); **Redo** (**Ctrl+Y**, **⌘⇧Z**) puts it back.
The history starts again after each Track, because tracking redraws every
frame. Undoing a delete brings the object back with its keyframes; the
next Track fills in the rest.

**To fix a mistake**, go to a frame where it's wrong, select the object in
the list, and click on the parts it missed (⌥ Option-click or Alt-click for
parts it shouldn't have). Press **▶ Track** again: only the part of the clip
near your fix is redone. Under **More** (below the list):
- **Undo the fix on this frame** removes your correction.
- **Merge into…**: if an object shows up twice (e.g. "dog 1" and "dog 2" for the same dog), select one and merge it into the other. Then Track again.
- **Find look-alikes**: drag a box round one example to add every similar object.

### More options

Click **More options** (right side, under the list):
- **Quality:** **Fast** tracks quicker, a little less accurately.
- **Background:** what the **Result** view shows behind what's kept.
- **Edges:** *Grow / shrink* moves the outline outwards or inwards. *Feather* softens it. *Smoothing* calms flickering edges.
- **Soft edges for hair and fur** (Windows): works out how see-through each
  edge pixel is, so loose hair and fur blend into the new background instead
  of being cut off, and puts the hair's own colour back at the edges so the
  old background doesn't show as a halo. The first time, it downloads a
  small model (ViTMatte, about 100 MB, Apache-2.0). The **Result** view shows
  it; saving takes longer (about 0.7 s per frame on a processor alone,
  much less with a graphics card). Not on the Mac yet.

**Other formats:** **File → Save in another format…** (or **Other formats…**
in the Remove background window) offers every format:

| If you want… | Choose |
|---|---|
| Apple apps (Keynote, Final Cut, Motion) with smaller see-through files (Mac only) | **HEVC with alpha** |
| A smaller MP4 than H.264 | **HEVC** (set a background under More options first) |
| Every frame as a picture | **PNG sequence** |
| The black-and-white cut-out shape only | **Matte only** |

---

## Update or uninstall on a Mac

**Help → Check for updates…** in BBG says whether there's a newer version
(when BBG's GitHub page is public).

**To update**, do the same as installing:

1. Download BBG again ([step 1](#step-1--download-bbg)), so that a fresh `BBG-main` folder is in Downloads.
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

**To update**, choose **Help → Check for updates…** in BBG. If there's a
newer version, click **Update now**: BBG downloads the new setup program,
starts it and closes. (BBG also checks once a day by itself, and only says
something when there's a new version.) If BBG's GitHub page is private, BBG
can't see it without your sign-in, so it opens the download page in your
browser instead: run the BBG-Setup.exe it downloads.

Or, by hand, do the same as installing: download and run
[BBG-Setup.exe](https://github.com/ParadoxTurnedSolution/BBG/releases/latest/download/BBG-Setup.exe)
again (or download BBG again, [Windows step 1](#windows-step-1--download-bbg),
and paste the same line into PowerShell).
Close BBG first. The model isn't downloaded again, the old version is
removed, and your projects (the `.bbg` folders next to your videos) are
untouched.

**To uninstall**, use Windows' own Settings:
- **Windows 11:** Start → Settings → **Apps** → **Installed apps** → **BBG (Background Be Gone)** → **⋯** → **Uninstall**.
- **Windows 10:** Start → Settings → **Apps** → **BBG (Background Be Gone)** → **Uninstall**.

A window opens and asks two questions: whether to remove BBG (press
**Enter**), and whether to delete the downloaded model too (type **y** to
free 3.4 GB; otherwise it stays in `%LOCALAPPDATA%\BBG\models`, ready for
a reinstall). It removes BBG, its Start menu and Desktop icons, and its log.
Your videos and the `.bbg` folders next to them are left alone.

---

## If something goes wrong on a Mac

| What happens | What to do |
|---|---|
| Terminal says **`No such file or directory`** | The `BBG-main` folder isn't in Downloads. Do [step 1](#step-1--download-bbg) again, and double-click the ZIP if there is one. If your browser saved it as `BBG-main 2`, delete the old `BBG-main` folder and rename the new one |
| **"There is already a folder called BBG in your home folder, and it isn't BBG"** | You have a folder of your own called BBG. Rename it (click its name in Finder, press Return, type a new name), then paste the install line again |
| **"Python wasn't installed"** | Paste the install line again, and type your Mac password when the small window asks. If your Mac account isn't an administrator, ask someone who is to type theirs |
| **"Python couldn't be downloaded"** | Check the internet connection, then paste the install line again |
| **"This Mac doesn't have an Apple chip"** | BBG can't run on Intel Macs |
| **"Terminal is running under Rosetta"** | Follow the instructions it prints, then try again |
| **"Something went wrong"** while installing | Usually the internet connection. Paste the same line again |
| The model download says **401**, **403**, or asks you to **log in** | Create a free account at [huggingface.co](https://huggingface.co), open the [model's page](https://huggingface.co/mlx-community/sam3.1-bf16) and accept its terms if asked, then make a token (your picture → Settings → Access Tokens → Create, type "Read"). Paste `cd ~/BBG && .venv/bin/hf auth login` into Terminal, paste the token when asked, then `.venv/bin/bbg-cli download-model` |
| **CERTIFICATE_VERIFY_FAILED** in Terminal | In Finder, open Applications → Python 3.… and double-click **Install Certificates.command**. Then try again |
| **"BBG can't find its files"** when opening BBG | The BBG folder in your home folder was moved, renamed or deleted. Put it back, or install again ([step 1](#step-1--download-bbg) and [step 2](#step-2--run-the-installer)) |
| **"BBG couldn't repair itself"** | Install again ([step 1](#step-1--download-bbg) and [step 2](#step-2--run-the-installer)). Your projects and the model are kept |
| macOS says BBG **"can't be opened"**, or is from an **"unidentified developer"** | Open System Settings → Privacy & Security, scroll down, and click **Open Anyway** next to BBG. (This shouldn't happen, because the installer builds BBG on your Mac) |
| You clicked **Don't Allow** when macOS asked about a folder | System Settings → Privacy & Security → Files and Folders → BBG: switch the folder on |
| Nothing happens when you open BBG | Wait half a minute (the first start is slow). Then see the log: in Finder, choose **Go → Go to Folder…**, paste `~/Library/Logs/BBG`, press Return |

## If something goes wrong on Windows

| What happens | What to do |
|---|---|
| **"Windows protected your PC"** | BBG isn't signed by a registered publisher yet. Click **More info**, then **Run anyway** (the PowerShell line avoids this warning) |
| **"BBG-main.zip is not in your Downloads folder"** | Do [Windows step 1](#windows-step-1--download-bbg) again. Keep the file's name starting with `BBG-main` |
| **"running scripts is disabled on this system"** | Copy the install line exactly as it is above, with nothing added, and paste that. Don't double-click `install.ps1` |
| **"This PC has an ARM processor"** | BBG can't run on ARM (Snapdragon) PCs yet |
| **"Python 3.11 or newer isn't installed, and it couldn't be installed automatically"** | Follow the three steps it shows. On the Python installer's first screen, tick **Add python.exe to PATH** |
| **"The NVIDIA driver is too old"** | Update it (the NVIDIA App, or [nvidia.com/drivers](https://www.nvidia.com/drivers)), then paste the install line again |
| **"This PC has NVIDIA graphics, but its driver didn't answer"**, or **"PyTorch can't compute on the graphics"** | Install the latest driver (the NVIDIA App, or [nvidia.com/drivers](https://www.nvidia.com/drivers)) and restart the PC, then paste the install line again. If it says the same, send the installer's messages to whoever looks after BBG |
| **"… is too old for today's PyTorch"** | The graphics card is older than PyTorch supports (before 2014). BBG works on the processor, but slowly |
| **"No graphics PyTorch can use were found"** | This PC has no NVIDIA or Intel Arc graphics. BBG still works, on the processor, but slowly. Nothing to fix |
| **"BBG is open. Close it"** | Close BBG, then paste the install line again |
| **"Only … GB free"** | Free some space (empty the Recycle Bin, remove large files), then paste the line again |
| **"Something went wrong"** while installing | Usually the internet connection. Paste the same line again |
| The model download stops, or is very slow | Check the internet connection, then open BBG again (or paste the install line again): the download carries on from where it stopped |
| **"BBG couldn't download it from ModelScope … trying Hugging Face"**, and it asks for a token | ModelScope couldn't be reached from this network, and Meta's copy on Hugging Face needs an approved account: make a free account at [huggingface.co](https://huggingface.co), accept Meta's terms at [huggingface.co/facebook/sam3](https://huggingface.co/facebook/sam3) (approval can take a while), make a **Read** token at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens), and paste it when BBG asks |
| Nothing happens when you open BBG | Wait half a minute (the first start is slow). Then see the log: paste `%LOCALAPPDATA%\BBG\Logs` into File Explorer's address bar and press Enter |

## If something goes wrong on either

| What happens | What to do |
|---|---|
| BBG is **very slow**, or the computer is struggling | Quit other apps (especially web browsers with many tabs). Under **More options**, set *Quality* to **Fast** |
| An outline is **wrong in a few places** | Fix it on the worst frame and Track again ([check it before saving](#check-it-before-saving-optional)) |
| **"Couldn't find …"** after typing what to keep | Try another word ("person" rather than "man in a hat"), go to a frame where it's easy to see, or click on it instead |
| You're not sure what to do next | Read the blue bar above the picture, or choose **Help → How to use BBG** |
| **Shadows or reflections** aren't kept | BBG keeps the object itself, not its shadow |
| Anything else | BBG keeps a log of what it did (**Help → Show BBG's log file**): `bbg.log`, in `~/Library/Logs/BBG` on a Mac, `%LOCALAPPDATA%\BBG\Logs` on Windows. Send it to whoever looks after BBG, with a screenshot of any message |

---

## Technical details

Everything below is for developers.

### Status

The v1 pipeline and GUI are built. **SAM 3 (the Windows and Linux backend)
has run with Meta's real weights** on a real clip, on a 4-core CPU with no
GPU (2026-12-19). The weights came from ModelScope through BBG's own
download (3.4 GB in 130 s, checksums good). Loading took 13 s, and finding
"person" on the first frame found both people in 17 s. Tracking 2 people
ran at about 20 s per frame: CPU-only use is very slow, and GPU speed is
not measured. The result was clean, including when one person was behind
the other. That run found two bugs, both fixed: MP4/MOV export failed on
clips with an uneven frame rate, and deleting an object found by a typed
phrase didn't stop that phrase being re-detected. **SAM 3.1 on MLX (the
Mac) has not run with the real weights yet**: that is Phase 0 of
[SCOPE.md](SCOPE.md) ([spike/](spike/README.md)). The screenshot above uses
the synthetic test backend, not SAM.

| Part | State | How it was checked |
|---|---|---|
| Video in/out: exact frame index, VFR, rotation, backwards decoding | done | tests, against the FFmpeg CLI |
| Export: ProRes 4444 / WebM with alpha, PNG, matte, H.264/HEVC flattened, audio passthrough | done | tests decode the output and check alpha, timing and audio |
| HEVC with alpha (`hevc_videotoolbox`) | written | **untested**: needs macOS |
| Tracking: keyframes, nearest-keyframe ownership, partial re-tracking, re-detection of typed phrases, flags, merge | done | tests with the synthetic backend (J > 0.95 against ground truth) |
| SAM 3.1 backend, macOS (mlx-vlm 0.7.11) | done | `tests/test_sam3_backend.py` (slow; 3 tests, passing) runs mlx-vlm's real SAM 3.1 code with random weights in a shallow, narrow config: phrase detection, clicks with refinement, session start, object order on add, bounded tracker memory, the full tracker loop. **Mask quality and speed: not measured** |
| SAM 3 backend, Windows and Linux (transformers 5.27.1, PyTorch) | done | `tests/test_sam3_torch_backend.py` (3 tests, in the normal suite) runs transformers' real SAM 3 code with random weights in a small config, the same checks. **Real weights, real clip, CPU: works** (see above); no GPU tested |
| GUI (PySide6) | done | offscreen tests: welcome screen, dropping a video in, the next-step hints, select, track, view modes, Remove background (tracks then saves in one go), the save dialog's choices, cancelling, macOS file-open events |
| `install.sh`, `BBG.app` (macOS) | done | shellcheck; bundle and launcher tests with a stubbed `osascript`; install flows run on Linux; the Python download-and-install step run against stubs (good download, wrongly signed download, cancelled password). **Not yet run on a Mac**: whether the menu bar and Dock say "BBG" (rather than "Python"), installing python.org's Python, and opening a video dropped on the Dock icon are untested |
| SAM 3 download on Windows (ModelScope, resumable, SHA-256 checked, Hugging Face fallback) | done | `tests/test_download.py` against a local web server: a dropped connection resumes, a corrupted file is refused, a missing file isn't retried, the Hugging Face fallback. the real download from ModelScope (all 3.4 GB, every checksum good, 130 s) |
| Soft edges (`bbg/matting.py`: ViTMatte small, plus blur-fusion foreground colours) | done | `tests/test_matting.py` (the trimap, the colours, and the model plumbing with a tiny random ViTMatte); by hand with the real model on the real clip: no halo, 0.7 s per 960×540 frame on a 4-core CPU |
| Remove mode and erasing (`bbg/erase.py`: frames lined up with ORB + RANSAC homographies, filled from the nearest frames showing background, then Telea inpainting) | done | `tests/test_remove.py` (erasing the moving ball matches the true background, error under 8 levels, under half of inpainting's; a see-through hole; the CLI), the window and folder tests; by hand on the real clip: the boy erased cleanly from a moving scene, 0.24 s per frame |
| Social media: reframing, size limits, GIF (`bbg/reframe.py`) | done | `tests/test_social.py` (crop sizes, the crop following the moving ball smoothly, a 9:16 MP4 under a size, see-through and square GIFs with exact timing); by hand on the real clip: the vertical crop keeps both children in view, 1.73 MB against a 2 MB limit |
| Choosing the PyTorch build for the graphics (`windows/gpu.ps1`, `windows/torch_check.py`) | done | `tests/test_gpu.ps1` under Windows PowerShell 5.1 in the Windows CI job: which build for which card and driver (RTX 40 and 50, GTX 10, Titan V, old drivers, cards too old), the driver query compiling, the nvidia-smi fallback with a fake nvidia-smi; `tests/test_torch_device.py`: a card that can't compute is passed over. **Asking a real NVIDIA driver (nvcuda.dll) is untested: no GPU on that machine** |
| `BBG-Setup.exe` (Inno Setup, `windows/BBG-Setup.iss`) | done | built by the Windows CI job from BBG's tracked files, run silently there (install, check, uninstall), and published from main as the `setup-latest` release. Signed only if a `WINDOWS_CERT_PFX` secret is set; **the wizard itself has only been run silently** |
| `install.ps1`, shortcuts, Settings > Apps entry, right-click entry, `uninstall.ps1` (Windows) | done | the Windows CI job runs the README's install line on a GitHub Windows machine (CPU PyTorch, no model), checks the shortcuts, Apps entry and right-click entry, starts BBG with `pythonw` and a project and reads its log, updates with the same line, and uninstalls. **No GPU, and no real model, on that machine** |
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
bbg-cli export clip.bbg reel.mp4 --format h264 --background blur --shape 9:16 --max-mb 25
bbg-cli export clip.bbg loop.gif --format gif --shape 1:1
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
  windows.py         Start menu / Desktop shortcuts, the Settings > Apps entry, the right-click entry
  gui/               PySide6 window (simple.py: welcome screen, Remove background dialog); the
                     engine thread that owns the model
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
- Windows and Linux: SAM 3 through transformers on PyTorch, `facebook/sam3`, downloaded from ModelScope's copy (no account) into `%LOCALAPPDATA%\BBG\models\sam3` (`~/.cache/bbg/models/sam3` on Linux), each file checked against its SHA-256 (`WEIGHTS` in `sam3_torch.py`); Hugging Face's gated copy is the fallback. transformers has SAM 3 but not 3.1, which adds joint multi-object tracking, so many objects track more slowly.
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
- **SAM weights** (3.1 on macOS, 3 elsewhere): Meta's SAM License, not Apache-2.0. They are downloaded at first run, after a prompt, and never shipped with BBG. `facebook/sam3` is gated on Hugging Face; BBG downloads ModelScope's copy, checked to be the same files (the small files' git ids against Meta's repository, the weights' sizes, and the weights' SHA-256 against a second copy).
- **The SAM code in mlx-vlm and transformers:** both projects are permissively licensed (MIT and Apache-2.0), but their SAM ports derive from Meta's SAM 3 code.
- **PyTorch:** BSD-3-Clause. Its CUDA builds include NVIDIA's redistributable CUDA libraries, under NVIDIA's licence.
- **FFmpeg:** PyAV's prebuilt wheels bundle an FFmpeg build that includes GPL encoders (x264, x265). Before distributing a packaged app, either meet the GPL for that bundle or build PyAV against an LGPL FFmpeg.

### Known limitations

- **No real-weight results yet.** Mask quality, speed and peak memory are unmeasured on either platform until Phase 0.
- **Windows runs SAM 3, not 3.1.** Same results per object, slower with many objects.
- **On Windows, only NVIDIA and Intel Arc graphics are used.** AMD graphics, and ARM (Snapdragon) PCs, aren't supported: AMD runs on the CPU, slowly, and ARM PCs are refused by the installer.
- **Short phrases only.** SAM is built for short phrases. For "the man on the left", type "man" and untick the others.
- **Duplicate objects.** Re-detection can create a duplicate when a tracked object re-emerges somewhere its track didn't follow: it appears as e.g. "ball 2". Both are kept by default, so the output is right. Use *Merge into…* to tidy the list.
- **Fast quality is approximate.** It tracks every other frame and averages the skipped frames from their neighbours. Fast motion will lag on those frames.
- **Shadows and reflections aren't included.** They aren't part of the object (SCOPE §13).
- **Installing needs Terminal (Mac) or PowerShell (Windows) once.** A downloaded app opens without that only if it is signed: on macOS with an Apple Developer ID and notarisation, on Windows with a code-signing certificate. Until then the installers build BBG locally instead.
