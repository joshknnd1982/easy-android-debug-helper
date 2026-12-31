"""Where the program keeps things. Nothing here depends on one person's PC."""
import os
import sys
from pathlib import Path

from . import APP_ID
from .system import LINUX


def data_dir() -> Path:
    """Per-user folder for settings, logs and downloaded tools. EADH_DATA_DIR overrides it (used by the tests)."""
    base = os.environ.get("EADH_DATA_DIR")
    if base:
        path = Path(base)
    elif LINUX:
        from . import linux
        path = linux.data_dir()
    else:
        path = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / APP_ID
    path.mkdir(parents=True, exist_ok=True)
    return path


def sub_dir(name: str) -> Path:
    path = data_dir() / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def package_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "eadh"
    return Path(__file__).resolve().parent


def documents_dir() -> Path:
    """The user's real Documents folder (OneDrive may have moved it)."""
    if LINUX:
        from . import linux
        return linux.documents_dir()
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        docs = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(docs), 0, None, ctypes.byref(out)) == 0:
            path = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
            if path.is_dir():
                return path
    except (OSError, AttributeError, ValueError):
        pass
    return Path.home()
