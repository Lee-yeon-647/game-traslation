import queue

import numpy as np
import pyaudiowpatch

from .errors import UserError

SAMPLE_RATE = 16000
_BLOCK_SECONDS = 0.1
_MAX_QUEUED_BLOCKS = 200


def to_speech_samples(pcm, channels, rate):
    """16비트 PCM을 16kHz 모노 float32로 바꾼다."""
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    mono = samples.reshape(-1, channels).mean(axis=1)
    if rate == SAMPLE_RATE:
        return mono
    # 낮추기 전에 평균을 내 높은 주파수가 접혀 들어오는 것을 줄인다.
    window = int(rate // SAMPLE_RATE)
    if window > 1:
        mono = np.convolve(mono, np.ones(window, dtype=np.float32) / window, mode="same")
    length = int(len(mono) * SAMPLE_RATE / rate)
    positions = np.arange(length) * (rate / SAMPLE_RATE)
    return np.interp(positions, np.arange(len(mono)), mono).astype(np.float32)


class LoopbackCapture:
    """기본 스피커로 나가는 소리를 듣는다. 소리가 없으면 데이터가 오지 않는다."""

    def __init__(self):
        self._blocks = queue.Queue(maxsize=_MAX_QUEUED_BLOCKS)
        self._audio = pyaudiowpatch.PyAudio()
        try:
            device = self._audio.get_default_wasapi_loopback()
            self._channels = device["maxInputChannels"]
            self._rate = int(device["defaultSampleRate"])
            self._stream = self._audio.open(
                format=pyaudiowpatch.paInt16,
                channels=self._channels,
                rate=self._rate,
                input=True,
                input_device_index=device["index"],
                frames_per_buffer=int(self._rate * _BLOCK_SECONDS),
                stream_callback=self._receive,
            )
        except (OSError, LookupError) as error:
            self._audio.terminate()
            raise UserError("스피커 소리를 가져올 수 없습니다. 출력 장치를 확인해 주세요.") from error

    def _receive(self, pcm, frame_count, time_info, status):
        # 번역이 밀리면 오래된 소리를 버린다.
        if self._blocks.full():
            try:
                self._blocks.get_nowait()
            except queue.Empty:
                pass
        self._blocks.put_nowait(pcm)
        return None, pyaudiowpatch.paContinue

    def read(self, timeout):
        """쌓인 소리를 모두 돌려준다. timeout 동안 아무것도 없으면 None."""
        try:
            blocks = [self._blocks.get(timeout=timeout)]
        except queue.Empty:
            return None
        while not self._blocks.empty():
            blocks.append(self._blocks.get_nowait())
        return to_speech_samples(b"".join(blocks), self._channels, self._rate)

    def close(self):
        # 장치가 빠진 스트림은 정지에서 예외가 날 수 있다.
        try:
            self._stream.stop_stream()
            self._stream.close()
        except OSError:
            pass
        finally:
            self._audio.terminate()
