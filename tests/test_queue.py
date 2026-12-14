"""Exercise the pinned yt-dlp and FFmpeg offline; no external video site needed."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import Mock
import subprocess

from yt_dlp.extractor.common import InfoExtractor
from downloader import DownloadOptions, DownloadQueue, _youtube_dl
from pDrop import App
from settings import save_history, load_history


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class QueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=32x32",
                        "-f", "lavfi", "-i", "sine=frequency=440", "-t", "0.2",
                        "-c:v", "mpeg4", "-c:a", "aac", str(root / "clip.mp4")], check=True)
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=root))
        Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        media = f"http://127.0.0.1:{server.server_port}/clip.mp4"

        class SampleIE(InfoExtractor):
            _VALID_URL = r"fixture:(?P<id>\w+)"
            def _real_extract(self, url):
                name = self._match_id(url)
                track = lambda line: [{"ext": "vtt", "data": f"WEBVTT\n\n00:00:00.000 --> 00:00:00.100\n{line}\n"}]
                return {"id": name, "title": name, "formats": [{"url": media, "ext": "mp4", "vcodec": "mpeg4", "acodec": "aac"}],
                        "subtitles": {"en": track("Manual caption")} if name == "both" else {},
                        "automatic_captions": {"en": track("Automatic caption")} if name != "none" else {}}

        def factory(params, playlist):
            ydl = _youtube_dl(dict(params, allowed_extractors=["Sample"]), playlist)
            ydl.add_info_extractor(SampleIE())
            return ydl
        cls.factory = staticmethod(factory)

    def test_manual_auto_missing_and_independent_audio(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            jobs = [("fixture:both", "txt"), ("fixture:auto", "txt"), ("fixture:none", "txt"), ("fixture:none", "mp3"), ("fixture:both", "video")]
            events = []
            result = DownloadQueue(DownloadOptions(dest), events.append, factory=self.factory).run(jobs)
            self.assertEqual([r.status for r in result], ["Completed", "Completed", "Failed", "Completed", "Completed"], result)
            self.assertEqual(Path(result[0].files[0]).read_text().strip(), "Manual caption")
            self.assertEqual(Path(result[1].files[0]).read_text().strip(), "Automatic caption")
            self.assertIn("captions", result[2].detail)
            self.assertTrue(any(path.endswith(".mp3") for path in result[3].files))
            self.assertEqual(sorted(p.suffix for p in dest.iterdir()), [".mp3", ".mp4", ".txt", ".txt"])

    def test_stop_resume_keeps_format_and_history_survives_restart(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            stop = Event()
            def receive(event):
                if event.status == "Completed":
                    stop.set()
            jobs = [("fixture:both", "txt"), ("fixture:both", "mp3")]
            queue = DownloadQueue(DownloadOptions(dest), receive, stop, self.factory)
            result = queue.run(jobs)
            self.assertEqual([r.status for r in result], ["Completed", "Stopped"])
            app = Mock(busy=False, stopped_jobs=[jobs[1]])
            App._resume_remaining(app)
            remaining = app._start.call_args.args[0]
            self.assertEqual(remaining, [jobs[1]])
            stop.clear()
            self.assertEqual(queue.run(remaining)[0].status, "Completed")
            app.history = []
            App._history_add_attempts(app, jobs, dest)
            history = dest / "history.json"
            save_history(app.history, path=history)
            self.assertEqual([(e["url"], e["mode"]) for e in load_history(history)], jobs)
            save_history(app.history[1:], path=history)
            self.assertEqual([e["mode"] for e in load_history(history)], ["mp3"])
            save_history([], path=history)
            self.assertEqual(load_history(history), [])
