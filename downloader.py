from __future__ import annotations

from dataclasses import dataclass
import importlib.util
from pathlib import Path
import shutil
import sys
import time
from threading import Event
from typing import Callable
from urllib.parse import urlsplit

MODES = {
    "video": "Video (best available)",
    "mp3": "Audio (MP3)",
    "audio": "Audio (original format)",
}

CONFLICTS = {
    "skip": "Keep existing / skip",
    "overwrite": "Overwrite existing",
    "rename": "Save a new copy",
}


@dataclass(frozen=True)
class DownloadOptions:
    destination: Path
    mode: str = "video"
    playlist: bool = False
    conflict: str = "skip"

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError("Choose a supported output mode.")
        if self.conflict not in CONFLICTS:
            raise ValueError("Choose a supported existing-file behavior.")


@dataclass(frozen=True)
class DownloadEvent:
    index: int
    status: str
    title: str = ""
    percent: float | None = None
    detail: str = ""
    files: tuple[str, ...] = ()
    downloaded_bytes: int | None = None
    total_bytes: int | None = None
    speed: float | None = None
    eta: float | None = None


@dataclass(frozen=True)
class DownloadResult:
    url: str
    status: str
    detail: str = ""
    files: tuple[str, ...] = ()
    title: str = ""


def parse_links(text: str) -> list[str]:
    """Accept one HTTP(S) URL per nonempty line, preserving first occurrence."""
    links = []
    for number, line in enumerate(text.splitlines(), 1):
        link = line.strip()
        if not link:
            continue
        try:
            parsed = urlsplit(link)
            valid = (
                parsed.scheme in {"http", "https"}
                and parsed.hostname
                and not any(c.isspace() for c in link)
            )
            parsed.port
        except ValueError:
            valid = False
        if not valid:
            raise ValueError(
                f"Line {number}: enter one complete http:// or https:// link."
            )
        if link not in links:
            links.append(link)
    if not links:
        raise ValueError("Paste at least one video or audio link.")
    return links


def find_tool(name: str) -> str | None:
    """Prefer shipped executables, then use the active environment's PATH."""
    filename = name + (".exe" if sys.platform == "win32" else "")
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for folder in (root / "tools", root):
        candidate = folder / filename
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def check_dependencies() -> None:
    if importlib.util.find_spec("yt_dlp") is None:
        raise RuntimeError(
            "yt-dlp is missing. Install the dependencies from the requirements folder first."
        )
    missing = [name for name in ("ffmpeg", "ffprobe") if not find_tool(name)]
    if missing:
        raise RuntimeError(
            "Missing "
            + ", ".join(missing)
            + ". Install the external tools manually or use the complete pDrop release."
        )


def prepare_destination(destination: Path) -> Path:
    from tempfile import TemporaryFile

    destination = destination.expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryFile(dir=destination):
        pass
    return destination


def _format_bytes(value: int | float | None) -> str:
    if value is None:
        return ""
    size = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(size) < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{size:.0f} B"
        size /= 1024
    return f"{size:.1f} TiB"


def make_ydl_options(
    options: DownloadOptions,
    progress: Callable,
    postprocess: Callable,
    logger: object,
) -> dict:
    suffix = {"video": "", "mp3": " - MP3", "audio": " - audio"}[options.mode]
    copy_suffix = " - %(epoch)s" if options.conflict == "rename" else ""
    parameters = {
        "paths": {"home": str(options.destination)},
        "outtmpl": {
            "default": (
                "%(title).150B [%(id)s]"
                + suffix
                + copy_suffix
                + ".%(ext)s"
            )
        },
        "windowsfilenames": True,
        "noplaylist": not options.playlist,
        "ignoreerrors": False,
        "overwrites": options.conflict == "overwrite",
        "continuedl": options.conflict != "overwrite",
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

    for executable_name, runtime_name in (
        ("qjs", "quickjs"),
        ("deno", "deno"),
        ("node", "node"),
    ):
        executable = find_tool(executable_name)
        if executable:
            parameters["js_runtimes"] = {runtime_name: {"path": executable}}
            break

    if options.mode == "video":
        parameters.update(format="bv*+ba/b", merge_output_format="mkv")
    else:
        parameters["format"] = "ba/b"
        parameters["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3" if options.mode == "mp3" else "best",
                "preferredquality": "192",
            }
        ]
    return parameters


