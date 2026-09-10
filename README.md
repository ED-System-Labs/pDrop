# pDrop

A Python desktop app for downloading videos and audio from links, with batch downloads, a simple GUI, and customizable download locations.

**Drop links. Download videos and audio.**

Version: **0.1.0** · Python/Tkinter · Download engine: yt-dlp

## Download and run

When a Windows release is available, download `pDrop-<version>-windows-x64.zip`
from [Releases](https://github.com/ED-System-Labs/pDrop/releases), extract the
entire ZIP, and open `pDrop.exe` inside the `pDrop` folder.

Keep the EXE and its `_internal` folder together. The portable build includes
Python, yt-dlp, FFmpeg/ffprobe, and Deno; users do not need to install Python or
use a terminal. The first Windows build is pending validation through the manual
workflow. Windows x64 is the initial release target; no Android build is included.

## Using pDrop

1. Paste one or more links, **one per line**. Duplicate identical links are removed.
2. Choose a destination with **Browse**. pDrop remembers the last folder and mode.
3. Select **Video (best available)**, **Audio (MP3)**, or **Audio (original format)**.
4. Click **Download All**, or press **Enter** in the links box. Use **Shift+Enter**
   for another line; **Ctrl+Enter** also starts downloading.
5. Watch each link's status and the overall progress. Use **Open Folder** to view
   the downloads. Select a row to see its latest details or error.

Links download one after another on a background thread. The window remains
responsive, failed links do not stop the remaining queue, and **Retry Failed**
retries only failed links using the currently selected settings.

**Stop After Current** finishes the current URL before stopping the remaining
queue. If that URL is a playlist, the playlist finishes first. Closing during a
download offers the same finish-then-close behavior. To run stopped links later,
paste them again or click Download All; completed files are not overwritten.

Playlists are off by default. A video URL with playlist parameters downloads
only that video. A playlist-only link requires **Download full playlists**.
The overall counter counts submitted URLs, not individual playlist videos.
If a playlist entry fails, that URL is marked failed and the next submitted URL
continues; retrying it retains already downloaded files.

Video mode preserves the best available streams. Separate video/audio streams
are merged into MKV without re-encoding; a source already containing both streams
keeps its original container. MP3 mode converts audio at a target 192 kbps.
Original-audio mode extracts audio without forcing MP3. Conversion cannot improve
the source's original quality. Audio filenames include `- audio` or `- MP3` so
audio conversion does not consume a video previously saved in the same folder.
Per-file percentage may restart for the separate
audio stream or next playlist entry; **Processing** means merging/conversion is
still underway, not that the finished file is ready.

Support depends on yt-dlp and the source site. This first version does not offer
login/cookie entry, quality selection, live-recording controls, or simultaneous
URL downloads. Some sites require authentication or may reject downloads.

## Run from source (Conda recommended)

From the project directory in Conda PowerShell:

```powershell
conda env create -f environment.yml
conda activate pdrop
python app.py
```

This creates a separate environment and leaves your base environment alone.
`environment.yml` includes Python, Tk, yt-dlp, its EJS component, FFmpeg, Deno,
and PyInstaller. `requirements.txt` is a Python-only alternative; it does not
install the external FFmpeg/Deno executables or Tk system libraries.

To apply a changed environment file:

```powershell
conda env update -n pdrop -f environment.yml
```

Preferences are stored outside the project: `%APPDATA%\pDrop\settings.json` on
Windows, `~/Library/Application Support/pDrop/settings.json` on macOS, and
`$XDG_CONFIG_HOME/pDrop/settings.json` (or `~/.config/pDrop/settings.json`) on Linux.
Links and download history are not persisted by pDrop.

## Build manually with GitHub Actions

The workflow is `.github/workflows/build.yml`. Its only trigger is
`workflow_dispatch`: **pushes, pull requests, and tags do not start a build**.

Once the workflow has been merged into the default branch:

1. Open **Actions → Build Windows app → Run workflow**.
2. Select a branch. Leave **tag** blank to build that branch's selected commit,
   or enter an existing tag such as `0.1.0` to build that exact tag.
3. Leave **draft_release** unchecked for a test build.
4. After it succeeds, download the artifact from the workflow run. Extract the
   artifact ZIP, then extract the enclosed portable app ZIP.

The workflow installs dependencies through conda-forge, runs tests, builds a
Windows app with PyInstaller, and checks the packaged app with Conda removed from
PATH. That check opens Tk and verifies yt-dlp extractors, EJS imports, FFmpeg,
ffprobe, and Deno. A failed test/check prevents uploading a successful build.
Artifacts are retained for 30 days, subject to repository settings.

For a release:

1. Update `version.py`, commit the intended code, and create/push a matching tag.
2. Run the workflow with that **existing tag** and **draft_release** checked.
3. Review the resulting draft and the bundled dependency notices/source
   requirements described in `THIRD_PARTY_NOTICES.md`, then publish when ready.

Tags may use `0.1.0` or `v0.1.0`; their version must match `version.py`.
The workflow never creates/moves tags, changes an existing release, or publishes
a release automatically. If a release for that tag already exists, the optional
draft step fails while the build artifact remains available.

Each portable ZIP includes `build-info.json` with the app version and source
commit, `build-check.json` with packaged checks, dependency metadata/notices,
and a separate SHA-256 checksum file next to the ZIP. yt-dlp/EJS versions are
pinned together; other Conda packages resolve at build time, so builds from the
same tag are not promised to be byte-for-byte identical.

## Local build and tests

In the activated environment on Windows:

```powershell
python -m unittest discover -s tests -v
python build_windows.py
```

The tests cover invalid/multiple links, queue failure isolation, stop behavior,
playlist opt-in, settings, GUI status updates, and real video downloading/MP3
conversion using generated media served over localhost. They do not depend on
public video sites. GUI tests skip on systems without a graphical display.

The build outputs `dist/pDrop/pDrop.exe` and the portable ZIP under `release/`.
Website changes can require a newer yt-dlp release: update the yt-dlp/EJS pins
together in the dependency files, test, bump `version.py`, and rebuild.

## Project files

| File | Purpose |
|---|---|
| `app.py` | Tkinter GUI and background-worker event handling |
| `downloader.py` | Reusable download queue, independent of the GUI |
| `settings.py` | Persistent destination/mode preferences |
| `version.py` | App/build version |
| `environment.yml` | Conda development/build environment |
| `requirements.txt` | Alternative Python package installation |
| `build_windows.py` | Windows packaging and bundled dependency checks |
| `.github/workflows/build.yml` | Manual build and optional draft release |
| `tests/` | Queue, settings, GUI, and local-media integration checks |

pDrop is developed separately from pConvert. Its downloader module can be reused
in pConvert later without bringing along the Tkinter interface.

## License

pDrop's own code is licensed under the [MIT License](LICENSE).
Bundled components retain their own licenses; see [third-party notices](THIRD_PARTY_NOTICES.md).
