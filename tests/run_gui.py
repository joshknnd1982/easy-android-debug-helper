"""Run the window tests on a separate, invisible Windows desktop, so they never disturb the person at the PC or their
screen reader. Usage: python tests/run_gui.py [pytest arguments]

--keys presses real keys. Then the new desktop is brought to the front, so it only runs on GitHub's test machines.

On Linux the separate desktop is an X server without a screen, with its own keyboard (linux/ci/desktop.sh)."""
import os
import pathlib
import subprocess
import sys
import tempfile

if sys.platform == "win32":
    import win32con
    import win32event
    import win32process
    import win32service

HERE = pathlib.Path(__file__).resolve().parent


def script(args):
    """The file that runs on the other desktop, and what it is told."""
    name = {"--keys": "real_keys.py", "--soak": "soak.py"}.get(args[0] if args else "", "start.py")
    return str(HERE / "gui" / name), args if name == "start.py" else args[1:]


def on_linux(args, seconds=400):
    file, more = script(args)
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "out.txt")
        line = ["bash", str(HERE.parent / "linux" / "ci" / "desktop.sh"), sys.executable, "-X", "faulthandler", file, out, *more]
        try:
            r = subprocess.run(line, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=seconds, cwd=HERE.parent)
            code, words = r.returncode, r.stdout
        except subprocess.TimeoutExpired as e:
            code, words = 99, e.stdout or b""
        text = pathlib.Path(out).read_text("utf-8", errors="replace") if os.path.exists(out) else "the tests wrote nothing"
        print(words.decode("utf-8", "replace")[-3000:] + text if code else text)
    return code


def main(args, seconds=240):
    if sys.platform != "win32":
        return on_linux(args)
    keys = args[:1] == ["--keys"]
    if keys and os.environ.get("GITHUB_ACTIONS") != "true":
        sys.exit("This test takes over the keyboard and the screen. It only runs on GitHub's test machines.")
    name = f"eadh_test_{os.getpid()}"
    desktop = win32service.CreateDesktop(name, 0, win32con.GENERIC_ALL, None)
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "out.txt")
        info = win32process.STARTUPINFO()
        info.lpDesktop = name
        file, more = script(args)
        line = subprocess.list2cmdline([sys.executable, file, out, *more])
        if keys:
            front = win32service.OpenInputDesktop(0, False, win32con.MAXIMUM_ALLOWED)
            desktop.SwitchDesktop()
        process, _t, _p, _i = win32process.CreateProcess(None, line, None, None, False, 0, None, str(HERE.parent), info)
        if win32event.WaitForSingleObject(process, seconds * 1000) != win32event.WAIT_OBJECT_0:
            win32process.TerminateProcess(process, 99)
            win32event.WaitForSingleObject(process, 5000)
        code = win32process.GetExitCodeProcess(process)
        if keys:
            front.SwitchDesktop()
        try:
            print(pathlib.Path(out).read_text("utf-8", errors="replace"))
        except OSError:
            print("the tests wrote nothing")
    desktop.CloseDesktop()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
