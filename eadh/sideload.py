"""Install one app, many apps, or a folder full of apps in one go (rule r5)."""
import os
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from . import apkinfo, log
from .adb import explain, looks_failed, sh_quote

BUNDLES = (".apks", ".apkm", ".xapk")
EXTENSIONS = (".apk",) + BUNDLES
WILDCARD = ("Android apps (*.apk;*.apks;*.apkm;*.xapk)|*.apk;*.apks;*.apkm;*.xapk|All files (*.*)|*.*")

OPTIONS = [      # key, label, adb flags, on by default
    ("grant", "Give each app all the permissions it asks for (runtime permissions)", ["-g"], False),
    ("downgrade", "Allow an older version to replace a newer one (Android may still refuse)", ["-d"], False),
    ("test", "Allow test versions of apps", ["-t"], True),
    ("old", "Allow very old apps that Android 14 and later block", ["--bypass-low-target-sdk-block"], False),
    ("store", "Mark the apps as installed by the Play Store", ["-i", "com.android.vending"], False),
]

REASONS = {
    "INSTALL_FAILED_ALREADY_EXISTS": "The app is already installed.",
    "INSTALL_FAILED_INVALID_APK": "The file is not a valid app. It may be damaged or only part of an app.",
    "INSTALL_FAILED_INSUFFICIENT_STORAGE": "There is not enough free space on the device.",
    "INSTALL_FAILED_UPDATE_INCOMPATIBLE": "The same app from another maker or source is installed. Uninstall it first. That deletes its data.",
    "INSTALL_FAILED_VERSION_DOWNGRADE": "A newer version is installed. Uninstall it first, or turn on the option for older versions.",
    "INSTALL_FAILED_OLDER_SDK": "This app needs a newer Android version than the device has.",
    "INSTALL_FAILED_NO_MATCHING_ABIS": "This app was made for a different kind of processor.",
    "INSTALL_FAILED_MISSING_SPLIT": "This file is only one part of the app. Add all the parts, or use an .apks, .apkm or .xapk file.",
    "INSTALL_FAILED_DEPRECATED_SDK_VERSION": "This app is too old for this Android version. Turn on the option for very old apps and try again.",
    "INSTALL_FAILED_USER_RESTRICTED": "The phone blocked it. If the phone asks a question, swipe right to Install and double tap; Xiaomi gives only about ten seconds. Then try again. On Xiaomi, turn on Install via USB in Developer options.",
    "INSTALL_FAILED_VERIFICATION_FAILURE": "The phone's safety check, for example Play Protect, blocked this app.",
    "INSTALL_FAILED_ABORTED": "The installation was refused or cancelled on the phone.",
    "INSTALL_FAILED_TEST_ONLY": "This is a test version. Turn on the option for test versions.",
    "INSTALL_FAILED_CONFLICTING_PROVIDER": "Another installed app uses the same internal name. Uninstall that app first.",
    "INSTALL_FAILED_DUPLICATE_PERMISSION": "Another installed app already defines one of this app's permissions. Uninstall that app first.",
    "INSTALL_FAILED_MISSING_SHARED_LIBRARY": "The device lacks a system part that this app needs.",
    "INSTALL_FAILED_MISSING_FEATURE": "The device lacks hardware that this app needs.",
    "INSTALL_PARSE_FAILED_NO_CERTIFICATES": "The app file is not signed, so Android will not install it.",
    "INSTALL_PARSE_FAILED_NOT_APK": "The file is not an app.",
    "INSTALL_PARSE_FAILED": "Android could not read the app file. It may be damaged or made for another Android version.",
    "INSTALL_FAILED": "Android refused to install the app.",
}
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
            jobs.append(Job(name, [path], bundle=True, problem="" if zipfile.is_zipfile(path) else "cannot be used: the file is damaged or encrypted"))
            continue
        try:
            info = apkinfo.read_apk(path)
        except apkinfo.NotAnApk as e:
            jobs.append(Job(name, [path], problem=f"cannot be used: {e}"))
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
                            problem="cannot be used: the main file of this app (often base.apk) is missing"))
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
            raise ValueError("This app was made for a different kind of processor.")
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
            raise ValueError("There is no app inside this file.")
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
    """A plain sentence for a failed installation."""
    m = re.search(r"\b(INSTALL_\w+)", output)
    if m:
        code = m.group(1)
        for key, words in REASONS.items():
            if code.startswith(key):
                return f"{words} Android's code: {code}."
    line = next((s.strip() for s in reversed(output.splitlines()) if s.strip()), "no reason given")
    return explain(output) or f"Android said: {line[:300]}"


def install(adb, serial: str, job: Job, flags: list, stop=None) -> bool:
    """Install one job. Sets job.status and job.message. Never raises for a bad file."""
    if job.problem:
        job.status, job.message = "failed", job.problem
        return False
    job.status = "installing"
    try:
        with tempfile.TemporaryDirectory(prefix="eadh-") as temp:
            files, extra, package = job.files, [], job.package
            if job.bundle:
                abis = adb.shell("getprop ro.product.cpu.abilist", serial).out.strip().split(",")
                files, extra, package = unpack_bundle(job.files[0], temp, [a for a in abis if a])
                job.package = package
            verb = "install" if len(files) == 1 else "install-multiple"
            r = adb.stream(adb.argv([verb, "-r", *flags, *files], serial), None, stop, 1800)
            if stop and stop.is_set():
                job.status, job.message = "stopped", "stopped"
                return False
            if looks_failed(r.code, r.out) or "Success" not in r.out:
                job.status, job.message = "failed", "failed: " + reason(r.out)
                return False
            for local, name in extra:
                folder = f"/sdcard/Android/obb/{package}"
                adb.shell(f"mkdir -p {sh_quote(folder)}", serial)
                r = adb.stream(adb.argv(["push", local, f"{folder}/{name}"], serial), None, stop, 3600)
                if looks_failed(r.code, r.out):
                    job.status, job.message = "installed", "installed, but its extra data file could not be copied"
                    return True
            job.status, job.message = "installed", "installed"
            return True
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError, apkinfo.NotAnApk) as e:
        log.error(f"sideload of {job.title} failed")
        job.status, job.message = "failed", f"failed: {e}"
        return False


def summary(jobs: list) -> str:
    good = sum(j.status == "installed" for j in jobs)
    bad = sum(j.status == "failed" for j in jobs)
    left = len(jobs) - good - bad
    text = f"{good} of {len(jobs)} installed."
    if bad:
        text += f" {bad} failed."
    if left:
        text += f" {left} not done."
    return text
