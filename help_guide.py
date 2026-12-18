"""Read-only, offline help for the pDrop desktop interface."""

import tkinter as tk
from tkinter import ttk

from version import __version__


# Each topic has a title, an optional illustrated interface reference, and
# labelled explanations. Examples contain no real links or local user data.
TOPICS = (
    ("Getting started", "workspace", (
        ("1. Open pDrop", "Extract the downloaded ZIP and run pDrop.exe. No installation is needed. Only download pDrop from the project's official GitHub releases."),
        ("2. Add links", "Copy a supported video or audio page URL and paste it into Links. Add more URLs on separate lines. Use media you have permission to download."),
        ("3. Choose a destination", "Under Save to, click Browse and select the folder where you want the files stored. You can also type a folder path."),
        ("4. Choose a format", "Leave Video (best available) selected for a normal video, or pick another output from Format. To choose several outputs for an individual link, open Custom Formats."),
        ("5. Download", "Click Download All. pDrop processes the requested outputs in order, and the Downloads table shows the status and progress of each output."),
        ("6. Find your files", "When an output is Completed, select its row and click Open File to play or read it, or use Open Folder to locate the downloads. The example URLs here are fictional; replace them with real links you are allowed to download."),
    )),
    ("Links and destination", "links", (
        ("Links", "Enter one complete HTTP or HTTPS URL per line. Duplicate links are removed when the list is submitted. Right-click for Paste, Copy, Cut and Clear Links."),
        ("Import TXT", "Add links from a UTF-8 text file containing one URL per line (maximum 5 MB). Imported links are appended to the existing list; duplicate entries are skipped."),
        ("Paste / Clear", "Paste adds clipboard text to the list. Clear removes the pasted links and their custom format choices, but does not remove results or downloaded files."),
        ("Save to / Browse", "Choose or type the destination folder. The app remembers your preference. Files are saved there, not beside pDrop.exe unless you choose that folder."),
        ("Playlists / multi-video pages", "Leave unchecked for individual videos. Check it deliberately when a supported URL contains an entire playlist or several videos. A playlist can create many files. You do not need this option for multiple separate URLs in Links. A playlist-only link may fail while it is unchecked."),
    )),
    ("Output formats", "formats", (
        ("Video (best available)", "Downloads the best available video and audio streams, subject to your quality and container preferences. Separate streams are normally merged into MKV without re-encoding."),
        ("Audio (MP3)", "Extracts audio and converts it to MP3, using the bitrate chosen in Settings (192 kbps by default)."),
        ("Audio (original format)", "Extracts audio without forcing it to MP3. The extension depends on the source."),
        ("Caption transcript (TXT)", "Saves readable text from existing manual or automatic captions, without media or timestamps. It does not transcribe audio. Missing captions or an unavailable language can cause this output to fail."),
        ("Custom Formats", "First enter the links on the main page, then open Custom Formats per Link. Select one or more rows, tick every output you want, then click Apply to selected. Each link can have one or several outputs. A separate output is queued for each chosen format."),
        ("Select all / Use main format / Done", "Select all selects every link in the custom-format window. Use main format removes overrides for selected rows, so they follow the main dropdown. Apply to selected saves your checked choices immediately; Done closes the window. Links without an override always use the main format."),
    )),
    ("Queue and progress", "queue", (
        ("Download All", "Starts every entered link with its default or custom outputs. The queue runs in the background, one output at a time. Separate rows show the format and individual progress."),
        ("Status and progress", "Queued means waiting, Starting means connecting, Downloading shows transfer progress, Processing means the file is being prepared, and Completed means the output finished. Failed means an error occurred; Stopped identifies unfinished outputs. The status area below the table shows overall progress and, when available, size, speed, ETA or error details. Select a row to inspect its details."),
        ("Retry Failed", "Starts failed outputs again, including failures currently hidden by filters. The original output formats are retained. Other outputs continue even if one fails."),
        ("Stop After Current / Resume Queue", "Request a stop after the current output finishes. While the stop is pending, Resume Queue cancels the request and normal processing continues. Once the queue has stopped, use Resume Remaining."),
        ("Resume Remaining", "Restarts the outputs left stopped in the current session, retaining their formats. This is not a pause of the active transfer. If you close pDrop, use History to download saved entries again."),
        ("Download completion", "Wait for Completed before opening a file. If you close during an active queue, pDrop offers to finish the current output, stop the remaining queue, and close."),
    )),
    ("Manage download results", "results", (
        ("Search / All statuses / Reset", "Search by title, URL, format or status; use the status dropdown to limit visible rows. Reset clears both filters. Filtering hides rows without changing downloads."),
        ("Select All", "Selects the currently visible rows. Ctrl+click selects individual rows; Shift+click selects a range."),
        ("Download Selected", "Re-downloads selected results with their original requested formats and current output preferences. Existing-file behavior still applies."),
        ("Open File / Open Folder", "Open File opens a tracked file for one selected result, when available. The main Open Folder button opens the current download destination. Right-click a result to open that result's own folder. Double-click or press Enter on a result to open its file, or its folder if no tracked file is available."),
        ("Remove Selected / Clear Results", "Remove Selected clears selected visible rows, not the files. Clear Results removes all current session rows, including filtered-out results. Neither deletes saved history or files."),
        ("Delete Files", "This is different: it deletes the actual tracked downloaded file(s) from disk after confirmation. Review the selected results and confirmation carefully. A deleted or partially deleted result is marked accordingly."),
        ("Right-click results", "Open File, Open Folder, Download Selected, Copy Link(s), Copy Details, Select All, Delete Downloaded Files, Remove Selected and Clear Results are available from the result menu. Copy Details is useful for inspecting or reporting errors; review copied text for private information."),
    )),
    ("Download history", "history", (
        ("History", "Open History in the top bar to review attempted downloads saved between sessions. The list includes date, title, format, status and URL. The search field filters saved records; the counter shows visible and total records."),
        ("Select All / Copy Links", "Select all visible records or choose individual entries. Copy Links puts their original URLs on the clipboard."),
        ("Download Selected", "Starts selected history entries again with the saved formats, using current destination and settings. It is unavailable while a queue is busy."),
        ("Delete Selected / Clear All", "Delete Selected removes selected history records. Clear All removes every saved record after confirmation. Neither deletes downloaded files."),
        ("Export TXT", "Saves a text file of the selected URLs, or all visible search results if nothing is selected. Duplicate URLs are removed. Exported URLs may contain private information; store or share them carefully."),
        ("Privacy", "History is stored locally, on Windows in the pDrop application-data folder (AppData/Roaming/pDrop). Use Settings > History to turn off new recordings or limit retained entries. Turning recording off does not erase existing records. Close closes the history window."),
    )),
    ("Settings", "settings", (
        ("Appearance", "Mode: System follows the Windows light/dark app preference; Light and Dark set a fixed theme; Clam (OG Beta) preserves the original beta look. Accent chooses Windows accent, Blue, Emerald, Violet, Rose or Amber. Clam retains its own original accent."),
        ("Downloads", "Existing files: Keep existing / skip avoids replacing existing outputs; Overwrite existing replaces them; Save a new copy creates separate outputs. Download playlists / multi-video pages controls the main playlist option. Clear pasted links when a download starts clears the Links box after submission. Clear previous results when a new download starts removes previous session rows, not files or history. Play a completion alert plays a sound when the queue finishes."),
        ("Output", "Video quality is a maximum resolution (Best available, 2160p/4K, 1440p, 1080p, 720p, 480p or 360p), not a guarantee. MP3 bitrate options are 128, 160, 192, 256 and 320 kbps. Video container: MKV (default) or Prefer MP4; MP4 is preferred rather than forced, and another format may be used if necessary. Caption language: Automatic, English, Spanish, French, German, Japanese, Korean or Portuguese; the requested language must be available."),
        ("History", "Record new download history controls whether new attempts are saved. Keep sets the history limit to 100, 500, 1,000 or Unlimited entries. Lowering the limit trims older entries. Turning recording off keeps existing entries; use History > Clear All to remove them."),
        ("Save / Cancel", "Save applies and remembers your changes. Cancel or Escape closes the window without applying them. The main window size is also remembered."),
    )),
    ("About and troubleshooting", "about", (
        ("About / Check for Updates", "View the installed version, bundled component information and diagnostics. Check for Updates queries GitHub's latest stable release; a newer experimental version can be shown as up to date. This does not automatically install updates."),
        ("Latest Release / GitHub / Close", "Latest Release opens the official latest stable release page for manual download. GitHub opens the project repository. Close dismisses About."),
        ("Copy Diagnostics", "Copies version and runtime availability information (pDrop, Python, yt-dlp, JavaScript runtime, FFmpeg and FFprobe). Review diagnostics and any error details before sharing them with a support report."),
        ("A link fails", "Select the failed row and inspect its details. Check your network connection, confirm the URL is complete and accessible, use a supported source and enable playlists only if required. Retry Failed after resolving the problem. Some sites restrict downloads or require access that pDrop cannot provide."),
        ("No captions or poor video quality", "Caption transcript requires existing captions, and selecting a language does not create missing captions. Try Automatic if a specific language is unavailable. Quality and file-container choices depend on available streams."),
        ("Cannot save or open a file", "Verify the destination exists, you have permission to write to it, and there is sufficient free disk space. A completed file may have been moved or deleted outside pDrop. If an existing file was skipped, check Settings > Downloads."),
        ("Need a newer build?", "The portable EXE does not update itself. Use Latest Release to get the latest stable ZIP, extract and run the new executable. If Windows shows a SmartScreen warning, confirm the source and trustworthiness before deciding whether to run the unsigned application."),
    )),
    ("Interactive tutorial", None, (
        ("Practice safely", "Select Interactive Tutorial at the top of Help to open a guided version of the download workspace. Follow the highlighted controls to paste a fictional link, choose a folder and formats, simulate queue progress, stop and resume, and open a pretend result."),
        ("Previous / Next / Pause / End Tutorial", "Previous and Next revisit or skip example steps. Pause temporarily freezes the practice session and any simulated progress; Resume continues it. End Tutorial or the window's close button exits at any time. This practice session never downloads, creates or deletes files, reads your clipboard, saves history, or changes real settings."),
    )),
    ("Keyboard shortcuts", None, (
        ("Links box", "Ctrl+V pastes, Ctrl+C copies, Ctrl+X cuts, and Ctrl+A selects the link text. Shift+Enter inserts a new line. Enter starts downloads; Ctrl+Enter is also available in the main workspace."),
        ("Downloads table", "Ctrl+A selects visible results, Ctrl+R re-downloads selected rows, Delete removes selected result rows (not the files), and Enter or double-click opens the selected file or folder."),
        ("History", "Ctrl+A selects visible records; Delete removes selected history entries, not downloaded files."),
        ("Help", "Scroll with the mouse wheel or scrollbar, select a topic from Jump to, or use Close / Escape to dismiss this window. The illustrated examples are references, not live download controls."),
    )),
)


