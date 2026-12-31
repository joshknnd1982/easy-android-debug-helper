"""Real errors of Google's real adb and fastboot, without a device. GitHub's test PCs have these tools; elsewhere it is skipped."""
import pytest

from eadh import adb, errors
from eadh.system import either

FOLDER = adb.find_platform_tools("")
pytestmark = pytest.mark.skipif(not FOLDER, reason="Android's platform tools are not on this PC")
CASES = [
    ("adb", ["shell", "ls"], "No device is connected"),
    ("adb", ["-s", "nothing", "shell", "ls"], "No device is connected"),
    ("adb", ["connect", "127.0.0.1:1"], "wireless debugging"),
    ("adb", ["connect", "no-such-host.invalid:5555"], "Check the address"),
    ("adb", ["pair", "127.0.0.1:1", "123456"], "Pair device with pairing code"),
    ("adb", ["push", "C:/nothing.txt", "/sdcard/"], ""),
    ("adb", ["forward", "--remove", "tcp:1"], ""),
    ("adb", ["no-such-command"], "check the spelling"),
    ("adb", ["install"], "missing"),
    ("adb", ["tcpip", "abc"], "port"),
    ("fastboot", ["flash", "boot", "C:/nothing.img"], ""),
    ("fastboot", ["getvar", "all"], "Restart to the bootloader (fastboot)"),
    ("sqlite3", [either("C:/Windows/win.ini", __file__), "select * from sqlite_master;"], ""),
]


@pytest.fixture(scope="module")
def tools():
    a = adb.Adb(FOLDER)
    yield a
    a.stop_server()


@pytest.mark.parametrize("tool, args, words", CASES, ids=[" ".join([t, *a])[:40] for t, a, _w in CASES])
def test_a_real_error_is_explained(tools, tool, args, words):
    if not tools.exe(tool):
        pytest.skip(f"{tool} is not on this PC")
    r = tools.run(args, tool=tool, timeout=5 if tool == "fastboot" else 60)
    print(r.code, repr(r.out[-600:]), "->", r.why)
    assert not r.ok and errors.DO in r.why
    assert errors.find(r.out) and words.lower() in r.why.lower(), (r.code, r.out[-600:], r.why)
