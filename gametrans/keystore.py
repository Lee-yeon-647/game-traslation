"""파파고 키를 Windows DPAPI로 암호화해 저장한다. 같은 Windows 계정에서만 풀린다."""

import ctypes
import json
from ctypes import wintypes

from .paths import DATA_DIR

KEY_PATH = DATA_DIR / "papago.bin"
_NO_UI = 0x1


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32")
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]


def _run(function, data):
    buffer = ctypes.create_string_buffer(data, len(data))
    source = _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    result = _Blob()
    if not function(ctypes.byref(source), None, None, None, None, _NO_UI, ctypes.byref(result)):
        raise OSError("DPAPI failed")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        _kernel32.LocalFree(result.data)


def save(client_id, client_secret, path=KEY_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    plain = json.dumps([client_id, client_secret]).encode("utf-8")
    partial = path.with_name(path.name + ".part")
    partial.write_bytes(_run(_crypt32.CryptProtectData, plain))
    partial.replace(path)


def load(path=KEY_PATH):
    """저장된 (Client ID, Client Secret). 없거나 풀 수 없으면 None."""
    try:
        client_id, client_secret = json.loads(_run(_crypt32.CryptUnprotectData, path.read_bytes()))
        return client_id, client_secret
    except (OSError, ValueError, TypeError):
        return None


def delete(path=KEY_PATH):
    path.unlink(missing_ok=True)
