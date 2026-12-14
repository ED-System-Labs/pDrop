"""UI smoke checks for the experimental workspace (requires a display)."""
import os
import sys
import unittest
from unittest.mock import patch

from pDrop import App


@unittest.skipUnless(sys.platform == "win32" or os.environ.get("DISPLAY"), "Tk display unavailable")
class LayoutTests(unittest.TestCase):
    def setUp(self):
        with patch("pDrop.load_settings", return_value={}), patch("pDrop.load_history", return_value=[]):
            self.app = App()
        self.addCleanup(self.app.destroy)

    def test_compact_workspace_and_theme(self):
        app = self.app
        app.geometry("820x640")
        for theme in ("dark", "light", "clam"):
            app.appearance.set(theme)
            app._apply_appearance()
            app.update_idletasks()
            self.assertGreater(app.table.winfo_height(), 80)
            self.assertLessEqual(app.detail_label.winfo_rooty() + app.detail_label.winfo_height(),
                                 app.winfo_rooty() + app.winfo_height() + 2)
            self.assertEqual(app.style.lookup("TNotebook", "background"), app.palette["bg"])
            self.assertEqual(app.style.lookup("TNotebook.Tab", "background", ("selected",)), app.palette["card"])
