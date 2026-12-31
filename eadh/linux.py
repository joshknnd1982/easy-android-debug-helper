"""What the program needs from Linux, without any window: its screen readers, USB devices, folders and other programs.

Messages go to the screen reader over the desktop's message bus (D-Bus). Orca offers a service there for exactly this, and
Linda, the screen reader of Sona Linux, answers the same service. It is reached through GLib, which wxPython needs anyway.
"""
import ctypes
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

from . import APP_ID, log

# Orca 51 and later, then Orca 49 and 50: (name on the bus, object, interface), and how to stop what is being said: (object, interface, method, arguments)
SERVICES = [
    (("org.gnome.Orca1.Service", "/org/gnome/Orca1/Service", "org.gnome.Orca1.Service"),
     ("/org/gnome/Orca1/Service/SpeechManager", "org.gnome.Orca1.SpeechManager", "InterruptSpeech", (False,))),
    (("org.gnome.Orca.Service", "/org/gnome/Orca/Service", "org.gnome.Orca.Service"),
     ("/org/gnome/Orca/Service/SpeechAndVerbosityManager", "org.gnome.Orca.Module", "ExecuteCommand", ("InterruptSpeech", False))),
]
BUS = ("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus")
NO_AUTO_START, SESSION = 1, 2


class Bus:
    """The message bus of the desktop session, as far as this program uses it."""

    def __init__(self):
        pointer, number, text = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
        gio, glib, gobject = (ctypes.CDLL(f"lib{n}-2.0.so.0") for n in ("gio", "glib", "gobject"))
        call = (pointer, text, text, text, text, pointer, pointer, number, number, pointer)
        for library, name, result, arguments in (
                (gio, "g_bus_get_sync", pointer, (number, pointer, pointer)),
                (gio, "g_dbus_connection_call", None, (*call, pointer, pointer)),
                (gio, "g_dbus_connection_call_sync", pointer, (*call, pointer)),
                (glib, "g_variant_new_string", pointer, (text,)),
                (glib, "g_variant_new_boolean", pointer, (number,)),
                (glib, "g_variant_new_tuple", pointer, (pointer, ctypes.c_size_t)),
                (glib, "g_variant_get_child_value", pointer, (pointer, ctypes.c_size_t)),
                (glib, "g_variant_get_uint32", ctypes.c_uint32, (pointer,)),
                (glib, "g_variant_unref", None, (pointer,)),
                (gobject, "g_object_unref", None, (pointer,))):
            function = getattr(library, name)
            function.restype, function.argtypes = result, arguments
            setattr(self, name, function)
        self.connection = self.g_bus_get_sync(SESSION, None, None)

    def _tuple(self, values):
        made = [self.g_variant_new_boolean(v) if isinstance(v, bool) else self.g_variant_new_string(v.encode()) for v in values]
        return self.g_variant_new_tuple((ctypes.c_void_p * len(made))(*made), len(made))

    def send(self, name, place, interface, method, *values):
        """Send and do not wait. The screen reader may just now be asking this window something, so waiting could stop both."""
        self.g_dbus_connection_call(self.connection, name.encode(), place.encode(), interface.encode(), method.encode(), self._tuple(values), None, NO_AUTO_START, 2000, None, None, None)

    def process(self, name) -> int:
        """The number of the process that owns this name on the bus, or 0. The bus itself answers, and at once."""
        if not self.connection:
            return 0
        answer = self.g_dbus_connection_call_sync(self.connection, *(s.encode() for s in BUS), b"GetConnectionUnixProcessID", self._tuple((name,)), None, NO_AUTO_START, 500, None, None)
        if not answer:
            return 0
        value = self.g_variant_get_child_value(answer, 0)
        number = self.g_variant_get_uint32(value)
        self.g_variant_unref(value)
        self.g_variant_unref(answer)
        return number


_bus = None


def bus():
    """The bus, or False when this session has none."""
    global _bus
    if _bus is None:
        try:
            _bus = Bus()
        except (OSError, AttributeError):
            log.error("the message bus of the desktop could not be used")
            _bus = False
    return _bus


def service():
    """(process, how to speak, how to stop) of the running screen reader, or None."""
    if bus():
        for speak, stop in SERVICES:
            process = bus().process(speak[0])
            if process:
                return process, speak, stop
    return None


