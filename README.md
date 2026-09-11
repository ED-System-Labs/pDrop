# pDrop

A Python desktop app for downloading videos and audio from links, with batch downloads, a simple GUI, and customizable download locations.

**Drop links. Download videos and audio.**

Version: **0.1.0** · Python/Tkinter · Download engine: yt-dlp

## Download and run

When a Windows release is available, download `pDrop-<version>.zip` from [Releases](https://github.com/ED-System-Labs/pDrop/releases), extract it once, and open `pDrop.exe`.

The Windows release is a single portable executable. You can move or copy `pDrop.exe` anywhere on the system without keeping an `_internal` folder or separate DLL/tool files beside it. Python, yt-dlp, FFmpeg/ffprobe, Deno, Tk, and required runtime components are bundled inside the executable and unpacked privately at runtime as needed.

Windows x64 is the initial release target; no Android build is included.

## Using pDrop

1. Paste one or more links, **one per line**. Duplicate identical links are removed.
2. Choose a destination with **Browse**. pDrop remembers the last folder and mode.
3. Select **Video (best available)**, **Audio (MP3)**, or **Audio (original format)**.
4. Click **Download All**, or press **Enter** in the links box. Use **Shift+Enter** for another line; **Ctrl+Enter** also starts downloading.
5. Watch each link's status and the overall progress. Use **Open Folder** to view the downloads. Select a row to see its latest details or error.

Use **Clear Links** to empty the pasted-links box manually. Use **Clear Results** to remove completed, failed, or stopped entries from the results table without starting another download.

The **Settings** button includes two persistent cleanup preferences:

- **Clear pasted links when a download starts** — off by default. pDrop captures the submitted links first and then clears the input box.
- **Clear previous results when a new download starts** — on by default to preserve the original behavior. Turn it off if you want previous completed/failed rows to remain until you press **Clear Results**.

Links download one after another on a background thread. The window remains responsive, failed links do not stop the remaining queue, and **Retry Failed** retries only failed links using the currently selected settings.

**Stop After Current** finishes the current URL before stopping the remaining queue. If that URL is a playlist, the playlist finishes first. Closing during a download offers the same finish-then-close behavior. To run stopped links later, paste them again or click Download All; completed files are not overwritten.

Playlists are off by default. A video URL with playlist parameters downloads only that video. A playlist-only link requires **Download full playlists**. The overall counter counts submitted URLs, not individual playlist videos.

Video mode preserves the best available streams. Separate video/audio streams are merged into MKV without re-encoding; a source already containing both streams keeps its original container. MP3 mode converts audio at a target 192 kbps. Original-audio mode extracts audio without forcing MP3.

Support depends on yt-dlp and the source site. This first version does not offer login/cookie entry, quality selection, live-recording controls, or simultaneous URL downloads. Some sites require authentication or may reject downloads.

## Run from source

Source dependency files are kept together in the `requirements/` folder. Choose the file that matches the environment manager you use.

### Conda, Miniconda, Miniforge, Mamba, Micromamba, and compatible IDEs

Use `requirements/conda-requirements.yml`. YAML files support comments, so the file also explains what it installs and which tools can use it.

It installs the complete pDrop source/build environment in one step, including Python, Tk, yt-dlp, yt-dlp-ejs, FFmpeg/ffprobe, Deno, and PyInstaller.

From the project directory:

```powershell
conda env create -f requirements/conda-requirements.yml
conda activate pdrop
python pDrop.py
```

To apply later dependency changes:

```powershell
conda env update -n pdrop -f requirements/conda-requirements.yml
```

The same YAML is also suitable for environment managers and IDEs that explicitly support Conda environment YAML files. Plain pip/venv, Poetry, Pipenv, and similar non-Conda tools do **not** directly install a Conda YAML file.

### pip, venv, and other pip-compatible environments

Use `requirements/pip-requirements.txt` for the Python dependencies:

```powershell
python -m pip install -r requirements/pip-requirements.txt
python pDrop.py
```

The pip requirements file installs the Python packages together, but pip does not provide the complete external runtime stack. A source installation using this route must also have:

- Tk / tkinter support for the Python installation
- FFmpeg, including `ffprobe`
- Deno 2 or newer

Those external tools can be installed with the operating system's package manager or directly from their upstream projects.

Both requirements files are conveniences, not restrictions. Users may install every dependency manually one by one instead and then run `python pDrop.py`.

Users downloading the normal Windows `pDrop.exe` release do not need either requirements file or any separate Python/environment setup.

Preferences are stored outside the project: `%APPDATA%\pDrop\settings.json` on Windows, `~/Library/Application Support/pDrop/settings.json` on macOS, and `$XDG_CONFIG_HOME/pDrop/settings.json` (or `~/.config/pDrop/settings.json`) on Linux. Links and download history are not persisted by pDrop.

## Build manually with GitHub Actions

The workflow is `.github/workflows/build.yml`. Its only trigger is `workflow_dispatch`: **pushes, pull requests, and tags do not start builds**.

1. Open **Actions → Build Windows app → Run workflow**.
2. Select a branch. Leave **tag** blank to build that branch's selected commit, or enter an existing tag such as `0.1.0` to build that exact tag.
3. Leave **draft_release** unchecked for a normal test build.
4. After it succeeds, download the artifact named `pDrop-<version>`. GitHub downloads it as one ZIP containing only `pDrop.exe`.

The workflow creates its build environment from `requirements/conda-requirements.yml`, creates a single-file Windows app with PyInstaller, and runs a packaged-app smoke check with Conda removed from PATH. That check verifies the bundled downloader dependencies and that the Tkinter window can initialize. Its temporary JSON report is not included with the downloadable app.

The old standalone `tests/` suite is intentionally not included on this branch. Validation is currently focused on the packaged executable plus manual feature testing.

For a release:

1. Update `version.py`, commit the intended code, and create/push a matching tag.
2. Run the workflow with that **existing tag** and **draft_release** checked.
3. Review the resulting draft and the dependency notices/source requirements described in `THIRD_PARTY_NOTICES.md`, then publish when ready.

The draft release contains one `pDrop-<version>.zip`, and that ZIP contains only `pDrop.exe`.

Tags may use `0.1.0` or `v0.1.0`; their version must match `version.py`. The workflow never creates or moves tags, changes an existing release, or publishes a release automatically.

## Local build

In the activated environment on Windows:

```powershell
python build_windows.py
```

The build outputs `dist/pDrop.exe`, validates the packaged executable, and copies the validated executable to `release/pDrop.exe` for GitHub Actions. Website changes can require a newer yt-dlp release: update the yt-dlp/EJS pins together in the appropriate requirements files, test manually, bump `version.py`, and rebuild.

`pDrop.exe` also receives normal Windows file metadata from `version.py`, including the product name, version, description, original filename, and ED-System-Labs company name. This improves file identification in Windows properties, but it is not a digital signature.

## Windows SmartScreen

New or unsigned Windows executables may show a Microsoft Defender SmartScreen warning such as **Windows protected your PC** or require **Run anyway**. This warning is based on application/file reputation and does not by itself mean pDrop contains malware.

The build includes normal Windows version metadata, but metadata alone cannot create SmartScreen publisher reputation. Long-term public distribution should use a trusted Authenticode/code-signing identity or another trusted distribution route. Early unsigned builds may continue to show SmartScreen warnings.

## Project files

| File | Purpose |
|---|---|
| `pDrop.py` | Tkinter GUI, desktop entry point, and background-worker event handling |
| `downloader.py` | Reusable download queue, independent of the GUI |
| `settings.py` | Persistent preferences, including cleanup behavior |
| `version.py` | Single app/build/version-metadata source |
| `requirements/conda-requirements.yml` | Full Conda-compatible source/build environment |
| `requirements/pip-requirements.txt` | Python dependencies for pip/venv-style environments |
| `build_windows.py` | Single-file Windows packaging and bundled dependency validation |
| `.github/workflows/build.yml` | Manual build and optional draft release |

pDrop is developed separately from pConvert. Its downloader module can be reused in pConvert later without bringing along the Tkinter interface.

## License

pDrop's own code is licensed under the [MIT License](LICENSE). Bundled components retain their own licenses; see [third-party notices](THIRD_PARTY_NOTICES.md).
