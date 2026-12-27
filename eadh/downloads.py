"""Get the newest screen reader, speech engine or helper from its maker's own releases on GitHub, ready to be sideloaded.

GitHub tells a checksum for each newer file. When there is one, the download must match it.
"""
import hashlib
import json
import os
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import APP_ID, VERSION, errors, log, paths

API = "https://api.github.com/repos/{repo}/releases/{which}"


class DownloadError(Exception):
    pass


@dataclass(frozen=True)
class Item:
    key: str
    title: str
    repo: str
    file: str               # which file of the release, as a pattern
    which: str = "latest"
    watch: str = ""         # the file for a watch


ITEMS = [
    Item("sandfly", "SandFly, screen reader, newest version", "aaron-gh/SandFly", r"sandfly\.apk", watch=r"sandfly-wear\.apk"),
    Item("sandfly-dev", "SandFly, screen reader, development build for testers", "aaron-gh/SandFly", r"sandfly\.apk", "tags/dev", r"sandfly-wear\.apk"),
    Item("shortcut-menu", "Shortcut Menu, starts accessibility functions with the volume keys", "aaron-gh/shortcut-menu", r"shortcut-menu.*\.apk"),
    Item("espeak", "eSpeak NG, speech engine", "espeak-ng/espeak-ng", r"espeak.*signed\.apk"),
]


def folder() -> Path:
    return paths.data_dir() / "downloads"


def _open(url: str):
    if not url.startswith("https://"):
        raise DownloadError("The address of the file is not secure, so it was not downloaded. " + errors.DO + "try again later.")
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": f"{APP_ID}/{VERSION}"}), timeout=30)


def find(item: Item, watch: bool = False) -> dict:
    """{'name', 'url', 'size', 'sha256' or '', 'version'} of the file on GitHub."""
    with _open(API.format(repo=item.repo, which=item.which)) as r:
        return pick(json.loads(r.read().decode("utf-8")), item, watch)


def pick(release: dict, item: Item, watch: bool = False) -> dict:
    pattern = item.watch if watch and item.watch else item.file
    for asset in release.get("assets") or []:
        if re.fullmatch(pattern, asset.get("name", ""), re.I):
            digest = re.fullmatch(r"sha256:([0-9a-f]{64})", asset.get("digest") or "")
            return {"name": asset["name"], "url": asset["browser_download_url"], "size": int(asset["size"]), "sha256": digest.group(1) if digest else "",
                    "version": str(release.get("name") or release.get("tag_name") or "")}
    raise DownloadError(f"The newest release has no file for this device. {errors.DO}try again later, or get the file from github.com/{item.repo}/releases and add it with the button Add files.")


def fits(path: Path, found: dict) -> bool:
    """True when this file is there already, whole and unchanged."""
    if not found["sha256"] or not path.is_file() or path.stat().st_size != found["size"]:
        return False
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == found["sha256"]


def get(item: Item, watch: bool = False, progress=None, stop=None) -> tuple:
    """Download the file. Returns (path, version, True when it could be checked). progress(percent, words) is optional."""
    say = progress or (lambda percent, words: None)
    try:
        found = find(item, watch)
        place = folder() / item.key
        place.mkdir(parents=True, exist_ok=True)
        target, part = place / re.sub(r"[^\w.-]", "_", found["name"]), place / "download.part"
        if fits(target, found):
            return str(target), found["version"], True
        digest, got = hashlib.sha256(), 0
        try:
            with _open(found["url"]) as r, open(part, "wb") as f:
                while block := r.read(1 << 18):
                    if stop and stop.is_set():
                        raise DownloadError("Stopped.")
                    f.write(block)
                    digest.update(block)
                    got += len(block)
                    say(min(100, got * 100 // max(1, found["size"])), f"Downloading {found['name']}")
            if got != found["size"] or (found["sha256"] and digest.hexdigest() != found["sha256"]):
                raise DownloadError("The download is damaged: it is not the file that GitHub describes. " + errors.DO + "try again. If it goes on, use another internet connection.")
            for old in place.glob("*.apk"):                 # only the newest one is kept
                old.unlink()
            os.replace(part, target)
        finally:
            part.unlink(missing_ok=True)
        log.info(f"downloaded {found['name']} {found['version']}, checksum {'fits' if found['sha256'] else 'not given'}")
        return str(target), found["version"], bool(found["sha256"])
    except DownloadError:
        raise
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.error("a download failed")
        raise DownloadError(errors.of_exception(e)) from e
