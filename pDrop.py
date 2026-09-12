"""pDrop desktop entry point: python pDrop.py."""

import argparse
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from downloader import (
    MODES,
    DownloadEvent,
    DownloadOptions,
    DownloadQueue,
    check_dependencies,
    find_tool,
    parse_links,
    prepare_destination,
)
from settings import load_settings, save_settings
from version import __version__


REPOSITORY_URL = "https://github.com/ED-System-Labs/pDrop"
RELEASES_URL = f"{REPOSITORY_URL}/releases"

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

PALETTES = {
    "light": {
        "bg": "#f4f6fa", "card": "#ffffff", "input": "#ffffff",
        "text": "#182230", "muted": "#667085", "border": "#dfe4ec",
        "header": "#111c30", "header_text": "#ffffff", "header_muted": "#bdc8da",
        "primary": "#2867e8", "primary_active": "#1e55c7", "primary_disabled": "#9bb4e8",
        "success": "#18794e", "success_bg": "#eaf8f0",
        "danger": "#b42318", "danger_bg": "#fff0ee",
        "warning": "#9a6700", "warning_bg": "#fff7db",
        "selection": "#dce8ff", "stop": "#b65b00", "stop_active": "#944a00",
    },
    "dark": {
        "bg": "#0e131b", "card": "#171e29", "input": "#111823",
        "text": "#f2f4f7", "muted": "#98a2b3", "border": "#2b3544",
        "header": "#090e15", "header_text": "#ffffff", "header_muted": "#aebbd0",
        "primary": "#5b82ff", "primary_active": "#7696ff", "primary_disabled": "#39496f",
        "success": "#64d69a", "success_bg": "#173326",
        "danger": "#ff8a80", "danger_bg": "#3a201f",
        "warning": "#f6c453", "warning_bg": "#382f18",
        "selection": "#26395f", "stop": "#d58b35", "stop_active": "#e2a45d",
    },
    "clam": {
        "bg": "#f3f5f9", "card": "#f3f5f9", "input": "#ffffff",
        "text": "#1f2937", "muted": "#667085", "border": "#cfd6e0",
        "header": "#17243c", "header_text": "#ffffff", "header_muted": "#c3d2eb",
        "primary": "#2563eb", "primary_active": "#1d4ed8", "primary_disabled": "#94a3b8",
        "success": "#167046", "success_bg": "#edf8f2",
        "danger": "#b42318", "danger_bg": "#fff0ee",
        "warning": "#946200", "warning_bg": "#fff6d8",
        "selection": "#dbeafe", "stop": "#b65b00", "stop_active": "#944a00",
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
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if value else "dark"
        except OSError:
            pass
    return "light"


def _system_accent() -> str:
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\DWM")
            value, _ = winreg.QueryValueEx(key, "ColorizationColor")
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
        rgb = [round(value + (255 - value) * min(factor, 1)) for value in rgb]
    else:
        rgb = [round(value * (1 + max(factor, -1))) for value in rgb]
    return "#" + "".join(f"{max(0, min(255, value)):02x}" for value in rgb)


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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"pDrop {__version__}")
        _set_window_icon(self)
        self.minsize(800, 650)
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.stop_committed = False
        self.busy = False
        self.closing = False
        self.results = []
        self.links = []
        self.details = {}
        self.row_urls = {}
        self.row_destinations = {}
        self.row_files = {}
        self.finished = 0
        self.active_destination = None
        self.batch_number = 0
        self.row_ids = {}

        preferences = load_settings()
        self.geometry(_valid_window_size(preferences.get("window_size")) or "980x790")
        destination = preferences.get("destination")
        if not isinstance(destination, str) or not destination.strip():
            destination = str(Path.home() / "Downloads")
        self.destination = tk.StringVar(value=destination)
        mode = preferences.get("mode", "video")
        self.mode = tk.StringVar(value=MODES.get(mode, MODES["video"])
                                 if isinstance(mode, str) else MODES["video"])
        self.playlist = tk.BooleanVar(value=False)
        self.clear_links_on_start = tk.BooleanVar(
            value=preferences.get("clear_links_on_start", False) is True)
        self.clear_results_on_start = tk.BooleanVar(
            value=preferences.get("clear_results_on_start", True) is not False)
        appearance = preferences.get("appearance", "system")
        if appearance not in APPEARANCE_CHOICES:
            appearance = "system"
        self.appearance = tk.StringVar(value=appearance)
        accent = preferences.get("accent", "system")
        if accent not in ACCENT_CHOICES:
            accent = "system"
        self.accent = tk.StringVar(value=accent)
        self.summary = tk.StringVar(value="Ready · Paste links to get started")
        self.detail = tk.StringVar(value="Select a download to see its details.")
        self.style = ttk.Style(self)
        self.palette = dict(PALETTES["light"])
        self._configure_styles()
        self._build_ui()
        self._refresh_native_colors()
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
        return [("Button.border", {"sticky": "nswe", "border": "1", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})]

    def _configure_styles(self):
        resolved = self._resolved_appearance()
        self.palette = dict(PALETTES.get(resolved, PALETTES["light"]))
        if resolved != "clam":
            primary = self._resolved_accent()
            self.palette["primary"] = primary
            self.palette["primary_active"] = _shade(primary, 0.16 if resolved == "dark" else -0.14)
            self.palette["primary_disabled"] = _shade(primary, -0.48 if resolved == "dark" else 0.48)
        p = self.palette
        self.style.theme_use("clam")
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
        self.style.configure("TEntry", fieldbackground=p["input"], foreground=p["text"], insertcolor=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], padding=7)
        self.style.configure("TCombobox", fieldbackground=p["input"], background=p["input"], foreground=p["text"], arrowcolor=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], padding=6)
        self.style.map("TCombobox", fieldbackground=[("readonly", p["input"]), ("disabled", p["card"])], foreground=[("readonly", p["text"]), ("disabled", p["muted"])], selectbackground=[("readonly", p["selection"])], selectforeground=[("readonly", p["text"])])
        self.style.configure("TCheckbutton", background=p["card"], foreground=p["text"], indicatorbackground=p["input"], indicatorforeground=p["primary"], bordercolor=p["border"], font=("Segoe UI", 10))
        self.style.map("TCheckbutton", background=[("active", p["card"])], foreground=[("disabled", p["muted"])])
        self.style.configure("Treeview", background=p["input"], fieldbackground=p["input"], foreground=p["text"], bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], rowheight=31, font=("Segoe UI", 10))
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
        self.header = tk.Frame(self, bg=p["header"], padx=24, pady=14)
        self.header.pack(fill="x")
        header_left = tk.Frame(self.header, bg=p["header"])
        header_left.pack(side="left")
        self.header_title = tk.Label(header_left, text="pDrop", bg=p["header"], fg=p["header_text"], font=("Segoe UI", 25, "bold"))
        self.header_title.pack(anchor="w")
        self.header_subtitle = tk.Label(header_left, text="Drop links. Download videos and audio.", bg=p["header"], fg=p["header_muted"], font=("Segoe UI", 10))
        self.header_subtitle.pack(anchor="w", pady=(1, 0))
        header_right = tk.Frame(self.header, bg=p["header"])
        header_right.pack(side="right", anchor="n")
        self.settings_button = ttk.Button(header_right, text="Settings", style="Header.TButton", command=self._open_settings, takefocus=False)
        self.settings_button.pack(side="right")
        self.about_button = ttk.Button(header_right, text="About", style="Header.TButton", command=self._open_about, takefocus=False)
        self.about_button.pack(side="right", padx=(0, 2))
        self.version_label = tk.Label(header_right, text=f"v{__version__}", bg=p["header"], fg=p["header_muted"], font=("Segoe UI", 9))
        self.version_label.pack(side="right", padx=(0, 8), pady=(6, 0))

        body = ttk.Frame(self, padding=(20, 18))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)
        links_card = ttk.Frame(body, style="Card.TFrame", padding=15)
        links_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        links_card.columnconfigure(0, weight=1)
        links_header = ttk.Frame(links_card, style="Card.TFrame")
        links_header.grid(row=0, column=0, sticky="ew")
        ttk.Label(links_header, text="Links", style="CardTitle.TLabel").pack(side="left")
        ttk.Label(links_header, text="one per line", style="Muted.TLabel").pack(side="left", padx=(8, 0))
        self.clear_links_button = ttk.Button(links_header, text="Clear", style="Quiet.TButton", command=self._clear_links, takefocus=False)
        self.clear_links_button.pack(side="right")
        input_frame = ttk.Frame(links_card, style="Card.TFrame")
        input_frame.grid(row=1, column=0, sticky="ew", pady=(9, 5))
        self.input = tk.Text(input_frame, height=4, wrap="none", font=("Segoe UI", 10), relief="flat", borderwidth=0, padx=11, pady=9, undo=True)
        self.input.pack(side="left", fill="both", expand=True)
        input_scroll = ttk.Scrollbar(input_frame, orient="vertical", command=self.input.yview)
        input_scroll.pack(side="right", fill="y")
        self.input.configure(yscrollcommand=input_scroll.set)
        self.input.bind("<Return>", self._enter_download)
        self.input.bind("<Shift-Return>", self._newline)
        self.input.bind("<Button-3>", self._show_input_menu)
        ttk.Label(links_card, text="Enter downloads · Shift+Enter adds a line · Ctrl+Enter also downloads", style="Muted.TLabel").grid(row=2, column=0, sticky="w")

        controls_card = ttk.Frame(body, style="Card.TFrame", padding=15)
        controls_card.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        controls_card.columnconfigure(1, weight=1)
        ttk.Label(controls_card, text="Save to", style="Card.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.folder_entry = ttk.Entry(controls_card, textvariable=self.destination)
        self.folder_entry.grid(row=0, column=1, sticky="ew")
        self.browse = ttk.Button(controls_card, text="Browse…", command=self._browse, takefocus=False)
        self.browse.grid(row=0, column=2, padx=(8, 0))
        ttk.Label(controls_card, text="Format", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=(12, 0))
        options = ttk.Frame(controls_card, style="Card.TFrame")
        options.grid(row=1, column=1, columnspan=2, sticky="ew", pady=(12, 0))
        self.mode_picker = ttk.Combobox(options, textvariable=self.mode, values=list(MODES.values()), state="readonly", width=27)
        self.mode_picker.pack(side="left")
        self.playlist_check = ttk.Checkbutton(options, text="Download playlists / multi-video pages", variable=self.playlist)
        self.playlist_check.pack(side="left", padx=(14, 0))

        action_bar = ttk.Frame(body, style="Card.TFrame", padding=(15, 12))
        action_bar.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self.download = ttk.Button(action_bar, text="Download All", style="Primary.TButton", command=self._start, takefocus=False)
        self.download.pack(side="left")
        self.retry = ttk.Button(action_bar, text="Retry Failed", command=self._retry, state="disabled", takefocus=False)
        self.retry.pack(side="left", padx=(8, 0))
        self.stop = ttk.Button(action_bar, text="Stop After Current", style="Stop.TButton", command=self._stop, state="disabled", takefocus=False)
        self.stop.pack(side="left", padx=(8, 0))
        self.open_folder_button = ttk.Button(action_bar, text="Open Folder", command=self._open_folder, takefocus=False)
        self.open_folder_button.pack(side="right")

        results_card = ttk.Frame(body, style="Card.TFrame", padding=15)
        results_card.grid(row=3, column=0, sticky="nsew")
        results_card.columnconfigure(0, weight=1)
        results_card.rowconfigure(1, weight=1)
        results_header = ttk.Frame(results_card, style="Card.TFrame")
        results_header.grid(row=0, column=0, sticky="ew", pady=(0, 9))
        ttk.Label(results_header, text="Downloads", style="CardTitle.TLabel").pack(side="left")
        self.clear_results_button = ttk.Button(results_header, text="Clear Results", style="Quiet.TButton", command=self._clear_results, state="disabled", takefocus=False)
        self.clear_results_button.pack(side="right")
        self.remove_result_button = ttk.Button(results_header, text="Remove Selected", style="Quiet.TButton", command=self._remove_selected_result, state="disabled", takefocus=False)
        self.remove_result_button.pack(side="right", padx=(6, 0))
        self.delete_files_button = ttk.Button(results_header, text="Delete Files", style="Delete.TButton", command=self._delete_selected_files, state="disabled", takefocus=False)
        self.delete_files_button.pack(side="right", padx=(6, 0))
        self.select_all_button = ttk.Button(results_header, text="Select All", style="Quiet.TButton", command=self._select_all_results, state="disabled", takefocus=False)
        self.select_all_button.pack(side="right", padx=(6, 0))
        table_frame = ttk.Frame(results_card, style="Card.TFrame")
        table_frame.grid(row=1, column=0, sticky="nsew")
        self.table = ttk.Treeview(table_frame, columns=("title", "status", "progress"), show="headings", height=7, selectmode="extended")
        for name, label, width in (("title", "Video / link", 520), ("status", "Status", 125), ("progress", "Progress", 85)):
            self.table.heading(name, text=label)
            self.table.column(name, width=width, minwidth=70, stretch=name == "title")
        self.table.pack(side="left", fill="both", expand=True)
        table_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        table_scroll.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=table_scroll.set)
        self.table.bind("<<TreeviewSelect>>", self._select)
        self.table.bind("<Double-1>", self._open_selected_folder)
        self.table.bind("<Button-3>", self._show_result_menu)
        self.table.bind("<Control-a>", self._select_all_results)
        progress_frame = ttk.Frame(results_card, style="Card.TFrame")
        progress_frame.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        progress_frame.columnconfigure(0, weight=1)
        ttk.Label(progress_frame, textvariable=self.summary, style="Summary.TLabel").grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(progress_frame, mode="determinate")
        self.progress.grid(row=1, column=0, sticky="ew", pady=(7, 7))
        self.detail_label = ttk.Label(progress_frame, textvariable=self.detail, style="Muted.TLabel", wraplength=860)
        self.detail_label.grid(row=2, column=0, sticky="ew")

        self.input_menu = tk.Menu(self, tearoff=False)
        self.input_menu.add_command(label="Paste", command=lambda: self.input.event_generate("<<Paste>>"))
        self.input_menu.add_command(label="Copy", command=lambda: self.input.event_generate("<<Copy>>"))
        self.input_menu.add_command(label="Cut", command=lambda: self.input.event_generate("<<Cut>>"))
        self.input_menu.add_separator()
        self.input_menu.add_command(label="Clear Links", command=self._clear_links)
        self.result_menu = tk.Menu(self, tearoff=False)
        self.result_menu.add_command(label="Open Folder", command=self._open_selected_folder)
        self.result_menu.add_command(label="Copy Link(s)", command=self._copy_selected_link)
        self.result_menu.add_command(label="Copy Details", command=self._copy_selected_detail)
        self.result_menu.add_separator()
        self.result_menu.add_command(label="Select All", command=self._select_all_results)
        self.result_menu.add_command(label="Delete Downloaded Files", command=self._delete_selected_files)
        self.result_menu.add_command(label="Remove Selected", command=self._remove_selected_result)
        self.result_menu.add_command(label="Clear Results", command=self._clear_results)
        self.input.focus_set()

    def _refresh_native_colors(self):
        p = self.palette
        self.configure(background=p["bg"])
        for widget in (self.header, self.header_title.master, self.version_label.master):
            widget.configure(bg=p["header"])
        self.header_title.configure(bg=p["header"], fg=p["header_text"])
        self.header_subtitle.configure(bg=p["header"], fg=p["header_muted"])
        self.version_label.configure(bg=p["header"], fg=p["header_muted"])
        self.input.configure(bg=p["input"], fg=p["text"], insertbackground=p["text"], selectbackground=p["selection"], selectforeground=p["text"], highlightthickness=1, highlightbackground=p["border"], highlightcolor=p["primary"])
        for menu in (self.input_menu, self.result_menu):
            try:
                menu.configure(bg=p["card"], fg=p["text"], activebackground=p["selection"], activeforeground=p["text"], selectcolor=p["primary"])
            except tk.TclError:
                pass
        self.table.tag_configure("Completed", foreground=p["success"], background=p["success_bg"])
        self.table.tag_configure("Failed", foreground=p["danger"], background=p["danger_bg"])
        self.table.tag_configure("Stopped", foreground=p["muted"])
        self.table.tag_configure("Warning", foreground=p["warning"], background=p["warning_bg"])
        self.table.tag_configure("Deleted", foreground=p["danger"], background=p["danger_bg"])

    def _apply_appearance(self):
        self._configure_styles()
        self._refresh_native_colors()
        self._update_stop_button()

    def _newline(self, _event):
        if not self.busy:
            self.input.insert("insert", "\n")
        return "break"

    def _enter_download(self, _event):
        if not self.busy:
            self._start()
        return "break"

    def _show_input_menu(self, event):
        if not self.busy:
            self.input_menu.tk_popup(event.x_root, event.y_root)

    def _show_result_menu(self, event):
        iid = self.table.identify_row(event.y)
        if iid:
            if iid not in self.table.selection():
                self.table.selection_set(iid)
            self.result_menu.tk_popup(event.x_root, event.y_root)

    def _browse(self):
        folder = filedialog.askdirectory(parent=self, title="Choose download folder", initialdir=self.destination.get() or str(Path.home()))
        if folder:
            self.destination.set(folder)
            self._save()

    def _save(self):
        try:
            save_settings({"destination": self.destination.get(), "mode": self._mode_key(),
                "clear_links_on_start": self.clear_links_on_start.get(),
                "clear_results_on_start": self.clear_results_on_start.get(),
                "appearance": self.appearance.get(), "accent": self.accent.get(),
                "window_size": f"{self.winfo_width()}x{self.winfo_height()}"})
        except OSError:
            self.summary.set("Preferences could not be saved. Downloads can still continue.")

    def _mode_key(self):
        return next(key for key, value in MODES.items() if value == self.mode.get())

    def _clear_links(self):
        if not self.busy:
            self.input.delete("1.0", "end")
            self.input.focus_set()

    def _clear_results(self, update_message=True):
        if self.busy:
            return
        for row in self.table.get_children():
            self.table.delete(row)
        self.results = []
        self.details.clear(); self.row_urls.clear(); self.row_destinations.clear(); self.row_files.clear()
        self.row_ids = {}; self.finished = 0
        self.progress.configure(value=0, maximum=1)
        self.retry.configure(state="disabled")
        self.detail.set("Select a download to see its details.")
        self._update_result_controls()
        if update_message:
            self.summary.set("Results cleared")

    def _remove_selected_result(self):
        if self.busy:
            return
        selection = self._selected_iids()
        if not selection:
            return
        for iid in selection:
            if self.table.exists(iid): self.table.delete(iid)
            self.details.pop(iid, None); self.row_urls.pop(iid, None); self.row_destinations.pop(iid, None); self.row_files.pop(iid, None)
        self.detail.set("Select a download to see its details.")
        self._update_result_controls()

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

    def _update_result_controls(self):
        rows = self.table.get_children(); selection = self._selected_iids(); idle = not self.busy
        self.clear_results_button.configure(state="normal" if idle and rows else "disabled")
        self.select_all_button.configure(state="normal" if idle and rows else "disabled")
        self.remove_result_button.configure(state="normal" if idle and selection else "disabled")
        can_delete = idle and any(self.row_files.get(iid) for iid in selection)
        self.delete_files_button.configure(state="normal" if can_delete else "disabled")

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
        deleted = set(); failures = []
        for path in existing:
            try:
                path.unlink(); deleted.add(str(path.resolve()))
            except OSError as error:
                failures.append(f"{path.name}: {error}")
        for iid in selection:
            known = self.row_files.get(iid, ()); remaining = []; changed = False
            for raw in known:
                try: resolved = str(Path(raw).resolve())
                except OSError: resolved = raw
                if resolved in deleted: changed = True
                elif Path(raw).is_file(): remaining.append(raw)
            self.row_files[iid] = tuple(remaining)
            if changed and self.table.exists(iid):
                title, _, _ = self.table.item(iid, "values")
                status = "Partial delete" if remaining else "Deleted"
                tag = "Warning" if remaining else "Deleted"
                self.table.item(iid, values=(title, status, "—"), tags=(tag,))
                self.details[iid] = "Some downloaded files were deleted; others remain." if remaining else "Downloaded file(s) deleted from disk."
        self._select(); self._update_result_controls()
        if failures:
            messagebox.showwarning("Some files could not be deleted", "\n".join(failures[:8]), parent=self)
        else:
            self.summary.set(f"Deleted {len(deleted)} downloaded file{'s' if len(deleted) != 1 else ''}")

    def _copy_text(self, text):
        if text:
            self.clipboard_clear(); self.clipboard_append(str(text))

    def _copy_selected_link(self):
        self._copy_text("\n".join(self.row_urls.get(iid, "") for iid in self._selected_iids() if self.row_urls.get(iid)))

    def _copy_selected_detail(self):
        self._copy_text("\n\n".join(self.details.get(iid, "") for iid in self._selected_iids() if self.details.get(iid)))

    def _open_selected_folder(self, _event=None):
        iid = self._selected_iid(); self._open_path(self.row_destinations.get(iid) if iid else None)

    def _open_path(self, folder):
        if not folder or not Path(folder).expanduser().is_dir():
            messagebox.showinfo("Open folder", "Choose an existing folder or start a download first.", parent=self); return
        folder = Path(folder).expanduser()
        try:
            if sys.platform == "win32": os.startfile(str(folder))
            else: subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)])
        except OSError as error:
            messagebox.showerror("Cannot open folder", str(error), parent=self)

    def _center_dialog(self, dialog):
        dialog.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - dialog.winfo_width()) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - dialog.winfo_height()) // 3)
        dialog.geometry(f"+{x}+{y}")

    def _prepare_dialog(self, dialog):
        dialog.configure(bg=self.palette["bg"]); _set_window_icon(dialog)

    def _open_settings(self):
        dialog = tk.Toplevel(self); dialog.title("pDrop Settings"); dialog.transient(self); dialog.resizable(False, False); self._prepare_dialog(dialog)
        frame = ttk.Frame(dialog, padding=20); frame.pack(fill="both", expand=True)
        appearance = tk.StringVar(value=APPEARANCE_CHOICES[self.appearance.get()])
        accent = tk.StringVar(value=ACCENT_CHOICES[self.accent.get()])
        clear_links = tk.BooleanVar(value=self.clear_links_on_start.get()); clear_results = tk.BooleanVar(value=self.clear_results_on_start.get())
        general = ttk.Frame(frame, style="Card.TFrame", padding=14); general.pack(fill="x", pady=(0, 10))
        ttk.Label(general, text="Appearance", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(general, text="System follows Windows light/dark. Clam keeps the original beta look.", style="Muted.TLabel").pack(anchor="w", pady=(2, 8))
        appearance_row = ttk.Frame(general, style="Card.TFrame"); appearance_row.pack(fill="x", pady=(0, 7))
        ttk.Label(appearance_row, text="Mode", style="Card.TLabel", width=12).pack(side="left")
        ttk.Combobox(appearance_row, textvariable=appearance, values=list(APPEARANCE_CHOICES.values()), state="readonly", width=24).pack(side="left")
        accent_row = ttk.Frame(general, style="Card.TFrame"); accent_row.pack(fill="x")
        ttk.Label(accent_row, text="Accent", style="Card.TLabel", width=12).pack(side="left")
        ttk.Combobox(accent_row, textvariable=accent, values=list(ACCENT_CHOICES.values()), state="readonly", width=24).pack(side="left")
        downloads = ttk.Frame(frame, style="Card.TFrame", padding=14); downloads.pack(fill="x")
        ttk.Label(downloads, text="Download cleanup", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 7))
        ttk.Checkbutton(downloads, text="Clear pasted links when a download starts", variable=clear_links).pack(anchor="w", pady=3)
        ttk.Checkbutton(downloads, text="Clear previous results when a new download starts", variable=clear_results).pack(anchor="w", pady=3)
        buttons = ttk.Frame(frame); buttons.pack(fill="x", pady=(14, 0))
        def apply():
            self.appearance.set({label:key for key,label in APPEARANCE_CHOICES.items()}[appearance.get()])
            self.accent.set({label:key for key,label in ACCENT_CHOICES.items()}[accent.get()])
            self.clear_links_on_start.set(clear_links.get()); self.clear_results_on_start.set(clear_results.get())
            self._apply_appearance(); self._save(); dialog.destroy()
        ttk.Button(buttons, text="Cancel", command=dialog.destroy, takefocus=False).pack(side="right")
        ttk.Button(buttons, text="Save", style="Primary.TButton", command=apply, takefocus=False).pack(side="right", padx=(0, 8))
        dialog.bind("<Escape>", lambda _event: dialog.destroy()); self._center_dialog(dialog); dialog.grab_set()

    def _open_about(self):
        dialog = tk.Toplevel(self); dialog.title("About pDrop"); dialog.transient(self); dialog.resizable(False, False); self._prepare_dialog(dialog)
        frame = ttk.Frame(dialog, padding=22); frame.pack(fill="both", expand=True)
        card = ttk.Frame(frame, style="Card.TFrame", padding=18); card.pack(fill="both", expand=True)
        ttk.Label(card, text="pDrop", style="CardTitle.TLabel", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(card, text=f"Version {__version__}", style="Muted.TLabel").pack(anchor="w", pady=(2, 10))
        ttk.Label(card, text="A lightweight desktop GUI for downloading video and audio with yt-dlp.", style="Card.TLabel", wraplength=420).pack(anchor="w")
        actions = ttk.Frame(card, style="Card.TFrame"); actions.pack(fill="x", pady=(14, 0))
        ttk.Button(actions, text="Check for Updates", style="Primary.TButton", command=lambda: webbrowser.open(RELEASES_URL), takefocus=False).pack(side="left")
        ttk.Button(actions, text="GitHub", command=lambda: webbrowser.open(REPOSITORY_URL), takefocus=False).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Close", command=dialog.destroy, takefocus=False).pack(side="right")
        self._center_dialog(dialog); dialog.grab_set()

    def _start(self, links=None):
        if self.busy: return
        from_input = links is None
        try:
            submitted = parse_links(self.input.get("1.0", "end")) if from_input else list(links)
            destination = prepare_destination(Path(self.destination.get())); check_dependencies()
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Cannot start download", str(error), parent=self); return
        self.destination.set(str(destination)); self.active_destination = destination; self._save()
        options = DownloadOptions(destination, self._mode_key(), self.playlist.get())
        self.links = list(submitted); self.results = []; self.finished = 0; self.stop_event.clear(); self.stop_committed = False
        if self.clear_results_on_start.get(): self._clear_results(update_message=False)
        if from_input and self.clear_links_on_start.get(): self.input.delete("1.0", "end")
        self.batch_number += 1; self.row_ids = {}
        for index, url in enumerate(self.links):
            iid = f"{self.batch_number}:{index}"; self.row_ids[index] = iid; self.row_urls[iid] = url; self.row_destinations[iid] = str(destination); self.row_files[iid] = ()
            self.table.insert("", "end", iid=iid, values=(url, "Queued", "—"))
        self.progress.configure(value=0, maximum=len(self.links)); self.summary.set(f"0 of {len(self.links)} links finished"); self.detail.set("Connecting…")
        self._set_busy(True); threading.Thread(target=self._work, args=(list(self.links), options), daemon=True).start()

    def _work(self, links, options):
        try: self.events.put(("done", DownloadQueue(options, self.events.put, self.stop_event).run(links)))
        except Exception as error: self.events.put(("fatal", str(error)))

    def _set_busy(self, busy):
        self.busy = busy; state = "disabled" if busy else "normal"
        for widget in (self.download, self.browse, self.folder_entry, self.playlist_check, self.clear_links_button): widget.configure(state=state)
        self.input.configure(state=state); self.mode_picker.configure(state="disabled" if busy else "readonly")
        self.retry.configure(state="normal" if not busy and any(r.status == "Failed" for r in self.results) else "disabled")
        self._update_stop_button(); self._update_result_controls()

    def _queue_has_next(self):
        return self.busy and (len(self.links) - self.finished) > 1

    def _update_stop_button(self):
        if not hasattr(self, "stop"): return
        if not self.busy:
            self.stop.configure(text="Stop After Current", style="Stop.TButton", state="disabled"); return
        if self.stop_event.is_set():
            if self.stop_committed or self.closing: self.stop.configure(text="Stopping Queue…", style="Stop.TButton", state="disabled")
            else: self.stop.configure(text="Resume Queue", style="StopArmed.TButton", state="normal")
            return
        self.stop.configure(text="Stop After Current", style="Stop.TButton", state="normal" if self._queue_has_next() else "disabled")

    def _poll(self):
        for _ in range(200):
            try: event = self.events.get_nowait()
            except queue.Empty: break
            if isinstance(event, DownloadEvent): self._handle_event(event)
            elif event[0] == "done":
                self.results = event[1]
                for index, result in enumerate(self.results):
                    iid = self.row_ids.get(index)
                    if iid and result.files: self.row_files[iid] = result.files
                completed = sum(r.status == "Completed" for r in self.results); failed = sum(r.status == "Failed" for r in self.results); stopped = sum(r.status == "Stopped" for r in self.results)
                self.summary.set(f"Finished · {completed} completed · {failed} failed · {stopped} stopped")
                self.stop_event.clear(); self.stop_committed = False; self._set_busy(False)
                if self.closing: self.destroy(); return
            else:
                self.stop_event.clear(); self.stop_committed = False; self._set_busy(False); messagebox.showerror("Download error", event[1], parent=self)
        self.after(80, self._poll)

    def _handle_event(self, event):
        iid = self.row_ids.get(event.index)
        if iid is None or not self.table.exists(iid): return
        if event.detail: self.details[iid] = event.detail; self.detail.set(event.detail)
        if event.files: self.row_files[iid] = event.files
        if event.status == "Warning": self.table.item(iid, tags=("Warning",)); return
        title, _, _ = self.table.item(iid, "values"); percent = f"{event.percent:.0f}%" if event.percent is not None else "—"
        self.table.item(iid, values=(event.title or title, event.status, percent), tags=(event.status,))
        if event.status in {"Completed", "Failed", "Stopped"}:
            if event.status == "Stopped": self.stop_committed = True
            self.finished += 1; self.progress.configure(value=self.finished); self.summary.set(f"{self.finished} of {len(self.links)} links finished"); self._update_stop_button()
        self._update_result_controls()

    def _select(self, _event=None):
        selection = self._selected_iids()
        if len(selection) == 1: self.detail.set(self.details.get(selection[0], "Waiting to download."))
        elif selection: self.detail.set(f"{len(selection)} results selected · {sum(bool(self.row_files.get(iid)) for iid in selection)} with tracked downloaded files")
        else: self.detail.set("Select a download to see its details.")
        self._update_result_controls()

    def _retry(self):
        failed = [result.url for result in self.results if result.status == "Failed"]
        if failed: self._start(failed)

    def _stop(self):
        if not self.busy or self.stop_committed: return
        if self.stop_event.is_set(): self.stop_event.clear(); self.summary.set("Queue resumed · the next link will continue normally")
        elif self._queue_has_next(): self.stop_event.set(); self.summary.set("Stop requested · current link will finish, then the queue will stop")
        self._update_stop_button()

    def _request_stop(self):
        if self.busy: self.stop_event.set(); self.summary.set("Stopping after the current link finishes…"); self._update_stop_button()

    def _open_folder(self):
        self._open_path(self.active_destination if self.busy else Path(self.destination.get()).expanduser())

    def _close(self):
        if self.busy:
            if messagebox.askyesno("Finish before closing?", "Finish the current link, stop the remaining queue, then close pDrop?", parent=self): self.closing = True; self._request_stop()
            return
        self._save(); self.destroy()


def self_test(report: Path) -> int:
    outcome = {"version": __version__, "ok": False}
    try:
        check_dependencies(); import yt_dlp; import yt_dlp_ejs
        from yt_dlp.extractor import gen_extractor_classes
        outcome["extractors"] = len(gen_extractor_classes()); outcome["yt_dlp"] = yt_dlp.version.__version__
        for name in ("ffmpeg", "ffprobe"):
            executable = find_tool(name)
            if not executable: raise RuntimeError(f"Missing bundled {name}")
            result = subprocess.run([executable, "-version"], capture_output=True, text=True, timeout=30, check=True); outcome[name] = result.stdout.splitlines()[0]
        js_runtime = find_tool("qjs") or find_tool("deno")
        if not js_runtime: raise RuntimeError("Missing bundled JavaScript runtime")
        icon = resource_path("assets", "pDrop.ico")
        if not icon.is_file(): raise RuntimeError("Missing bundled pDrop icon")
        outcome["icon"] = icon.name
        window = App(); window.withdraw(); window.update(); window.destroy(); outcome["ok"] = True
    except Exception as error: outcome["error"] = str(error)
    report.write_text(json.dumps(outcome, indent=2), encoding="utf-8")
    return 0 if outcome["ok"] else 1


def main():
    parser = argparse.ArgumentParser(description="pDrop video and audio downloader")
    parser.add_argument("--version", action="version", version=f"pDrop {__version__}")
    parser.add_argument("--self-test", type=Path, metavar="REPORT_JSON", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.self_test: return self_test(args.self_test)
    App().mainloop(); return 0


if __name__ == "__main__":
    raise SystemExit(main())
