from faster_whisper import WhisperModel

from .models import WHISPER_DIR_NAME
from .paths import MODEL_DIR


def is_reliable(segment):
    """배경음악·효과음에서 지어낸 문장을 거른다."""
    if segment.no_speech_prob > 0.6 and segment.avg_logprob < -0.5:
        return False
    return segment.avg_logprob > -1.2 and segment.compression_ratio < 2.4


class Transcriber:
    def __init__(self, model_dir=MODEL_DIR / WHISPER_DIR_NAME):
        self._model = WhisperModel(
            str(model_dir), device="cpu", compute_type="int8", cpu_threads=4,
            local_files_only=True,
        )

    def transcribe(self, samples, language):
        segments, _ = self._model.transcribe(
            samples,
            language=language.key.split("-")[0],
            beam_size=1,
            temperature=0.0,
            condition_on_previous_text=False,
            without_timestamps=True,
        )
        return language.line_joiner.join(
            segment.text.strip() for segment in segments if is_reliable(segment)
        ).strip()
