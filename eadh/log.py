"""Detailed debug log, so a problem on another person's PC can be understood from the file they send.

It never leaves the PC by itself. The Windows account name, e-mail addresses, pairing codes and Wi-Fi
passwords are removed before anything is written.
"""
import getpass
import logging
import logging.handlers
import os
import platform
import re
import sys
import threading
import time
import traceback

from . import APP_NAME, VERSION, paths

_log = logging.getLogger("eadh")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PAIR = re.compile(r"(\bpair\b['\", ]+[^\s'\",]+['\", ]+)\d{6}")
_WIFI = re.compile(r"((?:connect-network|add-network|add-suggestion|start-softap|start-lohs)\s+.*?(?:wpa2|wpa3|wep|wpa3_transition)\s+)(?:'[^']*'|\S+)")


def redact(text: str) -> str:
    text = _EMAIL.sub("<e-mail>", str(text))
    text = _PAIR.sub(r"\1<code>", text)
    text = _WIFI.sub(r"\1<password>", text)
    try:
        user = getpass.getuser()
    except (OSError, ImportError, KeyError):
        user = ""
    if len(user) > 2:
        text = re.sub(re.escape(user), "<user>", text, flags=re.I)
    return text


class _Redactor(logging.Formatter):
    def format(self, record):
        return redact(super().format(record))


def start() -> None:
    if _log.handlers:
        return
    _log.setLevel(logging.DEBUG)
    _log.propagate = False
    try:
        handler = logging.handlers.RotatingFileHandler(
            paths.sub_dir("logs") / "debug.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(_Redactor("%(asctime)s.%(msecs)03d %(message)s", "%Y-%m-%d %H:%M:%S"))
        _log.addHandler(handler)
    except OSError:
        _log.addHandler(logging.NullHandler())   # a log that cannot be written never stops the program
    info(f"start {APP_NAME} {VERSION}; Windows {platform.version()} on {os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE")}; Python {platform.python_version()}; "
         f"frozen={getattr(sys, 'frozen', False)}; data={paths.data_dir()}")
    sys.excepthook = _hook
    threading.excepthook = lambda a: _hook(a.exc_type, a.exc_value, a.exc_traceback)


def _hook(kind, value, tb):
    _log.error("UNCAUGHT %s", "".join(traceback.format_exception(kind, value, tb)))


def info(text: str) -> None:
    _log.info("%s", text)


def error(text: str) -> None:
    _log.error("ERROR %s\n%s", text, traceback.format_exc() if sys.exc_info()[0] else "")


def save_report(target: str, extra: str = "") -> None:
    """Write one file with everything a maintainer needs."""
    parts = [f"{APP_NAME} {VERSION} problem report, {time.strftime('%Y-%m-%d %H:%M:%S')}\n", redact(extra), "\n--- log ---\n"]
    folder = paths.sub_dir("logs")
    for name in ("debug.log.1", "debug.log"):
        try:
            parts.append((folder / name).read_text("utf-8", errors="replace")[-600_000:])
        except OSError:
            pass
    with open(target, "w", encoding="utf-8") as f:
        f.write("".join(parts))


def close() -> None:
    info("closed")
    for h in list(_log.handlers):
        h.close()
        _log.removeHandler(h)


def log_file() -> str:
    return os.path.join(paths.sub_dir("logs"), "debug.log")
