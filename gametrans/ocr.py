from pathlib import Path

import onnxruntime
import rapidocr
from rapidocr import LangRec, OCRVersion, RapidOCR

from .errors import UserError
from .models import CYRILLIC_FILE
from .paths import MODEL_DIR


_BUNDLED = Path(rapidocr.__file__).parent / "models"
onnxruntime.disable_telemetry_events()


class OcrReader:
    def __init__(self, language):
        params = {
            "Global.log_level": "error",
            "Global.use_cls": False,
            # 기본값(min 736)은 가로로 긴 자막 영역을 크게 확대해 느려진다.
            "Det.limit_type": "max",
            "Det.limit_side_len": 1280,
            "EngineConfig.onnxruntime.intra_op_num_threads": 4,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        }
        # 경로를 지정하지 않으면 rapidocr가 검증 없이 다시 내려받을 수 있다.
        params["Det.model_path"] = str(_BUNDLED / "PP-OCRv6_det_small.onnx")
        params["Rec.model_path"] = str(_BUNDLED / "PP-OCRv6_rec_small.onnx")
        if language.needs_cyrillic_ocr:
            params["Rec.ocr_version"] = OCRVersion.PPOCRV5
            params["Rec.lang_type"] = LangRec.ESLAV
            params["Rec.model_path"] = str(MODEL_DIR / CYRILLIC_FILE.relative_path)
        if not all(Path(params[key]).is_file() for key in ("Det.model_path", "Rec.model_path")):
            raise UserError("글자 인식 파일이 없습니다. 프로그램을 다시 설치해 주세요.")
        self._engine = RapidOCR(params=params)
        self._joiner = language.line_joiner

    def read(self, image):
        texts = self._engine(image).txts
        return self._joiner.join(text.strip() for text in texts or () if text.strip())
