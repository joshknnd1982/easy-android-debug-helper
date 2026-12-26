"""Run the window tests on a separate, invisible Windows desktop, so they never disturb the person at the PC or their
screen reader. Usage: python tests/run_gui.py [pytest arguments]"""
import os
import pathlib
import subprocess
import sys
import tempfile

import win32con
import win32event
import win32process
import win32service

HERE = pathlib.Path(__file__).resolve().parent


def main(args, seconds=240):
    name = f"eadh_test_{os.getpid()}"
    desktop = win32service.CreateDesktop(name, 0, win32con.GENERIC_ALL, None)
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "out.txt")
        info = win32process.STARTUPINFO()
        info.lpDesktop = name
        script = "soak.py" if args[:1] == ["--soak"] else "start.py"
        line = subprocess.list2cmdline([sys.executable, str(HERE / "gui" / script), out, *(args[1:] if script == "soak.py" else args)])
        process, _t, _p, _i = win32process.CreateProcess(None, line, None, None, False, 0, None, str(HERE.parent), info)
        if win32event.WaitForSingleObject(process, seconds * 1000) != win32event.WAIT_OBJECT_0:
            win32process.TerminateProcess(process, 99)
            win32event.WaitForSingleObject(process, 5000)
        code = win32process.GetExitCodeProcess(process)
        try:
            print(pathlib.Path(out).read_text("utf-8", errors="replace"))
        except OSError:
            print("the tests wrote nothing")
    desktop.CloseDesktop()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
