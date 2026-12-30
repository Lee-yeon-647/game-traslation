import hashlib
import shutil
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .errors import UserError
from .paths import MODEL_DIR

_NLLB_URL = (
    "https://huggingface.co/JustFrederik/nllb-200-distilled-600M-ct2-int8/"
    "resolve/302d78f00e6fdb50a1064059df7c392b735e9d05/"
)
NLLB_DIR_NAME = "nllb-200-600m-int8"


@dataclass(frozen=True)
class ModelFile:
    url: str
    relative_path: str
    size: int
    algorithm: str
    digest: str


def _nllb(name, size, algorithm, digest):
    return ModelFile(_NLLB_URL + name, f"{NLLB_DIR_NAME}/{name}", size, algorithm, digest)


NLLB_FILES = (
    _nllb("config.json", 159, "sha256",
          "0c2f6fa2057c7264d052fb4a62ba3476eeae70487acddfa8e779a53a00cbf44c"),
    _nllb("shared_vocabulary.txt", 2568098, "sha256",
          "a132a83330f45514c2476eb81d1d69b3c41762264d16ce0a7ea982e5d6c728e5"),
    _nllb("sentencepiece.bpe.model", 4852054, "sha256",
          "14bb8dfb35c0ffdea7bc01e56cea38b9e3d5efcdcb9c251d6b40538e1aab555a"),
    _nllb("model.bin", 622595991, "sha256",
          "ed1beaf75134de7505315a5223162f56acff397eff6b50638a500d3936fe707b"),
)

_WHISPER_URL = (
    "https://huggingface.co/Systran/faster-whisper-small/"
    "resolve/536b0662742c02347bc0e980a01041f333bce120/"
)
WHISPER_DIR_NAME = "whisper-small"


def _whisper(name, size, algorithm, digest):
    return ModelFile(_WHISPER_URL + name, f"{WHISPER_DIR_NAME}/{name}", size, algorithm, digest)


SPEECH_FILES = (
    _whisper("config.json", 2370, "git-sha1", "e5047537059bd8f182d9ca64c470201585015187"),
    _whisper("tokenizer.json", 2203239, "git-sha1", "7818adb6de9fa3064d3ff81226fdd675be1f6344"),
    _whisper("vocabulary.txt", 459861, "git-sha1", "c9074644d9d1205686f16d411564729461324b75"),
    _whisper("model.bin", 483546902, "sha256",
             "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
)

CYRILLIC_FILE = ModelFile(
    "https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/"
    "onnx/PP-OCRv5/rec/eslav_PP-OCRv5_rec_mobile.onnx",
    "ocr/eslav_PP-OCRv5_rec_mobile.onnx",
    7911802,
    "sha256",
    "08705d6721849b1347d26187f15a5e362c431963a2a62bfff4feac578c489aab",
)


_verified = set()


class DownloadCancelled(Exception):
    pass


def file_digest(path, algorithm):
    # git-sha1은 Hugging Face가 작은 파일에 제공하는 blob 해시다.
    if algorithm == "git-sha1":
        hasher = hashlib.sha1(f"blob {path.stat().st_size}\0".encode())
    else:
        hasher = hashlib.new(algorithm)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _is_ready(model_file, target):
    if not target.is_file() or target.stat().st_size != model_file.size:
        return False
    # 해시 확인은 실행당 한 번만 한다.
    key = (str(target), model_file.digest)
    if key not in _verified:
        if file_digest(target, model_file.algorithm) != model_file.digest:
            return False
        _verified.add(key)
    return True


def _download(model_file, target, opener, on_bytes, cancelled):
    """끊긴 .part는 남겨 두고 다음에 이어받는다. 무결성은 마지막 해시로 확인한다."""
    partial = target.with_name(target.name + ".part")
    offset = partial.stat().st_size if partial.is_file() else 0
    if offset >= model_file.size:
        offset = 0
    headers = {"User-Agent": "game-translation"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    request = urllib.request.Request(model_file.url, headers=headers)
    with opener(request, timeout=60) as response:
        if offset and getattr(response, "status", None) != 206:
            offset = 0
        received = offset
        on_bytes(offset)
        with partial.open("ab" if offset else "wb") as handle:
            while chunk := response.read(1 << 20):
                if cancelled():
                    raise DownloadCancelled()
                received += len(chunk)
                if received > model_file.size:
                    break
                handle.write(chunk)
                on_bytes(len(chunk))
    if received < model_file.size:
        raise ConnectionError("download interrupted")
    if received > model_file.size or file_digest(partial, model_file.algorithm) != model_file.digest:
        partial.unlink()
        raise UserError(f"내려받은 파일 검증에 실패했습니다: {target.name}")
    partial.replace(target)


def ensure_files(files, root=MODEL_DIR, report=None, cancelled=lambda: False,
                 opener=urllib.request.urlopen):
    """없거나 손상된 모델 파일만 내려받고, 해시가 맞는 파일만 최종 경로에 둔다."""
    root = Path(root)
    missing = [
        model_file for model_file in files
        if not _is_ready(model_file, root / model_file.relative_path)
    ]
    if not missing:
        return
    root.mkdir(parents=True, exist_ok=True)
    total_bytes = sum(model_file.size for model_file in missing)
    if shutil.disk_usage(root).free < total_bytes + 200_000_000:
        raise UserError("디스크 여유 공간이 부족합니다.")

    done_bytes = 0

    def on_bytes(count):
        nonlocal done_bytes
        done_bytes += count
        if report:
            report(f"모델 내려받는 중 {done_bytes * 100 // total_bytes}%")

    for model_file in missing:
        target = root / model_file.relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        _download(model_file, target, opener, on_bytes, cancelled)


if __name__ == "__main__":
    last_message = [""]

    def _print(message):
        if message != last_message[0] and message.endswith("0%"):
            sys.stdout.buffer.write((message + "\n").encode("utf-8"))
            sys.stdout.flush()
        last_message[0] = message

    ensure_files((*NLLB_FILES, CYRILLIC_FILE, *SPEECH_FILES), report=_print)
    sys.stdout.buffer.write(f"done: {MODEL_DIR}\n".encode("utf-8"))
