"""Install the program from its setup file, use it, update it and remove it, and look whether everything is as promised.

python release/check_install.py SETUP.exe [--tools]

The program itself runs on a separate, invisible desktop. --tools also downloads Google's tools into the program's own
folder and starts a real adb server from there, to see that closing and uninstalling leave nothing behind.
"""
import argparse
import ctypes
import os
import pathlib
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import winreg

import win32con
import win32gui
import win32process
import win32service

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eadh import APP_ID, VERSION, WINDOW_TITLE  # noqa: E402

EXE = "EasyAndroidDebugHelper.exe"
GUID = "{B3D0C7E4-52A9-4F1B-9E66-7A1C48D25F90}_is1"
MENU = pathlib.Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Easy Android Debug Helper"
DATA = pathlib.Path(os.environ["LOCALAPPDATA"]) / APP_ID
MACHINES = {0x14C: "x86", 0x8664: "x64", 0xAA64: "arm64"}
FAILED, STARTED = [], []


def check(what, ok, more=""):
    print(f"{'ok    ' if ok else 'FAILED'} {what} {more if not ok else ''}".rstrip(), flush=True)
    if not ok:
        FAILED.append(what)


def native():
    kernel, machine, mine = ctypes.windll.kernel32, ctypes.c_ushort(), ctypes.c_ushort()
    kernel.IsWow64Process2(ctypes.c_void_p(-1), ctypes.byref(mine), ctypes.byref(machine))
    return MACHINES.get(machine.value, platform.machine())


def kind(path):
    head = path.read_bytes()[:4096]
    return MACHINES.get(struct.unpack_from("<H", head, struct.unpack_from("<I", head, 0x3C)[0] + 4)[0])


def running(folder):
    """Programs that were started from a folder. Windows can know a folder by a second, real name."""
    names = tuple({str(folder).lower() + "\\", str(folder.resolve()).lower() + "\\"} | {str(p.resolve().parent).lower() + "\\" for p in folder.glob("*.exe")})
    found = []
    for pid in win32process.EnumProcesses():
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if handle:
            size, name = ctypes.c_ulong(1024), ctypes.create_unicode_buffer(1024)
            if ctypes.windll.kernel32.QueryFullProcessImageNameW(ctypes.c_void_p(handle), 0, name, ctypes.byref(size)) and name.value.lower().startswith(names):
                found.append(name.value)
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))
    return found


def wait(until, seconds):
    end = time.monotonic() + seconds
    while not until() and time.monotonic() < end:
        time.sleep(0.1)
    return until()


