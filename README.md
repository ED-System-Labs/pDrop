<div align="center">

[![Download pDrop](https://img.shields.io/badge/Download-pDrop-2867E8?style=for-the-badge&logo=github&logoColor=white)](https://github.com/ED-System-Labs/pDrop/releases)
[![Report an Issue](https://img.shields.io/badge/Report-an_Issue-D73A49?style=for-the-badge&logo=github&logoColor=white)](https://github.com/ED-System-Labs/pDrop/issues)
[![View Source](https://img.shields.io/badge/View-Source-24292F?style=for-the-badge&logo=github&logoColor=white)](https://github.com/ED-System-Labs/pDrop)

</div>

# pDrop

**Drop links. Download videos and audio.**

A lightweight Python desktop app for downloading videos and audio from links, with batch downloads, a simple GUI, and customizable download locations.

## Download and run

When a release is available, download `pDrop-<version>.zip` from [Releases](https://github.com/ED-System-Labs/pDrop/releases), extract it once, and then open `pDrop.exe`.

Windows is the initial release target and the windows is the only platform this has been tested on so far.  

## Using pDrop

1. Paste one or more links, one per line.
2. Choose a destination with **Browse**.
3. Select **Video**, **MP3**, or **Original Audio**.
4. Click **Download All**.
5. Follow progress in the **Downloads** list.

Duplicate links are removed automatically. pDrop remembers your destination, mode, appearance, and saved preferences.

## Download options

| Option | Purpose |
| --- | --- |
| **Video (best available)** | Downloads best video/audio streams and merges separate streams into MKV without re-encoding |
| **Audio (MP3)** | Converts extracted audio to MP3 at a target 192 kbps |
| **Audio (original format)** | Extracts audio without forcing MP3 |
| **Download playlists / multi-video pages** | Enables supported playlists and pages containing multiple videos |

## Controls

| Control | Purpose |
| --- | --- |
| **Retry Failed** | Retries failed downloads only |
| **Stop After Current** | Finishes the current item, then stops the remaining queue |
| **Resume Queue** | Cancels a pending stop and continues downloading |
| **Clear** | Clears pasted links |
| **Clear Results** | Clears displayed download history only |
| **Remove Selected** | Removes selected results without deleting files |
| **Select All** | Selects all result rows |
| **Delete Files** | Deletes files associated with selected results after confirmation |
| **Open Folder** | Opens the download destination |
| **Shift+Enter** | Adds another link line |
| **Ctrl+Enter** | Starts downloading |
| **Ctrl+A** | Selects all download results |
| **Double-click result** | Opens that result's folder |

Right-click the **Links** box for Paste/Copy/Cut/Clear actions. Right-click download results for folder, copy, selection, removal, clearing, and file-deletion options.

Downloads run sequentially in the background so the GUI stays responsive. Failed items do not stop the queue, and closing during a download can finish the current item before stopping and closing.

**Remove Selected** and **Clear Results** only change the GUI. **Delete Files** removes the actual downloaded files from disk.

## Appearance and settings

**Settings** includes four persistent appearance choices:
- **System** — follows the Windows application light/dark preference when pDrop starts.
- **Light** — modern light appearance.
- **Dark** — modern dark appearance.
- **Clam (OG Beta)** — keeps the original pDrop beta color/style feel for users who prefer it.

The current window size is remembered automatically. 
Settings also includes options to enable/disable:

- **Clear pasted links when a download starts** — off by default. pDrop captures the links first, then clears the input box.
- **Clear previous results when a new download starts** — on by default to preserve the original behavior. Turn it off to retain earlier rows until you clear them manually.

## Run from source

Source dependency files are kept together in the `requirements/` folder. Choose the file that matches your environment manager. Detailed steps not provided per enviornment as this project focuses on providing an interface (GUI) for those who don't want to or know how to use just yt-dlp i.e. in a terminal. 
If requested, more detailed steps for running from source can be added either here or to a seperate file in this repo detailing all the necessary steps for running from source. 

## Windows SmartScreen

New or unsigned Windows executables may show a Microsoft Defender SmartScreen warning such as **Windows protected your PC** or require **Run anyway**. File metadata improves identification but is not a digital signature and cannot guarantee removal of SmartScreen warnings. Long-term goals will include usage of trusted code signing or another trusted distribution route to avoid this pop up screen/step of using pDrop from/with its exe format. 

## Project files

pDrop/ 
├── pDrop.py 
├── downloader.py 
├── settings.py 
├── version.py 
├── build_windows.py 
│ 
├── requirements/ 
│ 	├── conda-requirements.yml 
│ 	└── pip-requirements.txt 
│ 
└── .github/ 
	└── workflows/ 
		└── build.yml
		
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