# The diagrams are drawn from the app palette with fictional data. They are
# intentionally compact, read-only interface references rather than screenshots.
DIAGRAM_HEIGHTS = {
    "workspace": 244, "links": 163, "formats": 186, "queue": 188,
    "results": 194, "history": 188, "settings": 190, "about": 154,
}


def draw_diagram(canvas, kind, palette, width):
    scale = width / 640
    p = palette
    canvas.configure(width=width, height=round(DIAGRAM_HEIGHTS[kind] * scale), bg=p["bg"])
    canvas.delete("all")

    def rect(x, y, w, h, fill=None, border=None):
        canvas.create_rectangle(x * scale, y * scale, (x + w) * scale, (y + h) * scale,
                                fill=fill or p["card"], outline=border or p["border"],
                                width=max(1, round(scale)))

    def label(x, y, value, size=13, color=None, bold=False, anchor="w"):
        canvas.create_text(x * scale, y * scale, text=value, anchor=anchor,
                           fill=color or p["text"],
                           font=("Segoe UI", -max(9, round(size * scale)), "bold" if bold else "normal"))

    def button(x, y, w, value, primary=False):
        color = p["primary"] if primary else p["card"]
        rect(x, y, w, 25, color, color if primary else p["border"])
        label(x + w / 2, y + 12.5, value, 12, "#ffffff" if primary else p["text"], primary, "center")

    def field(x, y, w, value):
        rect(x, y, w, 25, p["input"])
        label(x + 8, y + 12.5, value, 12)

    def links_area(y=0):
        rect(10, y + 10, 352, 139)
        rect(370, y + 10, 260, 139)
        label(21, y + 24, "Links", 14, bold=True)
        label(77, y + 24, "One per line", 11, p["muted"])
        label(182, y + 24, "Import TXT", 12)
        label(269, y + 24, "Paste", 12)
        label(313, y + 24, "Clear", 12)
        rect(21, y + 39, 330, 79, p["input"])
        label(31, y + 55, "https://example.invalid/video-one", 12)
        label(31, y + 73, "https://example.invalid/video-two", 12)
        label(21, y + 134, "Enter: download  ·  Shift+Enter: new line", 11, p["muted"])
        label(381, y + 24, "Save to", 13)
        field(381, y + 36, 161, "C:\\Downloads")
        button(547, y + 36, 72, "Browse")
        label(381, y + 77, "Format", 13)
        button(493, y + 65, 126, "Custom Formats")
        field(381, y + 94, 238, "Video (best available)    ▾")
        label(381, y + 134, "□  Playlists / multi-video pages", 12)

    def action_row(y):
        button(20, y, 112, "Download All", True)
        button(140, y, 102, "Retry Failed")
        button(250, y, 143, "Resume Remaining")
        button(401, y, 152, "Stop After Current")

    def result_rows(y):
        rect(10, y, 620, 122)
        label(20, y + 13, "Downloads", 14, bold=True)
        label(117, y + 13, "2 results", 11, p["muted"])
        label(476, y + 13, "Open File", 12)
        label(548, y + 13, "Open Folder", 12)
        label(20, y + 35, "Search", 12)
        field(73, y + 22, 327, "")
        field(408, y + 22, 139, "All statuses  ▾")
        label(559, y + 35, "Reset", 12)
        rect(20, y + 53, 600, 60, p["input"])
        label(28, y + 65, "Title / format / link", 12, bold=True)
        label(440, y + 65, "Status", 12, bold=True)
        label(548, y + 65, "Progress", 12, bold=True)
        label(28, y + 85, "Video: Example video", 12)
        label(440, y + 85, "Completed", 12, p["success"])
        label(548, y + 85, "100%", 12)
        label(28, y + 103, "MP3: Example audio", 12)
        label(440, y + 103, "Downloading", 12)
        label(548, y + 103, "42%", 12)

    if kind == "workspace":
        rect(10, 8, 620, 35, p["header"])
        label(20, 25, "pDrop", 19, p["header_text"], True)
        label(90, 28, f"v{__version__}", 10, p["header_muted"])
        label(358, 25, "History  Settings   |   Help  About", 12, p["header_text"])
        links_area(41)
        action_row(198)
        label(20, 235, "Illustration: enter links, choose an output, then Download All.", 11, p["muted"])
    elif kind == "links":
        links_area()
    elif kind == "formats":
        rect(10, 10, 620, 166)
        label(22, 26, "Custom Formats per Link", 15, bold=True)
        rect(22, 42, 596, 60, p["input"])
        label(30, 54, "Link", 12, bold=True)
        label(370, 54, "Outputs", 12, bold=True)
        rect(23, 65, 594, 20, p["selection"], p["selection"])
        label(30, 75, "https://example.invalid/video-one", 12)
        label(370, 75, "Video, MP3", 12)
        label(30, 94, "https://example.invalid/video-two", 12)
        label(370, 94, "Use main format", 12)
        label(24, 116, "☑ Video     ☑ Audio (MP3)     □ Audio (original)     □ Caption transcript", 12)
        button(22, 137, 92, "Select all")
        button(122, 137, 130, "Use main format")
        button(260, 137, 131, "Apply to selected", True)
        button(541, 137, 77, "Done")
    elif kind == "queue":
        action_row(10)
        result_rows(45)
        label(20, 178, "1 of 2 outputs finished  ·  Select a result to view its details.", 12, p["muted"])
    elif kind == "results":
        result_rows(10)
        button(20, 142, 87, "Select All")
        button(115, 142, 127, "Download Selected")
        button(250, 142, 101, "Delete Files")
        button(359, 142, 128, "Remove Selected")
        button(495, 142, 125, "Clear Results")
        label(20, 183, "Delete Files removes actual files; Remove Selected and Clear Results do not.", 11, p["muted"])
    elif kind == "history":
        rect(10, 10, 620, 168)
        label(22, 25, "Download History", 15, bold=True)
        label(463, 25, "Recording enabled", 12, p["muted"])
        label(22, 48, "Search", 12)
        field(74, 35, 454, "")
        label(548, 48, "1 of 1", 12, p["muted"])
        rect(22, 67, 596, 62, p["input"])
        label(30, 79, "Date", 12, bold=True)
        label(131, 79, "Title / format", 12, bold=True)
        label(321, 79, "Status", 12, bold=True)
        label(420, 79, "Link", 12, bold=True)
        label(30, 100, "Example date", 11)
        label(131, 100, "Video: Example video", 12)
        label(321, 100, "Completed", 12, p["success"])
        label(420, 100, "example.invalid", 12)
        button(22, 140, 80, "Select All")
        button(107, 140, 85, "Copy Links")
        button(197, 140, 124, "Download Selected")
        button(326, 140, 100, "Delete Selected")
        button(431, 140, 72, "Clear All")
        button(508, 140, 110, "Export TXT")
    elif kind == "settings":
        rect(10, 10, 620, 170)
        for x, w, title in ((22, 146, "Appearance"), (172, 146, "Downloads"),
                            (322, 146, "Output"), (472, 146, "History")):
            button(x, 20, w, title, title == "Output")
        for y, title, value in ((57, "Video quality", "Best available"), (84, "MP3 bitrate", "192 kbps"),
                                (111, "Video container", "MKV (default)"), (138, "Caption language", "Automatic")):
            label(28, y + 11, title, 12)
            field(188, y, 236, value + "    ▾")
        button(454, 138, 78, "Save", True)
        button(540, 138, 78, "Cancel")
    elif kind == "about":
        rect(10, 10, 620, 134)
        label(22, 28, "pDrop", 20, bold=True)
        label(22, 49, f"Version {__version__}  ·  Latest stable: not checked", 12, p["muted"])
        label(22, 76, "Diagnostics: Python, yt-dlp, JavaScript runtime, FFmpeg, FFprobe", 12)
        button(22, 103, 144, "Check for Updates", True)
        button(174, 103, 112, "Latest Release")
        button(294, 103, 126, "Copy Diagnostics")
        button(428, 103, 89, "GitHub")
        button(525, 103, 93, "Close")


