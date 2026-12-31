"""Short spoken messages through the user's own screen reader.

NVDA is reached through NV Access's controller client, JAWS through its COM object, and Narrator and others through
a Windows UI Automation notification. On Linux, Linda and Orca get the message over the desktop's message bus, and others
through an accessibility notification. The program has no voice of its own: with no screen reader it stays silent.
"""
import ctypes
import os
import sys

from . import linux, log, paths
from .system import LINUX

enabled = True
_nvda = None
_jaws = None
_jaws_tried = False
spoken = []            # the last messages, for the tests and the problem report


def processor() -> str:
    """The kind of program this is: x86, x64 or arm64. A DLL must be of the same kind."""
    return "arm64" if "ARM64" in sys.version else "x64" if sys.maxsize > 2**32 else "x86"


def _load_nvda():
    global _nvda
    if _nvda is None:
        try:
            _nvda = ctypes.windll.LoadLibrary(str(paths.package_dir() / "assets" / "nvda" / processor() / "nvdaControllerClient.dll"))
        except OSError:
            log.error("NVDA controller client could not be loaded")
            _nvda = False
    return _nvda


def _process_window(class_name: str) -> bool:
    return bool(ctypes.windll.user32.FindWindowW(class_name, None))


def _speak_nvda(text: str, interrupt: bool) -> bool:
    dll = _load_nvda()
    if not dll or dll.nvdaController_testIfRunning() != 0:
        return False
    if interrupt:
        dll.nvdaController_cancelSpeech()
    return dll.nvdaController_speakText(ctypes.c_wchar_p(text)) == 0


def _speak_jaws(text: str, interrupt: bool) -> bool:
    global _jaws, _jaws_tried
    if not _process_window("JFWUI2"):
        _jaws, _jaws_tried = None, False
        return False
    if _jaws is None and not _jaws_tried:
        _jaws_tried = True
        try:
            import comtypes.client
            _jaws = comtypes.client.CreateObject("FreedomSci.JawsApi", dynamic=True)
        except (OSError, ImportError):
            log.error("JAWS is running but its interface did not start")
    if _jaws is None:
        return False
    try:
        return bool(_jaws.SayString(text, interrupt))
    except OSError:
        _jaws = None
        return False


def _notify(hwnd: int, text: str, interrupt: bool) -> bool:
    """UI Automation notification: Narrator and other screen readers speak it. Windows 10 1709 and later."""
    if not hwnd:
        return False
    try:
        core, ole = ctypes.windll.uiautomationcore, ctypes.windll.oleaut32
        ole.SysAllocString.restype = ctypes.c_void_p
        ole.SysAllocString.argtypes = [ctypes.c_wchar_p]
        ole.SysFreeString.argtypes = [ctypes.c_void_p]
        core.UiaHostProviderFromHwnd.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        core.UiaRaiseNotificationEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
        provider = ctypes.c_void_p()
        if core.UiaHostProviderFromHwnd(hwnd, ctypes.byref(provider)) != 0 or not provider.value:
            return False
        message, activity = ole.SysAllocString(text), ole.SysAllocString("eadh.status")
        try:
            # 4 = "other" notification; 0 = important, all of them; 1 = important, only the most recent
            return core.UiaRaiseNotificationEvent(provider, 4, 1 if interrupt else 0, message, activity) == 0
        finally:
            ole.SysFreeString(message)
            ole.SysFreeString(activity)
            vtable = ctypes.cast(ctypes.cast(provider, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])(provider)      # Release
    except (OSError, AttributeError):
        return False


def com_works() -> bool:
    """The road to JAWS, tried with an object that every Windows has."""
    try:
        import comtypes.client
        box = comtypes.client.CreateObject("Scripting.Dictionary", dynamic=True)
        box.Add("word", True)
        return bool(box.Exists("word"))
    except (OSError, ImportError, AttributeError):
        return False


def running_reader() -> str:
    """nvda, jaws, narrator, on Linux linda or orca, or an empty string."""
    if LINUX:
        return linux.reader()
    dll = _load_nvda()
    if dll and dll.nvdaController_testIfRunning() == 0:
        return "nvda"
    if _process_window("JFWUI2"):
        return "jaws"
    try:
        kernel = ctypes.windll.kernel32
        kernel.OpenMutexW.restype = ctypes.c_void_p
        handle = kernel.OpenMutexW(0x00100000, False, "NarratorRunning")          # held by Narrator while it runs
        if handle:
            kernel.CloseHandle(ctypes.c_void_p(handle))
            return "narrator"
    except OSError:
        pass
    return ""


def say(text: str, interrupt: bool = False, hwnd: int = 0, notify=_notify) -> None:
    """Speak one short message. Call it from the user interface thread. notify is the way for every other screen reader."""
    text = " ".join(str(text).split())
    if not text:
        return
    spoken.append(text)
    del spoken[:-200]
    if not enabled or os.environ.get("EADH_NO_SPEECH"):
        return
    way = linux.speak(text, interrupt) if LINUX else "nvda" if _speak_nvda(text, interrupt) else "jaws" if _speak_jaws(text, interrupt) else ""
    way = way or ("notification" if notify(hwnd, text, interrupt) else "none")
    log.info(f"say [{way}] {text}")
