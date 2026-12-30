import threading
import time
import unicodedata
from collections import OrderedDict

import numpy as np

from .audio import LoopbackCapture
from .capture import ScreenCapture
from .errors import TransientError, UserError, describe_error
from .segmenter import UtteranceSegmenter

CAPTURE_INTERVAL = 0.2
MAX_TEXT_LENGTH = 600
BLACK_FRAMES_BEFORE_WARNING = 25
SILENT_READS_BEFORE_REOPEN = 7


def _running_status(label, translator):
    sent = getattr(translator, "sent_characters", None)
    return label if sent is None else f"{label} · 파파고로 보낸 글자 {sent:,}자"


class ChangeDetector:
    """마지막으로 읽은 화면과 달라졌으면, 잠깐 멈췄을 때 True.

    계속 움직이면 max_wait마다, 기준에 못 미치는 느린 변화(페이드인 등)는 refresh마다 읽는다.
    """

    def __init__(self, settle=0.35, max_wait=2.0, refresh=3.0, pixel_delta=30, min_pixels=20):
        self._settle = settle
        self._max_wait = max_wait
        self._refresh = refresh
        self._pixel_delta = pixel_delta
        self._min_pixels = min_pixels
        self._previous = None
        self._processed = None
        self._processed_at = 0.0
        self._pending_since = None
        self._changed_at = 0.0

    def _differs(self, first, second):
        # 면적 비율로 판단하면 큰 영역의 짧은 문구를 놓친다.
        if first is None or first.shape != second.shape:
            return True
        return np.count_nonzero(np.abs(first - second) > self._pixel_delta) >= self._min_pixels

    def should_process(self, image, now):
        thumbnail = image[::2, ::2].mean(axis=2).astype(np.int16)
        if self._differs(self._previous, thumbnail):
            self._changed_at = now
        self._previous = thumbnail
        if self._differs(self._processed, thumbnail):
            if self._pending_since is None:
                self._pending_since = now
        else:
            self._pending_since = None

        if self._pending_since is not None:
            settled = now - self._changed_at >= self._settle
            if not settled and now - self._pending_since < self._max_wait:
                return False
        elif now - self._processed_at < self._refresh or np.array_equal(self._processed, thumbnail):
            return False
        self._pending_since = None
        self._processed = thumbnail
        self._processed_at = now
        return True


class TextTranslation:
    """OCR 문장이 달라졌을 때만 번역하고 결과를 캐시한다."""

    def __init__(self, translator, language, cache_size=256):
        self._translator = translator
        self._language = language
        self._cache = OrderedDict()
        self._cache_size = cache_size
        self._last_text = None

    def forget_last(self):
        self._last_text = None

    def update(self, text):
        """자막을 바꿔야 하면 새 자막(빈 문자열은 지움), 그대로면 None."""
        # 비교와 캐시에만 NFKC를 쓴다. 번역에는 문장 부호가 살아 있는 원문을 넘긴다.
        source = " ".join(text.split())[:MAX_TEXT_LENGTH]
        normalized = unicodedata.normalize("NFKC", source)
        if normalized == self._last_text:
            return None
        if not normalized:
            self._last_text = normalized
            return ""
        if normalized not in self._cache:
            self._cache[normalized] = self._translator.translate(source, self._language)
            if len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        self._cache.move_to_end(normalized)
        self._last_text = normalized
        return self._cache[normalized]


class ScreenSender:
    """읽은 문장을 번역기에 보낼 때를 정한다. 일시 오류는 간격을 늘려 다시 보낸다.

    hold는 유료 엔진용이다. 문장이 그동안 바뀌지 않아야 보내며, 계속 바뀌어도 max_hold 뒤에는 보낸다.
    """

    def __init__(self, translation, hold=0.0, max_hold=8.0, first_retry=2.0, max_retry=60.0):
        self._translation = translation
        self._hold = hold
        self._max_hold = max_hold
        self._first_retry = first_retry
        self._max_retry = max_retry
        self._text = None
        self._send_at = 0.0
        self._waiting_since = None
        self._retry_at = 0.0
        self._delay = 0.0

    def offer(self, text, now):
        if text == self._text:
            return
        if self._waiting_since is None:
            self._waiting_since = now
        self._text = text
        hold = self._hold if text else 0.0
        self._send_at = min(now + hold, self._waiting_since + self._max_hold)

    @property
    def recovering(self):
        return self._delay > 0

    def poll(self, now):
        """바꿀 자막 또는 None. 실패하면 TransientError를 그대로 올린다."""
        if self._text is None or now < max(self._send_at, self._retry_at):
            return None
        try:
            subtitle = self._translation.update(self._text)
        except TransientError:
            self._delay = min(self._delay * 2 or self._first_retry, self._max_retry)
            self._retry_at = now + self._delay
            # 자막을 지우므로, 직전에 성공한 문장이 다시 보이면 또 표시해야 한다.
            self._translation.forget_last()
            raise
        self._text = None
        self._waiting_since = None
        self._delay = 0.0
        return subtitle