def _youtube_dl(parameters: dict, allow_playlist: bool):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    class PlaylistAwareYDL(YoutubeDL):
        def process_ie_result(self, ie_result, download=True, extra_info=None):
            if (
                not allow_playlist
                and ie_result.get("_type") in {"playlist", "multi_video"}
            ):
                raise DownloadError(
                    "This link contains a playlist or multiple videos. Enable "
                    "'Download playlists / multi-video pages' to continue."
                )
            return super().process_ie_result(ie_result, download, extra_info)

    return PlaylistAwareYDL(parameters)


def _normalize_output_paths(
    candidates: set[str], destination: Path
) -> tuple[str, ...]:
    """Return existing output files contained inside the selected destination."""
    root = destination.resolve()
    output = []
    for raw in sorted(candidates):
        try:
            path = Path(raw).expanduser().resolve()
        except (OSError, ValueError):
            continue
        try:
            inside_destination = path.is_relative_to(root)
        except ValueError:
            inside_destination = False
        if inside_destination and path.is_file():
            output.append(str(path))
    return tuple(dict.fromkeys(output))


def _collect_info_paths(info, candidates: set[str]) -> None:
    """Collect file paths reported by yt-dlp from an info dict or playlist tree."""
    if isinstance(info, dict):
        for key in ("filepath", "filename", "_filename"):
            value = info.get(key)
            if isinstance(value, str) and value:
                candidates.add(value)
        for key in ("requested_downloads", "entries"):
            value = info.get(key)
            if isinstance(value, (list, tuple)):
                for item in value:
                    _collect_info_paths(item, candidates)
    elif isinstance(info, (list, tuple)):
        for item in info:
            _collect_info_paths(item, candidates)


