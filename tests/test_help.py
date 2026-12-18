"""Offline reference checks and a Windows/display smoke test for Help."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from help_guide import DIAGRAM_HEIGHTS, TOPICS, draw_diagram
from pDrop import App, PALETTES
from tutorial import DEMO_LINK, DEMO_FOLDER, STEPS, PracticeTutorial
from downloader import MODES


class HelpContentTests(unittest.TestCase):
    def test_topics_and_illustrations(self):
        titles = [title for title, _, _ in TOPICS]
        self.assertEqual(len(titles), len(set(titles)))
        self.assertEqual({diagram for _, diagram, _ in TOPICS if diagram}, set(DIAGRAM_HEIGHTS))
        self.assertEqual(len(STEPS), 9)
        self.assertTrue(DEMO_LINK.startswith("https://example.invalid/"))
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

    def test_simulated_progress_pauses_and_resumes_without_a_display(self):
        state = SimpleNamespace(step=5, paused=False, animating=False, percent=0, timer=None,
                                status=Mock(), queue_progress=Mock(), set_row=Mock(),
                                refresh_controls=Mock(), after=Mock(return_value="tick"),
                                after_cancel=Mock())
        state.tick = lambda: PracticeTutorial.tick(state)
        state.cancel_timer = lambda: PracticeTutorial.cancel_timer(state)
        def show_step(step):
            state.step = step
            state.animating = False
        state.show_step = show_step
        PracticeTutorial.animate(state)
        self.assertTrue(state.animating)
        self.assertGreater(state.percent, 35)
        PracticeTutorial.toggle_pause(state)
        before = state.percent
        state.tick()
        self.assertEqual(state.percent, before)
        self.assertTrue(state.paused)
        PracticeTutorial.toggle_pause(state)
        self.assertFalse(state.paused)
        for _ in range(20):
            if not state.animating:
                break
            state.cancel_timer()
            state.tick()
        self.assertEqual(state.step, 6)
        PracticeTutorial.animate(state)
        for _ in range(20):
            if not state.animating:
                break
            state.cancel_timer()
            state.tick()
        self.assertEqual(state.step, 7)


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

    def test_practice_is_isolated_and_can_pause_resume_or_exit(self):
        app = self.app
        old_destination = app.destination.get()
        old_history = list(app.history)
        old_links = app.input.get("1.0", "end")
        app.help_button.invoke()
        app.help_guide.tutorial_button.invoke()
        app.update()
        practice = app.tutorial
        self.assertEqual(practice.step, 0)
        practice.controls["paste"].invoke()
        self.assertIn(DEMO_LINK, practice.links.get("1.0", "end"))
        practice.controls["browse"].invoke()
        self.assertEqual(practice.folder.get(), DEMO_FOLDER)
        practice.mode.set(MODES["mp3"])
        practice.choose_mode()
        self.assertEqual(practice.step, 3)
        practice.controls["custom"].invoke()
        app.update()
        self.assertTrue(practice.custom_dialog.winfo_exists())
        practice.custom_flags["video"].set(True)
        practice.custom_apply.invoke()
        practice.custom_done.invoke()
        self.assertEqual(practice.step, 4)
        practice.controls["download"].invoke()
        self.assertEqual(practice.step, 5)
        self.assertEqual(practice.table.set("mp3", "status"), "Queued")
        practice.controls["stop"].invoke()
        self.assertTrue(practice.animating)
        practice.toggle_pause()
        self.assertTrue(practice.paused)
        progress = practice.percent
        practice.tick()
        self.assertEqual(practice.percent, progress)
        practice.toggle_pause()
        self.assertFalse(practice.paused)
        for _ in range(20):
            practice.cancel_timer()
            if not practice.animating:
                break
            practice.tick()
        self.assertEqual(practice.step, 6)
        self.assertEqual(practice.table.set("mp3", "status"), "Stopped")
        practice.controls["resume"].invoke()
        for _ in range(20):
            practice.cancel_timer()
            if not practice.animating:
                break
            practice.tick()
        self.assertEqual(practice.step, 7)
        self.assertEqual(practice.table.set("mp3", "status"), "Completed")
        practice.table.selection_set("video")
        practice.refresh_controls()
        practice.controls["open"].invoke()
        self.assertEqual(practice.step, 8)
        practice.previous_button.invoke()
        self.assertEqual(practice.step, 7)
        practice.next_button.invoke()
        self.assertEqual(practice.step, 8)
        practice.next_button.invoke()
        self.assertFalse(practice.winfo_exists())
        self.assertEqual(app.destination.get(), old_destination)
        self.assertEqual(app.history, old_history)
        self.assertEqual(app.input.get("1.0", "end"), old_links)
        self.assertFalse(app.busy)

        app.help_guide.tutorial_button.invoke()
        practice = app.tutorial
        self.assertEqual(practice.step, 0)
        practice.finish()
        self.assertFalse(practice.winfo_exists())
