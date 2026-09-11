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

from downloader import (MODES, DownloadEvent, DownloadOptions, DownloadQueue,
                        check_dependencies, find_tool, parse_links, prepare_destination)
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
PALETTES = {
    "light": {
        "bg": "#f4f6fa", "card": "#ffffff", "input": "#ffffff",
        "text": "#182230", "muted": "#667085", "border": "#dfe4ec",
        "header": "#111c30", "header_text": "#ffffff", "header_muted": "#bdc8da",
        "primary": "#2867e8", "primary_active": "#1e55c7", "primary_disabled": "#9bb4e8",
        "success": "#18794e", "success_bg": "#eaf8f0",
        "danger": "#b42318", "danger_bg": "#fff0ee",
        "warning": "#9a6700", "warning_bg": "#fff7db",
        "selection": "#dce8ff",
    },
    "dark": {
        "bg": "#0e131b", "card": "#171e29", "input": "#111823",
        "text": "#f2f4f7", "muted": "#98a2b3", "border": "#2b3544",
        "header": "#090e15", "header_text": "#ffffff", "header_muted": "#aebbd0",
        "primary": "#5b82ff", "primary_active": "#7696ff", "primary_disabled": "#39496f",
        "success": "#64d69a", "success_bg": "#173326",
        "danger": "#ff8a80", "danger_bg": "#3a201f",
        "warning": "#f6c453", "warning_bg": "#382f18",
        "selection": "#26395f",
    },
    "clam": {
        "bg": "#f3f5f9", "card": "#f3f5f9", "input": "#ffffff",
        "text": "#1f2937", "muted": "#667085", "border": "#cfd6e0",
        "header": "#17243c", "header_text": "#ffffff", "header_muted": "#c3d2eb",
        "primary": "#2563eb", "primary_active": "#1d4ed8", "primary_disabled": "#94a3b8",
        "success": "#167046", "success_bg": "#edf8f2",
        "danger": "#b42318", "danger_bg": "#fff0ee",
        "warning": "#946200", "warning_bg": "#fff6d8",
        "selection": "#dbeafe",
    },
}


