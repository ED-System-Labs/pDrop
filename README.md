# pDrop

A lightweight Python desktop app for downloading videos and audio from links, with batch downloads, a simple GUI, and customizable download locations.

**Drop links. Download videos and audio.**

Version: **0.1.0** · Python/Tkinter · Download engine: yt-dlp

## Download and run

When a Windows release is available, download `pDrop-<version>.zip` from [Releases](https://github.com/ED-System-Labs/pDrop/releases), extract it once, and open `pDrop.exe`.

The Windows release is one portable executable. You can move or copy `pDrop.exe` anywhere without keeping an `_internal` folder or separate DLL/tool files beside it. Python, Tk, yt-dlp, FFmpeg/ffprobe, QuickJS, and the required runtime components are bundled inside the EXE and unpacked privately at runtime when needed.

Windows x64 is the initial release target.

## Using pDrop

1. Paste one or more links, **one per line**. Duplicate identical links are removed.
2. Choose a destination with **Browse**. pDrop remembers the last folder and download mode.
3. Select **Video (best available)**, **Audio (MP3)**, or **Audio (original format)**.
4. Click **Download All**, or press **Enter** in the links box. Use **Shift+Enter** for another line; **Ctrl+Enter** also starts downloading.
5. Watch each link's status and overall progress. Use **Open Folder** to view downloads.

Links download sequentially on a background thread so the GUI remains responsive. Failed links do not stop the rest of the queue, and **Retry Failed** retries only failed links using the current settings.

Use **Clear** above the links box to empty pasted links manually. Use **Clear Results** to remove the download history shown in the current window, or **Remove Selected** to remove one row. Right-click the links box for Paste/Copy/Cut/Clear actions. Right-click a result to open its folder, copy its link/details, remove it, or clear all results. Double-click a result to open its download folder.

**Stop After Current** finishes the current URL before stopping the remaining queue. If that URL is a playlist, the playlist finishes first. Closing during a download offers the same finish-then-close behavior.

Playlists are off by default. A video URL containing playlist parameters downloads only that video unless **Download full playlists** is enabled. The overall counter counts submitted URLs rather than individual playlist entries.

Video mode preserves the best available streams. Separate video/audio streams are merged into MKV without re-encoding. MP3 mode converts audio at a target 192 kbps. Original-audio mode extracts audio without forcing MP3.

Support depends on yt-dlp and the source site. Some sites require authentication or may reject downloads.

## Appearance and settings

pDrop uses only built-in Tk/ttk for its interface so the GUI stays lightweight. **Settings** includes four persistent appearance choices:

- **System** — follows the Windows application light/dark preference when pDrop starts.
- **Light** — modern light appearance.
- **Dark** — modern dark appearance.
- **Clam (OG Beta)** — keeps the original pDrop beta color/style feel for users who prefer it.

The current window size is remembered. Settings also includes:

- **Clear pasted links when a download starts** — off by default. pDrop captures the links first, then clears the input box.
- **Clear previous results when a new download starts** — on by default to preserve the original behavior. Turn it off to retain earlier rows until you clear them manually.

The header shows the current version and provides **Settings** and **About**. About displays the version and includes **Check for Updates** and **GitHub** buttons. Check for Updates currently opens the GitHub Releases page for manual update checking.

Preferences are stored outside the project: `%APPDATA%\pDrop\settings.json` on Windows, `~/Library/Application Support/pDrop/settings.json` on macOS, and `$XDG_CONFIG_HOME/pDrop/settings.json` (or `~/.config/pDrop/settings.json`) on Linux. Links and download history are not persisted.

## Run from source

Source dependency files are kept together in the `requirements/` folder. Choose the file that matches your environment manager.

### Conda-compatible environments

Use `requirements/conda-requirements.yml` with Conda, Miniconda, Miniforge, Mamba, Micromamba, or an IDE that supports Conda environment YAML files.

```powershell
conda env create -f requirements/conda-requirements.yml
conda activate pdrop
python pDrop.py
```

To apply later dependency changes:

```powershell
conda env update -n pdrop -f requirements/conda-requirements.yml
```

The Conda file installs Python, Tk, yt-dlp, yt-dlp-ejs, FFmpeg/ffprobe, Deno, and PyInstaller together. Deno is the recommended JavaScript runtime for normal source use. The Windows packaged build substitutes QuickJS to reduce executable size and one-file startup overhead.

Plain pip/venv, Poetry, Pipenv, and similar non-Conda tools do **not** directly install a Conda YAML file.

### pip, venv, and other pip-compatible environments

Use `requirements/pip-requirements.txt` for the Python packages:

```powershell
python -m pip install -r requirements/pip-requirements.txt
python pDrop.py
```

A pip-based source installation must also have Tk/tkinter support, FFmpeg including `ffprobe`, and a supported JavaScript runtime such as Deno available on the system/PATH. These can be installed through the operating system/package manager or directly from their upstream projects.

Both requirements files are conveniences. You may install the dependencies manually one at a time instead.

Users downloading the Windows `pDrop.exe` release do not need Python, either requirements file, or a separate environment.

## Build with GitHub Actions

The workflow is `.github/workflows/build.yml`. It is intentionally manual (`workflow_dispatch`): pushes, pull requests, and tags do not automatically start builds.

1. Open **Actions → Build Windows app → Run workflow**.
2. Select the branch to test. Leave **tag** blank for a branch build, or enter an existing matching version tag for a release build.
3. Leave **draft_release** unchecked for a normal test build.
4. After success, download the artifact named `pDrop-<version>`. GitHub provides one ZIP containing only `pDrop.exe`.

The workflow creates the Conda build environment, builds a PyInstaller **one-file** EXE, and runs a packaged-app smoke check with Conda removed from PATH. The temporary smoke-test JSON is not included in the downloadable app. The old standalone `tests/` directory is intentionally not present on this branch; validation is currently the packaged smoke test plus manual feature testing.

For a release, update `version.py`, commit the intended code, create/push the matching tag, then run the workflow with that tag and **draft_release** enabled. Review the resulting draft before publishing it. The draft contains one `pDrop-<version>.zip`, which contains only `pDrop.exe`.

## Lightweight Windows build

The Windows build is deliberately optimized around the single-portable-EXE goal:

- PyInstaller `--onefile` keeps all runtime files behind one `pDrop.exe`.
- The packaged build uses **QuickJS** instead of bundling the much larger Deno executable.
- Python bytecode is built with optimization enabled.
- obvious unused test/documentation modules are excluded from the frozen application.
- UPX/aggressive binary stripping is intentionally avoided to reduce compatibility and antivirus-risk tradeoffs.
- The finished EXE is smoke-tested before GitHub uploads it.

Because a one-file PyInstaller application must unpack its embedded runtime into a private temporary directory when launched, some startup overhead is inherent. Reducing the embedded payload reduces both file size and the amount of data that must be unpacked. Actual size/startup improvements should be measured from a fresh Windows workflow build rather than assumed.

`pDrop.exe` also receives normal Windows file metadata from `version.py`, including product name, version, description, original filename, and ED-System-Labs company name.

## Windows SmartScreen

New or unsigned Windows executables may show a Microsoft Defender SmartScreen warning such as **Windows protected your PC** or require **Run anyway**. File metadata improves identification but is not a digital signature and cannot guarantee removal of SmartScreen warnings. Long-term public distribution should use trusted code signing or another trusted distribution route.

## Versioning

`version.py` is the single source of truth for the pDrop application/release version. Update it when preparing a new release. The value is reused by the GUI, Windows file metadata, workflow validation, artifact naming, and release ZIP naming. `pDrop.py` and `pDrop.exe` themselves keep stable filenames so a newer EXE can simply replace an older one.

## Project files

| File | Purpose |
|---|---|
| `pDrop.py` | Tkinter GUI, desktop entry point, themes, dialogs, and worker event handling |
| `downloader.py` | Reusable yt-dlp download queue, independent of the GUI |
| `settings.py` | Persistent user preferences |
| `version.py` | Single app/release/version-metadata source |
| `requirements/conda-requirements.yml` | Full Conda-compatible source/build environment |
| `requirements/pip-requirements.txt` | Python dependencies for pip/venv-style environments |
| `build_windows.py` | Optimized single-file Windows packaging and smoke validation |
| `.github/workflows/build.yml` | Manual build and optional draft release |

pDrop is developed separately from pConvert. Its downloader module can be reused elsewhere without bringing along the Tkinter interface.

## License

pDrop's own code is licensed under the [MIT License](LICENSE). Bundled components retain their own licenses; see [third-party notices](THIRD_PARTY_NOTICES.md).
