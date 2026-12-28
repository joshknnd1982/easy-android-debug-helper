"""Make the release texts and checksums from the files that GitHub built and tested.

python release/publish.py FOLDER          FOLDER holds the setup file and the three portable zips
Writes CHANGELOG-<version>.md, SHA256SUMS.txt and notes.md into FOLDER.
"""
import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eadh import ISSUES_URL, REPO_URL, VERSION  # noqa: E402

KINDS = {"setup": "the installer, for every PC. This is the one to choose",
         "portable-x64": "without installation, 64-bit Intel and AMD", "portable-x86": "without installation, 32-bit", "portable-arm64": "without installation, ARM64"}


def main():
    folder = pathlib.Path(sys.argv[1])
    names = {k: f"EasyAndroidDebugHelper-{VERSION}-{k}" + (".exe" if k == "setup" else ".zip") for k in KINDS}
    sums = {n: hashlib.sha256((folder / n).read_bytes()).hexdigest().upper() for n in names.values()}
    part = (ROOT / "CHANGELOG.md").read_text("utf-8").split(f"## {VERSION}", 1)[1].split("\n## ")[0]
    part = f"## {VERSION}{part}".strip() + "\n"
    write = lambda name, text: (folder / name).write_text(text, "utf-8", newline="\n")      # noqa: E731
    write(f"CHANGELOG-{VERSION}.md", "# Changelog of Easy Android Debug Helper\n\n" + part)
    write("SHA256SUMS.txt", "".join(f"{s}  {n}\n" for n, s in sums.items()))
    files = "\n".join(f"- `{names[k]}`: {text}." for k, text in KINDS.items())
    checks = "\n".join(f"- `{n}`\n  `{s}`" for n, s in sums.items())
    write("notes.md", f"""Easy Android Debug Helper makes adb easy to use with NVDA, JAWS and Narrator. It gives Android screen readers and speech engines full access without root or Shizuku, takes all changes back when you want to start over, sets up a new screen reader and speech engine for you, brings speech back when a phone goes silent or cannot be understood, explains every error in plain English with a workaround, uninstalls bloatware but protects important system apps, reads the device's screen on your PC, installs many apps at once, and erases a device from your PC with one button and one question. Screen readers, speech engines and other apps that it installs appear installed from Google Play.

{part}
## Which file

{files}

Windows 10 and Windows 11. Nothing else is needed. On its first start the program offers to download Google's Android tools.

Windows may say that it protected your PC, because the program is new and has no paid certificate. Choose More info, then Run anyway.

## Tested, and not tested

GitHub's machines tested this version on 64-bit Windows, with the 32-bit program, and on a real ARM64 PC: every page, every control's name, the Tab order, the keys that work on every page with real key presses, installing, updating and uninstalling. Google's real adb was used.

**It has not been tried on a real Android device.** The author has none. What a device does was simulated, and commands were checked in Android's source code. Only the factory reset was also tried on Google's virtual phones, with Android 14 and Android 17: they were really erased. Also not tested: Windows 10 itself (the test PCs had Windows 11 and Windows Server) and speech with JAWS. If something does not work on yours, please tell us.

## Report a problem

[Open an issue]({ISSUES_URL}). Say which device, which Android version and what happened. The button Save problem report writes a file that helps. Pull requests are welcome too. The [read me]({REPO_URL}#readme) describes everything.

## SHA-256 checksums

{checks}
""")
    print((folder / "SHA256SUMS.txt").read_text("utf-8"))


if __name__ == "__main__":
    main()
