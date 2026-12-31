"""Windows or Linux? The program is the same on both. What differs asks here, so that every difference is easy to find."""
import os
import platform
import sys

LINUX = sys.platform.startswith("linux")


def either(windows: str, linux: str) -> str:
    """A text that names something of the system it runs on."""
    return linux if LINUX else windows


def name() -> str:
    """For the log and the self-test: which system, which version, which kind of processor."""
    if not LINUX:
        return f"Windows {platform.version()} on {os.environ.get('PROCESSOR_ARCHITEW6432') or os.environ.get('PROCESSOR_ARCHITECTURE')}"
    try:
        system = platform.freedesktop_os_release().get("PRETTY_NAME", "")
    except OSError:
        system = ""
    return f"{system or 'unknown system'}, Linux {platform.release()} on {platform.machine()}"
