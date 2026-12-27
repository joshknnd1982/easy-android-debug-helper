"""When all is done: turn USB debugging, wireless debugging and Developer options off from the PC.

Some banking apps refuse to run while they are on. The setting that carries the connection comes last, because the device
ends the connection, and with it the command, as soon as no kind of debugging is on.
"""
import time

from . import errors
from .adb import looks_failed

SETTINGS = ("adb_wifi_enabled", "development_settings_enabled", "adb_enabled")
WAIT = 1.0                      # seconds between two looks; the tests make it shorter
QUESTION = ("This turns off USB debugging, wireless debugging and Developer options on the device. Some banking apps ask for that.\n\n"
            "Afterwards this program cannot reach the device any more. Speech rescue with F9 and Take back all changes work again only after you turn debugging on again on the device itself. "
            "The Device and setup page has the steps. So do this only when speech on the device works well.\n\n"
            "What you set up stays: the screen reader, the speech engine, their access, and how apps appear installed.\n\nTurn debugging off now?")


def command(wireless: bool) -> str:
    order = ("development_settings_enabled", "adb_enabled", "adb_wifi_enabled") if wireless else SETTINGS
    return "trap '' HUP; " + "; ".join(f"settings put global {name} 0" for name in order)


def turn_off(sh, serials, wireless: bool, stop=None) -> tuple:
    """serials(): the devices that are connected now. Returns (worked, sentence). sh must not record: without a connection nothing could take it back."""
    first = sh("settings get global adb_enabled")
    if looks_failed(first.code, first.out):
        return False, first.why
    r = sh(command(wireless))
    for _attempt in range(10):
        if not serials():
            return True, "Debugging and Developer options are off. The device is not connected any more. To use this program with it again, turn debugging on again. The Device and setup page has the steps."
        if stop and stop.is_set():
            break
        time.sleep(WAIT)
    left = [name for name in SETTINGS if sh(f"settings get global {name}").out.strip() == "1"]
    if left:
        return False, "Debugging is still on. " + (r.why if not r.ok else errors.tell("SecurityException"))
    return True, "Debugging and Developer options are off. The device ends the connection when you unplug the cable or restart it."