class DownloadQueue:
    """Download submitted URLs sequentially without blocking the GUI thread."""

    def __init__(
        self,
        options: DownloadOptions,
        emit: Callable[[DownloadEvent], None],
        stop: Event | None = None,
        factory: Callable | None = None,
    ):
        self.options = options
        self.emit = emit
        self.stop = stop or Event()
        self.factory = factory or _youtube_dl

    def run(self, links: list[str]) -> list[DownloadResult]:
        results = []
        for index, url in enumerate(links):
            if self.stop.is_set():
                detail = "Not started because the queue was stopped."
                self.emit(
                    DownloadEvent(index, "Stopped", title=url, detail=detail)
                )
                results.append(
                    DownloadResult(url, "Stopped", detail=detail, title=url)
                )
                continue

            self.emit(
                DownloadEvent(index, "Starting", title=url, detail="Connecting…")
            )
            last_progress = 0.0
            errors = []
            output_paths: set[str] = set()
            last_title = url

            def remember(data):
                if not isinstance(data, dict):
                    return
                for key in ("filename", "filepath"):
                    value = data.get(key)
                    if isinstance(value, str) and value:
                        output_paths.add(value)
                _collect_info_paths(data.get("info_dict"), output_paths)

            def progress(data):
                nonlocal last_progress, last_title
                remember(data)
                now = time.monotonic()
                status = data.get("status")
                if status == "downloading" and now - last_progress < 0.15:
                    return
                last_progress = now
                info = data.get("info_dict") or {}
                title = str(info.get("title") or last_title or url)
                last_title = title
                playlist_index = info.get("playlist_index")
                playlist_count = info.get("playlist_count")
                display_title = title
                if playlist_index is not None:
                    if playlist_count:
                        display_title = f"{playlist_index}/{playlist_count}: {title}"
                    else:
                        display_title = f"{playlist_index}: {title}"

                if status == "finished":
                    self.emit(
                        DownloadEvent(
                            index,
                            "Processing",
                            title=display_title,
                            percent=100,
                            detail="Download received; finishing file…",
                        )
                    )
                elif status == "downloading":
                    downloaded = data.get("downloaded_bytes")
                    total = data.get("total_bytes") or data.get(
                        "total_bytes_estimate"
                    )
                    speed = data.get("speed")
                    eta = data.get("eta")
                    percent = (
                        min(100, (downloaded or 0) * 100 / total)
                        if total
                        else None
                    )
                    details = []
                    if downloaded is not None:
                        if total:
                            details.append(
                                f"{_format_bytes(downloaded)} / {_format_bytes(total)}"
                            )
                        else:
                            details.append(_format_bytes(downloaded))
                    if speed:
                        details.append(f"{_format_bytes(speed)}/s")
                    if eta is not None:
                        details.append(f"ETA {eta:.0f}s")
                    self.emit(
                        DownloadEvent(
                            index,
                            "Downloading",
                            display_title,
                            percent,
                            " • ".join(details),
                            downloaded_bytes=downloaded,
                            total_bytes=total,
                            speed=speed,
                            eta=eta,
                        )
                    )

            def postprocess(data):
                nonlocal last_title
                remember(data)
                info = data.get("info_dict") or {}
                last_title = str(info.get("title") or last_title or url)
                self.emit(
                    DownloadEvent(
                        index,
                        "Processing",
                        last_title,
                        percent=100,
                        detail="Merging or converting media…",
                    )
                )

            emit = self.emit

            class Logger:
                def debug(self, message):
                    pass

                def info(self, message):
                    pass

                def warning(self, message):
                    emit(
                        DownloadEvent(
                            index,
                            "Warning",
                            title=last_title,
                            detail=str(message),
                        )
                    )

                def error(self, message):
                    errors.append(str(message))

            try:
                parameters = make_ydl_options(
                    self.options, progress, postprocess, Logger()
                )
                with self.factory(parameters, self.options.playlist) as ydl:
                    info = ydl.extract_info(url, download=True)
                    _collect_info_paths(info, output_paths)
                    if isinstance(info, dict):
                        last_title = str(info.get("title") or last_title)
                if errors:
                    raise RuntimeError(errors[-1])
            except Exception as error:
                detail = (
                    str(error).removeprefix("ERROR: ").strip()
                    or type(error).__name__
                )
                if (
                    "Unsupported URL" in detail
                    or "unsupported url" in detail.lower()
                ):
                    detail = (
                        "This page is not currently supported by yt-dlp's site, "
                        "embed, or generic extractors. pDrop does not bypass DRM "
                        "or protected access controls."
                    )
                self.emit(
                    DownloadEvent(
                        index,
                        "Failed",
                        title=last_title,
                        detail=detail,
                    )
                )
                results.append(
                    DownloadResult(
                        url,
                        "Failed",
                        detail=detail,
                        title=last_title,
                    )
                )
            else:
                files = _normalize_output_paths(
                    output_paths, self.options.destination
                )
                if files:
                    detail = (
                        f"Saved {len(files)} file"
                        f"{'s' if len(files) != 1 else ''}."
                    )
                elif self.options.conflict == "skip":
                    detail = "Saved, or already present in the destination."
                else:
                    detail = "Download finished."
                self.emit(
                    DownloadEvent(
                        index,
                        "Completed",
                        title=last_title,
                        percent=100,
                        detail=detail,
                        files=files,
                    )
                )
                results.append(
                    DownloadResult(
                        url,
                        "Completed",
                        detail=detail,
                        files=files,
                        title=last_title,
                    )
                )
        return results
