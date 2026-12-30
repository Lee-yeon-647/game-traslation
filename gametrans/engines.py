import threading

from . import keystore
from .errors import UserError

from .models import CYRILLIC_FILE, NLLB_FILES, SPEECH_FILES, ensure_files
from .ocr import OcrReader
from .papago import PapagoTranslator
from .speech import Transcriber
from .translator import NllbTranslator


class Engines:
    """화면과 소리 번역이 번역 모델을 함께 쓰며, 각 모델은 한 번만 로드한다."""

    def __init__(self):
        # 음성 모델을 내려받는 동안 화면 번역이 기다리지 않게 잠금을 나눈다.
        self._translator_lock = threading.Lock()
        self._reader_lock = threading.Lock()
        self._transcriber_lock = threading.Lock()
        self._translator = None
        self._transcriber = None
        self._readers = {}

    def _get_translator(self, report, cancelled, engine):
        if engine == "papago":
            keys = keystore.load()
            if not keys:
                raise UserError("파파고 키를 먼저 저장해 주세요.")
            return PapagoTranslator(*keys)
        with self._translator_lock:
            ensure_files(NLLB_FILES, report=report, cancelled=cancelled)
            if self._translator is None:
                report("모델 불러오는 중")
                self._translator = NllbTranslator()
            return self._translator

    def prepare(self, language, report, cancelled, engine="nllb"):
        report("준비 중")
        translator = self._get_translator(report, cancelled, engine)
        with self._reader_lock:
            if language.needs_cyrillic_ocr:
                ensure_files((CYRILLIC_FILE,), report=report, cancelled=cancelled)
            if language.key not in self._readers:
                report("모델 불러오는 중")
                self._readers[language.key] = OcrReader(language)
            return self._readers[language.key], translator

    def prepare_audio(self, language, report, cancelled, engine="nllb"):
        report("준비 중")
        translator = self._get_translator(report, cancelled, engine)
        with self._transcriber_lock:
            ensure_files(SPEECH_FILES, report=report, cancelled=cancelled)
            if self._transcriber is None:
                report("모델 불러오는 중")
                self._transcriber = Transcriber()
            return self._transcriber, translator
