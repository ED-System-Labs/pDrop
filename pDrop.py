"""pDrop desktop entry point: python pDrop.py."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.request import Request, urlopen
import webbrowser

from downloader import (
    CONFLICTS,
    MODES,
    DownloadEvent,
    DownloadOptions,
    DownloadQueue,
    check_dependencies,
    find_tool,
    parse_links,
    prepare_destination,
)
from help_guide import HelpGuide
from tutorial import PracticeTutorial
from settings import load_history, load_settings, save_history, save_settings
from version import __version__


REPOSITORY_URL = "https://github.com/ED-System-Labs/pDrop"
RELEASES_URL = f"{REPOSITORY_URL}/releases/latest"
LATEST_RELEASE_API = (
    "https://api.github.com/repos/ED-System-Labs/pDrop/releases/latest"
)

APPEARANCE_CHOICES = {
    "system": "System",
    "light": "Light",
    "dark": "Dark",
    "clam": "Clam (OG Beta)",
}

ACCENT_CHOICES = {
    "system": "Windows accent",
    "blue": "Blue",
    "emerald": "Emerald",
    "violet": "Violet",
    "rose": "Rose",
    "amber": "Amber",
}

ACCENTS = {
    "blue": "#2867e8",
    "emerald": "#16865a",
    "violet": "#7557d9",
    "rose": "#c24170",
    "amber": "#c66b10",
}

VIDEO_QUALITY = {"Best available": 0, "2160p (4K)": 2160, "1440p": 1440, "1080p": 1080, "720p": 720, "480p": 480, "360p": 360}
MP3_QUALITY = {f"{rate} kbps": rate for rate in (128, 160, 192, 256, 320)}
VIDEO_CONTAINERS = {"MKV (default)": "mkv", "Prefer MP4": "mp4"}
CAPTION_LANGUAGES = {"Automatic": "auto", "English": "en", "Spanish": "es", "French": "fr", "German": "de", "Japanese": "ja", "Korean": "ko", "Portuguese": "pt"}


def _choice_label(choices, value, default):
    return next((label for label, key in choices.items() if key == value),
                next(label for label, key in choices.items() if key == default))


def _matches_query(query, *values):
    text = " ".join(str(value or "") for value in values).casefold()
    return all(word in text for word in query.casefold().split())


HISTORY_LIMIT_CHOICES = {
    "100 entries": 100,
    "500 entries": 500,
    "1,000 entries": 1000,
    "Unlimited": 0,
}

PALETTES = {
    "light": {
        "bg": "#f4f6fa", "card": "#ffffff", "input": "#ffffff",
        "text": "#182230", "muted": "#667085", "border": "#dfe4ec",
        "header": "#111c30", "header_text": "#ffffff",
        "header_muted": "#bdc8da", "primary": "#2867e8",
        "primary_active": "#1e55c7", "primary_disabled": "#9bb4e8",
        "success": "#18794e", "success_bg": "#eaf8f0",
        "danger": "#b42318", "danger_bg": "#fff0ee",
        "warning": "#9a6700", "warning_bg": "#fff7db",
        "selection": "#dce8ff", "stop": "#b65b00",
        "stop_active": "#944a00",
    },
    "dark": {
        "bg": "#0e131b", "card": "#171e29", "input": "#111823",
        "text": "#f2f4f7", "muted": "#98a2b3", "border": "#2b3544",
        "header": "#090e15", "header_text": "#ffffff",
        "header_muted": "#aebbd0", "primary": "#5b82ff",
        "primary_active": "#7696ff", "primary_disabled": "#39496f",
        "success": "#64d69a", "success_bg": "#173326",
        "danger": "#ff8a80", "danger_bg": "#3a201f",
        "warning": "#f6c453", "warning_bg": "#382f18",
        "selection": "#26395f", "stop": "#d58b35",
        "stop_active": "#e2a45d",
    },
    "clam": {
        "bg": "#f3f5f9", "card": "#f3f5f9", "input": "#ffffff",
        "text": "#1f2937", "muted": "#667085", "border": "#cfd6e0",
        "header": "#17243c", "header_text": "#ffffff",
        "header_muted": "#c3d2eb", "primary": "#2563eb",
        "primary_active": "#1d4ed8", "primary_disabled": "#94a3b8",
        "success": "#167046", "success_bg": "#edf8f2",
        "danger": "#b42318", "danger_bg": "#fff0ee",
        "warning": "#946200", "warning_bg": "#fff6d8",
        "selection": "#dbeafe", "stop": "#b65b00",
        "stop_active": "#944a00",
    },
}


def resource_path(*parts: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root.joinpath(*parts)


def _set_window_icon(window) -> None:
    icon = resource_path("assets", "pDrop.ico")
    if icon.is_file():
        try:
            window.iconbitmap(default=str(icon))
        except tk.TclError:
            pass


def _system_theme() -> str:
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if value else "dark"
        except OSError:
            pass
    return "light"


def _system_accent() -> str:
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\DWM",
            )
            value, _ = winreg.QueryValueEx(key, "ColorizationColor")
            # DWM ColorizationColor is ARGB; ignore alpha without swapping RGB.
            return f"#{int(value) & 0xFFFFFF:06x}"
        except (OSError, TypeError, ValueError):
            pass
    return ACCENTS["blue"]


def _shade(hex_color: str, factor: float) -> str:
    raw = hex_color.lstrip("#")
    try:
        rgb = [int(raw[index:index + 2], 16) for index in (0, 2, 4)]
    except (ValueError, TypeError):
        return ACCENTS["blue"]
    if factor >= 0:
        rgb = [
            round(value + (255 - value) * min(factor, 1))
            for value in rgb
        ]
    else:
        rgb = [
            round(value * (1 + max(factor, -1)))
            for value in rgb
        ]
    return "#" + "".join(
        f"{max(0, min(255, value)):02x}" for value in rgb
    )


def _valid_window_size(value) -> str | None:
    if not isinstance(value, str) or "x" not in value:
        return None
    try:
        width, height = (int(part) for part in value.split("x", 1))
    except ValueError:
        return None
    if 760 <= width <= 2400 and 620 <= height <= 1600:
        return f"{width}x{height}"
    return None


def _version_tuple(value: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in value.lstrip("v").split("."))
    except ValueError:
        return (0,)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"pDrop {__version__}")
        _set_window_icon(self)
        self.minsize(820, 640)

        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.stop_committed = False
        self.busy = False
        self.closing = False

        self.results = []
        self.jobs = []
        self.link_formats = {}
        self.details: dict[str, str] = {}
        self.row_jobs = {}
        self.row_destinations: dict[str, str] = {}
        self.row_files: dict[str, tuple[str, ...]] = {}
        self.row_history_ids: dict[str, str] = {}
        self.finished = 0
        self.active_destination: Path | None = None
        self.batch_number = 0
        self.row_ids: dict[int, str] = {}
        self.active_history_ids: dict[int, str] = {}
        self.stopped_jobs = []

        preferences = load_settings()
        self.history = load_history()
        self.record_history = tk.BooleanVar(value=preferences.get("record_history", True) is not False)
        self.history_save_error = False
        self.video_quality = tk.StringVar(value=_choice_label(VIDEO_QUALITY, preferences.get("video_height"), 0))
        self.mp3_quality = tk.StringVar(value=_choice_label(MP3_QUALITY, preferences.get("mp3_bitrate"), 192))
        self.video_container = tk.StringVar(value=_choice_label(VIDEO_CONTAINERS, preferences.get("video_container"), "mkv"))
        self.caption_language = tk.StringVar(value=_choice_label(CAPTION_LANGUAGES, preferences.get("caption_language"), "auto"))
        self.result_query = tk.StringVar()
        self.result_status = tk.StringVar(value="All statuses")
        self.result_count = tk.StringVar(value="0 results")

        self.geometry(
            _valid_window_size(preferences.get("window_size")) or "1040x820"
        )
        destination = preferences.get("destination")
        if not isinstance(destination, str) or not destination.strip():
            destination = str(Path.home() / "Downloads")
        self.destination = tk.StringVar(value=destination)

        mode = preferences.get("mode", "video")
        self.mode = tk.StringVar(
            value=MODES.get(mode, MODES["video"])
            if isinstance(mode, str)
            else MODES["video"]
        )
        self.playlist = tk.BooleanVar(
            value=preferences.get("playlist", False) is True
        )

        conflict = preferences.get("conflict", "skip")
        if conflict not in CONFLICTS:
            conflict = "skip"
        self.conflict = tk.StringVar(value=CONFLICTS[conflict])

        self.clear_links_on_start = tk.BooleanVar(
            value=preferences.get("clear_links_on_start", False) is True
        )
        self.clear_results_on_start = tk.BooleanVar(
            value=preferences.get("clear_results_on_start", True) is not False
        )
        self.completion_alert = tk.BooleanVar(
            value=preferences.get("completion_alert", False) is True
        )

        history_limit = preferences.get("history_limit", 500)
        if not isinstance(history_limit, int) or history_limit < 0:
            history_limit = 500
        self.history_limit = tk.IntVar(value=history_limit)

        appearance = preferences.get("appearance", "system")
        if appearance not in APPEARANCE_CHOICES:
            appearance = "system"
        self.appearance = tk.StringVar(value=appearance)

        accent = preferences.get("accent", "system")
        if accent not in ACCENT_CHOICES:
            accent = "system"
        self.accent = tk.StringVar(value=accent)

        self.summary = tk.StringVar(
            value="Ready · Paste links to get started"
        )
        self.detail = tk.StringVar(
            value="Select a download to see its details."
        )

        self.style = ttk.Style(self)
        self.palette = dict(PALETTES["light"])
        self._configure_styles()
        self._build_ui()
        self._refresh_native_colors()
        self._fit_minimum_height()

        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Control-Return>", self._enter_download)
        self.after(80, self._poll)

    def _resolved_appearance(self):
        selected = self.appearance.get()
        return _system_theme() if selected == "system" else selected

    def _resolved_accent(self):
        selected = self.accent.get()
        return _system_accent() if selected == "system" else ACCENTS[selected]

    def _button_layout(self):
        return [
            (
                "Button.border",
                {
                    "sticky": "nswe",
                    "border": "1",
                    "children": [
                        (
                            "Button.padding",
                            {
                                "sticky": "nswe",
                                "children": [
                                    ("Button.label", {"sticky": "nswe"})
                                ],
                            },
                        )
                    ],
                },
            )
        ]

    def _configure_styles(self):
        resolved = self._resolved_appearance()
        self.palette = dict(PALETTES.get(resolved, PALETTES["light"]))
        if resolved != "clam":
            primary = self._resolved_accent()
            self.palette["primary"] = primary
            self.palette["primary_active"] = _shade(
                primary, 0.16 if resolved == "dark" else -0.14
            )
            self.palette["primary_disabled"] = _shade(
                primary, -0.48 if resolved == "dark" else 0.48
            )

        p = self.palette
        self.style.theme_use("clam")
        self.style.configure("TNotebook", background=p["bg"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], tabmargins=(0, 0, 0, 0))
        self.style.configure("TNotebook.Tab", background=p["bg"], foreground=p["muted"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], padding=(14, 9), font=("Segoe UI", 10))
        self.style.map("TNotebook.Tab", background=[("selected", p["card"]), ("active", p["selection"])], foreground=[("selected", p["primary"]), ("active", p["text"])], lightcolor=[("selected", p["primary"])], darkcolor=[("selected", p["border"])], padding=[("selected", (14, 9))], expand=[("selected", (0, 0, 0, 0))])
        self.style.configure("Toolbar.TButton", background=p["card"], foreground=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], padding=(7, 5), font=("Segoe UI", 9))
        self.style.map("Toolbar.TButton", background=[("active", p["selection"])], foreground=[("disabled", p["muted"])])
        self.configure(background=p["bg"])
        self.style.configure("TFrame", background=p["bg"])
        self.style.configure("Card.TFrame", background=p["card"], relief="flat")
        self.style.configure("TLabel", background=p["bg"], foreground=p["text"], font=("Segoe UI", 10))
        self.style.configure("Card.TLabel", background=p["card"], foreground=p["text"], font=("Segoe UI", 10))
        self.style.configure("CardTitle.TLabel", background=p["card"], foreground=p["text"], font=("Segoe UI", 11, "bold"))
        self.style.configure("Muted.TLabel", background=p["card"], foreground=p["muted"], font=("Segoe UI", 9))
        self.style.configure("Summary.TLabel", background=p["card"], foreground=p["text"], font=("Segoe UI", 10, "bold"))
        layout = self._button_layout()
        for name in ("TButton", "Primary.TButton", "Quiet.TButton", "Header.TButton", "Stop.TButton", "StopArmed.TButton", "Delete.TButton"):
            try:
                self.style.layout(name, layout)
            except tk.TclError:
                pass
        self.style.configure("TButton", background=p["card"], foreground=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], padding=(12, 7), font=("Segoe UI", 10))
        self.style.map("TButton", background=[("active", p["selection"]), ("disabled", p["card"])], foreground=[("disabled", p["muted"])])
        self.style.configure("Primary.TButton", background=p["primary"], foreground="white", bordercolor=p["primary"], lightcolor=p["primary"], darkcolor=p["primary"], padding=(16, 9), font=("Segoe UI", 10, "bold"))
        self.style.map("Primary.TButton", background=[("active", p["primary_active"]), ("disabled", p["primary_disabled"])])
        self.style.configure("Quiet.TButton", background=p["card"], foreground=p["muted"], borderwidth=0, padding=(8, 5), font=("Segoe UI", 9))
        self.style.configure("Header.TButton", background=p["header"], foreground=p["header_muted"], bordercolor=p["header"], lightcolor=p["header"], darkcolor=p["header"], borderwidth=0, padding=(9, 5), font=("Segoe UI", 9))
        self.style.map("Header.TButton", background=[("active", p["header"])], foreground=[("active", p["header_text"])])
        self.style.configure("Stop.TButton", background=p["stop"], foreground="white", bordercolor=p["stop"], lightcolor=p["stop"], darkcolor=p["stop"], padding=(12, 7), font=("Segoe UI", 10, "bold"))
        self.style.map("Stop.TButton", background=[("active", p["stop_active"]), ("disabled", p["card"])], foreground=[("disabled", p["muted"])])
        self.style.configure("StopArmed.TButton", background=p["success"], foreground="#ffffff" if resolved != "dark" else "#07130d", bordercolor=p["success"], lightcolor=p["success"], darkcolor=p["success"], padding=(12, 7), font=("Segoe UI", 10, "bold"))
        self.style.configure("Delete.TButton", background=p["danger_bg"], foreground=p["danger"], bordercolor=p["danger_bg"], lightcolor=p["danger_bg"], darkcolor=p["danger_bg"], padding=(8, 5), font=("Segoe UI", 9, "bold"))
        self.style.configure("TEntry", fieldbackground=p["input"], foreground=p["text"], insertcolor=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], padding=5)
        self.style.configure("TCombobox", fieldbackground=p["input"], background=p["input"], foreground=p["text"], arrowcolor=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], padding=6)
        self.style.map("TCombobox", fieldbackground=[("readonly", p["input"]), ("disabled", p["card"])], foreground=[("readonly", p["text"]), ("disabled", p["muted"])], selectbackground=[("readonly", p["selection"])], selectforeground=[("readonly", p["text"])])
        self.style.configure("TCheckbutton", background=p["card"], foreground=p["text"], indicatorbackground=p["input"], indicatorforeground=p["primary"], bordercolor=p["border"], font=("Segoe UI", 10))
        self.style.map("TCheckbutton", background=[("active", p["card"])], foreground=[("disabled", p["muted"])])
        self.style.configure("Treeview", background=p["input"], fieldbackground=p["input"], foreground=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], rowheight=27, font=("Segoe UI", 10))
        self.style.map("Treeview", background=[("selected", p["selection"])], foreground=[("selected", p["text"])])
        self.style.configure("Treeview.Heading", background=p["card"], foreground=p["muted"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], relief="flat", font=("Segoe UI", 9, "bold"), padding=(8, 7))
        self.style.map("Treeview.Heading", background=[("active", p["selection"])], foreground=[("active", p["text"])])
        self.style.configure("TScrollbar", background=p["card"], troughcolor=p["input"], arrowcolor=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"])
        self.style.configure("Horizontal.TProgressbar", troughcolor=p["border"], background=p["primary"], bordercolor=p["border"], lightcolor=p["primary"], darkcolor=p["primary"], thickness=10)
        self.option_add("*TCombobox*Listbox.background", p["input"])
        self.option_add("*TCombobox*Listbox.foreground", p["text"])
        self.option_add("*TCombobox*Listbox.selectBackground", p["selection"])
        self.option_add("*TCombobox*Listbox.selectForeground", p["text"])

    def _build_ui(self):
        p = self.palette
        self.header = tk.Frame(self, bg=p["header"], padx=20, pady=9)
        self.header.pack(fill="x")
        header_left = tk.Frame(self.header, bg=p["header"])
        title_row = tk.Frame(header_left, bg=p["header"])
        title_row.pack(anchor="w")
        self.header_title = tk.Label(title_row, text="pDrop", bg=p["header"], fg=p["header_text"], font=("Segoe UI", 23, "bold"))
        self.header_title.pack(side="left")
        self.version_label = tk.Label(title_row, text=f"v{__version__}", bg=p["header"], fg=p["header_muted"], font=("Segoe UI", 9))
        self.version_label.pack(side="left", anchor="s", padx=(7, 0), pady=(0, 5))
        self.header_subtitle = tk.Label(header_left, text="Drop links. Download video, audio and transcripts.", bg=p["header"], fg=p["header_muted"], font=("Segoe UI", 10))
        self.header_subtitle.pack(anchor="w", pady=(1, 0))
        self.header_right = tk.Frame(self.header, bg=p["header"])
        self.header_right.pack(side="right", anchor="n", pady=(4, 0))
        self.history_button = ttk.Button(self.header_right, text="History", style="Header.TButton", command=self._open_history, takefocus=False, width=0)
        self.history_button.pack(side="left", padx=(0, 2))
        self.settings_button = ttk.Button(self.header_right, text="Settings", style="Header.TButton", command=self._open_settings, takefocus=False, width=0)
        self.settings_button.pack(side="left")
        self.header_divider = tk.Frame(self.header_right, bg=p["border"], width=1, height=17)
        self.header_divider.pack(side="left", padx=7)
        self.help_button = ttk.Button(self.header_right, text="Help", style="Header.TButton", command=self._open_help, takefocus=False, width=0)
        self.help_button.pack(side="left", padx=(0, 2))
        self.about_button = ttk.Button(self.header_right, text="About", style="Header.TButton", command=self._open_about, takefocus=False, width=0)
        self.about_button.pack(side="left")
        header_left.pack(side="left", fill="x", expand=True)

        body = ttk.Frame(self, padding=(16, 12))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(2, weight=1)
        composer = ttk.Frame(body)
        composer.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        composer.columnconfigure(0, weight=3, uniform="composer")
        composer.columnconfigure(1, weight=2, uniform="composer")
        links_card = ttk.Frame(composer, style="Card.TFrame", padding=10)
        links_card.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        links_card.columnconfigure(0, weight=1)
        links_card.rowconfigure(1, weight=1)
        links_header = ttk.Frame(links_card, style="Card.TFrame")
        links_header.grid(row=0, column=0, sticky="ew")
        ttk.Label(links_header, text="Links", style="CardTitle.TLabel").pack(side="left")
        ttk.Label(links_header, text="One per line", style="Muted.TLabel").pack(side="left", padx=(8, 0))
        self.clear_links_button = ttk.Button(links_header, text="Clear", style="Quiet.TButton", command=self._clear_links, takefocus=False)
        self.clear_links_button.pack(side="right")
        self.paste_button = ttk.Button(links_header, text="Paste", style="Quiet.TButton", command=self._paste_links, takefocus=False)
        self.paste_button.pack(side="right", padx=(0, 4))
        self.import_button = ttk.Button(links_header, text="Import TXT…", style="Quiet.TButton", command=self._import_links)
        self.import_button.pack(side="right", padx=(0, 4))
        input_frame = ttk.Frame(links_card, style="Card.TFrame")
        input_frame.grid(row=1, column=0, sticky="nsew", pady=(6, 4))
        self.input = tk.Text(input_frame, height=3, width=1, wrap="none", font=("Segoe UI", 10), relief="flat", borderwidth=0, padx=11, pady=9, undo=True)
        self.input.pack(side="left", fill="both", expand=True)
        input_scroll = ttk.Scrollbar(input_frame, orient="vertical", command=self.input.yview)
        input_scroll.pack(side="right", fill="y")
        self.input.configure(yscrollcommand=input_scroll.set)
        self.input.bind("<Return>", self._enter_download)
        self.input.bind("<Shift-Return>", self._newline)
        self.input.bind("<Button-3>", self._show_input_menu)
        ttk.Label(links_card, text="Enter: download   ·   Shift+Enter: new line", style="Muted.TLabel").grid(row=2, column=0, sticky="w")

        controls_card = ttk.Frame(composer, style="Card.TFrame", padding=10)
        controls_card.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        controls_card.columnconfigure(0, weight=1)
        ttk.Label(controls_card, text="Save to", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        self.folder_entry = ttk.Entry(controls_card, textvariable=self.destination)
        self.folder_entry.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.browse = ttk.Button(controls_card, text="Browse…", command=self._browse, takefocus=False)
        self.browse.grid(row=1, column=1, padx=(5, 0), pady=(4, 0))
        format_header = ttk.Frame(controls_card, style="Card.TFrame")
        format_header.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(7, 0))
        self.formats_button = ttk.Button(format_header, text="Custom Formats", command=self._choose_formats, style="Toolbar.TButton", width=0)
        self.formats_button.pack(side="right", padx=(4, 0))
        ttk.Label(format_header, text="Format", style="Card.TLabel").pack(side="left")
        self.mode_picker = ttk.Combobox(controls_card, textvariable=self.mode, values=list(MODES.values()), state="readonly", width=18)
        self.mode_picker.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))

        self.playlist_check = ttk.Checkbutton(controls_card, text="Playlists / multi-video pages", variable=self.playlist)
        self.playlist_check.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))

        action_bar = ttk.Frame(body, style="Card.TFrame", padding=(10, 7))
        action_bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.download = ttk.Button(action_bar, text="Download All", style="Primary.TButton", command=self._start, takefocus=False)
        self.download.pack(side="left")
        self.retry = ttk.Button(action_bar, text="Retry Failed", command=self._retry, state="disabled", takefocus=False)
        self.retry.pack(side="left", padx=(8, 0))
        self.resume_remaining = ttk.Button(action_bar, text="Resume Remaining", command=self._resume_remaining, state="disabled", takefocus=False)
        self.resume_remaining.pack(side="left", padx=(8, 0))
        self.stop = ttk.Button(action_bar, text="Stop After Current", style="Stop.TButton", command=self._stop, state="disabled", takefocus=False)
        self.stop.pack(side="left", padx=(8, 0))
        

        results_card = ttk.Frame(body, style="Card.TFrame", padding=10)
        results_card.grid(row=2, column=0, sticky="nsew")
        results_card.columnconfigure(0, weight=1)
        results_card.rowconfigure(2, weight=1, minsize=100)
        results_header = ttk.Frame(results_card, style="Card.TFrame")
        results_header.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ttk.Label(results_header, text="Downloads", style="CardTitle.TLabel").pack(side="left")
        ttk.Label(results_header, textvariable=self.result_count, style="Muted.TLabel").pack(side="left", padx=8)
        self.open_folder_button = ttk.Button(results_header, text="Open Folder", command=self._open_folder, style="Quiet.TButton")
        self.open_folder_button.pack(side="right")
        self.open_file_button = ttk.Button(results_header, text="Open File", command=self._open_selected_file, state="disabled", style="Quiet.TButton")
        self.open_file_button.pack(side="right", padx=6)
        result_tools = ttk.Frame(results_card, style="Card.TFrame")
        result_tools.grid(row=3, column=0, sticky="ew", pady=(5, 0))
        self.clear_results_button = ttk.Button(result_tools, text="Clear Results", style="Quiet.TButton", command=self._clear_results, state="disabled", takefocus=False)
        self.clear_results_button.pack(side="right")
        self.remove_result_button = ttk.Button(result_tools, text="Remove Selected", style="Quiet.TButton", command=self._remove_selected_result, state="disabled", takefocus=False)
        self.remove_result_button.pack(side="right", padx=(6, 0))
        self.delete_files_button = ttk.Button(result_tools, text="Delete Files", style="Delete.TButton", command=self._delete_selected_files, state="disabled", takefocus=False)
        self.delete_files_button.pack(side="right", padx=(6, 0))
        self.download_selected_button = ttk.Button(result_tools, text="Download Selected", style="Quiet.TButton", command=self._download_selected, state="disabled", takefocus=False)
        self.download_selected_button.pack(side="right", padx=(6, 0))
        self.select_all_button = ttk.Button(result_tools, text="Select All", style="Quiet.TButton", command=self._select_all_results, state="disabled", takefocus=False)
        self.select_all_button.pack(side="right", padx=(6, 0))
        filters = ttk.Frame(results_card, style="Card.TFrame")
        filters.grid(row=1, column=0, sticky="ew", pady=(0, 5))
        ttk.Label(filters, text="Search", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        ttk.Entry(filters, textvariable=self.result_query).pack(side="left", fill="x", expand=True)
        ttk.Combobox(filters, textvariable=self.result_status, values=("All statuses", "Queued", "Starting", "Downloading", "Processing", "Completed", "Failed", "Stopped", "Deleted", "Partial delete"), state="readonly", width=16).pack(side="left", padx=6)
        ttk.Button(filters, text="Reset", style="Quiet.TButton", command=self._reset_result_filter).pack(side="left")
        table_frame = ttk.Frame(results_card, style="Card.TFrame")
        table_frame.grid(row=2, column=0, sticky="nsew")
        self.table = ttk.Treeview(table_frame, columns=("title", "status", "progress"), show="headings", height=4, selectmode="extended")
        for name, label, width in (("title", "Title / format / link", 350), ("status", "Status", 110), ("progress", "Progress", 80)):
            self.table.heading(name, text=label)
            self.table.column(name, width=width, minwidth=70, stretch=name == "title")
        self.table.pack(side="left", fill="both", expand=True)
        table_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        table_scroll.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=table_scroll.set)
        self.table.bind("<<TreeviewSelect>>", self._select)
        self.table.bind("<Double-1>", self._open_selected_file_or_folder)
        self.table.bind("<Button-3>", self._show_result_menu)
        self.table.bind("<Control-a>", self._select_all_results)
        self.table.bind("<Control-r>", self._download_selected_event)
        self.table.bind("<Delete>", self._remove_selected_event)
        self.table.bind("<Return>", self._open_selected_file_event)
        progress_frame = ttk.Frame(results_card, style="Card.TFrame")
        progress_frame.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        progress_frame.columnconfigure(0, weight=1)
        ttk.Label(progress_frame, textvariable=self.summary, style="Summary.TLabel").grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(progress_frame, mode="determinate")
        self.progress.grid(row=1, column=0, sticky="ew", pady=(7, 7))
        self.detail_label = ttk.Label(progress_frame, textvariable=self.detail, style="Muted.TLabel", wraplength=920)
        self.detail_label.grid(row=2, column=0, sticky="ew")
        progress_frame.bind("<Configure>", lambda event: self.detail_label.configure(wraplength=max(150, event.width - 8)))

        self.input_menu = tk.Menu(self, tearoff=False)
        self.input_menu.add_command(label="Paste", command=self._paste_links)
        self.input_menu.add_command(label="Copy", command=lambda: self.input.event_generate("<<Copy>>"))
        self.input_menu.add_command(label="Cut", command=lambda: self.input.event_generate("<<Cut>>"))
        self.input_menu.add_separator()
        self.input_menu.add_command(label="Clear Links", command=self._clear_links)
        self.result_menu = tk.Menu(self, tearoff=False)
        self.result_menu.add_command(label="Open File", command=self._open_selected_file)
        self.result_menu.add_command(label="Open Folder", command=self._open_selected_folder)
        self.result_menu.add_command(label="Download Selected", command=self._download_selected)
        self.result_menu.add_separator()
        self.result_menu.add_command(label="Copy Link(s)", command=self._copy_selected_link)
        self.result_menu.add_command(label="Copy Details", command=self._copy_selected_detail)
        self.result_menu.add_separator()
        self.result_menu.add_command(label="Select All", command=self._select_all_results)
        self.result_menu.add_command(label="Delete Downloaded Files", command=self._delete_selected_files)
        self.result_menu.add_command(label="Remove Selected", command=self._remove_selected_result)
        self.result_menu.add_command(label="Clear Results", command=self._clear_results)
        self.result_query.trace_add("write", lambda *_: self._filter_results())
        self.input.bind("<Control-a>", lambda _event: (self.input.tag_add("sel", "1.0", "end-1c"), "break")[-1])
        self.result_status.trace_add("write", lambda *_: self._filter_results())
        self.input.focus_set()

    def _reset_result_filter(self):
        self.result_query.set("")
        self.result_status.set("All statuses")

    def _filter_results(self):
        query = self.result_query.get()
        status = self.result_status.get()
        for iid, (url, mode) in self.row_jobs.items():
            title, row_status, _ = self.table.item(iid, "values")
            visible = (status == "All statuses" or status == row_status) and _matches_query(query, title, url, MODES[mode], row_status)
            if visible:
                self.table.move(iid, "", "end")
            else:
                self.table.selection_remove(iid)
                self.table.detach(iid)
        self.result_count.set(f"{len(self.table.get_children())} of {len(self.row_jobs)} results")
        self._update_result_controls()

    def _refresh_native_colors(self):
        p = self.palette
        self.configure(background=p["bg"])
        for widget in (self.header, self.header_title.master, self.header_subtitle.master, self.header_right):
            widget.configure(bg=p["header"])
        self.header_divider.configure(bg=p["border"])
        self.header_title.configure(bg=p["header"], fg=p["header_text"])
        self.header_subtitle.configure(bg=p["header"], fg=p["header_muted"])
        self.version_label.configure(bg=p["header"], fg=p["header_muted"])
        self.input.configure(bg=p["input"], fg=p["text"], insertbackground=p["text"], selectbackground=p["selection"], selectforeground=p["text"], highlightthickness=1, highlightbackground=p["border"], highlightcolor=p["primary"])
        for menu in (self.input_menu, self.result_menu):
            try:
                menu.configure(bg=p["card"], fg=p["text"], activebackground=p["selection"], activeforeground=p["text"], selectcolor=p["primary"])
            except tk.TclError:
                pass
        self.table.tag_configure("Queued", foreground=p["muted"])
        self.table.tag_configure("Starting", foreground=p["primary"])
        self.table.tag_configure("Downloading", foreground=p["primary"])
        self.table.tag_configure("Processing", foreground=p["warning"])
        self.table.tag_configure("Completed", foreground=p["success"], background=p["success_bg"])
        self.table.tag_configure("Failed", foreground=p["danger"], background=p["danger_bg"])
        self.table.tag_configure("Stopped", foreground=p["muted"])
        self.table.tag_configure("Warning", foreground=p["warning"], background=p["warning_bg"])
        self.table.tag_configure("Deleted", foreground=p["danger"], background=p["danger_bg"])

    def _fit_minimum_height(self):
        # Font metrics and theme padding vary with the Windows display scale.
        # Keep enough room for the full workspace, including the results table.
        self.update_idletasks()
        self.minsize(820, max(640, self.winfo_reqheight()))

    def _apply_appearance(self):
        self._configure_styles()
        self._refresh_native_colors()
        guide = getattr(self, "help_guide", None)
        if guide is not None and guide.winfo_exists():
            self._prepare_dialog(guide.master)
            guide.apply_palette(self.palette)
        self._update_stop_button()
        self._fit_minimum_height()

    def _newline(self, _event):
        if not self.busy:
            self.input.insert("insert", "\n")
        return "break"

    def _enter_download(self, _event):
        if not self.busy:
            self._start()
        return "break"

    def _paste_links(self):
        if self.busy:
            return
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return
        if text:
            if self.input.get("1.0", "end-1c").strip():
                self.input.insert("end", "\n")
            self.input.insert("end", text.strip())
            self.input.focus_set()

    def _import_links(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(parent=self, title="Import links", filetypes=(("Text files", "*.txt"), ("All files", "*.*")))
        if not path:
            return
        try:
            if Path(path).stat().st_size > 5_000_000:
                raise ValueError("Choose a link list smaller than 5 MB.")
            urls = parse_links(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot import links", str(error), parent=self)
            return
        existing = self.input.get("1.0", "end-1c")
        current = set(existing.splitlines())
        additions = [url for url in urls if url not in current]
        if additions:
            self.input.insert("end", ("\n" if existing.strip() else "") + "\n".join(additions))
        self.summary.set(f"Imported {len(additions)} new link(s)")

    def _show_input_menu(self, event):
        if not self.busy:
            self.input_menu.tk_popup(event.x_root, event.y_root)

    def _show_result_menu(self, event):
        iid = self.table.identify_row(event.y)
        if iid:
            if iid not in self.table.selection():
                self.table.selection_set(iid)
            self._select()
            self.result_menu.tk_popup(event.x_root, event.y_root)

    def _browse(self):
        folder = filedialog.askdirectory(parent=self, title="Choose download folder", initialdir=self.destination.get() or str(Path.home()))
        if folder:
            self.destination.set(folder)
            self._save()

    def _choose_formats(self):
        try:
            urls = parse_links(self.input.get("1.0", "end"))
        except ValueError as error:
            messagebox.showinfo("Custom Formats per Link", str(error), parent=self)
            return
        dialog = tk.Toplevel(self)
        dialog.title("Custom Formats per Link")
        dialog.transient(self)
        self._prepare_dialog(dialog)
        frame = ttk.Frame(dialog, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Select links, choose their outputs, then apply. Other links keep the main format.").pack(anchor="w")
        table = ttk.Treeview(frame, columns=("link", "outputs"), show="headings", height=min(8, len(urls)))
        table.heading("link", text="Link")
        table.heading("outputs", text="Outputs")
        table.column("link", width=320)
        table.column("outputs", width=260)
        table.pack(fill="both", expand=True, pady=8)
        choices = {url: self.link_formats[url] for url in urls if url in self.link_formats}
        flags = {key: tk.BooleanVar(value=False) for key in MODES}
        def label(url):
            return ", ".join(MODES[key] for key in choices[url]) if url in choices else "Use main format"
        for i, url in enumerate(urls):
            table.insert("", "end", iid=str(i), values=(url, label(url)))
        def select(_event=None):
            selected = [choices.get(urls[int(i)], (self._mode_key(),)) for i in table.selection()]
            for key, flag in flags.items():
                flag.set(bool(selected) and all(key in group for group in selected))
        def apply(reset=False):
            keys = tuple(key for key, flag in flags.items() if flag.get())
            if not reset and not keys:
                messagebox.showinfo("Choose outputs", "Select at least one output.", parent=dialog)
                return
            for i in table.selection():
                url = urls[int(i)]
                if reset:
                    choices.pop(url, None)
                else:
                    choices[url] = keys
                table.set(i, "outputs", label(url))
            self.link_formats = choices.copy()
            select()
        bar = ttk.Frame(frame)
        bar.pack(anchor="w")
        for key, flag in flags.items():
            ttk.Checkbutton(bar, text=MODES[key], variable=flag).pack(side="left")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(8, 0))
        for title, cmd in (("Select all", lambda: table.selection_set(table.get_children())),
                           ("Use main format", lambda: apply(True)), ("Apply to selected", apply)):
            ttk.Button(buttons, text=title, command=cmd).pack(side="left", padx=2)
        ttk.Button(buttons, text="Done", command=dialog.destroy).pack(side="right")
        table.bind("<<TreeviewSelect>>", select)
        table.selection_set("0")
        select()
        self._center_dialog(dialog)
        dialog.grab_set()

    def _mode_key(self):
        return next(key for key, value in MODES.items() if value == self.mode.get())

    def _conflict_key(self):
        return next(key for key, value in CONFLICTS.items() if value == self.conflict.get())

    def _save(self):
        try:
            save_settings({
                "destination": self.destination.get(),
                "mode": self._mode_key(),
                "playlist": self.playlist.get(),
                "conflict": self._conflict_key(),
                "clear_links_on_start": self.clear_links_on_start.get(),
                "clear_results_on_start": self.clear_results_on_start.get(),
                "completion_alert": self.completion_alert.get(),
                "history_limit": self.history_limit.get(),
                "record_history": self.record_history.get(),
                "video_height": VIDEO_QUALITY[self.video_quality.get()],
                "mp3_bitrate": MP3_QUALITY[self.mp3_quality.get()],
                "video_container": VIDEO_CONTAINERS[self.video_container.get()],
                "caption_language": CAPTION_LANGUAGES[self.caption_language.get()],
                "appearance": self.appearance.get(),
                "accent": self.accent.get(),
                "window_size": f"{self.winfo_width()}x{self.winfo_height()}",
            })
            self._save_history()
        except OSError:
            self.summary.set("Preferences could not be saved. Downloads can still continue.")

    def _clear_links(self):
        if not self.busy:
            self.input.delete("1.0", "end")
            self.link_formats.clear()
            self.input.focus_set()

    def _clear_results(self, update_message=True):
        if self.busy:
            return
        for row in tuple(self.row_jobs):
            self.table.delete(row)
        self.result_count.set("0 results")
        self.results = []
        self.details.clear()
        self.row_jobs.clear()
        self.row_destinations.clear()
        self.row_files.clear()
        self.row_history_ids.clear()
        self.row_ids = {}
        self.finished = 0
        self.progress.configure(value=0, maximum=1)
        self.retry.configure(state="disabled")
        self.detail.set("Select a download to see its details.")
        self._update_result_controls()
        if update_message:
            self.summary.set("Results cleared · history was kept")

    def _remove_selected_result(self):
        if self.busy:
            return
        selection = self._selected_iids()
        if not selection:
            return
        for iid in selection:
            if self.table.exists(iid):
                self.table.delete(iid)
            self.details.pop(iid, None)
            self.row_jobs.pop(iid, None)
            self.row_destinations.pop(iid, None)
            self.row_files.pop(iid, None)
            self.row_history_ids.pop(iid, None)
        self.detail.set("Select a download to see its details.")
        self._filter_results()

    def _remove_selected_event(self, _event=None):
        self._remove_selected_result()
        return "break"

    def _selected_iids(self):
        return tuple(self.table.selection())

    def _selected_iid(self):
        selection = self._selected_iids()
        return selection[0] if selection else None

    def _select_all_results(self, _event=None):
        if self.busy:
            return "break" if _event is not None else None
        rows = self.table.get_children()
        if rows:
            self.table.selection_set(rows)
            self._select()
        return "break" if _event is not None else None

    def _status_jobs(self, status):
        return [self.row_jobs[iid] for iid in self.row_jobs
                if self.table.set(iid, "status") == status]

    def _download_selected(self):
        if not self.busy and self._selected_iids():
            self._start([self.row_jobs[iid] for iid in self._selected_iids()])

    def _download_selected_event(self, _event=None):
        self._download_selected()
        return "break"

    def _retry(self):
        failed = self._status_jobs("Failed")
        if failed:
            self._start(failed)

    def _resume_remaining(self):
        if self.busy or not self.stopped_jobs:
            return
        links = list(dict.fromkeys(self.stopped_jobs))
        self._start(links)

    def _update_result_controls(self):
        rows = self.table.get_children()
        selection = self._selected_iids()
        idle = not self.busy
        self.clear_results_button.configure(state="normal" if idle and self.row_jobs else "disabled")
        self.select_all_button.configure(state="normal" if idle and rows else "disabled")
        self.remove_result_button.configure(state="normal" if idle and selection else "disabled")
        self.download_selected_button.configure(state="normal" if idle and selection else "disabled")
        can_delete = idle and any(self.row_files.get(iid) for iid in selection)
        self.delete_files_button.configure(state="normal" if can_delete else "disabled")
        can_open_file = idle and len(selection) == 1 and any(Path(path).is_file() for path in self.row_files.get(selection[0], ()))
        self.open_file_button.configure(state="normal" if can_open_file else "disabled")
        self.retry.configure(state="normal" if idle and self._status_jobs("Failed") else "disabled")
        self.resume_remaining.configure(state="normal" if idle and self.stopped_jobs else "disabled")

    def _delete_selected_files(self):
        if self.busy:
            return
        selection = self._selected_iids()
        if not selection:
            return
        candidates = []
        for iid in selection:
            candidates.extend(self.row_files.get(iid, ()))
        existing = [Path(path) for path in dict.fromkeys(candidates) if Path(path).is_file()]
        if not existing:
            messagebox.showinfo("Delete files", "No downloaded files are available for the selected result(s).", parent=self)
            return
        if not messagebox.askyesno("Delete downloaded files?", f"Delete {len(existing)} downloaded file{'s' if len(existing) != 1 else ''} from disk?\n\nThis cannot be undone.", parent=self):
            return
        deleted = set()
        failures = []
        for path in existing:
            try:
                path.unlink()
                deleted.add(str(path.resolve()))
            except OSError as error:
                failures.append(f"{path.name}: {error}")
        for iid in selection:
            known = self.row_files.get(iid, ())
            remaining = []
            changed = False
            for raw in known:
                try:
                    resolved = str(Path(raw).resolve())
                except OSError:
                    resolved = raw
                if resolved in deleted:
                    changed = True
                elif Path(raw).is_file():
                    remaining.append(raw)
            self.row_files[iid] = tuple(remaining)
            if changed and self.table.exists(iid):
                title, _, _ = self.table.item(iid, "values")
                status = "Partial delete" if remaining else "Deleted"
                tag = "Warning" if remaining else "Deleted"
                self.table.item(iid, values=(title, status, "—"), tags=(tag,))
                self.details[iid] = "Some downloaded files were deleted; others remain." if remaining else "Downloaded file(s) deleted from disk."
                history_id = self.row_history_ids.get(iid)
                if history_id:
                    self._history_update_by_id(history_id, status=status, detail=self.details[iid], files=tuple(remaining))
        self._save_history()
        self._filter_results()
        self._select()
        self._update_result_controls()
        if failures:
            messagebox.showwarning("Some files could not be deleted", "\n".join(failures[:8]), parent=self)
        else:
            self.summary.set(f"Deleted {len(deleted)} downloaded file{'s' if len(deleted) != 1 else ''}")

    def _copy_text(self, text):
        if text:
            self.clipboard_clear()
            self.clipboard_append(str(text))

    def _copy_selected_link(self):
        self._copy_text("\n".join(dict.fromkeys(self.row_jobs[iid][0] for iid in self._selected_iids())))

    def _copy_selected_detail(self):
        self._copy_text("\n\n".join(self.details.get(iid, "") for iid in self._selected_iids() if self.details.get(iid)))

    def _select(self, _event=None):
        selection = self._selected_iids()
        if len(selection) == 1:
            self.detail.set(self.details.get(selection[0], "Waiting to download."))
        elif selection:
            tracked = sum(bool(self.row_files.get(iid)) for iid in selection)
            self.detail.set(f"{len(selection)} results selected · {tracked} with tracked downloaded files")
        else:
            self.detail.set("Select a download to see its details.")
        self._update_result_controls()

    def _open_selected_folder(self, _event=None):
        iid = self._selected_iid()
        self._open_path(self.row_destinations.get(iid) if iid else None)

    def _open_selected_file(self):
        iid = self._selected_iid()
        if not iid:
            return
        for raw in self.row_files.get(iid, ()):
            path = Path(raw)
            if path.is_file():
                self._open_path(path, file_ok=True)
                return
        messagebox.showinfo("Open file", "No tracked downloaded file is available for this result.", parent=self)

    def _open_selected_file_event(self, _event=None):
        self._open_selected_file_or_folder()
        return "break"

    def _open_selected_file_or_folder(self, _event=None):
        iid = self._selected_iid()
        if iid and any(Path(path).is_file() for path in self.row_files.get(iid, ())):
            self._open_selected_file()
        else:
            self._open_selected_folder()

    def _open_path(self, target, file_ok=False):
        if not target:
            messagebox.showinfo("Open", "Choose an existing folder or completed download first.", parent=self)
            return
        path = Path(target).expanduser()
        valid = path.is_file() if file_ok else path.is_dir()
        if not valid:
            messagebox.showinfo("Open", "The selected path is no longer available.", parent=self)
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(path))
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
        except OSError as error:
            messagebox.showerror("Cannot open", str(error), parent=self)

    def _open_folder(self):
        target = self.active_destination if self.busy else Path(self.destination.get()).expanduser()
        self._open_path(target)

    def _history_limit_value(self) -> int:
        value = self.history_limit.get()
        return value if isinstance(value, int) and value >= 0 else 500

    def _trim_history(self):
        limit = self._history_limit_value()
        if limit > 0 and len(self.history) > limit:
            self.history = self.history[-limit:]

    def _save_history(self):
        self._trim_history()
        try:
            save_history(self.history, limit=self._history_limit_value())
        except OSError:
            self.history_save_error = True
            return False
        self.history_save_error = False
        return True

    def _history_add_attempts(self, jobs, destination: Path) -> dict[int, str]:
        ids = {}
        if not self.record_history.get():
            return ids
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        token = time.time_ns()
        for index, (url, mode) in enumerate(jobs):
            entry_id = f"{token}-{index}"
            ids[index] = entry_id
            self.history.append({
                "id": entry_id,
                "timestamp": stamp,
                "url": url,
                "title": url,
                "status": "Queued",
                "detail": "Waiting to download.",
                "destination": str(destination),
                "mode": mode,
                "files": [],
            })
        self._save_history()
        return ids

    def _history_entry(self, entry_id: str) -> dict | None:
        for entry in reversed(self.history):
            if entry.get("id") == entry_id:
                return entry
        return None

    def _history_update_by_id(self, entry_id: str, **values):
        entry = self._history_entry(entry_id)
        if not entry:
            return
        for key, value in values.items():
            if key == "files":
                entry[key] = list(value or ())
            elif value is not None:
                entry[key] = value
        entry["updated"] = datetime.now().astimezone().isoformat(timespec="seconds")

    def _history_update_event(self, event: DownloadEvent):
        entry_id = self.active_history_ids.get(event.index)
        if not entry_id:
            return
        self._history_update_by_id(entry_id, status=event.status, title=event.title or None, detail=event.detail or None, files=event.files if event.files else None)
        if event.status in {"Completed", "Failed", "Stopped", "Deleted"}:
            self._save_history()

    def _open_history(self):
        dialog = tk.Toplevel(self)
        dialog.title("pDrop Download History")
        dialog.transient(self)
        dialog.geometry("960x580")
        dialog.minsize(820, 440)
        self._prepare_dialog(dialog)
        frame = ttk.Frame(dialog, padding=18)
        frame.pack(fill="both", expand=True)
        card = ttk.Frame(frame, style="Card.TFrame", padding=14)
        card.pack(fill="both", expand=True)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)
        top = ttk.Frame(card, style="Card.TFrame")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 9))
        ttk.Label(top, text="Download History", style="CardTitle.TLabel").pack(side="left")
        ttk.Label(top, text="Recording enabled" if self.record_history.get() else "Recording disabled", style="Muted.TLabel").pack(side="left", padx=(8, 0))
        query = tk.StringVar()
        count = tk.StringVar()
        search = ttk.Frame(card, style="Card.TFrame")
        search.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(search, text="Search", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        ttk.Entry(search, textvariable=query).pack(side="left", expand=True, fill="x")
        ttk.Label(search, textvariable=count, style="Muted.TLabel").pack(side="right", padx=8)
        table_frame = ttk.Frame(card, style="Card.TFrame")
        table_frame.grid(row=2, column=0, sticky="nsew")
        table = ttk.Treeview(table_frame, columns=("date", "title", "status", "url"), show="headings", selectmode="extended")
        for name, label, width in (("date", "Date", 145), ("title", "Title", 280), ("status", "Status", 105), ("url", "Link", 300)):
            table.heading(name, text=label)
            table.column(name, width=width, minwidth=80, stretch=name in {"title", "url"})
        table.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
        scroll.pack(side="right", fill="y")
        table.configure(yscrollcommand=scroll.set)

        def refresh():
            for row in table.get_children():
                table.delete(row)
            for entry in reversed(self.history):
                entry_id = str(entry.get("id", ""))
                if not entry_id or not _matches_query(query.get(), entry.get("title"), entry.get("url"), entry.get("status"), entry.get("timestamp"), MODES.get(entry.get("mode"), "")):
                    continue
                raw_date = str(entry.get("timestamp", ""))
                display_date = raw_date.replace("T", " ")[:16]
                table.insert("", "end", iid=entry_id, values=(display_date, f"{MODES.get(entry.get('mode'), 'Video')}: {entry.get('title') or entry.get('url', '')}", entry.get("status", ""), entry.get("url", "")))
            count.set(f"{len(table.get_children())} of {len(self.history)}" + (" · Save failed" if self.history_save_error else ""))
            update_buttons()

        def selected_entries():
            ids = set(table.selection())
            return [entry for entry in self.history if str(entry.get("id", "")) in ids]

        def copy_links():
            self._copy_text("\n".join(entry.get("url", "") for entry in selected_entries() if entry.get("url")))

        def redownload():
            if self.busy:
                return
            urls = [(entry["url"], entry.get("mode", "video")) for entry in selected_entries() if entry.get("url")]
            if urls:
                dialog.destroy()
                self._start(urls)

        def export_links():
            entries = selected_entries()
            if not entries:
                visible = set(table.get_children())
                entries = [entry for entry in self.history if str(entry.get("id", "")) in visible]
            links = list(dict.fromkeys(str(entry["url"]) for entry in entries if entry.get("url")))
            if not links:
                return
            path = filedialog.asksaveasfilename(parent=dialog, title="Export link list (may contain private URLs)", defaultextension=".txt", filetypes=(("Text files", "*.txt"),))
            if path:
                try:
                    Path(path).write_text("\n".join(links) + "\n", encoding="utf-8")
                except OSError as error:
                    messagebox.showerror("Cannot export links", str(error), parent=dialog)

        def delete_selected():
            ids = set(table.selection())
            if not ids:
                return
            self.history = [entry for entry in self.history if str(entry.get("id", "")) not in ids]
            self._save_history()
            refresh()

        def clear_all():
            if not self.history:
                return
            if messagebox.askyesno("Clear download history?", "Remove all saved download-history entries?\n\nDownloaded files will not be deleted.", parent=dialog):
                self.history.clear()
                self._save_history()
                refresh()

        buttons = ttk.Frame(card, style="Card.TFrame")
        buttons.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        select_all = ttk.Button(buttons, text="Select All", command=lambda: table.selection_set(table.get_children()), takefocus=False)
        select_all.pack(side="left")
        copy_button = ttk.Button(buttons, text="Copy Links", command=copy_links, takefocus=False)
        copy_button.pack(side="left", padx=(6, 0))
        redownload_button = ttk.Button(buttons, text="Download Selected", command=redownload, takefocus=False)
        redownload_button.pack(side="left", padx=(6, 0))
        delete_button = ttk.Button(buttons, text="Delete Selected", style="Delete.TButton", command=delete_selected, takefocus=False)
        delete_button.pack(side="left", padx=(6, 0))
        clear_button = ttk.Button(buttons, text="Clear All", command=clear_all, takefocus=False)
        clear_button.pack(side="left", padx=(6, 0))
        export_button = ttk.Button(buttons, text="Export TXT…", command=export_links)
        export_button.pack(side="left", padx=6)
        ttk.Button(buttons, text="Close", command=dialog.destroy, takefocus=False).pack(side="right")

        def update_buttons(_event=None):
            has_rows = bool(table.get_children())
            selected = bool(table.selection())
            select_all.configure(state="normal" if has_rows else "disabled")
            copy_button.configure(state="normal" if selected else "disabled")
            redownload_button.configure(state="normal" if selected and not self.busy else "disabled")
            delete_button.configure(state="normal" if selected else "disabled")
            clear_button.configure(state="normal" if self.history else "disabled")
            export_button.configure(state="normal" if has_rows else "disabled")

        table.bind("<<TreeviewSelect>>", update_buttons)
        table.bind("<Control-a>", lambda _event: (table.selection_set(table.get_children()), "break")[-1])
        table.bind("<Delete>", lambda _event: (delete_selected(), "break")[-1])
        query.trace_add("write", lambda *_: refresh())
        refresh()
        self._center_dialog(dialog)
        dialog.grab_set()

    def _center_dialog(self, dialog):
        dialog.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - dialog.winfo_width()) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - dialog.winfo_height()) // 3)
        dialog.geometry(f"+{x}+{y}")

    def _prepare_dialog(self, dialog):
        dialog.configure(bg=self.palette["bg"])
        _set_window_icon(dialog)

    def _open_help(self):
        guide = getattr(self, "help_guide", None)
        if guide is not None and guide.winfo_exists():
            guide.master.lift()
            guide.text.focus_set()
            return
        dialog = tk.Toplevel(self)
        dialog.title("pDrop Help")
        dialog.transient(self)
        dialog.geometry("850x650")
        dialog.minsize(620, 420)
        self._prepare_dialog(dialog)
        self.help_guide = HelpGuide(dialog, self.palette, self._open_tutorial)
        self.help_guide.pack(fill="both", expand=True)
        self._center_dialog(dialog)

    def _open_tutorial(self):
        tutorial = getattr(self, "tutorial", None)
        if tutorial is not None and tutorial.winfo_exists():
            tutorial.master.lift()
            return
        parent = self.help_guide.master
        dialog = tk.Toplevel(parent)
        dialog.title("pDrop Interactive Tutorial")
        dialog.transient(parent)
        self._prepare_dialog(dialog)
        self.tutorial = PracticeTutorial(dialog, self.palette)
        self.tutorial.pack(fill="both", expand=True)
        dialog.update_idletasks()
        dialog.minsize(max(760, dialog.winfo_reqwidth()), max(560, dialog.winfo_reqheight()))
        dialog.geometry(f"{max(900, dialog.winfo_reqwidth())}x{max(640, dialog.winfo_reqheight())}")
        self._center_dialog(dialog)
        dialog.grab_set()

    def _open_settings(self):
        dialog = tk.Toplevel(self)
        dialog.title("pDrop Settings")
        dialog.transient(self)
        dialog.resizable(True, True)
        self._prepare_dialog(dialog)
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill="both", expand=True)
        appearance = tk.StringVar(value=APPEARANCE_CHOICES[self.appearance.get()])
        accent = tk.StringVar(value=ACCENT_CHOICES[self.accent.get()])
        conflict = tk.StringVar(value=self.conflict.get())
        playlist = tk.BooleanVar(value=self.playlist.get())
        clear_links = tk.BooleanVar(value=self.clear_links_on_start.get())
        clear_results = tk.BooleanVar(value=self.clear_results_on_start.get())
        completion_alert = tk.BooleanVar(value=self.completion_alert.get())
        current_limit = self.history_limit.get()
        history_limit_label = next((label for label, value in HISTORY_LIMIT_CHOICES.items() if value == current_limit), "500 entries")
        history_limit = tk.StringVar(value=history_limit_label)
        record_history = tk.BooleanVar(value=self.record_history.get())
        video_quality = tk.StringVar(value=self.video_quality.get())
        mp3_quality = tk.StringVar(value=self.mp3_quality.get())
        video_container = tk.StringVar(value=self.video_container.get())
        caption_language = tk.StringVar(value=self.caption_language.get())
        tabs = ttk.Notebook(frame)
        tabs.pack(fill="both", expand=True)
        tabs.enable_traversal()
        general = ttk.Frame(tabs, style="Card.TFrame", padding=14)
        tabs.add(general, text="Appearance")
        ttk.Label(general, text="Appearance", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(general, text="System follows Windows light/dark. Clam keeps the original beta look.", style="Muted.TLabel").pack(anchor="w", pady=(2, 8))
        appearance_row = ttk.Frame(general, style="Card.TFrame")
        appearance_row.pack(fill="x", pady=(0, 7))
        ttk.Label(appearance_row, text="Mode", style="Card.TLabel", width=14).pack(side="left")
        ttk.Combobox(appearance_row, textvariable=appearance, values=list(APPEARANCE_CHOICES.values()), state="readonly", width=26).pack(side="left")
        accent_row = ttk.Frame(general, style="Card.TFrame")
        accent_row.pack(fill="x")
        ttk.Label(accent_row, text="Accent", style="Card.TLabel", width=14).pack(side="left")
        ttk.Combobox(accent_row, textvariable=accent, values=list(ACCENT_CHOICES.values()), state="readonly", width=26).pack(side="left")
        downloads = ttk.Frame(tabs, style="Card.TFrame", padding=14)
        tabs.add(downloads, text="Downloads")
        ttk.Label(downloads, text="Downloads", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 7))
        conflict_row = ttk.Frame(downloads, style="Card.TFrame")
        conflict_row.pack(fill="x", pady=(0, 5))
        ttk.Label(conflict_row, text="Existing files", style="Card.TLabel", width=14).pack(side="left")
        ttk.Combobox(conflict_row, textvariable=conflict, values=list(CONFLICTS.values()), state="readonly", width=26).pack(side="left")
        ttk.Checkbutton(downloads, text="Download playlists / multi-video pages", variable=playlist).pack(anchor="w", pady=3)
        ttk.Checkbutton(downloads, text="Clear pasted links when a download starts", variable=clear_links).pack(anchor="w", pady=3)
        ttk.Checkbutton(downloads, text="Clear previous results when a new download starts", variable=clear_results).pack(anchor="w", pady=3)
        ttk.Checkbutton(downloads, text="Play a completion alert when a queue finishes", variable=completion_alert).pack(anchor="w", pady=3)
        outputs = ttk.Frame(tabs, style="Card.TFrame", padding=14)
        tabs.add(outputs, text="Output")
        ttk.Label(outputs, text="Output preferences", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
        for label, variable, choices in (("Video quality", video_quality, VIDEO_QUALITY), ("MP3 bitrate", mp3_quality, MP3_QUALITY), ("Video container", video_container, VIDEO_CONTAINERS), ("Caption language", caption_language, CAPTION_LANGUAGES)):
            row = ttk.Frame(outputs, style="Card.TFrame")
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, style="Card.TLabel", width=18).pack(side="left")
            ttk.Combobox(row, textvariable=variable, values=list(choices), state="readonly", width=26).pack(side="left")
        ttk.Label(outputs, text="Quality is a maximum. MP4 is preferred, not forced. Captions depend on available tracks.", style="Muted.TLabel", wraplength=350).pack(anchor="w", pady=(10, 0))
        history_card = ttk.Frame(tabs, style="Card.TFrame", padding=14)
        tabs.add(history_card, text="History")
        ttk.Label(history_card, text="History", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 7))
        ttk.Checkbutton(history_card, text="Record new download history", variable=record_history).pack(anchor="w", pady=(0, 5))
        ttk.Label(history_card, text="Disabling recording keeps previous history. Use History > Clear All to remove it.", style="Muted.TLabel", wraplength=350).pack(anchor="w", pady=(0, 8))
        history_row = ttk.Frame(history_card, style="Card.TFrame")
        history_row.pack(fill="x")
        ttk.Label(history_row, text="Keep", style="Card.TLabel", width=14).pack(side="left")
        ttk.Combobox(history_row, textvariable=history_limit, values=list(HISTORY_LIMIT_CHOICES), state="readonly", width=26).pack(side="left")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(14, 0))

        def apply():
            self.appearance.set({label: key for key, label in APPEARANCE_CHOICES.items()}[appearance.get()])
            self.accent.set({label: key for key, label in ACCENT_CHOICES.items()}[accent.get()])
            self.conflict.set(conflict.get())
            self.playlist.set(playlist.get())
            self.clear_links_on_start.set(clear_links.get())
            self.clear_results_on_start.set(clear_results.get())
            self.completion_alert.set(completion_alert.get())
            self.history_limit.set(HISTORY_LIMIT_CHOICES[history_limit.get()])
            self.record_history.set(record_history.get())
            self.video_quality.set(video_quality.get())
            self.mp3_quality.set(mp3_quality.get())
            self.video_container.set(video_container.get())
            self.caption_language.set(caption_language.get())
            self._trim_history()
            self._apply_appearance()
            self._save()
            dialog.destroy()

        ttk.Button(buttons, text="Cancel", command=dialog.destroy, takefocus=False).pack(side="right")
        ttk.Button(buttons, text="Save", style="Primary.TButton", command=apply, takefocus=False).pack(side="right", padx=(0, 8))
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        self._center_dialog(dialog)
        dialog.grab_set()

    def _diagnostics_text(self) -> str:
        try:
            import yt_dlp
            ytdlp_version = yt_dlp.version.__version__
        except Exception:
            ytdlp_version = "unavailable"
        runtime = "not found"
        for name in ("qjs", "deno", "node"):
            path = find_tool(name)
            if path:
                runtime = f"{name} (available)"
                break
        ffmpeg = "available" if find_tool("ffmpeg") else "not found"
        ffprobe = "available" if find_tool("ffprobe") else "not found"
        return "\n".join([
            f"pDrop: {__version__}",
            f"Python: {sys.version.split()[0]}",
            f"Platform: {sys.platform}",
            f"yt-dlp: {ytdlp_version}",
            f"JavaScript runtime: {runtime}",
            f"FFmpeg: {ffmpeg}",
            f"FFprobe: {ffprobe}",
        ])

    def _check_updates(self, status_var: tk.StringVar):
        status_var.set(f"Current: {__version__} · Checking GitHub…")

        def worker():
            try:
                request = Request(LATEST_RELEASE_API, headers={"User-Agent": f"pDrop/{__version__}", "Accept": "application/vnd.github+json"})
                with urlopen(request, timeout=8) as response:
                    data = json.load(response)
                latest = str(data.get("tag_name", "")).lstrip("v")
                if not latest:
                    raise ValueError("No release tag returned.")
                if _version_tuple(latest) > _version_tuple(__version__):
                    message = f"Current: {__version__} · Latest stable: {latest} · Update available"
                else:
                    message = f"Current: {__version__} · Latest stable: {latest} · Up to date"
            except Exception:
                message = f"Current: {__version__} · Could not query GitHub automatically; use Latest Release to check manually."
            self.after(0, lambda: status_var.set(message))

        threading.Thread(target=worker, daemon=True).start()

    def _open_about(self):
        dialog = tk.Toplevel(self)
        dialog.title("About pDrop")
        dialog.transient(self)
        dialog.resizable(False, False)
        self._prepare_dialog(dialog)
        frame = ttk.Frame(dialog, padding=22)
        frame.pack(fill="both", expand=True)
        card = ttk.Frame(frame, style="Card.TFrame", padding=18)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text="pDrop", style="CardTitle.TLabel", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(card, text=f"Version {__version__}", style="Muted.TLabel").pack(anchor="w", pady=(2, 10))
        ttk.Label(card, text="A lightweight desktop GUI for downloading video and audio with yt-dlp.", style="Card.TLabel", wraplength=500).pack(anchor="w")
        update_status = tk.StringVar(value=f"Current: {__version__} · Latest stable: not checked")
        ttk.Label(card, textvariable=update_status, style="Muted.TLabel", wraplength=500).pack(anchor="w", pady=(10, 0))
        diagnostics = self._diagnostics_text()
        diagnostics_box = tk.Text(card, height=7, width=68, wrap="none", font=("Consolas", 8), relief="flat", padx=8, pady=7)
        diagnostics_box.configure(bg=self.palette["input"], fg=self.palette["text"], selectbackground=self.palette["selection"], selectforeground=self.palette["text"])
        diagnostics_box.insert("1.0", diagnostics)
        diagnostics_box.configure(state="disabled")
        diagnostics_box.pack(fill="x", pady=(12, 0))
        actions = ttk.Frame(card, style="Card.TFrame")
        actions.pack(fill="x", pady=(14, 0))
        ttk.Button(actions, text="Check for Updates", style="Primary.TButton", command=lambda: self._check_updates(update_status), takefocus=False).pack(side="left")
        ttk.Button(actions, text="Latest Release", command=lambda: webbrowser.open(RELEASES_URL), takefocus=False).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Copy Diagnostics", command=lambda: self._copy_text(diagnostics), takefocus=False).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="GitHub", command=lambda: webbrowser.open(REPOSITORY_URL), takefocus=False).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Close", command=dialog.destroy, takefocus=False).pack(side="left", padx=(8, 0))
        self._center_dialog(dialog)
        dialog.grab_set()

    def _start(self, links=None):
        if self.busy:
            return
        from_input = links is None
        try:
            if from_input:
                urls = parse_links(self.input.get("1.0", "end"))
                submitted = [(url, mode) for url in urls for mode in self.link_formats.get(url, (self._mode_key(),))]
            else:
                submitted = list(dict.fromkeys(links))
            if not submitted:
                raise ValueError("Choose at least one link to download.")
            destination = prepare_destination(Path(self.destination.get()))
            check_dependencies()
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Cannot start download", str(error), parent=self)
            return
        self.destination.set(str(destination))
        self.active_destination = destination
        self._save()
        options = DownloadOptions(destination=destination, mode=self._mode_key(), playlist=self.playlist.get(), conflict=self._conflict_key(),
                                  video_height=VIDEO_QUALITY[self.video_quality.get()], mp3_bitrate=MP3_QUALITY[self.mp3_quality.get()],
                                  video_container=VIDEO_CONTAINERS[self.video_container.get()], caption_language=CAPTION_LANGUAGES[self.caption_language.get()])
        self.jobs = list(submitted)
        self.stopped_jobs = [url for url in self.stopped_jobs if url not in self.jobs]
        self.results = []
        self.finished = 0
        self.stop_event.clear()
        self.stop_committed = False
        if self.clear_results_on_start.get():
            self._clear_results(update_message=False)
        if from_input and self.clear_links_on_start.get():
            self._clear_links()
        self.batch_number += 1
        self.row_ids = {}
        self.active_history_ids = self._history_add_attempts(self.jobs, destination)
        for index, (url, mode) in enumerate(self.jobs):
            iid = f"{self.batch_number}:{index}"
            self.row_ids[index] = iid
            self.row_jobs[iid] = (url, mode)
            self.row_destinations[iid] = str(destination)
            self.row_files[iid] = ()
            self.row_history_ids[iid] = self.active_history_ids.get(index, "")
            self.table.insert("", "end", iid=iid, values=(f"{MODES[mode]}: {url}", "Queued", "—"), tags=("Queued",))
        self.progress.configure(value=0, maximum=max(1, len(self.jobs)))
        self.summary.set(f"0 of {len(self.jobs)} outputs finished")
        self.detail.set("Connecting…")
        self._filter_results()
        self._set_busy(True)
        threading.Thread(target=self._work, args=(list(self.jobs), options), daemon=True).start()

    def _work(self, links, options):
        try:
            results = DownloadQueue(options, self.events.put, self.stop_event).run(links)
            self.events.put(("done", results))
        except Exception as error:
            self.events.put(("fatal", str(error)))

    def _set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for widget in (self.download, self.browse, self.folder_entry, self.playlist_check, self.clear_links_button, self.paste_button, self.formats_button, self.import_button, self.settings_button):
            widget.configure(state=state)
        self.input.configure(state=state)
        self.mode_picker.configure(state="disabled" if busy else "readonly")
        self._update_stop_button()
        self._update_result_controls()

    def _queue_has_next(self):
        return self.busy and (len(self.jobs) - self.finished) > 1

    def _update_stop_button(self):
        if not hasattr(self, "stop"):
            return
        if not self.busy:
            self.stop.configure(text="Stop After Current", style="Stop.TButton", state="disabled")
            return
        if self.stop_event.is_set():
            if self.stop_committed or self.closing:
                self.stop.configure(text="Stopping Queue…", style="Stop.TButton", state="disabled")
            else:
                self.stop.configure(text="Resume Queue", style="StopArmed.TButton", state="normal")
            return
        self.stop.configure(text="Stop After Current", style="Stop.TButton", state="normal" if self._queue_has_next() else "disabled")

    def _poll(self):
        for _ in range(200):
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if isinstance(event, DownloadEvent):
                self._handle_event(event)
            elif event[0] == "done":
                self.results = event[1]
                for index, result in enumerate(self.results):
                    iid = self.row_ids.get(index)
                    if iid and result.files:
                        self.row_files[iid] = result.files
                    history_id = self.active_history_ids.get(index)
                    if history_id:
                        self._history_update_by_id(history_id, status=result.status, title=result.title or result.url, detail=result.detail, files=result.files)
                completed = sum(r.status == "Completed" for r in self.results)
                failed = sum(r.status == "Failed" for r in self.results)
                stopped = sum(r.status == "Stopped" for r in self.results)
                newly_stopped = [job for job, r in zip(self.jobs, self.results) if r.status == "Stopped"]
                self.stopped_jobs = list(dict.fromkeys(self.stopped_jobs + newly_stopped))
                self.summary.set(f"Finished · {completed} completed · {failed} failed · {stopped} stopped")
                self.stop_event.clear()
                self.stop_committed = False
                if not self._save_history():
                    self.summary.set(self.summary.get() + " · History could not be saved")
                self._set_busy(False)
                self._notify_completion(failed, stopped)
                if self.closing:
                    self.destroy()
                    return
            else:
                # Recover unfinished jobs instead of leaving them stuck as Downloading.
                for index, job in enumerate(self.jobs):
                    iid = self.row_ids.get(index)
                    if iid and self.table.set(iid, "status") not in {"Completed", "Failed", "Stopped"}:
                        self._handle_event(DownloadEvent(index, "Stopped", detail="Queue interrupted unexpectedly; resume to retry."))
                        self.stopped_jobs.append(job)
                self.stopped_jobs = list(dict.fromkeys(self.stopped_jobs))
                self.stop_event.clear()
                self.stop_committed = False
                self._save_history()
                self._set_busy(False)
                self.summary.set("Queue interrupted · resume remaining to retry")
                if self.closing:
                    self.destroy()
                    return
                messagebox.showerror("Download error", event[1], parent=self)
        self.after(80, self._poll)

    def _handle_event(self, event: DownloadEvent):
        iid = self.row_ids.get(event.index)
        if iid is None or not self.table.exists(iid):
            return
        self._history_update_event(event)
        if event.detail:
            self.details[iid] = event.detail
            self.detail.set(event.detail)
        if event.files:
            self.row_files[iid] = event.files
        if event.status == "Warning":
            self.table.item(iid, tags=("Warning",))
            return
        title, _, _ = self.table.item(iid, "values")
        percent = f"{event.percent:.0f}%" if event.percent is not None else "—"
        self.table.item(iid, values=(f"{MODES[self.row_jobs[iid][1]]}: {event.title}" if event.title else title, event.status, percent), tags=(event.status,))
        if event.status in {"Completed", "Failed", "Stopped"}:
            if event.status == "Stopped":
                self.stop_committed = True
            self.finished += 1
            self.progress.configure(value=self.finished)
            self.summary.set(f"{self.finished} of {len(self.jobs)} outputs finished")
            self._update_stop_button()
        # Avoid rebuilding the entire table on every transfer tick unless filtering.
        if self.result_query.get() or self.result_status.get() != "All statuses":
            self._filter_results()
        else:
            self._update_result_controls()

    def _stop(self):
        if not self.busy or self.stop_committed:
            return
        if self.stop_event.is_set():
            self.stop_event.clear()
            self.summary.set("Queue resumed · the next link will continue normally")
        elif self._queue_has_next():
            self.stop_event.set()
            self.summary.set("Stop requested · current link will finish, then the queue will stop")
        self._update_stop_button()

    def _request_stop(self):
        if self.busy:
            self.stop_event.set()
            self.summary.set("Stopping after the current link finishes…")
            self._update_stop_button()

    def _notify_completion(self, failed: int, stopped: int):
        if not self.completion_alert.get() or self.closing:
            return
        try:
            if sys.platform == "win32":
                import winsound
                sound = winsound.MB_ICONEXCLAMATION if failed or stopped else winsound.MB_ICONASTERISK
                winsound.MessageBeep(sound)
            else:
                self.bell()
        except Exception:
            pass

    def _close(self):
        if self.busy:
            if messagebox.askyesno("Finish before closing?", "Finish the current link, stop the remaining queue, then close pDrop?", parent=self):
                self.closing = True
                self._request_stop()
            return
        self._save()
        self.destroy()


def self_test(report: Path) -> int:
    outcome = {"version": __version__, "ok": False}
    try:
        check_dependencies()
        import yt_dlp
        import yt_dlp_ejs
        from yt_dlp.extractor import gen_extractor_classes
        outcome["extractors"] = len(gen_extractor_classes())
        outcome["yt_dlp"] = yt_dlp.version.__version__
        for name in ("ffmpeg", "ffprobe"):
            executable = find_tool(name)
            if not executable:
                raise RuntimeError(f"Missing bundled {name}")
            result = subprocess.run([executable, "-version"], capture_output=True, text=True, timeout=30, check=True)
            outcome[name] = result.stdout.splitlines()[0]
        js_runtime = find_tool("qjs") or find_tool("deno")
        if not js_runtime:
            raise RuntimeError("Missing bundled JavaScript runtime")
        icon = resource_path("assets", "pDrop.ico")
        if not icon.is_file():
            raise RuntimeError("Missing bundled pDrop icon")
        outcome["icon"] = icon.name
        window = App()
        window.withdraw()
        window.update()
        window.destroy()
        outcome["ok"] = True
    except Exception as error:
        outcome["error"] = str(error)
    report.write_text(json.dumps(outcome, indent=2), encoding="utf-8")
    return 0 if outcome["ok"] else 1


def main():
    parser = argparse.ArgumentParser(description="pDrop video and audio downloader")
    parser.add_argument("--version", action="version", version=f"pDrop {__version__}")
    parser.add_argument("--self-test", type=Path, metavar="REPORT_JSON", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.self_test:
        return self_test(args.self_test)
    App().mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
