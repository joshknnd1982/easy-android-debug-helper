"""Ask Windows which phones are plugged in, even when USB debugging is off and adb cannot see them.

Uses the Windows configuration manager directly, so it is quick and needs no extra program. On Linux linux.plugged_in reads the
same from the kernel.
"""
import ctypes
import re
import uuid
from ctypes import wintypes

from . import linux, log
from .system import LINUX

PRESENT, BY_CLASS = 0x100, 0x200
WPD_CLASS = "{eec5ad98-8080-425f-922a-dabf3de3f69a}"            # portable devices: a phone in file transfer mode
ADB_CLASSES = ("{3f966bd9-fa04-4ec5-991c-d326973b5128}",)       # Android USB device: the adb interface is there
ADB_INTERFACE = "{f72fe0d4-cbcb-407d-8814-9ed673d0dd6b}"
APPLE = "VID_05AC"


def _ids(class_guid: str) -> list:
    cfg = ctypes.windll.cfgmgr32
    size = wintypes.ULONG()
    if cfg.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), class_guid, PRESENT | BY_CLASS) != 0 or size.value < 2:
        return []
    buf = ctypes.create_unicode_buffer(size.value)
    if cfg.CM_Get_Device_ID_ListW(class_guid, buf, size, PRESENT | BY_CLASS) != 0:
        return []
    return [s for s in ctypes.wstring_at(ctypes.addressof(buf), size.value).split("\0") if s]


def _name(instance: str) -> str:
    cfg = ctypes.windll.cfgmgr32
    node = wintypes.DWORD()
    if cfg.CM_Locate_DevNodeW(ctypes.byref(node), instance, 0) != 0:
        return ""
    for prop in (0x0D, 0x01):                                    # friendly name, then description
        size = wintypes.ULONG(512)
        buf = ctypes.create_unicode_buffer(256)
        if cfg.CM_Get_DevNode_Registry_PropertyW(node, prop, None, buf, ctypes.byref(size), 0) == 0 and buf.value:
            return buf.value
    return ""


def _has_interface(guid: str) -> bool:
    cfg = ctypes.windll.cfgmgr32
    raw = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(guid).bytes_le)
    size = wintypes.ULONG()
    return cfg.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(raw), None, 0) == 0 and size.value > 1


def plugged_in() -> dict:
    """{'names': phones, tablets or cameras in file transfer mode, 'debugging': True when an adb interface is present}"""
    if LINUX:
        return linux.plugged_in()
    names, debugging = [], False
    try:
        for instance in _ids(WPD_CLASS):
            # USB memory sticks appear as SWD\WPDBUSENUM..., phones as USB\VID_...
            if re.match(r"USB\\VID_", instance, re.I) and APPLE not in instance.upper():
                names.append(_name(instance) or "a portable device")
        debugging = _has_interface(ADB_INTERFACE) or any(_ids(c) for c in ADB_CLASSES)
    except (OSError, AttributeError, ValueError):
        log.error("Windows device list could not be read")
    return {"names": list(dict.fromkeys(names)), "debugging": debugging}