def setup(exe, folder, *more):
    return subprocess.run([str(exe), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER", f"/DIR={folder}", *more], timeout=170).returncode


def uninstall(folder, *more):
    code = subprocess.run([str(folder / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", *more], timeout=120).returncode
    wait(lambda: not folder.exists(), 30)
    return code


def listed():
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{GUID}"))
        return True
    except OSError:
        return False


class Started:
    """The installed program on its own desktop."""
    def __init__(self, exe):
        self.name = f"eadh_install_{os.getpid()}_{time.monotonic_ns()}"
        self.desktop = win32service.CreateDesktop(self.name, 0, win32con.GENERIC_ALL, None)
        info = win32process.STARTUPINFO()
        info.lpDesktop = self.name
        STARTED.append(self)
        self.process = win32process.CreateProcess(str(exe), f'"{exe}"', None, None, False, 0, None, tempfile.gettempdir(), info)[0]

    def windows(self):
        try:
            everything = self.desktop.EnumDesktopWindows()
        except win32service.error:                              # no window yet
            return []
        return [w for w in everything if win32gui.GetWindowText(w) == WINDOW_TITLE and win32gui.IsWindowVisible(w)]

    def ended(self):
        return win32process.GetExitCodeProcess(self.process) != 259


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("setup", type=pathlib.Path)
    parser.add_argument("--tools", action="store_true")
    args = parser.parse_args()
    if listed() or MENU.exists():
        sys.exit("The program is already installed on this PC. This check would remove it, so it stops here.")
    os.environ["EADH_NO_SPEECH"] = "1"
    os.environ["ANDROID_ADB_SERVER_PORT"] = "5049"             # never touch an adb server that somebody uses
    exe = args.setup.resolve()
    temp = tempfile.mkdtemp(prefix="eadh it's a test ")
    try:
        everything(exe, temp, args)
    finally:                                                   # also after an error: nothing of this check stays on the PC
        for program in STARTED:
            if not program.ended():
                win32process.TerminateProcess(program.process, 1)
        left = pathlib.Path(temp) / "Easy Android Debug Helper"
        if listed() and (left / "unins000.exe").exists():
            uninstall(left, "/DELETEUSERDATA=1")
        shutil.rmtree(temp, ignore_errors=True)
    print(f"{len(FAILED)} problems" if FAILED else "Everything is as promised.")
    return 1 if FAILED else 0


def everything(exe, temp, args):
    full = pathlib.Path(temp) / "full"
    full.mkdir()
    (full / "letter.txt").write_text("important")
    check("setup refuses a folder that holds other files", setup(exe, full) != 0 and [p.name for p in full.iterdir()] == ["letter.txt"])

    folder = pathlib.Path(temp) / "Easy Android Debug Helper"
    check("setup ends well", setup(exe, folder) == 0)
    check("the right build is installed", (folder / EXE).exists() and kind(folder / EXE) == native() == kind(next((folder / "_internal").glob("python3*.dll"))), f"{native()}")
    check("documents are there", all((folder / n).exists() for n in ("README.md", "CHANGELOG.md", "LICENSE", "THIRD_PARTY_NOTICES.txt")))
    links = sorted(p.stem for p in MENU.glob("*.lnk"))
    check("the Start menu has all entries", len(links) == 5 and "Android speech rescue" in links, links)
    check("Windows lists the program", listed())
    result = pathlib.Path(temp) / "self-test.json"
    code = subprocess.run([str(folder / EXE), "--self-test", str(result)], timeout=120).returncode
    check("the installed program opens every page", code == 0 and f'"version": "{VERSION}"' in result.read_text("utf-8"))

    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "settings.json").write_text('{"asked_install": true}', "utf-8")
    tools = DATA / "platform-tools"
    if args.tools:
        from eadh import tools_install
        tools_install.install()
        check("Google's tools are installed", (tools / "adb.exe").exists())
    program = Started(folder / EXE)
    check("the window opens", wait(lambda: bool(program.windows()), 40))
    if args.tools:
        check("it starts adb by itself", wait(lambda: bool(running(tools)), 30))
    time.sleep(2)
    win32gui.PostMessage(program.windows()[0], win32con.WM_CLOSE, 0, 0)
    check("closing ends the program", wait(program.ended, 20))
    check("closing leaves nothing running", wait(lambda: not running(folder) and not running(tools), 10), running(folder) + running(tools))

    (folder / "_internal" / "old library.dll").write_text("from an older version")
    check("an update installs over it", setup(exe, folder) == 0 and not (folder / "_internal" / "old library.dll").exists())
    program = Started(folder / EXE)
    wait(lambda: bool(program.windows()), 40)
    if args.tools:
        wait(lambda: bool(running(tools)), 30)
    check("uninstall ends well while the program runs", uninstall(folder) == 0)
    check("the program folder is gone", not folder.exists(), list(folder.rglob("*"))[:5] if folder.exists() else "")
    check("nothing runs any more", wait(lambda: program.ended() and not running(tools), 5))
    check("the downloaded tools are gone", wait(lambda: not tools.exists(), 15))
    check("the Start menu is clean", not MENU.exists())
    check("Windows does not list it any more", not listed())
    check("the settings are kept", (DATA / "settings.json").exists())

    setup(exe, folder)
    uninstall(folder, "/DELETEUSERDATA=1")
    check("settings go when asked for", wait(lambda: not DATA.exists(), 15) and not folder.exists())
    shutil.rmtree(full)


if __name__ == "__main__":
    sys.exit(main())
