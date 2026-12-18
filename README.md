<div align="center">

[![Download pDrop](https://img.shields.io/badge/Download-pDrop-2867E8?style=for-the-badge&logo=github&logoColor=white)](https://github.com/ED-System-Labs/pDrop/releases)

</div>

# pDrop

**Drop links. Download videos and audio.**

A lightweight desktop app for downloading video, audio, and readable caption transcripts from links. Choose one or more output formats per link, manage a download queue, and revisit past downloads without using a terminal.

## Download and run

Download the newest `pDrop-<version>.zip` from [Latest Release](https://github.com/ED-System-Labs/pDrop/releases/latest), extract it once, and then open `pDrop.exe`.

The Windows release is a portable single executable: no installation, separate runtime files, or `_internal` folder is required. Windows is currently the only tested platform for the packaged app.

## What's new in 0.4.0

- Choose video, MP3, original audio, or caption transcripts (TXT) independently for each link, including multiple outputs per link.
- Resume stopped queues, retry failures, or download selected results again without losing the requested format.
- Browse persistent download history, copy or re-download links, and remove entries without deleting files.
- View richer live progress, open downloaded files, paste links with one click, and configure existing-file behavior and completion alerts.
- Check for updates manually and copy diagnostics from About.

## Experimental 0.5.0 branch

This branch builds on 0.4.0 and is not a published release. New experimental features include searchable download results and history, TXT link import/export, optional history recording, maximum video resolution, MP3 bitrate, MP4 preference, and caption-language settings. Settings are grouped into theme-aware tabs. The main workspace uses a compact side-by-side link and output area, with an expanding results table and separate search and action rows. Open **Help** for a complete offline user guide with illustrated interface references and topic navigation, plus an interactive tutorial that practices the core download workflow with fictional data and simulated progress. The tutorial never accesses the network or changes real files, settings, history, or clipboard contents. Existing output preferences and history files remain compatible.

- Result filters only change what is visible. **Clear Results** clears all session rows, and **Retry Failed** includes hidden failed rows.
- History export writes selected links, or the visible search results when nothing is selected, to a text file. URLs may contain private information.
- Disabling history recording stops recording new attempts without deleting earlier history. Clear All removes old records.
- Video quality limits are maximums, not guarantees. Prefer MP4 allows fallback to other formats. Captions must be available in the selected language; automatic retains the existing default behavior.
- On an unexpected queue error, unfinished jobs can be resumed. Caption conversion has a timeout and removes repeated rolling caption lines.

## Using pDrop

1. Paste one or more links, one per line, or use **Paste**.
2. Choose a destination with **Browse**.
3. Choose the default format. For different or multiple outputs, open **Custom Formats**, select one or more links, tick the outputs, and click **Apply to selected**. **Use main format** resets an override.
4. Click **Download All**.
5. Follow live title, progress, transfer size, speed, and ETA details in the **Downloads** area when available.

Duplicate links are removed automatically. pDrop remembers your destination, mode, playlist preference, appearance, accent, existing-file behavior, and saved preferences.

## Download options

| Option | Purpose |
| --- | --- |
| **Video (best available)** | Downloads best video/audio streams and merges separate streams into MKV without re-encoding |
| **Audio (MP3)** | Converts extracted audio to MP3 at a target 192 kbps |
| **Audio (original format)** | Extracts audio without forcing MP3 |
| **Caption transcript (TXT)** | Saves readable caption text without media or timestamps. Uses available manual or automatic captions (English preferred, otherwise another available language); does not transcribe speech when captions are missing. |
| **Download playlists / multi-video pages** | Enables supported playlists and pages containing multiple videos |
| **Existing files** | Choose whether to keep/skip an existing output, overwrite it, or save a new copy |

## Controls

| Control | Purpose |
| --- | --- |
| **Download All** | Downloads all links currently entered |
| **Download Selected** | Re-downloads only selected result rows |
| **Retry Failed** | Retries failed downloads only |
| **Stop After Current** | Finishes the current item, then stops the remaining queue |
| **Resume Queue** | Cancels a pending stop before the current item finishes |
| **Resume Remaining** | Starts the links that were left stopped after the queue has ended |
| **History** | Opens persistent attempted-download history saved between sessions |
| **Paste** | Pastes clipboard contents into the Links box |
| **Clear** | Clears pasted links |
| **Clear Results** | Clears visible result rows only; persistent history is kept |
| **Remove Selected** | Removes selected visible results without deleting files or history |
| **Select All** | Selects all visible result rows |
| **Delete Files** | Deletes files associated with selected results after confirmation |
| **Open File** | Opens the tracked downloaded file for one selected result |
| **Open Folder** | Opens the download destination |
| **Shift+Enter** | Adds another link line |
| **Ctrl+Enter** | Starts downloading |
| **Ctrl+A** | Selects all download results |
| **Ctrl+R** | Downloads selected result rows again |
| **Delete** | Removes selected visible result rows |
| **Enter / Double-click result** | Opens its downloaded file when available, otherwise its folder |

Right-click the **Links** box for Paste/Copy/Cut/Clear actions. Right-click download results for file/folder opening, re-downloading, copying, selecting, removal, clearing, and file-deletion options.

Each link/format pair has a separate result and history entry. If a format fails, the others continue. Retry, resume, and history downloads retain the requested format; Stop After Current finishes the current output.

Downloads run sequentially in the background so the GUI stays responsive. Failed items do not stop the queue, and closing during a download can finish the current item before stopping and closing.

**Remove Selected** and **Clear Results** only change the current GUI. **Delete Files** removes the actual downloaded files from disk. Persistent **History** is managed separately.

## Download history

pDrop keeps a persistent history of attempted links between sessions. The History window supports:

- selecting individual or all entries
- copying saved links
- downloading selected history entries again
- deleting selected history entries
- clearing all saved history without deleting downloaded files
- configurable history retention of 100, 500, 1,000, or unlimited entries

History is stored locally in the normal pDrop application-data folder (on Windows, `%APPDATA%\pDrop\history.json`), separate from the portable executable. Saved links can contain private information; use **Clear All** to remove the stored history.

## Appearance and settings

**Settings** includes four persistent appearance choices:
- **System** — follows the Windows application light/dark preference when pDrop starts.
- **Light** — modern light appearance.
- **Dark** — modern dark appearance.
- **Clam (OG Beta)** — keeps the original pDrop beta color/style feel for users who prefer it.

Accent choices include Windows accent, Blue, Emerald, Violet, Rose, and Amber.

The current window size is remembered automatically. Settings also includes options for:

- existing-file behavior: keep/skip, overwrite, or save a new copy
- playlist / multi-video downloading
- clearing pasted links when a download starts
- clearing previous visible results when a new download starts
- optional completion alert when a queue finishes
- persistent history retention limit

## About and updates

The **About** dialog shows the current pDrop version and provides:

- **Check for Updates** — compares the installed version with GitHub's latest published release
- **Latest Release** — opens the latest GitHub release page for manual download
- **Copy Diagnostics** — copies pDrop, Python, yt-dlp, JavaScript runtime, FFmpeg, and FFprobe information for troubleshooting
- **GitHub** — opens the project repository

Updates remain manual; pDrop does not replace its own executable automatically.

## Run from source

Source dependency files are kept together in the `requirements/` folder. Choose the file that matches your environment manager. Detailed steps are not provided per environment because this project focuses on providing a GUI for users who do not want to use yt-dlp directly in a terminal.

If requested, more detailed source-install steps can be added separately.

## Windows SmartScreen

New or unsigned Windows executables may show a Microsoft Defender SmartScreen warning such as **Windows protected your PC** or require **Run anyway**. File metadata improves identification but is not a digital signature and cannot guarantee removal of SmartScreen warnings. A future trusted code-signing or distribution route may reduce this friction.

## Project files

| File | Purpose |
|---|---|
| `pDrop.py` | Tkinter GUI, desktop entry point, themes, dialogs, queue controls, history UI, and worker event handling |
| `help_guide.py` | Read-only offline user guide, topic navigation, and theme-aware interface illustrations |
| `tutorial.py` | Isolated interactive practice session with simulated downloads and guided controls |
| `downloader.py` | Reusable yt-dlp download queue, progress reporting, and output handling independent of the GUI |
| `settings.py` | Persistent preferences and download-history storage |
| `version.py` | Single app/release/version-metadata source |
| `assets/pDrop.ico` | Windows application/executable icon bundled inside `pDrop.exe` |
| `requirements/conda-requirements.yml` | Full Conda-compatible source/build environment |
| `requirements/pip-requirements.txt` | Python dependencies for pip/venv-style environments |
| `build_windows.py` | Optimized single-file Windows packaging and smoke validation |
| `.github/workflows/build.yml` | Manual Windows build, regression checks, and optional draft release with one versioned ZIP |
| `tests/test_queue.py` | Offline regression tests for downloads, captions, queue resumption, and history |

pDrop is developed separately from pConvert. Its downloader module can be reused elsewhere without bringing along the Tkinter interface.

## License & Third-party components

pDrop's own code is licensed under the [MIT License](LICENSE). Bundled components retain their own licenses. Dependencies retain their own licenses; pDrop's MIT license does not replace them.

The Windows single-file build includes Python/Tk, yt-dlp, yt-dlp-ejs, FFmpeg/ffprobe, QuickJS, and their required runtime components inside `pDrop.exe`. PyInstaller extracts bundled runtime files to a private temporary location while the app is running; users do not need to keep separate DLLs, tools, or an `_internal` folder beside the executable.

Normal source installations may use Deno instead of QuickJS. The Windows build intentionally substitutes QuickJS because it provides the JavaScript runtime yt-dlp needs with a much smaller packaged footprint.

- [Python license](https://docs.python.org/3/license.html)
- [yt-dlp licensing](https://github.com/yt-dlp/yt-dlp#license)
- [yt-dlp-ejs](https://github.com/yt-dlp/ejs)
- [FFmpeg legal information](https://ffmpeg.org/legal.html)
- [QuickJS](https://bellard.org/quickjs/)
- [Deno license](https://github.com/denoland/deno/blob/main/LICENSE.md) (source-install runtime)

FFmpeg's applicable license depends on its build configuration and enabled libraries. Before publishing a binary release, review the actual bundled packages and provide any corresponding source/build materials required by their licenses. The optional release workflow creates a draft for this review; it never publishes the release automatically.
