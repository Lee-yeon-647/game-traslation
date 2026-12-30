import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter

_EXCLUDE_FROM_CAPTURE = 0x11
_WM_HOTKEY = 0x0312
_MOD_ALT_CONTROL_NOREPEAT = 0x0001 | 0x0002 | 0x4000

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
_user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
_user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]


def exclude_from_capture(window):
    return bool(_user32.SetWindowDisplayAffinity(int(window.winId()), _EXCLUDE_FROM_CAPTURE))


class Hotkeys(QAbstractNativeEventFilter):
    """Ctrl+Alt+글자 전역 단축키."""

    def __init__(self, application):
        super().__init__()
        self._actions = {}
        application.installNativeEventFilter(self)

    def register(self, letter, action):
        hotkey_id = len(self._actions) + 1
        if not _user32.RegisterHotKey(None, hotkey_id, _MOD_ALT_CONTROL_NOREPEAT, ord(letter)):
            return False
        self._actions[hotkey_id] = action
        return True

    def unregister_all(self):
        for hotkey_id in self._actions:
            _user32.UnregisterHotKey(None, hotkey_id)
        self._actions.clear()

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            native = wintypes.MSG.from_address(int(message))
            if native.message == _WM_HOTKEY and native.wParam in self._actions:
                self._actions[native.wParam]()
                return True, 0
        return False, 0