def _system_theme() -> str:
    """Return dark/light from Windows app theme when available."""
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
        self.minsize(800, 650)
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.busy = False
        self.closing = False
        self.results = []
        self.links = []
        self.details = {}
        self.row_urls = {}
        self.row_destinations = {}
        self.finished = 0
        self.active_destination = None
        self.batch_number = 0
        self.row_ids = {}

        preferences = load_settings()
        size = _valid_window_size(preferences.get("window_size")) or "980x790"
        self.geometry(size)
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
        self.summary = tk.StringVar(value="Ready · Paste links to get started")
        self.detail = tk.StringVar(value="Select a download to see its details.")
        self.style = ttk.Style(self)
        self.palette = PALETTES["light"]
        self._configure_styles()
        self._build_ui()
        self._refresh_native_colors()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Control-Return>", self._enter_download)
        self.after(80, self._poll)

    def _resolved_appearance(self):
        selected = self.appearance.get()
        return _system_theme() if selected == "system" else selected

    def _configure_styles(self):
        self.palette = PALETTES.get(self._resolved_appearance(), PALETTES["light"])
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
        self.style.configure("TButton", background=p["card"], foreground=p["text"], padding=(12, 7), font=("Segoe UI", 10))
        self.style.configure("Primary.TButton", background=p["primary"], foreground="white", padding=(16, 9), font=("Segoe UI", 10, "bold"))
        self.style.map("Primary.TButton", background=[("active", p["primary_active"]), ("disabled", p["primary_disabled"])])
        self.style.configure("Quiet.TButton", background=p["card"], foreground=p["muted"], borderwidth=0, padding=(8, 5), font=("Segoe UI", 9))
        self.style.configure("Header.TButton", background=p["header"], foreground=p["header_muted"], borderwidth=0, padding=(9, 5), font=("Segoe UI", 9))
        self.style.configure("TEntry", fieldbackground=p["input"], foreground=p["text"], padding=7)
        self.style.configure("TCombobox", fieldbackground=p["input"], background=p["input"], foreground=p["text"], padding=6)
        self.style.configure("TCheckbutton", background=p["card"], foreground=p["text"], font=("Segoe UI", 10))
        self.style.configure("Treeview", background=p["input"], fieldbackground=p["input"], foreground=p["text"], rowheight=31, font=("Segoe UI", 10))
        self.style.map("Treeview", background=[("selected", p["selection"])], foreground=[("selected", p["text"])])
        self.style.configure("Treeview.Heading", background=p["card"], foreground=p["muted"], relief="flat", font=("Segoe UI", 9, "bold"), padding=(8, 7))
        self.style.configure("Horizontal.TProgressbar", troughcolor=p["border"], background=p["primary"], thickness=10)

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
        self.settings_button = ttk.Button(header_right, text="Settings", style="Header.TButton", command=self._open_settings)
        self.settings_button.pack(side="right")
        self.about_button = ttk.Button(header_right, text="About", style="Header.TButton", command=self._open_about)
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
        self.clear_links_button = ttk.Button(links_header, text="Clear", style="Quiet.TButton", command=self._clear_links)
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
        self.browse = ttk.Button(controls_card, text="Browse…", command=self._browse)
        self.browse.grid(row=0, column=2, padx=(8, 0))
        ttk.Label(controls_card, text="Format", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=(12, 0))
        options = ttk.Frame(controls_card, style="Card.TFrame")
        options.grid(row=1, column=1, columnspan=2, sticky="ew", pady=(12, 0))
        self.mode_picker = ttk.Combobox(options, textvariable=self.mode, values=list(MODES.values()), state="readonly", width=27)
        self.mode_picker.pack(side="left")
        self.playlist_check = ttk.Checkbutton(options, text="Download full playlists", variable=self.playlist)
        self.playlist_check.pack(side="left", padx=(14, 0))

        action_bar = ttk.Frame(body, style="Card.TFrame", padding=(15, 12))
        action_bar.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self.download = ttk.Button(action_bar, text="Download All", style="Primary.TButton", command=self._start)
        self.download.pack(side="left")
        self.retry = ttk.Button(action_bar, text="Retry Failed", command=self._retry, state="disabled")
        self.retry.pack(side="left", padx=(8, 0))
        self.stop = ttk.Button(action_bar, text="Stop After Current", command=self._stop, state="disabled")
        self.stop.pack(side="left", padx=(8, 0))
        self.open_folder_button = ttk.Button(action_bar, text="Open Folder", command=self._open_folder)
        self.open_folder_button.pack(side="right")

        results_card = ttk.Frame(body, style="Card.TFrame", padding=15)
        results_card.grid(row=3, column=0, sticky="nsew")
        results_card.columnconfigure(0, weight=1)
        results_card.rowconfigure(1, weight=1)
        results_header = ttk.Frame(results_card, style="Card.TFrame")
        results_header.grid(row=0, column=0, sticky="ew", pady=(0, 9))
        ttk.Label(results_header, text="Downloads", style="CardTitle.TLabel").pack(side="left")
        self.remove_result_button = ttk.Button(results_header, text="Remove Selected", style="Quiet.TButton", command=self._remove_selected_result, state="disabled")
        self.remove_result_button.pack(side="right", padx=(6, 0))
        self.clear_results_button = ttk.Button(results_header, text="Clear Results", style="Quiet.TButton", command=self._clear_results, state="disabled")
        self.clear_results_button.pack(side="right")
        table_frame = ttk.Frame(results_card, style="Card.TFrame")
        table_frame.grid(row=1, column=0, sticky="nsew")
        self.table = ttk.Treeview(table_frame, columns=("title", "status", "progress"), show="headings", height=7, selectmode="browse")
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
        self.result_menu.add_command(label="Copy Link", command=self._copy_selected_link)
        self.result_menu.add_command(label="Copy Details", command=self._copy_selected_detail)
        self.result_menu.add_separator()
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
                menu.configure(bg=p["card"], fg=p["text"], activebackground=p["selection"], activeforeground=p["text"])
            except tk.TclError:
                pass
        self.table.tag_configure("Completed", foreground=p["success"], background=p["success_bg"])
        self.table.tag_configure("Failed", foreground=p["danger"], background=p["danger_bg"])
        self.table.tag_configure("Stopped", foreground=p["muted"])
        self.table.tag_configure("Warning", foreground=p["warning"], background=p["warning_bg"])

    def _apply_appearance(self):
        self._configure_styles()
        self._refresh_native_colors()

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
            self.table.selection_set(iid)
            self.result_menu.tk_popup(event.x_root, event.y_root)

    def _browse(self):
        folder = filedialog.askdirectory(parent=self, title="Choose download folder", initialdir=self.destination.get() or str(Path.home()))
        if folder:
            self.destination.set(folder)
            self._save()

    def _save(self):
        try:
            save_settings({
                "destination": self.destination.get(),
                "mode": self._mode_key(),
                "clear_links_on_start": self.clear_links_on_start.get(),
                "clear_results_on_start": self.clear_results_on_start.get(),
                "appearance": self.appearance.get(),
                "window_size": f"{self.winfo_width()}x{self.winfo_height()}",
            })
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
        self.details.clear()
        self.row_urls.clear()
        self.row_destinations.clear()
        self.row_ids = {}
        self.finished = 0
        self.progress.configure(value=0, maximum=1)
        self.retry.configure(state="disabled")
        self.clear_results_button.configure(state="disabled")
        self.remove_result_button.configure(state="disabled")
        self.detail.set("Select a download to see its details.")
        if update_message:
            self.summary.set("Results cleared")

    def _remove_selected_result(self):
        if self.busy:
            return
        selection = self.table.selection()
        if not selection:
            return
        iid = selection[0]
        self.table.delete(iid)
        self.details.pop(iid, None)
        self.row_urls.pop(iid, None)
        self.row_destinations.pop(iid, None)
        self.remove_result_button.configure(state="disabled")
        self.detail.set("Select a download to see its details.")

    def _selected_iid(self):
        selection = self.table.selection()
        return selection[0] if selection else None

    def _copy_text(self, text):
        if text:
            self.clipboard_clear()
            self.clipboard_append(str(text))

    def _copy_selected_link(self):
        iid = self._selected_iid()
        if iid:
            self._copy_text(self.row_urls.get(iid, ""))

    def _copy_selected_detail(self):
        iid = self._selected_iid()
        if iid:
            self._copy_text(self.details.get(iid, ""))

    def _open_selected_folder(self, _event=None):
        iid = self._selected_iid()
        self._open_path(self.row_destinations.get(iid) if iid else None)

    def _open_path(self, folder):
        if not folder or not Path(folder).expanduser().is_dir():
            messagebox.showinfo("Open folder", "Choose an existing folder or start a download first.", parent=self)
            return
        folder = Path(folder).expanduser()
        try:
            if sys.platform == "win32":
                os.startfile(str(folder))
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)])
        except OSError as error:
            messagebox.showerror("Cannot open folder", str(error), parent=self)

    def _center_dialog(self, dialog):
        dialog.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - dialog.winfo_width()) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - dialog.winfo_height()) // 3)
        dialog.geometry(f"+{x}+{y}")

    def _open_settings(self):
        dialog = tk.Toplevel(self)
        dialog.title("pDrop Settings")
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.configure(bg=self.palette["bg"])
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill="both", expand=True)
        appearance = tk.StringVar(value=APPEARANCE_CHOICES[self.appearance.get()])
        clear_links = tk.BooleanVar(value=self.clear_links_on_start.get())
        clear_results = tk.BooleanVar(value=self.clear_results_on_start.get())
        general = ttk.Frame(frame, style="Card.TFrame", padding=14)
        general.pack(fill="x", pady=(0, 10))
        ttk.Label(general, text="Appearance", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(general, text="System follows Windows. Clam keeps the original beta look.", style="Muted.TLabel").pack(anchor="w", pady=(2, 8))
        ttk.Combobox(general, textvariable=appearance, values=list(APPEARANCE_CHOICES.values()), state="readonly", width=22).pack(anchor="w")
        downloads = ttk.Frame(frame, style="Card.TFrame", padding=14)
        downloads.pack(fill="x")
        ttk.Label(downloads, text="Download cleanup", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 7))
        ttk.Checkbutton(downloads, text="Clear pasted links when a download starts", variable=clear_links).pack(anchor="w", pady=3)
        ttk.Checkbutton(downloads, text="Clear previous results when a new download starts", variable=clear_results).pack(anchor="w", pady=3)
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(14, 0))

        def apply():
            reverse = {label: key for key, label in APPEARANCE_CHOICES.items()}
            self.appearance.set(reverse[appearance.get()])
            self.clear_links_on_start.set(clear_links.get())
            self.clear_results_on_start.set(clear_results.get())
            self._apply_appearance()
            self._save()
            dialog.destroy()

        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Save", style="Primary.TButton", command=apply).pack(side="right", padx=(0, 8))
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        self._center_dialog(dialog)
        dialog.grab_set()

    def _open_about(self):
        dialog = tk.Toplevel(self)
        dialog.title("About pDrop")
        dialog.transient(self)
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, padding=22)
        frame.pack(fill="both", expand=True)
        card = ttk.Frame(frame, style="Card.TFrame", padding=18)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text="pDrop", style="CardTitle.TLabel", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(card, text=f"Version {__version__}", style="Muted.TLabel").pack(anchor="w", pady=(2, 10))
        ttk.Label(card, text="A lightweight desktop GUI for downloading video and audio with yt-dlp.", style="Card.TLabel", wraplength=420).pack(anchor="w")
        actions = ttk.Frame(card, style="Card.TFrame")
        actions.pack(fill="x", pady=(14, 0))
        ttk.Button(actions, text="Check for Updates", style="Primary.TButton", command=lambda: webbrowser.open(RELEASES_URL)).pack(side="left")
        ttk.Button(actions, text="GitHub", command=lambda: webbrowser.open(REPOSITORY_URL)).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="Close", command=dialog.destroy).pack(side="right")
        self._center_dialog(dialog)
        dialog.grab_set()

    def _start(self, links=None):
        if self.busy:
            return
        from_input = links is None
        try:
            submitted = parse_links(self.input.get("1.0", "end")) if from_input else list(links)
            destination = prepare_destination(Path(self.destination.get()))
            check_dependencies()
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Cannot start download", str(error), parent=self)
            return
        self.destination.set(str(destination))
        self.active_destination = destination
        self._save()
        options = DownloadOptions(destination, self._mode_key(), self.playlist.get())
        self.links = list(submitted)
        self.results = []
        self.finished = 0
        self.stop_event.clear()
        if self.clear_results_on_start.get():
            self._clear_results(update_message=False)
        if from_input and self.clear_links_on_start.get():
            self.input.delete("1.0", "end")
        self.batch_number += 1
        self.row_ids = {}
        for index, url in enumerate(self.links):
            iid = f"{self.batch_number}:{index}"
            self.row_ids[index] = iid
            self.row_urls[iid] = url
            self.row_destinations[iid] = str(destination)
            self.table.insert("", "end", iid=iid, values=(url, "Queued", "—"))
        self.progress.configure(value=0, maximum=len(self.links))
        self.summary.set(f"0 of {len(self.links)} links finished")
        self.detail.set("Connecting…")
        self._set_busy(True)
        threading.Thread(target=self._work, args=(list(self.links), options), daemon=True).start()

    def _work(self, links, options):
        try:
            self.events.put(("done", DownloadQueue(options, self.events.put, self.stop_event).run(links)))
        except Exception as error:
            self.events.put(("fatal", str(error)))

    def _set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for widget in (self.download, self.browse, self.folder_entry, self.playlist_check, self.clear_links_button):
            widget.configure(state=state)
        self.input.configure(state=state)
        self.mode_picker.configure(state="disabled" if busy else "readonly")
        self.stop.configure(state="normal" if busy else "disabled")
        self.retry.configure(state="normal" if not busy and any(r.status == "Failed" for r in self.results) else "disabled")
        self.clear_results_button.configure(state="normal" if not busy and self.table.get_children() else "disabled")
        self.remove_result_button.configure(state="normal" if not busy and self.table.selection() else "disabled")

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
                completed = sum(r.status == "Completed" for r in self.results)
                failed = sum(r.status == "Failed" for r in self.results)
                stopped = sum(r.status == "Stopped" for r in self.results)
                self.summary.set(f"Finished · {completed} completed · {failed} failed · {stopped} stopped")
                self._set_busy(False)
                if self.closing:
                    self.destroy()
                    return
            else:
                self._set_busy(False)
                messagebox.showerror("Download error", event[1], parent=self)
        self.after(80, self._poll)

    def _handle_event(self, event):
        iid = self.row_ids.get(event.index)
        if iid is None or not self.table.exists(iid):
            return
        if event.detail:
            self.details[iid] = event.detail
            self.detail.set(event.detail)
        if event.status == "Warning":
            self.table.item(iid, tags=("Warning",))
            return
        title, _, _ = self.table.item(iid, "values")
        percent = f"{event.percent:.0f}%" if event.percent is not None else "—"
        self.table.item(iid, values=(event.title or title, event.status, percent), tags=(event.status,))
        if event.status in {"Completed", "Failed", "Stopped"}:
            self.finished += 1
            self.progress.configure(value=self.finished)
            self.summary.set(f"{self.finished} of {len(self.links)} links finished")

    def _select(self, _event=None):
        iid = self._selected_iid()
        if iid:
            self.detail.set(self.details.get(iid, "Waiting to download."))
        self.remove_result_button.configure(state="normal" if iid and not self.busy else "disabled")

    def _retry(self):
        failed = [result.url for result in self.results if result.status == "Failed"]
        if failed:
            self._start(failed)

    def _stop(self):
        self.stop_event.set()
        self.stop.configure(state="disabled")
        self.summary.set("Stopping after the current link finishes…")

    def _open_folder(self):
        self._open_path(self.active_destination if self.busy else Path(self.destination.get()).expanduser())

    def _close(self):
        if self.busy:
            if messagebox.askyesno("Finish before closing?", "Finish the current link, stop the remaining queue, then close pDrop?", parent=self):
                self.closing = True
                self._stop()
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