def speak(text: str, interrupt: bool) -> str:
    """Give the text to the screen reader. Returns the way it went, or an empty string."""
    found = service()
    if not found:
        return ""
    process, talk, stop = found
    if interrupt:
        place, interface, method, values = stop
        bus().send(talk[0], place, interface, method, *values)
    bus().send(*talk, "PresentMessage", text)
    return reader_of(process) or "screen reader"


def reader_of(process: int) -> str:
    """linda or orca, from the command line of the process."""
    try:
        parts = Path(f"/proc/{process}/cmdline").read_bytes().decode("utf-8", "replace").split("\0")
    except OSError:
        return ""
    names = [os.path.basename(p).lstrip(".").lower() for p in parts[:6]]
    return next((r for r in ("linda", "orca") if any(n.startswith(r) for n in names)), "")


def reader() -> str:
    """linda, orca or an empty string."""
    found = service()
    return reader_of(found[0]) if found else ""


# ----- USB ---------------------------------------------------------------------------------------------------------

APPLE = "05ac"
PICTURES, OF_THE_MAKER, ANDROID = "06", "ff", "42"          # USB's numbers for a camera or phone in file transfer mode, and for adb and fastboot


def _word(path: Path) -> str:
    try:
        return path.read_text("utf-8", "replace").strip()
    except OSError:
        return ""


def plugged_in(root="/sys/bus/usb/devices") -> dict:
    """The same answer as winusb.plugged_in on Windows, from the kernel's own list."""
    names, debugging = [], False
    for device in sorted(Path(root).glob("*")):
        if ":" in device.name or _word(device / "idVendor").lower() in ("", APPLE):
            continue
        portable = False
        for part in device.glob("*:*"):
            kind, sub, protocol, said = (_word(part / n).lower() for n in ("bInterfaceClass", "bInterfaceSubClass", "bInterfaceProtocol", "interface"))
            portable = portable or kind == PICTURES or said in ("mtp", "ptp")
            debugging = debugging or (kind, sub) == (OF_THE_MAKER, ANDROID) and protocol in ("01", "03")
        if portable:
            names.append((_word(device / "product") or _word(device / "manufacturer") or "a portable device").replace("_", " "))
    return {"names": list(dict.fromkeys(names)), "debugging": debugging}


# ----- folders and other programs ----------------------------------------------------------------------------------

def data_dir() -> Path:
    """One folder for settings, logs and what is remembered, as on Windows, so that the button in the options opens all of it."""
    base = os.environ.get("XDG_DATA_HOME", "")
    return (Path(base) if os.path.isabs(base) else Path.home() / ".local" / "share") / APP_ID


def documents_dir() -> Path:
    """The person's Documents folder, whatever it is called in their language. Their home folder when they have none."""
    base = os.environ.get("XDG_CONFIG_HOME", "")
    text = _word((Path(base) if os.path.isabs(base) else Path.home() / ".config") / "user-dirs.dirs")
    found = re.search(r'^\s*XDG_DOCUMENTS_DIR="(\$HOME)?/?([^"]*)"', text, re.M)
    path = (Path.home() if found.group(1) else Path("/")) / re.sub(r"\\(.)", r"\1", found.group(2)) if found else Path.home() / "Documents"
    return path if path.is_dir() else Path.home()


def split_line(line: str) -> list:
    """Split a command line the way Linux shells do. A quote without a partner counts as a letter."""
    try:
        return shlex.split(line)
    except ValueError:
        return line.split()


def _start(argv: list, env=None) -> None:
    """Start a program that lives on by itself."""
    subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env=env, cwd=Path.home())


def open_folder(path) -> None:
    """Show a folder in the desktop's file manager."""
    _start([shutil.which("xdg-open") or "xdg-open", str(path)])


TERMINALS = [("xdg-terminal-exec",), ("mate-terminal", "-x"), ("gnome-terminal", "--"), ("konsole", "-e"), ("xfce4-terminal", "-x"), ("x-terminal-emulator", "-e"), ("xterm", "-e")]


def open_terminal(argv: list, env: dict) -> None:
    """Run a command in a new terminal window. FileNotFoundError when there is no terminal program."""
    for name, *before in TERMINALS:
        if shutil.which(name):
            _start([shutil.which(name), *before, *argv], env)
            return
    raise FileNotFoundError("no terminal program")
