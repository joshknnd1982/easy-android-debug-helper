"""Build the program for the kind of Python that runs this script, test the result, and make the portable zip.

python release/build.py --out FOLDER

Run it with a 64-bit Python for x64, a 32-bit Python for x86 and an ARM64 Python for ARM PCs. FOLDER must be outside
the project and outside OneDrive. The result is FOLDER/<kind>/EasyAndroidDebugHelper and FOLDER/<name>-portable-<kind>.zip.
"""
import argparse
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eadh import APP_NAME, VERSION, speech  # noqa: E402

NAME = "EasyAndroidDebugHelper"
KIND = speech.processor()
MACHINES = {"x86": 0x14C, "x64": 0x8664, "arm64": 0xAA64}
NOT_NEEDED = ["numpy", "tkinter", "PIL", "pytest", "win32com", "pythoncom", "pywintypes", "win32api", "win32gui", "setuptools", "pip", "pydoc_data", "test"]
TEXTS = ["README.md", "CHANGELOG.md", "LICENSE", "THIRD_PARTY_NOTICES.txt"]


def machine(path: pathlib.Path) -> int:
    """The processor a Windows program or DLL was made for."""
    with open(path, "rb") as f:
        head = f.read(4096)
    return struct.unpack_from("<H", head, struct.unpack_from("<I", head, 0x3C)[0] + 4)[0]


def version_file(path: pathlib.Path):
    numbers = tuple(int(n) for n in (VERSION + ".0").split("."))
    path.write_text(f"""VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
 kids=[StringFileInfo([StringTable('040904B0', [StringStruct('CompanyName', 'Josh Kennedy'), StringStruct('FileDescription', {APP_NAME!r}),
 StringStruct('FileVersion', {VERSION!r}), StringStruct('InternalName', {NAME!r}), StringStruct('LegalCopyright', 'Copyright (c) 2026 Josh Kennedy. MIT License.'),
 StringStruct('OriginalFilename', '{NAME}.exe'), StringStruct('ProductName', {APP_NAME!r}), StringStruct('ProductVersion', {VERSION!r})])]),
 VarFileInfo([VarStruct('Translation', [1033, 1200])])])""", "utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=pathlib.Path)
    out = parser.parse_args().out.resolve()
    if ROOT in [out, *out.parents] or "onedrive" in str(out).lower():
        sys.exit("Choose a folder outside the project and outside OneDrive.")
    work, dist = out / f"work-{KIND}", out / KIND
    for folder in (work, dist):
        shutil.rmtree(folder, ignore_errors=True)
    work.mkdir(parents=True)
    version_file(work / "version.txt")
    (work / "start.py").write_text("import sys\nfrom eadh.__main__ import main\nsys.exit(main())\n", "utf-8")
    line = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed", "--name", NAME, "--log-level", "WARN",
            "--distpath", str(dist), "--workpath", str(work), "--specpath", str(work), "--paths", str(ROOT), "--icon", str(ROOT / "eadh" / "assets" / "app.ico"),
            "--version-file", str(work / "version.txt"), "--add-data", f"{ROOT / 'eadh' / 'data'}{os.pathsep}eadh/data", "--add-data", f"{ROOT / 'eadh' / 'assets'}{os.pathsep}eadh/assets",
            "--collect-submodules", "eadh", "--hidden-import", "comtypes.client", "--hidden-import", "comtypes.stream"]
    for name in NOT_NEEDED:
        line += ["--exclude-module", name]
    subprocess.run([*line, str(work / "start.py")], check=True)
    folder = dist / NAME
    for other in set(MACHINES) - {KIND}:                       # each build keeps only its own NVDA client
        shutil.rmtree(folder / "_internal" / "eadh" / "assets" / "nvda" / other)
    for name in TEXTS:
        shutil.copyfile(ROOT / name, folder / name)

    wrong = [p.name for p in folder.rglob("*") if p.suffix.lower() in (".exe", ".dll", ".pyd") and machine(p) != MACHINES[KIND]]
    if wrong:
        sys.exit(f"Made for another processor: {wrong}")
    result = work / "self-test.json"
    data = work / "data"
    subprocess.run([str(folder / f"{NAME}.exe"), "--self-test", str(result)], check=True, timeout=180, env={**os.environ, "EADH_DATA_DIR": str(data), "EADH_NO_SPEECH": "1"})
    found = json.loads(result.read_text("utf-8"))
    if not found["ok"] or found["processor"] != KIND or found["version"] != VERSION:
        sys.exit(f"The self-test failed: {found}")

    archive = out / f"{NAME}-{VERSION}-portable-{KIND}.zip"
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                z.write(p, pathlib.Path(NAME) / p.relative_to(folder))
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    print(f"{KIND}: {len(found['pages'])} pages, Python {found['python']}, {size // 2**20} MB, zip {archive.stat().st_size // 2**20} MB: {archive}")


if __name__ == "__main__":
    main()