class HelpGuide(ttk.Frame):
    """Scrollable, non-interactive reference; never runs downloads or file actions."""

    def __init__(self, parent, palette, open_tutorial):
        super().__init__(parent, padding=15)
        self.palette = dict(palette)
        self.diagrams = []
        self.diagram_width = 0

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 9))
        ttk.Label(header, text="pDrop User Guide", font=("Segoe UI", 18, "bold")).pack(side="left")
        ttk.Button(header, text="Close", command=parent.destroy, width=0).pack(side="right")
        self.tutorial_button = ttk.Button(header, text="Interactive Tutorial", command=open_tutorial, style="Primary.TButton", width=0)
        self.tutorial_button.pack(side="right", padx=(0, 8))
        ttk.Label(self, text="Read from the beginning or jump directly to a topic.").pack(anchor="w")

        navigation = ttk.Frame(self)
        navigation.pack(fill="x", pady=(8, 10))
        ttk.Label(navigation, text="Jump to").pack(side="left", padx=(0, 7))
        self.topic = ttk.Combobox(navigation, state="readonly",
                                  values=[title for title, _, _ in TOPICS], width=32)
        self.topic.current(0)
        self.topic.pack(side="left", fill="x", expand=True)
        self.topic.bind("<<ComboboxSelected>>", lambda _event: self.jump_to(self.topic.current()))

        reading = ttk.Frame(self)
        reading.pack(fill="both", expand=True)
        self.text = tk.Text(reading, wrap="word", relief="flat", borderwidth=0, padx=13, pady=10,
                            font=("Segoe UI", 10), cursor="arrow", width=1, height=1)
        self.text.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(reading, orient="vertical", command=self.text.yview)
        scrollbar.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=scrollbar.set)
        self.text.tag_configure("heading", font=("Segoe UI", 15, "bold"), spacing1=14, spacing3=7)
        self.text.tag_configure("key", font=("Segoe UI", 10, "bold"))
        self.text.tag_configure("caption", font=("Segoe UI", 9), spacing3=7)
        self.text.tag_configure("body", spacing3=5)
        self.text.insert("end", "The illustrations use example links, destinations and results. They are not live controls.\n\n", "caption")
        for index, (title, diagram, entries) in enumerate(TOPICS):
            mark = f"topic_{index}"
            self.text.mark_set(mark, "end-1c")
            self.text.mark_gravity(mark, "left")
            self.text.insert("end", title + "\n", "heading")
            if diagram:
                canvas = tk.Canvas(self.text, highlightthickness=0, borderwidth=0, takefocus=False)
                self.diagrams.append((canvas, diagram))
                self.text.window_create("end", window=canvas)
                self.text.insert("end", "\nIllustrated interface reference\n", "caption")
                canvas.bind("<MouseWheel>", self._scroll_image)
                canvas.bind("<Button-4>", lambda _event: self.text.yview_scroll(-3, "units"))
                canvas.bind("<Button-5>", lambda _event: self.text.yview_scroll(3, "units"))
            for name, explanation in entries:
                self.text.insert("end", name + "  ", "key")
                self.text.insert("end", explanation + "\n\n", "body")
        self.text.configure(state="disabled")
        self.text.bind("<Configure>", self._resize_diagrams)
        parent.bind("<Escape>", lambda _event: parent.destroy())
        self.apply_palette(palette)
        self.text.focus_set()

    def jump_to(self, index):
        if 0 <= index < len(TOPICS):
            self.text.yview(f"topic_{index}")
            self.topic.current(index)

    def _scroll_image(self, event):
        direction = -1 if event.delta > 0 else 1
        self.text.yview_scroll(direction * 3, "units")
        return "break"

    def _resize_diagrams(self, event=None):
        available = event.width if event else self.text.winfo_width()
        width = max(100, min(900, available - 30))
        if width != self.diagram_width:
            self.diagram_width = width
            for canvas, kind in self.diagrams:
                draw_diagram(canvas, kind, self.palette, width)

    def apply_palette(self, palette):
        self.palette = dict(palette)
        self.text.configure(bg=palette["input"], fg=palette["text"],
                            selectbackground=palette["selection"], selectforeground=palette["text"])
        self.text.tag_configure("heading", foreground=palette["text"])
        self.text.tag_configure("caption", foreground=palette["muted"])
        self.diagram_width = 0
        self._resize_diagrams()
