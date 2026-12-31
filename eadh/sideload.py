"""Install one app, many apps, or a folder full of apps in one go (rule r5)."""
import os
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from . import apkinfo, errors, log, origin
from .adb import looks_failed, sh_quote
from .system import either

BUNDLES = (".apks", ".apkm", ".xapk")
EXTENSIONS = (".apk",) + BUNDLES
WILDCARD = "Android apps (*.apk;*.apks;*.apkm;*.xapk)|*.apk;*.apks;*.apkm;*.xapk|" + either("All files (*.*)|*.*", "All files|*")

OPTIONS = [      # key, label, adb flags, on by default
    ("grant", "Give each app all the permissions it asks for (runtime permissions)", ["-g"], False),
    ("downgrade", "Allow an older version to replace a newer one (Android may still refuse)", ["-d"], False),
    ("test", "Allow test versions of apps", ["-t"], True),
    ("old", "Allow very old apps that Android 14 and later block", ["--bypass-low-target-sdk-block"], False),
]

ABI = re.compile(r"(arm64_v8a|armeabi_v7a|armeabi|x86_64|x86|mips64|mips|riscv64)$")


@dataclass
class Job:
    """One app to install: a single file, a set of split files, or a bundle."""
    title: str
    files: list
    package: str = ""
    version: str = ""
    bundle: bool = False
    problem: str = ""
    status: str = "waiting"
    message: str = ""
    play: str = ""                  # yes: it appears installed from Google Play. no: it should, but does not

    def describe(self) -> str:
        parts = [self.title]
        if self.package:
            parts.append(self.package + (f" version {self.version}" if self.version else ""))
        if len(self.files) > 1:
            parts.append(f"{len(self.files)} parts")
        parts.append(self.problem or self.message or self.status)
        return ", ".join(parts)


def scan_folder(folder: str, subfolders: bool = True) -> list:
    root = Path(folder)
    found = root.rglob("*") if subfolders else root.glob("*")
    return sorted((str(p) for p in found if p.suffix.lower() in EXTENSIONS and p.is_file()), key=str.lower)


def plan(paths: list) -> list:
    """Turn file names into jobs. Files that are parts of the same app version are put together."""
    jobs, bases, splits, seen = [], {}, {}, set()
    for path in paths:
        real = os.path.normcase(os.path.abspath(path))
        if real in seen:
            continue
        seen.add(real)
        name = os.path.basename(path)
        if name.lower().endswith(BUNDLES):
            jobs.append(Job(name, [path], bundle=True, problem="" if zipfile.is_zipfile(path) else "cannot be used: the file is damaged or encrypted. What you can do: download it again."))
            continue
        try:
            info = apkinfo.read_apk(path)
        except apkinfo.NotAnApk as e:
            jobs.append(Job(name, [path], problem=f"cannot be used: {e}. What you can do: download it again."))
            continue
        if info.split:
            splits.setdefault((info.package, info.version_code), []).append(path)
        else:
            job = Job(name, [path], info.package, info.version_name or str(info.version_code or ""))
            jobs.append(job)
            bases.setdefault((info.package, info.version_code), job)
    for key, files in splits.items():
        if key in bases:
            bases[key].files += files
        else:
            jobs.append(Job(os.path.basename(files[0]), files, key[0],
                            problem="cannot be used: the main file of this app (often base.apk) is missing. What you can do: add all files of the app together."))
    return jobs


def pick_splits(infos: list, abis: list) -> list:
    """From (path, ApkInfo) of one app, leave out parts made for other processors. Raises ValueError when none fits."""
    by_abi, keep = {}, []
    for path, info in infos:
        m = ABI.search(info.split.replace("-", "_").split(".")[-1]) if info.split else None
        if m:
            by_abi.setdefault(m.group(1), []).append(path)
        else:
            keep.append(path)
    if by_abi:
        best = next((a.replace("-", "_") for a in abis if a.replace("-", "_") in by_abi), None)
        if best is None and abis:
            raise ValueError(str(errors.find("INSTALL_FAILED_NO_MATCHING_ABIS")))
        keep += by_abi[best or next(iter(by_abi))]
    return keep


def unpack_bundle(path: str, folder: str, abis: list):
    """Returns (apk files to install, [(local expansion file, name on the device)], package)."""
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        apks = [n for n in names if n.lower().endswith(".apk")]
        universal = [n for n in apks if os.path.basename(n).lower() == "universal.apk"]
        made_by_bundletool = [n for n in apks if n.startswith("splits/")]
        if universal:
            apks = universal
        elif made_by_bundletool:        # names ending in _2, _3 are variants for newer versions; the first fits all
            apks = [n for n in made_by_bundletool if not re.search(r"_\d+\.apk$", n)]
        infos = []
        for i, name in enumerate(apks):
            target = os.path.join(folder, f"{i:03d}_{re.sub(r'[^A-Za-z0-9._-]', '_', os.path.basename(name))}")
            with z.open(name) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            infos.append((target, apkinfo.read_apk(target)))
        if not infos:
            raise ValueError("There is no app inside this file. What you can do: download it again, or choose a file that ends in .apk, .apks, .apkm or .xapk.")
        main = next((i for _p, i in infos if not i.split), infos[0][1])
        infos = [(p, i) for p, i in infos if i.package == main.package]
        extra = []
        for name in names:
            if name.lower().endswith(".obb"):
                target = os.path.join(folder, re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(name)))
                with z.open(name) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
                extra.append((target, os.path.basename(target)))
        return pick_splits(infos, abis), extra, main.package


