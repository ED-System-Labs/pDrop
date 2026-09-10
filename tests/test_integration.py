"""Real yt-dlp/FFmpeg downloads of generated media over loopback; no public sites."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from downloader import DownloadOptions, DownloadQueue, prepare_destination


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is required")
class MediaIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.clip = cls.root / "sample.mp4"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                        "-i", "color=c=blue:s=160x90:r=10", "-f", "lavfi", "-i",
                        "sine=frequency=440:sample_rate=44100", "-t", "0.5", "-c:v", "mpeg4",
                        "-c:a", "aac", "-y", str(cls.clip)], check=True, capture_output=True)

        class Handler(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(cls.root)))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.addClassCleanup(cls.shutdown)
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def shutdown(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def test_actual_video_download_continues_after_http_failure(self):
        output = prepare_destination(self.root / "video 100% café")
        events = []
        urls = [self.base_url + "/missing.mp4", self.base_url + "/sample.mp4"]
        results = DownloadQueue(DownloadOptions(output), events.append).run(urls)
        self.assertEqual([r.status for r in results], ["Failed", "Completed"])
        downloaded = list(output.glob("*.mp4"))
        self.assertEqual(len(downloaded), 1)
        self.assertEqual(downloaded[0].read_bytes(), self.clip.read_bytes())
        # Running the same URL again keeps an existing completed file intact.
        before = downloaded[0].stat().st_mtime_ns
        again = DownloadQueue(DownloadOptions(output), events.append).run(urls[1:])
        self.assertEqual(again[0].status, "Completed")
        self.assertEqual(downloaded[0].stat().st_mtime_ns, before)

    def test_actual_mp3_conversion(self):
        output = prepare_destination(self.root / "mp3")
        results = DownloadQueue(DownloadOptions(output, "mp3"), lambda event: None).run([self.base_url + "/sample.mp4"])
        self.assertEqual(results[0].status, "Completed", results[0].detail)
        downloaded = list(output.glob("*.mp3"))
        self.assertEqual(len(downloaded), 1)
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(downloaded[0])],
                               capture_output=True, text=True, check=True)
        streams = json.loads(probe.stdout)["streams"]
        self.assertEqual(streams[0]["codec_name"], "mp3")
        self.assertEqual(len(streams), 1)

    def test_audio_conversion_preserves_existing_video_in_same_folder(self):
        output = prepare_destination(self.root / "shared")
        url = self.base_url + "/sample.mp4"
        video = DownloadQueue(DownloadOptions(output), lambda event: None).run([url])
        self.assertEqual(video[0].status, "Completed", video[0].detail)
        original = next(output.glob("*.mp4"))
        content = original.read_bytes()
        for mode in ("audio", "mp3"):
            result = DownloadQueue(DownloadOptions(output, mode), lambda event: None).run([url])
            self.assertEqual(result[0].status, "Completed", result[0].detail)
            self.assertEqual(original.read_bytes(), content)
        self.assertEqual(len(list(output.glob("*.m4a"))), 1)
        self.assertEqual(len(list(output.glob("*.mp3"))), 1)


if __name__ == "__main__":
    unittest.main()
