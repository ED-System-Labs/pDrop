"""A self-contained pDrop practice session: no downloads or user data."""
import tkinter as tk
from tkinter import ttk

from downloader import MODES


DEMO_LINK = "https://example.invalid/practice-video"
DEMO_FOLDER = r"C:\Downloads\pDrop practice"

# The steps use the same control names as the real workspace. Advancing without
# doing an action fills in its example result; revisiting reconstructs the demo.
STEPS = (
    ("Add a link", "Click Paste to insert a fictional video link. In the main app, Paste uses your clipboard. Enter one link per line."),
    ("Choose where to save", "Click Browse to choose a pretend destination folder. The real app opens a folder picker; no folder is created here."),
    ("Choose a format", "Open Format and select Audio (MP3). This would normally download the audio as an MP3 file."),
    ("Customize a link", "Click Custom Formats. Select Video (best available) and Audio (MP3), click Apply to selected, then Done. This requests two outputs from one link."),
    ("Start the queue", "Click Download All. pDrop processes the two requested outputs sequentially. Nothing is being downloaded in practice mode."),
    ("Stop safely", "Click Stop After Current. Watch the pretend video finish while the remaining MP3 is left stopped, instead of interrupting the current output."),
    ("Resume the remaining output", "Click Resume Remaining. The practice MP3 will show simulated progress and finish. A real queue would resume stopped outputs."),
    ("Find the downloaded file", "Select a completed example row, then click Open File. In the real app, this opens the tracked file when available."),
    ("Tutorial complete", "You have practiced adding a link, choosing formats, starting and managing a queue, and opening a result. Finish to return to Help, or revisit any step with Previous."),
)