def reason(output: str) -> str:
    """Plain words for a failed installation, with what can be done, and Android's own code for a search on the web."""
    m = re.search(r"\b(INSTALL_\w+)", output)
    return errors.tell(output) + (f" Android's code: {m.group(1)}." if m else "")


def prepare(adb, serial: str, job: Job, folder: str) -> tuple:
    """The files to send: (app files, [(extra data file, its name)], package). A bundle is unpacked into the folder first."""
    if not job.bundle:
        return job.files, [], job.package
    abis = adb.shell("getprop ro.product.cpu.abilist", serial).out.strip().split(",")
    files, extra, job.package = unpack_bundle(job.files[0], folder, [a for a in abis if a])
    return files, extra, job.package


def copy_extra(adb, serial: str, job: Job, package: str, extra: list, stop=None) -> str:
    """The big data files that some games bring. Returns "" or what went wrong."""
    for local, name in extra:
        folder = f"/sdcard/Android/obb/{package}"
        adb.shell(f"mkdir -p {sh_quote(folder)}", serial)
        r = adb.stream(adb.argv(["push", local, f"{folder}/{name}"], serial), None, stop, 3600)
        if looks_failed(r.code, r.out):
            return "Its extra data file could not be copied. " + r.why
    return ""


def finish(job: Job, chooser, wanted: bool, more: str = "") -> None:
    """The app is on the device. Ask Android whether other apps really see Google Play as its source."""
    job.status, job.message, job.play = "installed", "installed" + more, ""
    if wanted and chooser.kept(job.package):
        job.play, job.message = "yes", f"installed, appears installed from Google Play{more}"
    elif wanted:
        job.play = "no"
        job.message += "" if not chooser.play else ". The device did not let it appear installed from Google Play"


def install(adb, serial: str, job: Job, flags: list, stop=None, chooser=None) -> bool:
    """Install one job. Sets job.status and job.message. Never raises for a bad file. chooser: see origin.Chooser."""
    if job.problem:
        job.status, job.message = "failed", job.problem
        return False
    job.status = "installing"
    try:
        with tempfile.TemporaryDirectory(prefix="eadh-") as temp:
            files, extra, package = prepare(adb, serial, job, temp)
            verb = "install" if len(files) == 1 else "install-multiple"
            wanted = bool(chooser and chooser.wants(package, files))
            for options in chooser.options(package, wanted) if chooser else [[]]:
                r = adb.stream(adb.argv([verb, "-r", *flags, *options, *files], serial), None, stop, 1800)
                if "INSTALL_" in r.out or not origin.REFUSES_FLAG.search(r.out):
                    break                                               # only a device that does not take the store's name gets the app without it
            if stop and stop.is_set():
                job.status, job.message = "stopped", "stopped"
                return False
            if looks_failed(r.code, r.out) or "Success" not in r.out:
                job.status, job.message = "failed", "failed: " + reason(r.out)
                return False
            problem = copy_extra(adb, serial, job, package, extra, stop)
            finish(job, chooser, wanted)
            job.message += ". " + problem if problem else ""
            return True
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError, apkinfo.NotAnApk) as e:
        log.error(f"sideload of {job.title} failed")
        job.status, job.message = "failed", "failed: " + (str(e) if isinstance(e, (ValueError, apkinfo.NotAnApk)) else errors.of_exception(e))
        return False


def summary(jobs: list, chooser=None) -> str:
    good = sum(j.status == "installed" for j in jobs)
    bad = sum(j.status == "failed" for j in jobs)
    left = len(jobs) - good - bad
    text = f"{good} of {len(jobs)} installed."
    marked, refused = sum(j.play == "yes" for j in jobs), sum(j.play == "no" for j in jobs)
    if marked:
        text += f" {marked} appear{'s' if marked == 1 else ''} installed from Google Play."
    if refused:
        text += " This device has no Google Play, so nothing can appear installed from it." if chooser and not chooser.play else f" {refused} could not be made to appear installed from Google Play."
    if bad:
        text += f" {bad} failed."
    if left:
        text += f" {left} not done."
    if bad:                                                 # the reason that comes most often, with what can be done
        text += " " + (errors.main_reason(j.message or "failed: " + j.problem for j in jobs if j.status == "failed") or "")
    return text.strip()
