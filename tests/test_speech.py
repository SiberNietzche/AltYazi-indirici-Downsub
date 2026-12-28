import hashlib
import io
import os
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from altyazi import speech, speech_files  # noqa: E402
from altyazi.engine import Engine, EngineError, Session  # noqa: E402
from altyazi.subtitles import Cue  # noqa: E402


def words(*items):
    return {"start": items[0][0], "end": items[-1][1], "text": "".join(w[2] for w in items), "words": [list(w) for w in items]}


class Response(io.BytesIO):
    def __init__(self, data, status=200):
        super().__init__(data)
        self.status = status


class CueTests(unittest.TestCase):
    def test_long_speech_is_split_into_readable_lines(self):
        cues = speech.build_cues([words(*[(i * 300, i * 300 + 300, f" sözcük{i}") for i in range(60)])])
        self.assertGreater(len(cues), 2)
        self.assertTrue(all(len(c.text) <= speech.MAX_CUE_CHARS and c.end - c.start <= speech.MAX_CUE_MS for c in cues))
        self.assertEqual(" ".join(c.text for c in cues), " ".join(f"sözcük{i}" for i in range(60)))
        self.assertTrue(all(a.end <= b.start for a, b in zip(cues, cues[1:])))

    def test_silence_starts_a_new_line(self):
        cues = speech.build_cues([words((0, 500, " bir"), (5000, 5500, " iki"))])
        self.assertEqual([(c.start, c.end, c.text) for c in cues], [(0, 500, "bir"), (5000, 5500, "iki")])

    def test_segments_without_words_and_empty_text(self):
        cues = speech.build_cues([{"start": 0, "end": 900, "text": " merhaba "}, {"start": 900, "end": 950, "text": " "}])
        self.assertEqual([c.text for c in cues], ["merhaba"])


class DownloadTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.data = b"x" * 1000
        self.entry = {"url": "https://example.invalid/f", "sha256": hashlib.sha256(self.data).hexdigest(), "size": 1000}

    def run_download(self, *responses, cancel=None):
        with mock.patch.object(speech, "urlopen", side_effect=list(responses)) as opened:
            speech._download(self.entry, self.folder / "f", lambda n: None, cancel or threading.Event())
        return opened

    def test_interrupted_download_resumes(self):
        with self.assertRaises(EngineError):
            self.run_download(Response(self.data[:400]))
        self.assertFalse((self.folder / "f").exists())
        opened = self.run_download(Response(self.data[400:], 206))
        self.assertEqual(opened.call_args[0][0].get_header("Range"), "bytes=400-")
        self.assertEqual((self.folder / "f").read_bytes(), self.data)

    def test_wrong_content_is_rejected_and_removed(self):
        with self.assertRaises(EngineError) as caught:
            self.run_download(Response(b"y" * 1000))
        self.assertEqual(caught.exception.params["detail"], "checksum")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_cancel_stops_the_download(self):
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(speech.Cancelled):
            self.run_download(Response(self.data), cancel=cancel)

    def test_archive_cannot_escape_the_folder(self):
        for name in ("../kotu.py", "/kotu.py", "C:/kotu.py"):
            path = self.folder / "a.whl"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr(name, "x")
            with self.assertRaises(EngineError):
                speech._unpack(path, self.folder / "out")


