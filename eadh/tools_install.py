"""Install Google's Android platform tools (adb, fastboot and friends) for the current user.

The package list comes from Google's own feed, only the stable channel is used, and the file's checksum and size
must match the feed. Nothing is changed when anything fails: the new folder replaces the old one at the very end.
"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from . import APP_ID, VERSION, adb, errors, log, paths
from .system import LINUX, either

BASE = "https://dl.google.com/android/repository/"
FEED = BASE + "repository2-3.xml"
LICENSE_URL = "https://developer.android.com/studio/terms"
NEEDED = ("adb", "fastboot") if LINUX else ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll", "fastboot.exe")
HOST = either("windows", "linux")


class InstallError(Exception):
    pass


def _open(url: str):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": f"{APP_ID}/{VERSION}"}), timeout=30)


def built_in() -> str:
    """The folder of the tools that came with the program, as in its package for Sona Linux, or an empty string. They need no download."""
    folder = os.environ.get("EADH_TOOLS_DIR", "") if LINUX else ""
    return folder if folder and adb.Adb(folder).available else ""


def pick_package(xml: str, host: str = HOST) -> dict:
    """The newest stable platform tools for this system: version, url, size and checksum."""
    best = None
    for m in re.finditer(r'<remotePackage path="platform-tools">.*?</remotePackage>', xml, re.S):
        block = m.group(0)
        if 'ref="channel-0"' not in block:
            continue
        version = tuple(int(n) for n in re.findall(r"<(?:major|minor|micro)>(\d+)<", block))
        for archive in re.findall(r"<archive>.*?</archive>", block, re.S):
            if f"<host-os>{host}</host-os>" not in archive:
                continue
            url = re.search(r"<url>([\w.-]+\.zip)</url>", archive)
            size = re.search(r"<size>(\d+)</size>", archive)
            sha = re.search(r'<checksum(?: type="(\w+)")?>([0-9a-fA-F]+)</checksum>', archive)
            if url and size and sha and (best is None or version > best["version"]):
                best = {"version": version, "url": BASE + url.group(1), "size": int(size.group(1)),
                        "algorithm": (sha.group(1) or "sha1").replace("-", ""), "checksum": sha.group(2).lower()}
    if not best:
        raise InstallError(f"Google's list has no stable {either('Windows', 'Linux')} package. What you can do: try again later, or download Platform Tools from developer.android.com and use the button Choose tools folder.")
    return best


def latest() -> dict:
    with _open(FEED) as r:
        return pick_package(r.read().decode("utf-8", "replace"))


def install(progress=None, stop=None) -> str:
    """Download, check and unpack. Returns the folder with adb. progress(percent, words) is optional."""
    say = progress or (lambda percent, words: None)
    try:
        say(0, "Asking Google for the newest version")
        package = latest()
        name = ".".join(map(str, package["version"]))
        target = paths.data_dir() / "platform-tools"
        with tempfile.TemporaryDirectory(prefix="eadh-") as temp:
            archive = Path(temp) / "platform-tools.zip"
            digest, got = hashlib.new(package["algorithm"]), 0
            with _open(package["url"]) as r, open(archive, "wb") as f:
                while True:
                    block = r.read(131072)
                    if not block:
                        break
                    if stop and stop.is_set():
                        raise InstallError("Stopped. Nothing was changed.")
                    f.write(block)
                    digest.update(block)
                    got += len(block)
                    say(min(90, got * 90 // package["size"]), f"Downloading platform tools {name}")
            if got != package["size"] or digest.hexdigest() != package["checksum"]:
                raise InstallError("The download is damaged: it does not match Google's checksum. Nothing was changed. What you can do: try again. If it goes on, use another internet connection.")
            say(92, "Unpacking")
            unpack(archive, Path(temp) / "new")
            new = Path(temp) / "new" / "platform-tools"
            if LINUX:
                make_ready(new)
            replace_folder(new, target)
        say(100, f"Platform tools {name} are installed")
        log.info(f"platform tools {name} installed in {target}")
        return str(target)
    except InstallError:
        raise
    except (OSError, zipfile.BadZipFile, ValueError) as e:
        log.error("platform tools were not installed")
        raise InstallError("The tools were not installed. " + errors.of_exception(e)) from e


def unpack(archive: Path, folder: Path) -> None:
    root = folder.resolve()
    with zipfile.ZipFile(archive) as z:
        for item in z.namelist():
            if not (root / item).resolve().is_relative_to(root):
                raise InstallError("The download holds an unsafe path. Nothing was changed. What you can do: try again with another internet connection.")
        z.extractall(root)
    missing = [n for n in NEEDED if not (root / "platform-tools" / n).is_file()]
    if missing:
        raise InstallError("The download is not complete. Nothing was changed. What you can do: try again.")


def make_ready(folder: Path) -> None:
    """Linux only: a zip file does not keep the right to run a program, and Google's programs do not start on every Linux."""
    for file in folder.iterdir():
        if file.is_file() and file.read_bytes()[:4] == b"\x7fELF":
            file.chmod(0o755)
    try:
        works = subprocess.run([str(folder / "adb"), "version"], stdin=subprocess.DEVNULL, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        works = False
    if not works:
        raise InstallError("Google's tools do not start on this Linux. Nothing was changed. What you can do: install adb and fastboot from your system's own programs. "
                           "The package is often called android-tools. Then start this program again.")


def replace_folder(new: Path, target: Path) -> None:
    old = target.with_name(target.name + ".old")
    shutil.rmtree(old, ignore_errors=True)
    if target.exists():
        os.replace(target, old)
    try:
        shutil.copytree(new, target)
    except OSError:
        shutil.rmtree(target, ignore_errors=True)
        if old.exists():
            os.replace(old, target)
        raise
    shutil.rmtree(old, ignore_errors=True)