class Worker(threading.Thread):
    """prepare()로 엔진을 만든 뒤 영역을 감시한다. 콜백은 이 스레드에서 호출된다."""

    def __init__(self, region, language, prepare, on_status, on_subtitle, on_error, hold=0.0):
        super().__init__(daemon=True)
        self._hold = hold
        self._region = region
        self._language = language
        self._prepare = prepare
        self._on_status = on_status
        self._on_subtitle = on_subtitle
        self._on_error = on_error
        self._stopped = threading.Event()

    def stop(self):
        self._stopped.set()

    def run(self):
        capture = None
        try:
            reader, translator = self._prepare(self._language, self._on_status, self._stopped.is_set)
            capture = ScreenCapture()
            if not capture.fits_screen(self._region):
                raise UserError("저장된 영역이 화면 밖입니다. 영역을 다시 선택해 주세요.")
            detector = ChangeDetector()
            sender = ScreenSender(TextTranslation(translator, self._language), self._hold)
            self._on_status(_running_status("번역 중", translator))
            black_frames = 0
            while not self._stopped.is_set():
                image = capture.grab(self._region)
                is_black = image.max() < 8
                if not is_black and black_frames >= BLACK_FRAMES_BEFORE_WARNING:
                    self._on_status("번역 중")
                black_frames = black_frames + 1 if is_black else 0
                if black_frames == BLACK_FRAMES_BEFORE_WARNING:
                    self._on_status("화면이 검게 보입니다. 게임을 '테두리 없는 창 모드'로 바꿔 주세요.")
                if detector.should_process(image, time.monotonic()):
                    sender.offer(reader.read(image), time.monotonic())
                recovering = sender.recovering
                try:
                    subtitle = sender.poll(time.monotonic())
                except TransientError as error:
                    # 이전 문장의 번역이 새 문장의 것처럼 남지 않게 지운다.
                    self._on_subtitle("")
                    self._on_status(str(error))
                else:
                    # 자막 표시 안내가 덮이지 않게 상태를 먼저 보낸다.
                    if recovering and not sender.recovering or subtitle:
                        self._on_status(_running_status("번역 중", translator))
                    if subtitle is not None and not self._stopped.is_set():
                        self._on_subtitle(subtitle)
                self._stopped.wait(CAPTURE_INTERVAL)
        except Exception as error:
            if not self._stopped.is_set():
                self._on_error(describe_error(error))
        finally:
            if capture:
                capture.close()


class AudioWorker(threading.Thread):
    """스피커 소리에서 발화를 잘라 번역한다. 콜백은 이 스레드에서 호출된다."""

    def __init__(self, language, prepare, on_status, on_subtitle, on_error,
                 open_capture=LoopbackCapture):
        super().__init__(daemon=True)
        self._language = language
        self._prepare = prepare
        self._on_status = on_status
        self._on_subtitle = on_subtitle
        self._on_error = on_error
        self._open_capture = open_capture
        self._stopped = threading.Event()

    def stop(self):
        self._stopped.set()

    def run(self):
        capture = None
        try:
            transcriber, translator = self._prepare(
                self._language, self._on_status, self._stopped.is_set
            )
            segmenter = UtteranceSegmenter()
            capture = self._open_capture()
            translation = TextTranslation(translator, self._language)
            self._on_status("듣는 중")
            silent_reads = 0
            while not self._stopped.is_set():
                if capture is None:
                    try:
                        capture = self._open_capture()
                        self._on_status("듣는 중")
                    except UserError as error:
                        self._on_status(str(error))
                        self._stopped.wait(2.0)
                        continue
                samples = capture.read(timeout=0.7)
                silent_reads = silent_reads + 1 if samples is None else 0
                utterances = segmenter.flush() if samples is None else segmenter.feed(samples)
                for utterance in utterances:
                    if self._stopped.is_set():
                        break
                    text = transcriber.transcribe(utterance, self._language)
                    # 같은 대사가 다시 들리면 다시 보여준다.
                    translation.forget_last()
                    try:
                        subtitle = translation.update(text)
                    except TransientError as error:
                        self._on_status(str(error))
                        continue
                    if subtitle and not self._stopped.is_set():
                        self._on_status(_running_status("듣는 중", translator))
                        self._on_subtitle(subtitle)
                # 조용할 때 다시 열어, 바뀌거나 빠진 출력 장치를 따라간다.
                if silent_reads >= SILENT_READS_BEFORE_REOPEN:
                    silent_reads = 0
                    capture.close()
                    capture = None
        except Exception as error:
            if not self._stopped.is_set():
                self._on_error(describe_error(error))
        finally:
            if capture:
                capture.close()
