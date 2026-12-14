from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass, replace
import html
import re
import subprocess
from tempfile import TemporaryDirectory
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
    "txt": "Caption transcript (TXT)",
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
    video_height: int = 0
    mp3_bitrate: int = 192
    video_container: str = "mkv"
    caption_language: str = "auto"

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError("Choose a supported output mode.")
        if self.conflict not in CONFLICTS:
            raise ValueError("Choose a supported existing-file behavior.")
        if self.video_height not in (0, 2160, 1440, 1080, 720, 480, 360):
            raise ValueError("Choose a supported video quality limit.")
        if self.mp3_bitrate not in (128, 160, 192, 256, 320):
            raise ValueError("Choose a supported MP3 bitrate.")
        if self.video_container not in ("mkv", "mp4"):
            raise ValueError("Choose MKV or MP4 preference.")
        if self.caption_language not in ("auto", "en", "es", "fr", "de", "ja", "ko", "pt"):
            raise ValueError("Choose a supported caption language.")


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
    suffix = {"video": "", "mp3": " - MP3", "audio": " - audio", "txt": " - transcript"}[options.mode]
    copy_suffix = f" - {time.time_ns()}" if options.conflict == "rename" else ""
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

    if options.mode == "txt":
        parameters.update(skip_download=True, writesubtitles=True, writeautomaticsub=True,
                          subtitlesformat="vtt/srt/best")
        if options.caption_language != "auto":
            parameters["subtitleslangs"] = [options.caption_language]
    elif options.mode == "video":
        limit = f"[height<={options.video_height}]" if options.video_height else ""
        best = f"bv*{limit}+ba/b{limit}"
        if options.video_container == "mp4":
            best = f"bv*[ext=mp4]{limit}+ba[ext=m4a]/b[ext=mp4]{limit}/" + best
        parameters.update(format=best, merge_output_format="mp4/mkv" if options.video_container == "mp4" else "mkv")
    else:
        parameters["format"] = "ba/b"
        parameters["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3" if options.mode == "mp3" else "best",
                "preferredquality": str(options.mp3_bitrate) if options.mode == "mp3" else "192",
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


def _caption_tracks(info):
    if info.get("_type") in {"playlist", "multi_video"}:
        for item in info.get("entries") or ():
            if item:
                yield from _caption_tracks(item)
    else:
        yield info.get("title", "Video"), info.get("requested_subtitles") or {}


def _transcript_text(caption: Path) -> str:
    # FFmpeg handles VTT, SRT, TTML and other supported text subtitle formats.
    try:
        result = subprocess.run([find_tool("ffmpeg"), "-nostdin", "-v", "error", "-i", str(caption),
                                 "-f", "srt", "pipe:1"], capture_output=True, check=False, timeout=60,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as error:
        raise ValueError("Caption conversion timed out.") from error
    if result.returncode:
        raise ValueError("Cannot convert this caption format to text.")
    lines = []
    for block in re.split(r"\n\s*\n", result.stdout.decode("utf-8-sig").replace("\r", "").strip()):
        cue = block.splitlines()
        if len(cue) < 3 or "-->" not in cue[1]:
            continue
        current = [html.unescape(re.sub(r"<[^>]*>", "", raw)).strip() for raw in cue[2:]]
        current = [line for line in current if line]
        # Rolling captions repeat earlier lines in the next cue.
        overlap = next((n for n in range(min(len(lines), len(current)), 0, -1)
                        if lines[-n:] == current[:n]), 0)
        lines.extend(current[overlap:])
    if not lines:
        raise ValueError("The captions contain no readable text.")
    return "\n".join(lines) + "\n"


def save_transcripts(info, staging: Path, options: DownloadOptions, paths: set):
    missing = []
    for title, tracks in _caption_tracks(info or {}):
        count = 0
        for track in tracks.values():
            raw = track.get("filepath")
            if not raw:
                continue
            caption = Path(raw).resolve()
            if not caption.is_relative_to(staging.resolve()) or not caption.is_file():
                continue
            target = options.destination / caption.with_suffix(".txt").name
            if options.conflict != "skip" or not target.is_file():
                text = _transcript_text(caption)
                # Staging is inside the destination so the final move is atomic.
                ready = staging / "transcript.tmp"
                ready.write_text(text, encoding="utf-8")
                ready.replace(target)
            paths.add(str(target))
            count += 1
        if not count:
            missing.append(title)
    if missing or not paths:
        message = "No downloadable manual or automatic captions for: " + ", ".join(missing or ["this link"])
        if paths:
            message = f"Saved {len(paths)} transcript(s); " + message
        raise ValueError(message)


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

    def run(self, jobs: list[tuple[str, str]]) -> list[DownloadResult]:
        results = []
        for index, (url, mode) in enumerate(jobs):
            options = replace(self.options, mode=mode)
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
                is_text = mode == "txt"
                with (TemporaryDirectory(dir=options.destination) if is_text else nullcontext()) as tmp:
                    current = replace(options, destination=Path(tmp)) if is_text else options
                    parameters = make_ydl_options(current, progress, postprocess, Logger())
                    with self.factory(parameters, options.playlist) as ydl:
                        info = ydl.extract_info(url, download=True)
                        if is_text:
                            output_paths.clear()
                            save_transcripts(info, current.destination, options, output_paths)
                        else:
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
                        detail=detail, files=_normalize_output_paths(output_paths, options.destination),
                    )
                )
                results.append(
                    DownloadResult(
                        url,
                        "Failed",
                        detail=detail, files=_normalize_output_paths(output_paths, options.destination),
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
