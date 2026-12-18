"""UI smoke checks for the experimental workspace (requires a display)."""
import os
import sys
import time
import unittest
from unittest.mock import patch

from pDrop import App


@unittest.skipUnless(sys.platform == "win32" or os.environ.get("DISPLAY"), "Tk display unavailable")
class LayoutTests(unittest.TestCase):
    def setUp(self):
        with patch("pDrop.load_settings", return_value={}), patch("pDrop.load_history", return_value=[]):
            self.app = App()
        self.addCleanup(self.app.destroy)
        self.app.deiconify()
        self.app.update()

    def settle_geometry(self, width, height):
        app = self.app
        app.geometry(f"{width}x{height}")
        deadline = time.monotonic() + 3
        # Windows must process map/configure events, not just Tk idle tasks,
        # before winfo_height can report the actual size of a child widget.
        while True:
            app.update()
            if (app.winfo_ismapped() and app.table.winfo_ismapped()
                    and app.winfo_width() == width and app.winfo_height() == height
                    and app.table.winfo_height() > 1):
                return
            if time.monotonic() >= deadline:
                self.fail(
                    f"Window geometry did not settle: requested {width}x{height}, "
                    f"actual {app.winfo_width()}x{app.winfo_height()}, "
                    f"window mapped={app.winfo_ismapped()}, "
                    f"table mapped={app.table.winfo_ismapped()}, "
                    f"table height={app.table.winfo_height()}"
                )
            time.sleep(0.02)

    def test_compact_workspace_and_theme(self):
        app = self.app
        for theme in ("dark", "light", "clam"):
            with self.subTest(theme=theme):
                app.appearance.set(theme)
                app._apply_appearance()
                width, height = app.minsize()
                self.assertEqual(width, 820)
                self.assertGreaterEqual(height, 640)
                self.settle_geometry(width, height)
                self.assertGreater(app.table.winfo_height(), 80)
                self.assertTrue(app.detail_label.winfo_ismapped())
                self.assertLessEqual(app.detail_label.winfo_rooty() + app.detail_label.winfo_height(),
                                     app.winfo_rooty() + app.winfo_height() + 2)
                self.assertEqual(app.version_label.master, app.header_title.master)
                navigation = (app.history_button, app.settings_button, app.header_divider,
                              app.help_button, app.about_button)
                positions = [widget.winfo_rootx() for widget in navigation]
                self.assertEqual(positions, sorted(positions))
                for button in (app.history_button, app.settings_button, app.help_button, app.about_button):
                    self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth())
                self.assertEqual(app.style.lookup("TNotebook", "background"), app.palette["bg"])
                self.assertEqual(app.style.lookup("TNotebook.Tab", "background", ("selected",)), app.palette["card"])
