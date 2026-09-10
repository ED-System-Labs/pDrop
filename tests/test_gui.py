"""Tk smoke tests run on Windows CI; skipped on Linux without a display."""

import sys
import tkinter as tk
import unittest
from unittest.mock import patch

from pDrop import App
from downloader import DownloadEvent


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.preferences = patch("pDrop.load_settings", return_value={})
        self.preferences.start()
        self.addCleanup(self.preferences.stop)
        try:
            self.app = App()
        except tk.TclError:
            if sys.platform == "win32":
                raise
            self.skipTest("No graphical display available")
        self.addCleanup(self.app.destroy)
        self.app.withdraw()

    def test_window_and_keyboard_multiline_input(self):
        self.app.input.insert("1.0", "https://example.com/one")
        self.app._newline(None)
        self.app.input.insert("insert", "https://example.com/two")
        self.assertEqual(self.app.input.get("1.0", "end-1c"),
                         "https://example.com/one\nhttps://example.com/two")
        self.app.update()

    def test_terminal_status_updates_row_and_overall_progress(self):
        self.app.links = ["https://example.com/one"]
        self.app.table.insert("", "end", iid="0", values=(self.app.links[0], "Queued", "—"))
        self.app._handle_event(DownloadEvent(0, "Failed", detail="Video unavailable"))
        self.assertEqual(self.app.table.item("0", "values")[1], "Failed")
        self.assertEqual(self.app.finished, 1)
        self.assertEqual(self.app.details["0"], "Video unavailable")


if __name__ == "__main__":
    unittest.main()
