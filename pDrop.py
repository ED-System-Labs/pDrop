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

from downloader import (MODES, DownloadEvent, DownloadOptions, DownloadQueue,
                        check_dependencies, find_tool, parse_links, prepare_destination)
from settings import load_settings, save_settings
from version import __version__


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"pDrop {__version__}")
        self.geometry("940x760")
        self.minsize(760, 640)
        self.configure(background="#f3f5f9")
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.busy = False
        self.closing = False
        self.results = []
        self.links = []
        self.details = {}
        self.finished = 0
        self.active_destination = None
        self.batch_number = 0
        self.row_ids = {}

        preferences = load_settings()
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
        self.summary = tk.StringVar(value="Ready. Paste your links to get started.")
        self.detail = tk.StringVar(value="Select a download to see its details.")
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Control-Return>", self._enter_download)
        self.after(80, self._poll)

    def _build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f3f5f9")
        style.configure("TLabel", background="#f3f5f9", foreground="#1f2937",
                        font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 7))
        style.configure("Accent.TButton", background="#2563eb", foreground="white")
        style.map("Accent.TButton",
                  background=[("active", "#1d4ed8"), ("disabled", "#94a3b8")])
        style.configure("TCheckbutton", background="#f3f5f9", font=("Segoe UI", 10))
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=30)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        header = tk.Frame(self, bg="#17243c", padx=24, pady=18)
        header.pack(fill="x")
        header_top = tk.Frame(header, bg="#17243c")
        header_top.pack(fill="x")
        tk.Label(header_top, text="pDrop", bg="#17243c", fg="white",
                 font=("Segoe UI", 28, "bold")).pack(side="left")
        tk.Label(header_top, text=f"v{__version__}", bg="#17243c", fg="#c3d2eb",
                 font=("Segoe UI", 10)).pack(side="right", anchor="n", pady=(8, 0))
        tk.Label(header, text="Drop links. Download videos and audio.", bg="#17243c",
                 fg="#c3d2eb", font=("Segoe UI", 11)).pack(anchor="w")

        body = ttk.Frame(self, padding=(24, 16))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(7, weight=1)

        links_header = ttk.Frame(body)
        links_header.grid(row=0, column=0, sticky="ew")
        ttk.Label(links_header, text="Links · one per line",
                  font=("Segoe UI", 11, "bold")).pack(side="left")
        self.clear_links_button = ttk.Button(links_header, text="Clear Links",
                                             command=self._clear_links)
        self.clear_links_button.pack(side="right")

        input_frame = ttk.Frame(body)
        input_frame.grid(row=1, column=0, sticky="ew", pady=(6, 4))
        self.input = tk.Text(input_frame, height=4, wrap="none", font=("Segoe UI", 10),
                             relief="solid", borderwidth=1, padx=10, pady=8, undo=True)
        self.input.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(input_frame, orient="vertical", command=self.input.yview)
        scroll.pack(side="right", fill="y")
        self.input.configure(yscrollcommand=scroll.set)
        self.input.bind("<Return>", self._enter_download)
        self.input.bind("<Shift-Return>", self._newline)
        ttk.Label(body,
                  text="Enter: download   •   Shift+Enter: new line   •   Paste several links together").grid(
                      row=2, column=0, sticky="w")

        folder = ttk.Frame(body)
        folder.grid(row=3, column=0, sticky="ew", pady=(12, 8))
        folder.columnconfigure(1, weight=1)
        ttk.Label(folder, text="Save to").grid(row=0, column=0, padx=(0, 10))
        self.folder_entry = ttk.Entry(folder, textvariable=self.destination)
        self.folder_entry.grid(row=0, column=1, sticky="ew")
        self.browse = ttk.Button(folder, text="Browse…", command=self._browse)
        self.browse.grid(row=0, column=2, padx=(8, 0))

        options = ttk.Frame(body)
        options.grid(row=4, column=0, sticky="ew")
        self.mode_picker = ttk.Combobox(options, textvariable=self.mode,
                                       values=list(MODES.values()), state="readonly", width=26)
        self.mode_picker.pack(side="left")
        self.playlist_check = ttk.Checkbutton(options, text="Download full playlists",
                                              variable=self.playlist)
        self.playlist_check.pack(side="left", padx=14)

        actions = ttk.Frame(body)
        actions.grid(row=5, column=0, sticky="ew", pady=12)
        self.download = ttk.Button(actions, text="Download All", style="Accent.TButton",
                                   command=self._start)
        self.download.pack(side="left")
        self.retry = ttk.Button(actions, text="Retry Failed", command=self._retry,
                                state="disabled")
        self.retry.pack(side="left", padx=8)
        self.stop = ttk.Button(actions, text="Stop After Current", command=self._stop,
                               state="disabled")
        self.stop.pack(side="left")
        ttk.Button(actions, text="Open Folder", command=self._open_folder).pack(side="right")
        self.settings_button = ttk.Button(actions, text="Settings", command=self._open_settings)
        self.settings_button.pack(side="right", padx=(0, 8))

        results_header = ttk.Frame(body)
        results_header.grid(row=6, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(results_header, textvariable=self.summary).pack(side="left", fill="x", expand=True)
        self.clear_results_button = ttk.Button(results_header, text="Clear Results",
                                               command=self._clear_results, state="disabled")
        self.clear_results_button.pack(side="right")

        table = ttk.Frame(body)
        table.grid(row=7, column=0, sticky="nsew")
        self.table = ttk.Treeview(table, columns=("title", "status", "progress"),
                                  show="headings", height=6, selectmode="browse")
        for name, label, width in (("title", "Video / link", 470),
                                   ("status", "Status", 120),
                                   ("progress", "Progress", 95)):
            self.table.heading(name, text=label)
            self.table.column(name, width=width, minwidth=70, stretch=name == "title")
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(table, orient="vertical", command=self.table.yview)
        scrollbar.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.bind("<<TreeviewSelect>>", self._select)
        self.table.tag_configure("Completed", foreground="#167046")
        self.table.tag_configure("Failed", foreground="#b42318")
        self.table.tag_configure("Stopped", foreground="#667085")

        self.progress = ttk.Progressbar(body, mode="determinate")
        self.progress.grid(row=8, column=0, sticky="ew", pady=(12, 6))
        ttk.Label(body, textvariable=self.detail, wraplength=820).grid(
            row=9, column=0, sticky="ew")
        self.input.focus_set()

    def _newline(self, _event):
        if not self.busy:
            self.input.insert("insert", "\n")
        return "break"

    def _enter_download(self, _event):
        if not self.busy:
            self._start()
        return "break"

    def _browse(self):
        folder = filedialog.askdirectory(parent=self, title="Choose download folder",
                                         initialdir=self.destination.get() or str(Path.home()))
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
            })
        except OSError:
            self.summary.set("Preferences could not be saved. Downloads can still continue.")

    def _mode_key(self):
        return next(key for key, value in MODES.items() if value == self.mode.get())

    def _clear_links(self):
        if self.busy:
            return
        self.input.delete("1.0", "end")
        self.input.focus_set()

    def _clear_results(self, update_message=True):
        if self.busy:
            return
        for row in self.table.get_children():
            self.table.delete(row)
        self.results = []
        self.details.clear()
        self.row_ids = {}
        self.finished = 0
        self.progress.configure(value=0, maximum=1)
        self.retry.configure(state="disabled")
        self.clear_results_button.configure(state="disabled")
        self.detail.set("Select a download to see its details.")
        if update_message:
            self.summary.set("Results cleared.")

    def _open_settings(self):
        dialog = tk.Toplevel(self)
        dialog.title("pDrop Settings")
        dialog.transient(self)
        dialog.resizable(False, False)

        frame = ttk.Frame(dialog, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Download cleanup", font=("Segoe UI", 11, "bold")).pack(
            anchor="w", pady=(0, 10))

        clear_links = tk.BooleanVar(value=self.clear_links_on_start.get())
        clear_results = tk.BooleanVar(value=self.clear_results_on_start.get())
        ttk.Checkbutton(frame, text="Clear pasted links when a download starts",
                        variable=clear_links).pack(anchor="w", pady=3)
        ttk.Label(frame,
                  text="The submitted links are captured first, then removed from the links box.",
                  wraplength=430).pack(anchor="w", padx=(24, 0), pady=(0, 8))
        ttk.Checkbutton(frame, text="Clear previous results when a new download starts",
                        variable=clear_results).pack(anchor="w", pady=3)
        ttk.Label(frame,
                  text="Turn this off to keep completed/failed rows until you use Clear Results.",
                  wraplength=430).pack(anchor="w", padx=(24, 0), pady=(0, 12))

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(6, 0))

        def apply():
            self.clear_links_on_start.set(clear_links.get())
            self.clear_results_on_start.set(clear_results.get())
            self._save()
            dialog.destroy()

        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Save", style="Accent.TButton", command=apply).pack(
            side="right", padx=(0, 8))
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - dialog.winfo_width()) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - dialog.winfo_height()) // 3)
        dialog.geometry(f"+{x}+{y}")
        dialog.grab_set()

    def _start(self, links=None):
        if self.busy:
            return
        from_input = links is None
        try:
            submitted = parse_links(self.input.get("1.0", "end")) if from_input else list(links)
            if not submitted:
                raise ValueError("Paste at least one video or audio link.")
            if not self.destination.get().strip():
                raise ValueError("Choose a destination folder first.")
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
            self.table.insert("", "end", iid=iid, values=(url, "Queued", "—"))
        self.clear_results_button.configure(state="normal")
        self.progress.configure(value=0, maximum=len(self.links))
        self.summary.set(f"0 of {len(self.links)} links finished")
        self.detail.set("Connecting…")
        self._set_busy(True)
        threading.Thread(target=self._work, args=(list(self.links), options), daemon=True).start()

    def _work(self, links, options):
        # All Tk calls stay on the main thread. The worker sends plain data only.
        try:
            results = DownloadQueue(options, self.events.put, self.stop_event).run(links)
            self.events.put(("done", results))
        except Exception as error:
            self.events.put(("fatal", str(error)))

    def _set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for widget in (self.download, self.browse, self.folder_entry, self.playlist_check,
                       self.clear_links_button):
            widget.configure(state=state)
        self.input.configure(state=state)
        self.mode_picker.configure(state="disabled" if busy else "readonly")
        self.stop.configure(state="normal" if busy else "disabled")
        self.retry.configure(
            state="normal" if not busy and any(r.status == "Failed" for r in self.results)
            else "disabled")
        self.clear_results_button.configure(
            state="normal" if not busy and self.table.get_children() else "disabled")

    def _poll(self):
        # Bound each polling pass so large playlists cannot starve the UI.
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
                self.summary.set(
                    f"Finished: {completed} completed • {failed} failed • {stopped} stopped")
                self._set_busy(False)
                if self.closing:
                    self.destroy()
                    return
            else:
                self._set_busy(False)
                messagebox.showerror("Download error", event[1], parent=self)
                if self.closing:
                    self.destroy()
                    return
        self.after(80, self._poll)

    def _handle_event(self, event):
        iid = self.row_ids.get(event.index)
        if iid is None or not self.table.exists(iid):
            return
        if event.detail:
            self.details[iid] = event.detail
            self.detail.set(event.detail)
        if event.status == "Warning":
            return
        title, _, _ = self.table.item(iid, "values")
        percent = f"{event.percent:.0f}%" if event.percent is not None else "—"
        self.table.item(iid, values=(event.title or title, event.status, percent),
                        tags=(event.status,))
        if event.status == "Starting":
            self.table.see(iid)
        if event.status in {"Completed", "Failed", "Stopped"}:
            self.finished += 1
            self.progress.configure(value=self.finished)
            self.summary.set(f"{self.finished} of {len(self.links)} links finished")

    def _select(self, _event=None):
        selection = self.table.selection()
        if selection:
            self.detail.set(self.details.get(selection[0], "Waiting to download."))

    def _retry(self):
        failed = [result.url for result in self.results if result.status == "Failed"]
        if failed:
            self._start(failed)

    def _stop(self):
        self.stop_event.set()
        self.stop.configure(state="disabled")
        self.summary.set(
            "Stopping after the current link finishes (including its playlist, if enabled)…")

    def _open_folder(self):
        folder = self.active_destination if self.busy else Path(self.destination.get()).expanduser()
        if not folder.is_dir():
            messagebox.showinfo("Open folder",
                                "Choose an existing folder or start a download first.", parent=self)
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(folder))
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open",
                                  str(folder)])
        except OSError as error:
            messagebox.showerror("Cannot open folder", str(error), parent=self)

    def _close(self):
        if self.busy:
            if messagebox.askyesno(
                    "Finish before closing?",
                    "Finish the current link, stop the remaining queue, then close pDrop?",
                    parent=self):
                self.closing = True
                self._stop()
            return
        self._save()
        self.destroy()


def self_test(report: Path) -> int:
    """Offline packaged-app check used by the Windows workflow."""
    outcome = {"version": __version__, "ok": False}
    try:
        check_dependencies()
        import yt_dlp
        import yt_dlp_ejs
        from yt_dlp.extractor import gen_extractor_classes
        outcome["extractors"] = len(gen_extractor_classes())
        outcome["yt_dlp"] = yt_dlp.version.__version__
        for name in ("ffmpeg", "ffprobe", "deno"):
            executable = find_tool(name)
            if not executable:
                raise RuntimeError(f"Missing bundled {name}")
            result = subprocess.run(
                [executable, "--version" if name == "deno" else "-version"],
                capture_output=True, text=True, timeout=30, check=True)
            outcome[name] = result.stdout.splitlines()[0]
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
    parser.add_argument("--self-test", type=Path, metavar="REPORT_JSON",
                        help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.self_test:
        return self_test(args.self_test)
    App().mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
