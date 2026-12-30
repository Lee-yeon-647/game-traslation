import numpy as np

from .audio import SAMPLE_RATE


def silero_speech(samples):
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    options = VadOptions(min_silence_duration_ms=500, speech_pad_ms=200)
    return get_speech_timestamps(samples, options)


class UtteranceSegmenter:
    """소리를 모아 말이 끊기는 곳에서 한 덩어리씩 내보낸다."""

    def __init__(self, find_speech=silero_speech, end_silence=0.6, max_seconds=8.0,
                 check_every=0.4):
        self._find_speech = find_speech
        self._end_silence = int(end_silence * SAMPLE_RATE)
        self._max_samples = int(max_seconds * SAMPLE_RATE)
        self._check_every = int(check_every * SAMPLE_RATE)
        self._buffer = np.zeros(0, dtype=np.float32)
        self._unchecked = 0

    def feed(self, samples):
        """끝난 발화 목록을 돌려준다."""
        self._buffer = np.concatenate([self._buffer, samples])
        self._unchecked += len(samples)
        if self._unchecked < self._check_every:
            return []
        self._unchecked = 0

        utterances = []
        # 밀린 소리가 한꺼번에 들어와도 한 덩어리가 너무 길어지지 않게 잘라 본다.
        while len(self._buffer):
            window = self._buffer[: self._max_samples]
            speech = self._find_speech(window)
            full = len(self._buffer) >= self._max_samples
            if not speech:
                self._buffer = self._buffer[len(window):] if full else self._buffer[-SAMPLE_RATE // 2:]
                if not full:
                    break
                continue
            start, end = speech[0]["start"], speech[-1]["end"]
            if len(speech) > 1:
                # 쉼 뒤에 다음 말이 이미 시작됐으면 앞부분을 먼저 내보낸다.
                cut = end = speech[-2]["end"]
            elif len(window) - end >= self._end_silence:
                cut = end
            elif full:
                cut = len(window)
            else:
                break
            utterances.append(self._buffer[start:cut])
            self._buffer = self._buffer[cut:]
        return utterances

    def flush(self):
        """소리가 끊겼을 때 남은 말을 내보낸다."""
        speech = self._find_speech(self._buffer) if len(self._buffer) else []
        utterances = [self._buffer[speech[0]["start"]: speech[-1]["end"]]] if speech else []
        self._buffer = np.zeros(0, dtype=np.float32)
        self._unchecked = 0
        return utterances
