import hashlib
import io
import tempfile
import urllib.parse
from urllib.error import HTTPError, URLError
import unittest
from pathlib import Path

import numpy as np

from gametrans import geometry, keystore, settings
from gametrans.errors import TransientError
from gametrans.papago import PapagoTranslator
from gametrans.audio import to_speech_samples
from gametrans.segmenter import UtteranceSegmenter
from gametrans.capture import Region
from gametrans.errors import UserError
from gametrans.languages import LANGUAGES
from gametrans.models import DownloadCancelled, ModelFile, ensure_files
from gametrans.pipeline import ChangeDetector, ScreenSender, TextTranslation
from gametrans.translator import split_sentences


class CountingTranslator:
    def __init__(self):
        self.calls = 0

    def translate(self, text, language):
        self.calls += 1
        return "번역:" + text


def frame(value):
    image = np.zeros((40, 200, 3), dtype=np.uint8)
    image[:, :value] = 255
    return image


class GeometryTest(unittest.TestCase):
    def test_scaled_screen_left_of_primary(self):
        region = geometry.to_physical((-2880, 0), 1.5, (100, 200, 400, 60))
        self.assertEqual(region, Region(-2730, 300, 600, 90))
        self.assertEqual(geometry.to_logical((-2880, 0), 1.5, region), (-2780, 200, 400, 60))

    def test_subtitle_avoids_region(self):
        screen = (0, 0, 1920, 1080)
        self.assertEqual(geometry.place_subtitle((600, 100, 700, 100), screen, 80)[1:], (208, 700, False))
        self.assertEqual(geometry.place_subtitle((600, 950, 700, 100), screen, 80)[1], 862)
        self.assertTrue(geometry.place_subtitle((0, 0, 1920, 1080), screen, 80)[3])


class PipelineTest(unittest.TestCase):
    def test_waits_until_screen_settles_and_skips_unchanged(self):
        detector = ChangeDetector(settle=0.3, max_wait=5)
        self.assertFalse(detector.should_process(frame(10), 0.0))
        self.assertFalse(detector.should_process(frame(50), 0.2))
        self.assertTrue(detector.should_process(frame(50), 0.6))
        self.assertFalse(detector.should_process(frame(50), 0.8))

    def test_moving_screen_is_processed_after_max_wait(self):
        detector = ChangeDetector(settle=0.3, max_wait=1.0)
        results = [detector.should_process(frame(10 + step * 20), step * 0.2) for step in range(8)]
        self.assertTrue(any(results))

    def _run(self, frames):
        detector = ChangeDetector()
        return [image for step, image in enumerate(frames)
                if detector.should_process(image, 10 + step * 0.2)]

    def test_fade_in_ends_on_final_frame(self):
        blank = np.zeros((300, 1600, 3), dtype=np.uint8)
        frames = []
        for step in range(40):
            image = blank.copy()
            image[100:140, 200:900] = min(step, 10) * 20
            frames.append(image)
        self.assertGreaterEqual(int(self._run(frames)[-1].max()), 170)

    def test_typed_characters_are_all_read(self):
        frames = []
        for step in range(40):
            image = np.zeros((300, 1600, 3), dtype=np.uint8)
            image[100:130, 100:100 + min(step + 1, 20) * 20] = 255
            frames.append(image)
        self.assertEqual(int(self._run(frames)[-1][115, 495, 0]), 255)

    def test_short_text_in_large_region(self):
        blank = np.zeros((1080, 1920, 3), dtype=np.uint8)
        text = blank.copy()
        text[500:530, 900:990] = 255
        self.assertEqual(len(self._run([blank] * 5 + [text] * 5)), 2)

    def test_cjk_punctuation_splits_after_normalization(self):
        translator = CountingTranslator()
        translator.translate = lambda text, language: "|".join(split_sentences(text))
        translation = TextTranslation(translator, LANGUAGES["ja"])
        self.assertEqual(translation.update("元気？今日は…！行こう"), "元気？|今日は…！|行こう")
        self.assertEqual(split_sentences("“你好。”他说"), ["“你好。”", "他说"])
        self.assertEqual(split_sentences("「こんにちは。」"), ["「こんにちは。」"])
        self.assertEqual(split_sentences("Version 3.5 is out."), ["Version 3.5 is out."])

    def test_translates_only_new_text(self):
        translator = CountingTranslator()
        translation = TextTranslation(translator, LANGUAGES["en"])
        self.assertEqual(translation.update("Hello"), "번역:Hello")
        self.assertIsNone(translation.update("  Hello "))
        self.assertEqual(translation.update(""), "")
        self.assertEqual(translation.update("Hello"), "번역:Hello")
        self.assertEqual(translator.calls, 1)

    def test_splits_sentences(self):
        self.assertEqual(split_sentences("こんにちは。元気？"), ["こんにちは。", "元気？"])
        self.assertEqual(split_sentences("Go now. Run!"), ["Go now.", "Run!"])