class PracticeTutorial(ttk.Frame):
    """An isolated, interactive walkthrough with in-memory example state."""

    def __init__(self, parent, palette):
        super().__init__(parent, padding=14)
        self.palette = dict(palette)
        self.step = 0
        self.paused = False
        self.animating = False
        self.percent = 0
        self.timer = None
        self.custom_dialog = None
        self.controls = {}
        self.folder = tk.StringVar(self)
        self.mode = tk.StringVar(self)
        self.custom_note = tk.StringVar(self)
        self.status = tk.StringVar(self)

        # Match normal button geometry when highlighting, so controls don't jump.
        style = ttk.Style(self)
        style.configure("PracticeFocus.TButton", background=palette["primary"], foreground="#ffffff",
                        bordercolor=palette["primary"], lightcolor=palette["primary"],
                        darkcolor=palette["primary"], padding=(12, 7), font=("Segoe UI", 10))
        style.map("PracticeFocus.TButton", background=[("active", palette["primary_active"])],
                  foreground=[("active", "#ffffff")])

        instruction_card = ttk.Frame(self, style="Card.TFrame", padding=12)
        instruction_card.pack(fill="x", pady=(0, 8))
        self.step_label = ttk.Label(instruction_card, style="CardTitle.TLabel", font=("Segoe UI", 15, "bold"))
        self.step_label.pack(anchor="w")
        ttk.Label(instruction_card, text="Practice mode  ·  All links, files and progress are fictional.",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 5))
        self.instruction = ttk.Label(instruction_card, style="Card.TLabel", wraplength=740)
        self.instruction.pack(anchor="w", fill="x")
        instruction_card.bind("<Configure>", lambda event: self.instruction.configure(wraplength=max(200, event.width - 28)))
        self.step_progress = ttk.Progressbar(instruction_card, mode="determinate", maximum=len(STEPS))
        self.step_progress.pack(fill="x", pady=(8, 0))

        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(footer, text="End Tutorial", command=self.finish, width=0).pack(side="left")
        self.pause_button = ttk.Button(footer, text="Pause", command=self.toggle_pause, width=10)
        self.pause_button.pack(side="left", padx=(7, 0))
        self.next_button = ttk.Button(footer, text="Next", command=self.next_step, width=10)
        self.next_button.pack(side="right")
        self.previous_button = ttk.Button(footer, text="Previous", command=lambda: self.show_step(self.step - 1), width=10)
        self.previous_button.pack(side="right", padx=(0, 7))

        composer = ttk.Frame(self)
        composer.pack(fill="x", pady=(0, 8))
        composer.columnconfigure(0, weight=3, uniform="practice")
        composer.columnconfigure(1, weight=2, uniform="practice")
        links = ttk.Frame(composer, style="Card.TFrame", padding=10)
        links.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        links_header = ttk.Frame(links, style="Card.TFrame")
        links_header.pack(fill="x", pady=(0, 5))
        self._button(links_header, "paste", "Paste", lambda: self.show_step(1)).pack(side="right")
        ttk.Label(links_header, text="Links", style="CardTitle.TLabel").pack(side="left")
        ttk.Label(links_header, text="One per line", style="Muted.TLabel").pack(side="left", padx=7)
        self.links = tk.Text(links, height=3, width=1, wrap="none", font=("Segoe UI", 10), relief="flat",
                             padx=8, pady=7, bg=palette["input"], fg=palette["text"], state="disabled")
        self.links.pack(fill="both", expand=True)
        ttk.Label(links, text="The demo uses a single example link.", style="Muted.TLabel").pack(anchor="w", pady=(5, 0))

        options = ttk.Frame(composer, style="Card.TFrame", padding=10)
        options.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        ttk.Label(options, text="Save to", style="Card.TLabel").pack(anchor="w")
        destination = ttk.Frame(options, style="Card.TFrame")
        destination.pack(fill="x", pady=(3, 5))
        self._button(destination, "browse", "Browse", lambda: self.show_step(2)).pack(side="right", padx=(5, 0))
        ttk.Entry(destination, textvariable=self.folder, state="readonly", width=1).pack(side="left", fill="x", expand=True)
        formats = ttk.Frame(options, style="Card.TFrame")
        formats.pack(fill="x")
        self._button(formats, "custom", "Custom Formats", self.open_custom).pack(side="right")
        ttk.Label(formats, text="Format", style="Card.TLabel").pack(side="left")
        self.mode_border = tk.Frame(options, bg=palette["card"], highlightthickness=2,
                                    highlightbackground=palette["card"])
        self.mode_border.pack(fill="x", pady=(3, 0))
        self.mode_picker = ttk.Combobox(self.mode_border, textvariable=self.mode,
                                        values=list(MODES.values()), width=18, state="disabled")
        self.mode_picker.pack(fill="x")
        self.mode_picker.bind("<<ComboboxSelected>>", self.choose_mode)
        ttk.Label(options, textvariable=self.custom_note, style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

        actions = ttk.Frame(self, style="Card.TFrame", padding=(10, 7))
        actions.pack(fill="x", pady=(0, 8))
        self._button(actions, "download", "Download All", lambda: self.show_step(5)).pack(side="left")
        self._button(actions, "resume", "Resume Remaining", self.animate).pack(side="left", padx=(7, 0))
        self._button(actions, "stop", "Stop After Current", self.animate).pack(side="left", padx=(7, 0))

        results = ttk.Frame(self, style="Card.TFrame", padding=10)
        results.pack(fill="both", expand=True)
        toolbar = ttk.Frame(results, style="Card.TFrame")
        toolbar.pack(fill="x", pady=(0, 5))
        self._button(toolbar, "open", "Open File", lambda: self.show_step(8)).pack(side="right")
        ttk.Label(toolbar, text="Downloads", style="CardTitle.TLabel").pack(side="left")
        self.table_border = tk.Frame(results, bg=palette["card"], highlightthickness=2,
                                     highlightbackground=palette["card"])
        self.table_border.pack(fill="both", expand=True)
        self.table = ttk.Treeview(self.table_border, columns=("title", "status", "progress"), show="headings",
                                  height=3, selectmode="browse")
        for key, label, width in (("title", "Title / format / link", 280), ("status", "Status", 110),
                                  ("progress", "Progress", 85)):
            self.table.heading(key, text=label)
            self.table.column(key, width=width, minwidth=70, stretch=key == "title")
        self.table.pack(fill="both", expand=True)
        self.table.tag_configure("Completed", foreground=palette["success"], background=palette["success_bg"])
        self.table.tag_configure("Downloading", foreground=palette["primary"])
        self.table.tag_configure("Stopped", foreground=palette["muted"])
        self.table.bind("<<TreeviewSelect>>", lambda _event: self.refresh_controls())
        ttk.Label(results, textvariable=self.status, style="CardTitle.TLabel").pack(anchor="w", pady=(5, 0))
        self.queue_progress = ttk.Progressbar(results, mode="determinate", maximum=100)
        self.queue_progress.pack(fill="x", pady=(4, 0))

        parent.protocol("WM_DELETE_WINDOW", self.finish)
        parent.bind("<Escape>", lambda _event: self.finish())
        self.bind("<Destroy>", self._on_destroy)
        self.show_step(0)

    def _button(self, parent, key, label, command):
        button = ttk.Button(parent, text=label, command=command, width=0)
        self.controls[key] = button
        return button

    def show_step(self, step):
        self.cancel_timer()
        self.step = max(0, min(len(STEPS) - 1, step))
        self.animating = False
        self.paused = False
        self.percent = 0
        self.links.configure(state="normal")
        self.links.delete("1.0", "end")
        if self.step >= 1:
            self.links.insert("1.0", DEMO_LINK)
        self.links.configure(state="disabled")
        self.folder.set(DEMO_FOLDER if self.step >= 2 else r"C:\Downloads")
        self.mode.set(MODES["mp3"] if self.step >= 3 else MODES["video"])
        self.custom_note.set("Custom outputs: Video + MP3" if self.step >= 4 else "Playlists / multi-video pages: off")
        self.table.delete(*self.table.get_children())
        if self.step >= 5:
            self.set_row("video", "Downloading" if self.step == 5 else "Completed", 35 if self.step == 5 else 100)
            self.set_row("mp3", "Queued" if self.step == 5 else ("Stopped" if self.step == 6 else "Completed"),
                         100 if self.step >= 7 else None)
        self.status.set(("Ready · Add a practice link" if self.step < 5 else
                         "Downloading example video" if self.step == 5 else
                         "1 completed · 1 stopped" if self.step == 6 else
                         "2 example outputs completed"))
        self.queue_progress.configure(value=0 if self.step < 5 else 18 if self.step == 5 else 50 if self.step == 6 else 100)
        self.refresh_controls()

    def set_row(self, key, status, percent=None):
        title = "Video: Example video" if key == "video" else "Audio (MP3): Example video"
        values = (title, status, "—" if percent is None else f"{percent}%")
        if self.table.exists(key):
            self.table.item(key, values=values, tags=(status,))
        else:
            self.table.insert("", "end", iid=key, values=values, tags=(status,))

    def refresh_controls(self):
        title, explanation = STEPS[self.step]
        self.step_label.configure(text=f"Step {self.step + 1} of {len(STEPS)}  ·  {title}")
        self.step_progress.configure(value=self.step + 1)
        if self.paused:
            explanation = "Tutorial paused. Click Resume to continue."
        elif self.animating:
            explanation = "Simulating the current output finishing. You can pause or leave the tutorial at any time."
        self.instruction.configure(text=explanation)
        target = {0: "paste", 1: "browse", 3: "custom", 4: "download", 5: "stop", 6: "resume"}.get(self.step)
        if self.step == 7 and self.table.selection():
            target = "open"
        active = not self.paused and not self.animating
        for key, button in self.controls.items():
            highlight = active and key == target
            button.configure(state="normal" if highlight else "disabled",
                             style="PracticeFocus.TButton" if highlight else "TButton")
        choose_format = active and self.step == 2
        self.mode_picker.configure(state="readonly" if choose_format else "disabled")
        self.mode_border.configure(highlightbackground=self.palette["primary"] if choose_format else self.palette["card"])
        self.table_border.configure(highlightbackground=self.palette["primary"] if active and self.step == 7 else self.palette["card"])
        self.pause_button.configure(text="Resume" if self.paused else "Pause")
        self.previous_button.configure(state="disabled" if self.paused or self.step == 0 else "normal")
        self.next_button.configure(text="Finish" if self.step == len(STEPS) - 1 else "Next",
                                   state="disabled" if self.paused else "normal")

    def choose_mode(self, _event=None):
        if self.step == 2 and not self.paused:
            if self.mode.get() == MODES["mp3"]:
                self.show_step(3)
            else:
                self.instruction.configure(text="For this practice step, choose Audio (MP3) in the Format dropdown.")

    def open_custom(self):
        if self.step != 3 or self.paused or self.custom_dialog is not None:
            return
        dialog = tk.Toplevel(self.master)
        self.custom_dialog = dialog
        dialog.title("Custom Formats per Link (Practice)")
        dialog.transient(self.master)
        dialog.configure(bg=self.palette["bg"])
        frame = ttk.Frame(dialog, padding=13)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Select Video and MP3, apply the choices, then click Done.").pack(anchor="w")
        table = ttk.Treeview(frame, columns=("link", "outputs"), show="headings", height=1, selectmode="browse")
        table.heading("link", text="Link")
        table.heading("outputs", text="Outputs")
        table.column("link", width=290)
        table.column("outputs", width=190)
        table.insert("", "end", iid="demo", values=(DEMO_LINK, "Use main format"))
        table.selection_set("demo")
        table.pack(fill="x", pady=8)
        choices = ttk.Frame(frame)
        choices.pack(fill="x")
        self.custom_flags = {key: tk.BooleanVar(dialog, value=key == "mp3") for key in MODES}
        for index, (key, caption) in enumerate(MODES.items()):
            ttk.Checkbutton(choices, text=caption, variable=self.custom_flags[key]).grid(
                row=index // 2, column=index % 2, sticky="w", padx=(0, 12), pady=3)
        feedback = tk.StringVar(dialog, value="The current main format is Audio (MP3).")
        ttk.Label(frame, textvariable=feedback, wraplength=500).pack(anchor="w", pady=(4, 0))
        applied = False

        def apply():
            nonlocal applied
            chosen = {key for key, flag in self.custom_flags.items() if flag.get()}
            if chosen != {"video", "mp3"}:
                feedback.set("For this exercise, select only Video (best available) and Audio (MP3).")
                return
            applied = True
            table.set("demo", "outputs", "Video + MP3")
            feedback.set("Two outputs applied. Click Done to return to the practice workspace.")

        def reset():
            nonlocal applied
            applied = False
            for key, flag in self.custom_flags.items():
                flag.set(key == "mp3")
            table.set("demo", "outputs", "Use main format")
            feedback.set("The example now uses the main format.")

        def close():
            self.custom_dialog = None
            dialog.destroy()
            self.master.grab_set()
            if applied:
                self.show_step(4)

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Select all", command=lambda: table.selection_set("demo"), width=0).pack(side="left")
        ttk.Button(buttons, text="Use main format", command=reset, width=0).pack(side="left", padx=5)
        self.custom_apply = ttk.Button(buttons, text="Apply to selected", command=apply, style="Primary.TButton", width=0)
        self.custom_apply.pack(side="left")
        self.custom_done = ttk.Button(buttons, text="Done", command=close, width=0)
        self.custom_done.pack(side="right")
        dialog.protocol("WM_DELETE_WINDOW", close)
        dialog.bind("<Escape>", lambda _event: close())
        dialog.update_idletasks()
        x = self.master.winfo_rootx() + max(0, (self.master.winfo_width() - dialog.winfo_reqwidth()) // 2)
        y = self.master.winfo_rooty() + max(0, (self.master.winfo_height() - dialog.winfo_reqheight()) // 3)
        dialog.geometry(f"+{x}+{y}")
        dialog.grab_set()

    def animate(self):
        if self.step not in (5, 6) or self.paused or self.animating:
            return
        self.animating = True
        self.percent = 35 if self.step == 5 else 0
        self.status.set("Stop requested · finishing example video" if self.step == 5 else "Resuming example MP3")
        self.refresh_controls()
        self.tick()

    def tick(self):
        self.timer = None
        if self.paused or not self.animating:
            return
        self.percent = min(100, self.percent + 8)
        self.set_row("video" if self.step == 5 else "mp3", "Downloading", self.percent)
        self.queue_progress.configure(value=(0 if self.step == 5 else 50) + self.percent / 2)
        if self.percent == 100:
            self.show_step(self.step + 1)
        else:
            self.timer = self.after(160, self.tick)

    def cancel_timer(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None

    def toggle_pause(self):
        self.paused = not self.paused
        self.cancel_timer()
        self.refresh_controls()
        if not self.paused and self.animating:
            self.timer = self.after(160, self.tick)

    def next_step(self):
        if self.step == len(STEPS) - 1:
            self.finish()
        else:
            self.show_step(self.step + 1)

    def finish(self):
        self.cancel_timer()
        self.master.destroy()

    def _on_destroy(self, event):
        if event.widget is self:
            self.cancel_timer()
