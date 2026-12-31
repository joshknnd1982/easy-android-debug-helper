"""Run every test: the engine tests and the window tests side by side, the window tests on a hidden desktop."""
import concurrent.futures
import os
import pathlib
import subprocess
import sys
import tempfile

TESTS = pathlib.Path(__file__).resolve().parent
WINDOW, DEVICE = str(TESTS / "gui" / "test_window.py"), str(TESTS / "gui" / "test_device_pages.py")
CHANGES = "full_access or taking_back or changes_page or reset_one or installed_apps"


def gui(file, choice="", part="1/1"):
    return [sys.executable, str(TESTS / "run_gui.py"), file, "--part", part, *(["-k", choice] if choice else [])]


PARTS = {       # the longest first
    **{f"windows {n}": gui(WINDOW, f"not has_a_name and not real_tab and not ({CHANGES})", f"{n}/3") for n in (1, 2, 3)},
    "changes": gui(WINDOW, CHANGES),
    "names": gui(WINDOW, "has_a_name"),
    **{f"tab key {n}": gui(WINDOW, "real_tab", f"{n}/2") for n in (1, 2)},
    **{f"device pages {n}": gui(DEVICE, "", f"{n}/2") for n in (1, 2)},
    "store page": gui(str(TESTS / "gui" / "test_store_page.py")),
    "reset page": gui(str(TESTS / "gui" / "test_reset_page.py")),
    "engine": [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--ignore", str(TESTS / "gui"), str(TESTS)],
}
AT_ONCE = max(4, min(len(PARTS), (os.cpu_count() or 4) // 2 + 2))        # more would only slow each other down


def run(line):
    with tempfile.TemporaryFile() as out:
        code = subprocess.run(line, stdout=out, stderr=subprocess.STDOUT, cwd=TESTS.parent).returncode
        out.seek(0)
        return code, out.read().decode("utf-8", "replace").strip()


if __name__ == "__main__":
    if sys.platform == "win32":     # comtypes writes a helper file at its first use. Made here once, so that the parts do not all write it at the same time.
        subprocess.run([sys.executable, "-c", "from comtypes.client import GetModule; GetModule('oleacc.dll')"], check=True)
    parts = dict(list(PARTS.items())[int(sys.argv[1]) - 1::int(sys.argv[2])] if len(sys.argv) == 3 else PARTS)          # 2 3: the second of three shares, on another machine
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        for name, (code, text) in zip(parts, pool.map(run, parts.values())):
            print(f"--- {name}: {'passed' if code == 0 else 'FAILED'}\n{text if code else text.splitlines()[-1] if text else ''}")
            bad += code != 0
    sys.exit(1 if bad else 0)