def loud_parts(samples):
    """VAD 대역: 0이 아닌 구간 전체를 하나의 발화로 본다."""
    found = np.flatnonzero(samples)
    return [{"start": int(found[0]), "end": int(found[-1]) + 1}] if len(found) else []


def tone(seconds, level=0.5):
    return np.full(int(seconds * 16000), level, dtype=np.float32)


class AudioTest(unittest.TestCase):
    def test_converts_stereo_48k_to_mono_16k(self):
        pcm = np.full(4800 * 2, 16384, dtype=np.int16).tobytes()
        samples = to_speech_samples(pcm, 2, 48000)
        self.assertEqual(len(samples), 1600)
        self.assertAlmostEqual(float(samples[800]), 0.5, places=3)

    def test_emits_utterance_after_pause(self):
        segmenter = UtteranceSegmenter(loud_parts)
        self.assertEqual(segmenter.feed(tone(1.0)), [])
        utterances = segmenter.feed(tone(1.0, 0))
        self.assertEqual([len(part) for part in utterances], [16000])

    def test_cuts_at_short_pause_when_next_line_started(self):
        def two_lines(samples):
            edges = np.flatnonzero(np.diff(np.concatenate([[0], samples != 0, [0]])))
            return [{"start": int(a), "end": int(b)} for a, b in zip(edges[::2], edges[1::2])]

        segmenter = UtteranceSegmenter(two_lines)
        line = np.concatenate([tone(3.0), tone(0.5, 0), tone(1.0)])
        self.assertEqual([len(part) for part in segmenter.feed(line)], [48000])

    def test_splits_endless_speech(self):
        segmenter = UtteranceSegmenter(loud_parts, max_seconds=4)
        utterances = segmenter.feed(tone(10))
        self.assertEqual([len(part) for part in utterances], [64000, 64000])
        self.assertEqual([len(part) for part in segmenter.flush()], [32000])

    def test_silence_is_dropped(self):
        segmenter = UtteranceSegmenter(loud_parts)
        self.assertEqual(segmenter.feed(tone(30, 0)), [])
        self.assertEqual(segmenter.flush(), [])


