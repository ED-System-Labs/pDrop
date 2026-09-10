"""Reusable yt-dlp download queue. No GUI dependencies or shell commands."""

from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import Callable
from urllib.parse import urlsplit
import importlib.util
import shutil
import sys
import time


MODES = {"video": "Video (best available)", "mp3": "Audio (MP3)",
         "audio": "Audio (original format)"}


@dataclass(frozen=True)
class DownloadOptions:
    destination: Path
    mode: str = "video"
    playlist: bool = False

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError("Choose a supported output mode.")


@dataclass(frozen=True)
class DownloadEvent:
    index: int
    status: str
    title: str = ""
    percent: float | None = None
    detail: str = ""


@dataclass(frozen=True)
class DownloadResult:
    url: str
    status: str
    detail: str = ""


def parse_links(text: str) -> list[str]:
    """Accept one HTTP(S) URL per nonempty line, preserving first occurrence."""
    links = []
    for number, line in enumerate(text.splitlines(), 1):
        link = line.strip()
        if not link:
            continue
        try:
            parsed = urlsplit(link)
            valid = (parsed.scheme in {"http", "https"} and parsed.hostname
                     and not any(c.isspace() for c in link))
            # Accessing port also detects malformed ports and IPv6 addresses.
            parsed.port
        except ValueError:
            valid = False
        if not valid:
            raise ValueError(f"Line {number}: enter one complete http:// or https:// link.")
        if link not in links:
            links.append(link)
    if not links:
        raise ValueError("Paste at least one video or audio link.")
    return links


def find_tool(name: str) -> str | None:
    """Prefer shipped executables; then use the active environment's PATH."""
    filename = name + (".exe" if sys.platform == "win32" else "")
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for folder in (root / "tools", root):
        candidate = folder / filename
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def check_dependencies() -> None:
    if importlib.util.find_spec("yt_dlp") is None:
        raise RuntimeError("yt-dlp is missing. Install the project's environment.yml first.")
    missing = [name for name in ("ffmpeg", "ffprobe") if not find_tool(name)]
    if missing:
        raise RuntimeError("Missing " + ", ".join(missing)
                           + ". Install FFmpeg or use the complete pDrop release folder.")


def prepare_destination(destination: Path) -> Path:
    from tempfile import TemporaryFile
    destination = destination.expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    # Test actual write permission, including protected/readonly Windows folders.
    with TemporaryFile(dir=destination):
        pass
    return destination


def make_ydl_options(options: DownloadOptions, progress: Callable,
                     postprocess: Callable, logger: object) -> dict:
    # FFmpeg may remove its source after extraction. Separate mode filenames
    # prevent converting an existing video download in place and deleting it.
    suffix = {"video": "", "mp3": " - MP3", "audio": " - audio"}[options.mode]
    parameters = {
        "paths": {"home": str(options.destination)},
        "outtmpl": {"default": "%(title).160B [%(id)s]" + suffix + ".%(ext)s"},
        "windowsfilenames": True,
        "noplaylist": not options.playlist,
        "ignoreerrors": False,
        "overwrites": False,
        "continuedl": True,
        "quiet": True,
        "no_warnings": False,
        "noprogress": True,
        "nocolor": True,
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 3,
        "concurrent_fragment_downloads": 1,
        "progress_hooks": [progress],
        "postprocessor_hooks": [postprocess],
        "logger": logger,
    }
    ffmpeg = find_tool("ffmpeg")
    if ffmpeg:
        parameters["ffmpeg_location"] = str(Path(ffmpeg).parent)
    for runtime in ("deno", "node"):
        executable = find_tool(runtime)
        if executable:
            parameters["js_runtimes"] = {runtime: {"path": executable}}
            break
    if options.mode == "video":
        parameters.update(format="bv*+ba/b", merge_output_format="mkv")
    else:
        parameters["format"] = "ba/b"
        parameters["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3" if options.mode == "mp3" else "best",
            "preferredquality": "192",
        }]
    return parameters


def _youtube_dl(parameters: dict, allow_playlist: bool):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    class PlaylistAwareYDL(YoutubeDL):
        def process_ie_result(self, ie_result, download=True, extra_info=None):
            # noplaylist alone does not reject URLs pointing ONLY at a playlist.
            if not allow_playlist and ie_result.get("_type") in {"playlist", "multi_video"}:
                raise DownloadError("This link is a playlist. Enable 'Download full playlists' to continue.")
            return super().process_ie_result(ie_result, download, extra_info)

    return PlaylistAwareYDL(parameters)


class DownloadQueue:
    """Sequential URLs; callbacks execute on the caller's background thread.

    A stop request finishes the current URL (including its playlist), then skips
    the rest. This avoids interrupting a file write or FFmpeg conversion.
    """

    def __init__(self, options: DownloadOptions,
                 emit: Callable[[DownloadEvent], None], stop: Event | None = None,
                 factory: Callable | None = None):
        self.options = options
        self.emit = emit
        self.stop = stop or Event()
        self.factory = factory or _youtube_dl

    def run(self, links: list[str]) -> list[DownloadResult]:
        results = []
        for index, url in enumerate(links):
            if self.stop.is_set():
                self.emit(DownloadEvent(index, "Stopped", detail="Not started."))
                results.append(DownloadResult(url, "Stopped"))
                continue
            self.emit(DownloadEvent(index, "Starting", title=url))
            last_progress = 0.0
            errors = []

            def progress(data):
                nonlocal last_progress
                now = time.monotonic()
                status = data.get("status")
                if status == "downloading" and now - last_progress < 0.15:
                    return
                last_progress = now
                info = data.get("info_dict") or {}
                title = str(info.get("title") or url)
                playlist_index = info.get("playlist_index")
                if playlist_index is not None:
                    title = f"{playlist_index}: {title}"
                if status == "finished":
                    self.emit(DownloadEvent(index, "Processing", title=title,
                                            detail="Download received; finishing file…"))
                elif status == "downloading":
                    total = data.get("total_bytes") or data.get("total_bytes_estimate")
                    percent = min(100, data.get("downloaded_bytes", 0) * 100 / total) if total else None
                    details = []
                    if data.get("speed"):
                        details.append(f"{data['speed'] / 1024 / 1024:.1f} MiB/s")
                    if data.get("eta") is not None:
                        details.append(f"{data['eta']:.0f}s remaining")
                    self.emit(DownloadEvent(index, "Downloading", title, percent, " • ".join(details)))

            def postprocess(data):
                info = data.get("info_dict") or {}
                self.emit(DownloadEvent(index, "Processing", str(info.get("title") or url),
                                        detail="Merging or converting media…"))

            emit = self.emit

            class Logger:
                def debug(self, message):
                    pass

                def info(self, message):
                    pass

                def warning(self, message):
                    emit(DownloadEvent(index, "Warning", detail=str(message)))

                def error(self, message):
                    errors.append(str(message))

            try:
                parameters = make_ydl_options(self.options, progress, postprocess, Logger())
                with self.factory(parameters, self.options.playlist) as ydl:
                    code = ydl.download([url])
                if code or errors:
                    raise RuntimeError(errors[-1] if errors else "The download did not complete.")
            except Exception as error:
                detail = str(error).removeprefix("ERROR: ").strip() or type(error).__name__
                self.emit(DownloadEvent(index, "Failed", detail=detail))
                results.append(DownloadResult(url, "Failed", detail))
            else:
                self.emit(DownloadEvent(index, "Completed", percent=100,
                                        detail="Saved, or already present in the destination."))
                results.append(DownloadResult(url, "Completed"))
        return results
