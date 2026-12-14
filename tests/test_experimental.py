"""Offline checks for experimental preferences and privacy behavior."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from downloader import DownloadOptions, make_ydl_options, _transcript_text
from pDrop import App, _matches_query, _choice_label, VIDEO_QUALITY


class ExperimentalTests(unittest.TestCase):
    def options(self, **kwargs):
        return make_ydl_options(DownloadOptions(Path("."), **kwargs), Mock(), Mock(), Mock())

    def test_default_formats_unchanged(self):
        self.assertEqual(self.options()["format"], "bv*+ba/b")
        self.assertEqual(self.options()["merge_output_format"], "mkv")
        self.assertEqual(self.options(mode="mp3")["postprocessors"][0]["preferredquality"], "192")

    def test_output_preferences(self):
        opts = self.options(video_height=720, video_container="mp4")
        self.assertIn("[height<=720]", opts["format"])
        self.assertEqual(opts["merge_output_format"], "mp4/mkv")
        self.assertEqual(self.options(mode="mp3", mp3_bitrate=320)["postprocessors"][0]["preferredquality"], "320")
        self.assertEqual(self.options(mode="txt", caption_language="es")["subtitleslangs"], ["es"])
        self.assertNotIn("subtitleslangs", self.options(mode="txt"))
        with self.assertRaises(ValueError):
            DownloadOptions(Path("."), video_height=5)

    def test_search_and_defaults(self):
        self.assertTrue(_matches_query("VIDEO test", "Test title", "Video"))
        self.assertFalse(_matches_query("failed", "Completed"))
        self.assertTrue(_matches_query("", "Anything"))
        self.assertEqual(_choice_label(VIDEO_QUALITY, None, 0), "Best available")

    def test_history_recording_disabled(self):
        app = Mock()
        app.record_history.get.return_value = False
        app.history = []
        self.assertEqual(App._history_add_attempts(app, [("https://example.org", "video")], Path(".")), {})
        self.assertEqual(app.history, [])
        app._save_history.assert_not_called()

    def test_caption_overlap_and_timeout(self):
        srt = b"1\n00:00:00,000 --> 00:00:01,000\nLine A\nLine B\n\n2\n00:00:01,000 --> 00:00:02,000\nLine A\nLine B\nLine C\n"
        with patch("downloader.find_tool", return_value="ffmpeg"), patch("downloader.subprocess.run", return_value=Mock(returncode=0, stdout=srt)):
            self.assertEqual(_transcript_text(Path("sample.vtt")), "Line A\nLine B\nLine C\n")
        with patch("downloader.find_tool", return_value="ffmpeg"), patch("downloader.subprocess.run", side_effect=subprocess.TimeoutExpired("ffmpeg", 60)):
            with self.assertRaisesRegex(ValueError, "timed out"):
                _transcript_text(Path("sample.vtt"))
