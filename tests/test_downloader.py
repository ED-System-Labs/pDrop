from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from downloader import (DownloadOptions, DownloadQueue, _youtube_dl,
                        check_dependencies, parse_links, prepare_destination)
from settings import load_settings, save_settings


class QueueTests(unittest.TestCase):
    def execute(self, behavior, urls=None, stop=None, mode="video"):
        events, options = [], []

        class FakeYDL:
            def __init__(self, parameters, playlist):
                self.parameters = parameters
                options.append(parameters)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def download(self, links):
                return behavior(links[0], self.parameters)

        results = DownloadQueue(DownloadOptions(Path("output"), mode), events.append,
                                stop, FakeYDL).run(urls or ["https://test.invalid/a"])
        return results, events, options

    def test_bad_link_does_not_prevent_next_download(self):
        calls = []

        def behavior(url, params):
            calls.append(url)
            if url.endswith("bad"):
                raise RuntimeError("Unavailable video")
            return 0

        urls = ["https://test.invalid/bad", "https://test.invalid/good"]
        results, _, _ = self.execute(behavior, urls)
        self.assertEqual(calls, urls)
        self.assertEqual([r.status for r in results], ["Failed", "Completed"])
        self.assertIn("Unavailable", results[0].detail)

    def test_postprocess_failure_is_not_reported_as_success(self):
        def behavior(url, params):
            params["progress_hooks"][0]({"status": "finished", "info_dict": {"title": "Example"}})
            raise RuntimeError("FFmpeg conversion failed")

        results, events, _ = self.execute(behavior)
        self.assertEqual(results[0].status, "Failed")
        self.assertNotIn("Completed", [e.status for e in events])

    def test_nonzero_exit_and_logged_errors_are_failures(self):
        results, _, _ = self.execute(lambda url, params: 1)
        self.assertEqual(results[0].status, "Failed")

        def logged_error(url, params):
            params["logger"].error("Missing playlist entry")
            return 0

        results, _, _ = self.execute(logged_error)
        self.assertEqual(results[0].status, "Failed")

    def test_stop_finishes_current_and_does_not_start_next(self):
        stop = Event()
        calls = []

        def behavior(url, params):
            calls.append(url)
            stop.set()
            return 0

        results, _, _ = self.execute(behavior, ["https://test.invalid/a", "https://test.invalid/b"], stop)
        self.assertEqual(len(calls), 1)
        self.assertEqual([r.status for r in results], ["Completed", "Stopped"])

    def test_audio_mode_requests_mp3_postprocessing(self):
        _, _, options = self.execute(lambda url, params: 0, mode="mp3")
        self.assertEqual(options[0]["postprocessors"][0]["preferredcodec"], "mp3")
        self.assertFalse(options[0]["overwrites"])

    def test_unknown_progress_total_is_supported(self):
        def behavior(url, params):
            params["progress_hooks"][0]({"status": "downloading", "downloaded_bytes": 512})
            return 0

        _, events, _ = self.execute(behavior)
        progress = next(e for e in events if e.status == "Downloading")
        self.assertIsNone(progress.percent)

    def test_playlist_only_link_requires_opt_in(self):
        from yt_dlp.utils import DownloadError
        with _youtube_dl({"quiet": True}, False) as ydl:
            with self.assertRaisesRegex(DownloadError, "Enable"):
                ydl.process_ie_result({"_type": "playlist", "id": "x", "entries": []})
        with _youtube_dl({"quiet": True}, True) as ydl:
            result = ydl.process_ie_result({"_type": "playlist", "id": "x", "entries": [],
                                            "extractor": "test", "extractor_key": "Test",
                                            "webpage_url": "https://test.invalid/playlist"})
            self.assertEqual(result["_type"], "playlist")


class InputAndSettingsTests(unittest.TestCase):
    def test_multiline_urls_are_trimmed_and_deduplicated(self):
        self.assertEqual(parse_links(" https://example.com/a?x=1&y=2 \n\nhttps://example.com/b\nhttps://example.com/a?x=1&y=2"),
                         ["https://example.com/a?x=1&y=2", "https://example.com/b"])

    def test_invalid_input_reports_line(self):
        for value in ("file:///tmp/video", "hello", "https://example.com/a https://example.com/b", "http://[invalid", "https://example.com:wrong"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "Line 2"):
                parse_links("https://example.com/good\n" + value)
        with self.assertRaises(ValueError):
            parse_links(" \n ")

    def test_destination_and_settings_with_spaces_and_unicode(self):
        with TemporaryDirectory() as folder:
            destination = prepare_destination(Path(folder) / "downloads 100% café")
            self.assertTrue(destination.is_dir())
            path = Path(folder) / "preferences" / "settings.json"
            values = {"destination": str(destination), "mode": "mp3"}
            save_settings(values, path)
            self.assertEqual(load_settings(path), values)
            save_settings({"mode": "video"}, path)
            self.assertEqual(load_settings(path), {"mode": "video"})
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_bad_preferences_do_not_prevent_startup(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            self.assertEqual(load_settings(path), {})
            for contents in ("{broken", "[]", "null", "12"):
                path.write_text(contents, encoding="utf-8")
                self.assertEqual(load_settings(path), {})

    def test_missing_ffmpeg_is_actionable(self):
        with patch("downloader.find_tool", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "ffmpeg"):
                check_dependencies()


if __name__ == "__main__":
    unittest.main()
