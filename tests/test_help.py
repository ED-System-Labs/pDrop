"""Offline reference checks and a Windows/display smoke test for Help."""
import os
import sys
import unittest
from unittest.mock import Mock, patch

from help_guide import DIAGRAM_HEIGHTS, TOPICS, draw_diagram
from pDrop import App, PALETTES


class HelpContentTests(unittest.TestCase):
    def test_topics_and_illustrations(self):
        titles = [title for title, _, _ in TOPICS]
        self.assertEqual(len(titles), len(set(titles)))
        self.assertEqual({diagram for _, diagram, _ in TOPICS if diagram}, set(DIAGRAM_HEIGHTS))
        content = " ".join(name + " " + explanation for _, _, entries in TOPICS
                           for name, explanation in entries)
        for control in ("Download All", "Custom Formats per Link", "Resume Queue",
                        "Delete Files", "Clear Results", "Export TXT", "Check for Updates"):
            self.assertIn(control, content)
        for palette in PALETTES.values():
            for kind in DIAGRAM_HEIGHTS:
                with self.subTest(kind=kind):
                    canvas = Mock()
                    draw_diagram(canvas, kind, palette, 640)
                    canvas.configure.assert_called_once_with(
                        width=640, height=DIAGRAM_HEIGHTS[kind], bg=palette["bg"])
                    self.assertTrue(canvas.create_text.called)
                    self.assertTrue(canvas.create_rectangle.called)


@unittest.skipUnless(sys.platform == "win32" or os.environ.get("DISPLAY"), "Tk display unavailable")
class HelpWindowTests(unittest.TestCase):
    def setUp(self):
        with patch("pDrop.load_settings", return_value={}), patch("pDrop.load_history", return_value=[]):
            self.app = App()
        self.addCleanup(self.app.destroy)
        self.app.update()

    def test_help_is_scrollable_read_only_and_reusable(self):
        app = self.app
        app.help_button.invoke()
        app.update()
        guide = app.help_guide
        self.assertTrue(guide.winfo_exists())
        self.assertEqual(guide.text.cget("state"), "disabled")
        self.assertEqual(len(guide.diagrams), len(DIAGRAM_HEIGHTS))
        self.assertGreater(guide.diagram_width, 100)
        self.assertIn("Custom Formats", guide.text.get("1.0", "end"))
        for index in range(len(TOPICS)):
            guide.jump_to(index)
            self.assertEqual(guide.topic.current(), index)
        app._open_help()
        self.assertIs(app.help_guide, guide)
        app.appearance.set("dark")
        app._apply_appearance()
        app.update()
        self.assertEqual(guide.text.cget("bg"), app.palette["input"])
        guide.master.destroy()
        app._open_help()
        app.update()
        self.assertTrue(app.help_guide.winfo_exists())
        self.assertIsNot(app.help_guide, guide)