class FileListTests(unittest.TestCase):
    def test_every_file_is_pinned(self):
        entries = [e for group in (speech_files.PACKAGES, speech_files.MODELS, speech_files.ANDROID_MODELS) for files in group.values() for e in files]
        for entry in entries:
            self.assertRegex(entry["sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(entry["url"], r"^https://(files\.pythonhosted\.org|huggingface\.co)/")
        self.assertEqual({len(files) for files in speech_files.PACKAGES.values()}, {6})

    def test_unknown_system_is_unsupported(self):
        with mock.patch.object(speech.system, "PLATFORM", "android"):
            self.assertIsNone(speech.target())
            self.assertEqual(speech.SpeechManager(Engine()).status(), {"supported": False})


class FakeAndroidEngine:
    """SpeechEngine.java yerine geçer."""

    def __init__(self, result=b"tr\n0\t900\t merhaba\n", error=None, memory=8e9):
        self.result, self.error, self._memory, self.calls = result, error, memory, []

    def available(self):
        return True

    def memory(self):
        return self._memory

    def prepare(self):
        self.calls.append("prepare")

    def cancel(self):
        self.calls.append("cancel")

    def keepAlive(self, on):
        self.calls.append(f"keep {on}")

    def totalMillis(self):
        return 1000

    def doneMillis(self):
        return 900

    def transcribe(self, model, audio, language):
        if self.error:
            raise self.error
        return self.result


class AndroidTests(unittest.TestCase):
    def start(self, engine):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        (Path(folder.name) / "ggml.bin").write_bytes(b"x")
        for patch in (
            mock.patch.dict(os.environ, {"ALTYAZI_DATA_DIR": folder.name}),
            mock.patch.object(speech.system, "PLATFORM", "android"),
            mock.patch.object(speech, "_android_engine", return_value=engine),
            mock.patch.object(speech, "install_model", return_value=Path(folder.name)),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        source = Engine()
        source.download_audio = lambda *args: Path("ses.webm")
        source._sessions["s"] = Session("s", "https://example.com/v", {"title": "x"}, mock.Mock())
        manager = speech.SpeechManager(source)
        status = manager.start("s", "small", None)
        for _ in range(300):
            job = manager.status()["job"]
            if job["state"] != "running" and engine.calls[-1:] == ["keep False"]:
                return status, job
            time.sleep(0.01)
        self.fail("iş bitmedi")

    def test_transcribes_with_the_embedded_engine(self):
        engine = FakeAndroidEngine()
        status, job = self.start(engine)
        self.assertEqual((status["packages"], status["default"]), (0, "small"))
        self.assertEqual([m["id"] for m in status["models"]], ["base", "small"])
        self.assertEqual([t["key"] for t in job["result"]["tracks"]], ["speech:tr"])
        self.assertEqual(engine.calls, ["prepare", "keep True", "keep False"])

    def test_failure_releases_the_service(self):
        engine = FakeAndroidEngine(error=RuntimeError("x"), memory=2e9)
        status, job = self.start(engine)
        self.assertEqual(status["default"], "base")
        self.assertEqual(job["error"]["code"], "speech_failed")

    def test_output_with_broken_text_is_still_read(self):
        lang, segments = speech.parse_android("en\n0\t10\t a\tb\n".encode() + b"10\t20\t \xff\n\n")
        self.assertEqual(lang, "en")
        self.assertEqual([(s["start"], s["text"]) for s in segments], [(0, " a\tb"), (10, " \ufffd")])


class AudioDownloadTests(unittest.TestCase):
    def download(self, errors):
        calls = []

        class FakeYdl:
            def __init__(self, options):
                self.path = Path(options["outtmpl"]["default"].replace("%(ext)s", "webm"))

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download):
                calls.append(url)
                if len(calls) <= len(errors):
                    raise RuntimeError(errors[len(calls) - 1])
                self.path.write_bytes(b"ses")

        source = Engine()
        source._sessions["s"] = Session("s", "https://example.com/v", {"title": "x"}, mock.Mock())
        with tempfile.TemporaryDirectory() as folder, mock.patch("altyazi.engine.yt_dlp.YoutubeDL", FakeYdl), \
                mock.patch("altyazi.engine._AUDIO_DELAYS", (0, 0, None)):
            try:
                return source.download_audio("s", Path(folder), lambda *a: None, threading.Event()).name, len(calls)
            except EngineError as error:
                return error.code, len(calls)

    def test_forbidden_audio_is_requested_again(self):
        refused = "unable to download video data: HTTP Error 403: Forbidden"
        self.assertEqual(self.download([refused, refused]), ("ses.webm", 3))
        self.assertEqual(self.download([refused] * 3), ("source_error", 3))

    def test_other_errors_are_not_retried(self):
        self.assertEqual(self.download(["This video is DRM protected"]), ("drm", 1))


class OverlapTests(unittest.TestCase):
    def test_cues_with_the_same_start_do_not_overlap(self):
        rows = [(1000, 1000, "bir."), (1000, 1100, "iki."), (1100, 2000, "üç.")]
        cues = speech.build_cues([{"start": a, "end": b, "text": t} for a, b, t in rows])
        self.assertEqual([c.text for c in cues], ["bir.", "iki.", "üç."])
        for a, b in zip(cues, cues[1:]):
            self.assertLessEqual(a.end, b.start)
            self.assertLess(b.start, b.end)


class SoundMarkTests(unittest.TestCase):
    def test_sound_marks_are_dropped_but_speech_is_kept(self):
        rows = [" [MÜZİK ÇALIYOR]", " (alkış)", " ♪ ♪", " *müzik*", " [Ali] merhaba", " ♪ şarkı sözü ♪", " (gülerek) evet"]
        data = "tr\n" + "".join(f"{i}\t{i + 1}\t{row}\n" for i, row in enumerate(rows))
        _, segments = speech.parse_android(data.encode())
        self.assertEqual([s["text"].strip() for s in segments], ["[Ali] merhaba", "♪ şarkı sözü ♪", "(gülerek) evet"])


class ManagerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (
            mock.patch.dict(os.environ, {"ALTYAZI_DATA_DIR": folder.name}),
            mock.patch.object(speech, "target", return_value="windows-x86_64"),
            mock.patch.object(speech, "install_packages", return_value=Path("p")),
            mock.patch.object(speech, "install_model", return_value=Path("m")),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.engine = Engine()
        self.engine.download_audio = lambda *args: Path("ses.webm")
        self.info = {"title": "Deneme", "duration": 10}
        self.engine._sessions["s"] = Session("s", "https://example.com/v", self.info, mock.Mock())
        self.manager = speech.SpeechManager(self.engine)

    def wait(self):
        for _ in range(200):
            job = self.manager.status()["job"]
            if job["state"] != "running":
                return job
            time.sleep(0.01)
        self.fail("iş bitmedi")

    def test_result_becomes_a_downloadable_track(self):
        self.manager._transcribe = lambda *args: ("tr", [words((0, 500, " merhaba"))])
        self.manager.start("s", "small", None)
        job = self.wait()
        self.assertEqual(job["state"], "finished", job["error"])
        self.assertEqual([t["key"] for t in job["result"]["tracks"]], ["speech:tr"])
        data, ext, stem, google = self.engine.render("s", "speech:tr", "srt")
        self.assertIn("00:00:00,000 --> 00:00:00,500\nmerhaba", data.decode())
        self.assertEqual((ext, stem, google), ("srt", "Deneme.tr", False))

    def test_refresh_keeps_the_track(self):
        self.engine.add_speech("s", "tr", [Cue(0, 500, "merhaba")])
        self.engine._extract = lambda url: (mock.Mock(), dict(self.info))
        self.assertEqual([t["key"] for t in self.engine.refresh("s")["tracks"]], ["speech:tr"])

    def test_silence_and_failures_are_reported(self):
        self.manager._transcribe = lambda *args: ("tr", [])
        self.manager.start("s", "small", None)
        self.assertEqual(self.wait()["error"]["code"], "speech_empty")
        self.manager._transcribe = mock.Mock(side_effect=RuntimeError("x"))
        self.manager.start("s", "small", None)
        self.assertEqual(self.wait()["error"]["code"], "speech_failed")

    def test_one_job_at_a_time_and_cancel(self):
        def slow(*args):
            args[-1].wait(5)
            raise speech.Cancelled

        self.manager._transcribe = slow
        self.manager.start("s", "small", "tr")
        with self.assertRaises(EngineError) as caught:
            self.manager.start("s", "small", None)
        self.assertEqual(caught.exception.code, "speech_busy")
        with self.assertRaises(EngineError):
            self.manager.delete()
        self.manager.cancel()
        self.assertEqual(self.wait()["state"], "cancelled")

    def test_unsuitable_requests_are_refused(self):
        for change, code in (({"is_live": True}, "speech_live"), ({"duration": 5 * 3600}, "speech_too_long"),
                             ({"_type": "playlist"}, "invalid_request")):
            with mock.patch.dict(self.info, change), self.assertRaises(EngineError) as caught:
                self.manager.start("s", "small", None)
            self.assertEqual(caught.exception.code, code)
        for model, language in (("huge", None), ("small", "ku")):
            with self.assertRaises(EngineError):
                self.manager.start("s", model, language)


if __name__ == "__main__":
    unittest.main()
