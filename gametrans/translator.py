import re
from pathlib import Path
from typing import Protocol

import ctranslate2
import sentencepiece

from .languages import TARGET_CODE
from .models import NLLB_DIR_NAME
from .paths import MODEL_DIR

_CLOSERS = "」』”\"’')）】\\]"
_SENTENCE = re.compile(
    rf".+?(?:(?:[。！？!?…]+|\.+(?=\s|$|[^\x00-\x7f]|[{_CLOSERS}]))[{_CLOSERS}]*|$)", re.S
)
_MAX_SENTENCE_LENGTH = 200


class Translator(Protocol):
    def translate(self, text, language) -> str: ...


def split_sentences(text):
    return [
        sentence[start:start + _MAX_SENTENCE_LENGTH]
        for match in _SENTENCE.findall(text)
        if (sentence := match.strip())
        for start in range(0, len(sentence), _MAX_SENTENCE_LENGTH)
    ]


class NllbTranslator:
    def __init__(self, model_dir=MODEL_DIR / NLLB_DIR_NAME):
        model_dir = Path(model_dir)
        # 경로 대신 bytes로 읽어 한글 사용자 폴더에서도 열리게 한다.
        self._tokenizer = sentencepiece.SentencePieceProcessor(
            model_proto=(model_dir / "sentencepiece.bpe.model").read_bytes()
        )
        self._engine = ctranslate2.Translator(
            str(model_dir), device="cpu", compute_type="int8", inter_threads=1, intra_threads=4
        )

    def translate(self, text, language):
        sentences = split_sentences(text)
        if not sentences:
            return ""
        sources = [
            [language.nllb_code, *self._tokenizer.encode(sentence, out_type=str), "</s>"]
            for sentence in sentences
        ]
        translations = self._engine.translate_batch(
            sources,
            target_prefix=[[TARGET_CODE]] * len(sources),
            beam_size=2,
            max_input_length=400,
            max_decoding_length=200,
            no_repeat_ngram_size=4,
        )
        return " ".join(
            self._tokenizer.decode(translation.hypotheses[0][1:]) for translation in translations
        )
