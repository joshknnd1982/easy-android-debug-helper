"""Run every test: the engine tests and the window tests side by side, the window tests on a hidden desktop."""
import pathlib
import subprocess
import sys
import tempfile

TESTS = pathlib.Path(__file__).resolve().parent
WINDOW = str(TESTS / "gui" / "test_window.py")
CHANGES = "full_access or taking_back or changes_page or reset_one or installed_apps"
PARTS = {
    "engine": [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--ignore", str(TESTS / "gui"), str(TESTS)],
    "names": [sys.executable, str(TESTS / "run_gui.py"), WINDOW, "-k", "has_a_name"],
    "tab key": [sys.executable, str(TESTS / "run_gui.py"), WINDOW, "-k", "real_tab"],
    "changes": [sys.executable, str(TESTS / "run_gui.py"), WINDOW, "-k", CHANGES],
    "windows": [sys.executable, str(TESTS / "run_gui.py"), WINDOW, "-k", f"not has_a_name and not real_tab and not ({CHANGES})"],
}

if __name__ == "__main__":
    # comtypes writes a helper file at its first use. Made here once, so that the parts do not all write it at the same time.
    subprocess.run([sys.executable, "-c", "from comtypes.client import GetModule; GetModule('oleacc.dll')"], check=True)
    running = []
    for name, line in PARTS.items():
        out = tempfile.TemporaryFile()
        running.append((name, out, subprocess.Popen(line, stdout=out, stderr=subprocess.STDOUT, cwd=TESTS.parent)))
    bad = 0
    for name, out, process in running:
        code = process.wait()
        out.seek(0)
        text = out.read().decode("utf-8", "replace").strip()
        print(f"--- {name}: {'passed' if code == 0 else 'FAILED'}\n{text if code else text.splitlines()[-1] if text else ''}")
        bad += code != 0
    sys.exit(1 if bad else 0)