class PapagoTest(unittest.TestCase):
    def test_sends_form_request_and_reads_result(self):
        sent = []

        def opener(request, timeout):
            sent.append(request)
            return io.BytesIO('{"message":{"result":{"translatedText":"안녕"}}}'.encode())

        translator = PapagoTranslator("my-id", "my-secret", opener)
        self.assertEqual(translator.translate("你好", LANGUAGES["zh-Hans"]), "안녕")
        form = dict(urllib.parse.parse_qsl(sent[0].data.decode()))
        self.assertEqual(form, {"source": "zh-CN", "target": "ko", "text": "你好"})
        self.assertEqual(sent[0].get_header("X-ncp-apigw-api-key"), "my-secret")

    def test_errors_are_korean_and_hide_keys(self):
        for failure, kind in ((HTTPError("u", 401, "m", {}, None), UserError),
                              (HTTPError("u", 429, "m", {}, None), TransientError),
                              (URLError("offline"), TransientError)):
            def opener(request, timeout, failure=failure):
                raise failure

            with self.assertRaises(kind) as caught:
                PapagoTranslator("my-id", "my-secret", opener).translate("a", LANGUAGES["en"])
            self.assertNotIn("my-secret", str(caught.exception))

    def test_failed_sentence_is_retried(self):
        translator = CountingTranslator()
        succeed = translator.translate

        def fail(text, language):
            translator.translate = succeed
            raise TransientError("x")

        translator.translate = fail
        translation = TextTranslation(translator, LANGUAGES["en"])
        with self.assertRaises(TransientError):
            translation.update("Hi")
        self.assertEqual(translation.update("Hi"), "번역:Hi")

    def test_still_screen_is_retried_after_error(self):
        translator = CountingTranslator()
        succeed = translator.translate

        def fail(text, language):
            translator.translate = succeed
            raise TransientError("x")

        translator.translate = fail
        sender = ScreenSender(TextTranslation(translator, LANGUAGES["en"]))
        sender.offer("Hi", 0.0)
        with self.assertRaises(TransientError):
            sender.poll(0.0)
        self.assertIsNone(sender.poll(1.0))
        self.assertEqual(sender.poll(2.0), "번역:Hi")
        self.assertFalse(sender.recovering)

    def test_paid_engine_waits_for_finished_sentence(self):
        translator = CountingTranslator()
        sender = ScreenSender(TextTranslation(translator, LANGUAGES["en"]), hold=2.2)
        for step, text in enumerate(("He", "Hello th", "Hello there.")):
            sender.offer(text, step * 2.0)
            self.assertIsNone(sender.poll(step * 2.0 + 0.5))
        self.assertEqual(sender.poll(6.3), "번역:Hello there.")
        self.assertEqual(translator.calls, 1)

    def test_keys_are_stored_encrypted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "papago.bin"
            self.assertIsNone(keystore.load(path))
            keystore.save("my-id", "my-secret", path)
            self.assertNotIn(b"my-secret", path.read_bytes())
            self.assertEqual(keystore.load(path), ("my-id", "my-secret"))
            keystore.delete(path)
            self.assertIsNone(keystore.load(path))


class StorageTest(unittest.TestCase):
    def test_broken_settings_fall_back_to_default(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(settings.load(path), settings.Settings())
            stored = settings.Settings("ru", Region(-10, 5, 100, 40))
            settings.save(stored, path)
            self.assertEqual(settings.load(path), stored)

    def test_rejects_download_with_wrong_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.bin"
            source.write_bytes(b"tampered")
            model_file = ModelFile(source.as_uri(), "m/model.bin", 8, "sha256", "0" * 64)
            with self.assertRaises(UserError):
                ensure_files((model_file,), root=Path(folder) / "root")
            self.assertEqual(list((Path(folder) / "root" / "m").iterdir()), [])

    def test_resumes_cancelled_download(self):
        payload = bytes(range(256)) * 12000
        requested_ranges = []

        class Response(io.BytesIO):
            def __init__(self, request, timeout):
                header = request.get_header("Range")
                requested_ranges.append(header)
                start = int(header[6:-1]) if header else 0
                super().__init__(payload[start:])
                self.status = 206 if header else 200

        model_file = ModelFile("https://example.invalid/m", "m.bin", len(payload), "sha256",
                               hashlib.sha256(payload).hexdigest())
        with tempfile.TemporaryDirectory() as folder:
            checks = iter([False, True])
            with self.assertRaises(DownloadCancelled):
                ensure_files((model_file,), root=folder, opener=Response,
                             cancelled=lambda: next(checks))
            ensure_files((model_file,), root=folder, opener=Response)
            self.assertEqual((Path(folder) / "m.bin").read_bytes(), payload)
            self.assertEqual(requested_ranges, [None, "bytes=1048576-"])


if __name__ == "__main__":
    unittest.main()
