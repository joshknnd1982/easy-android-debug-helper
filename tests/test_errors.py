"""Every error of a command line tool must reach the person in plain English, with something to do about it."""
import re
import urllib.error
import zipfile

import pytest

from eadh import adb, catalog, errors

# (text exactly as adb, fastboot, Android, scrcpy or Windows writes it, words that the answer must have)
REAL = [
    ("adb.exe: device unauthorized.\nThis adb server's $ADB_VENDOR_KEYS is not set\nTry 'adb kill-server' if that seems wrong.", "Always allow"),
    ("failed to authenticate to 192.168.1.20:5555", "Always allow"),
    ("adb.exe: no devices/emulators found", "No device is connected"),
    ("adb.exe: device 'R58M123' not found", "No device is connected"),
    ("adb.exe: more than one device/emulator", "Ctrl+D"),
    ("adb.exe: device offline", "plug it in again"),
    ("error: closed", "connection to the device broke"),
    ("adb server version (40) doesn't match this client (41); killing...", "Close the other program"),
    ("* daemon not running; starting now at tcp:5037\n* failed to start daemon\nerror: cannot connect to daemon", "did not start"),
    ("cannot connect to 192.168.1.9:5555: No connection could be made because the target machine actively refused it. (10061)", "same Wi-Fi network"),
    ("failed to connect to '192.168.1.9:37123': Operation timed out", "same Wi-Fi network"),
    ("cannot resolve host 'myphone' and port 5555: No such host is known. (11001)", "typing mistakes"),
    ("cannot connect to 10.0.0.9:5555: A socket operation was attempted to an unreachable network. (10051)", "VPN"),
    ("error: protocol fault (couldn't read status message): No error", "new code"),
    ("Failed: Wrong password or connection was dropped.", "new code"),
    ("Failed: Unable to start pairing client.", "new code"),
    ("adb.exe: error: cannot bind listener: Only one usage of each socket address is normally permitted. (10048)", "another port number"),
    ("adb.exe: error: listener 'tcp:5000' not found", "List forwarded ports"),
    ("adb: error: cannot stat 'C:\\x.apk': No such file or directory", "on this PC"),
    ("adb: error: failed to copy 'a.txt' to '/system/a.txt': remote couldn't create file: Read-only file system", "/sdcard/Download"),
    ("adb: error: failed to copy 'a' to '/data/a': remote couldn't create file: Permission denied", "/sdcard"),
    ("adb: error: failed to stat remote object '/sdcard/zzz': No such file or directory", "does not exist"),
    ("adb: error: cannot create 'C:\\a:b.txt': Invalid argument", "without the signs"),
    ("adb: error: failed to copy 'big' to '/sdcard/big': remote write failed: No space left on device", "Free space by trimming all caches"),
    ("adb.exe: failed to install x.apk: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: Existing package com.x signatures do not match newer version; ignoring!]", "Uninstall the installed one first"),
    ("adb.exe: failed to install x.apk: Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]", "free space"),
    ("adb.exe: failed to install x.apk: Failure [INSTALL_FAILED_VERSION_DOWNGRADE: Downgrade detected: Update version code 5 is older than current 6]", "whether to replace the app"),
    ("Error: not enough space for a copy of the old app", "free space"),
    ("java.lang.SecurityException: Caller does not have same cert as new installer package com.android.vending", "not signed by the same maker"),
    ("adb.exe: failed to install x.apk: Failure [INSTALL_PARSE_FAILED_NOT_APK: Failed to parse /data/app/base.apk]", "Download it again"),
    ("adb.exe: failed to install x.apk: Failure [INSTALL_FAILED_DEPRECATED_SDK_VERSION: App package must target at least SDK version 24, but found 19]", "very old apps"),
    ("Error: Could not access the Package Manager.  Is the system running?", "Wait a minute"),
    ("cmd: Can't find service: package", "Wait a minute"),
    ("Failure [DELETE_FAILED_INTERNAL_ERROR]", "Uninstall apps page"),
    ("Failure [DELETE_FAILED_DEVICE_POLICY_MANAGER]", "Device admin apps"),
    ("Failure [not installed for 0]", "List installed apps"),
    ("Exception occurred while executing 'grant':\njava.lang.IllegalArgumentException: Unknown package: com.zzz\n\tat com.android.server.pm.Foo.bar(Foo.java:12)", "no app with this name"),
    ("java.lang.SecurityException: Package com.x has not requested permission android.permission.CAMERA", "does not ask"),
    ("java.lang.SecurityException: Permission android.permission.BLUETOOTH requested by com.x is not a changeable permission type", "does not ask"),
    ("java.lang.IllegalArgumentException: Unknown permission: android.permission.FOO", "does not know this permission"),
    ("java.lang.SecurityException: grantRuntimePermission: Neither user 2000 nor current process has android.permission.GRANT_RUNTIME_PERMISSIONS.", "Xiaomi"),
    ("java.lang.SecurityException: Permission denial: writing to settings requires:android.permission.WRITE_SECURE_SETTINGS", "Xiaomi"),
    ("java.lang.SecurityException: Injecting input events requires the caller (or the source of the instrumentation, if any) to have the INJECT_EVENTS permission.", "Xiaomi"),
    ("java.lang.SecurityException: Shell cannot change component state for com.x/null to 2", "protects this app"),
    ("java.lang.SecurityException: Cannot disable a protected package: com.x", "protects this app"),
    ("cmd: Can't find service: blob_store", "does not have this command"),
    ("/system/bin/sh: foo: inaccessible or not found", "does not have this command"),
    ("Unknown command: set-something", "does not have this command"),
    ("No shell command implementation.", "does not have this command"),
    ("/system/bin/sh: syntax error: unexpected ')'", "quotes"),
    ("Error: Activity class {com.x/com.x.Main} does not exist.", "no app or screen"),
    ("Starting: Intent { act=foo }\nError: Activity not started, unable to resolve Intent { act=foo flg=0x10000000 }", "no app or screen"),
    ("** No activities found to run, monkey aborted.", "no app or screen"),
    ("java.lang.SecurityException: Permission Denial: starting Intent { cmp=com.x/.A } from null (pid=1, uid=2000) not exported from uid 10123", "Open the app"),
    ("Error: app is in background uid null", "Open the app"),
    ("java.lang.IllegalStateException: Not allowed to set the device owner because there are already some accounts on the device.", "accounts"),
    ("adbd cannot run as root in production builds", "F7"),
    ("run-as: package not debuggable: com.x", "test versions"),
    ("Bad arguments", "missing"),
    ("java.lang.NumberFormatException: For input string: \"abc\"", "digits"),
    ("java.lang.NullPointerException: Attempt to get length of null array", "cannot type"),
    ("ERROR: null root node returned by UiTestAutomationBridge.", "screen may be off"),
    ("ERROR: could not get idle state.", "moves all the time"),
    ("cmd: Failure calling service package: Broken pipe (32)", "Restart the device"),
    ("error: the command took too long and was stopped.", "in time"),
    ("< waiting for any device >", "Restart to the bootloader (fastboot)"),
    ("FAILED (remote: 'Flashing is not allowed in Lock State')\nfastboot: error: Command failed", "bootloader is locked"),
    ("FAILED (remote: 'flashing unlock is not allowed')\nfastboot: error: Command failed", "OEM unlocking"),
    ("FAILED (remote: 'unknown command')\nfastboot: error: Command failed", "other mode"),
    ("FAILED (remote: 'No such partition.')\nfastboot: error: Command failed", "no partition"),
    ("fastboot: error: cannot load 'boot.img': No such file or directory", "on this PC"),
    ("FAILED (Status read failed (Too many links))\nfastboot: error: Command failed", "Do not turn the device off"),
    ("ERROR: Could not find any ADB device", "No device is connected"),
    ("ERROR: Multiple (2) ADB devices:", "Ctrl+D"),
    ("ERROR: Server connection failed", "smaller picture"),
    ("No package found matching input criteria.", "maker's own web page"),
    ("ERROR: JAVA_HOME is not set and no 'java' command could be found in your PATH.", "Java"),
    ("Error: LinkageError java.lang.UnsupportedClassVersionError: com/android/x has been compiled by a more recent version", "newer Java"),
    ("PANIC: Cannot find AVD system path.", "emulator"),
]
CODES = sorted({m for m in re.findall(r"\b((?:INSTALL|DELETE)_(?:PARSE_)?FAILED_\w+|INSTALL_ACTIVATION_FAILED)", """
INSTALL_FAILED_ALREADY_EXISTS INSTALL_FAILED_INVALID_APK INSTALL_FAILED_INVALID_URI INSTALL_FAILED_DUPLICATE_PACKAGE INSTALL_FAILED_NO_SHARED_USER
INSTALL_FAILED_SHARED_USER_INCOMPATIBLE INSTALL_FAILED_REPLACE_COULDNT_DELETE INSTALL_FAILED_DEXOPT INSTALL_FAILED_NEWER_SDK INSTALL_FAILED_TEST_ONLY
INSTALL_FAILED_CPU_ABI_INCOMPATIBLE INSTALL_FAILED_VERIFICATION_TIMEOUT INSTALL_FAILED_PACKAGE_CHANGED INSTALL_FAILED_UID_CHANGED INSTALL_FAILED_ABORTED
INSTALL_FAILED_BAD_DEX_METADATA INSTALL_FAILED_BAD_SIGNATURE INSTALL_FAILED_OTHER_STAGED_SESSION_IN_PROGRESS INSTALL_FAILED_BAD_PERMISSION_GROUP
INSTALL_ACTIVATION_FAILED INSTALL_PARSE_FAILED_BAD_MANIFEST INSTALL_PARSE_FAILED_RESOURCES_ARSC_COMPRESSED INSTALL_PARSE_FAILED_INCONSISTENT_CERTIFICATES
DELETE_FAILED_USER_RESTRICTED DELETE_FAILED_OWNER_BLOCKED DELETE_FAILED_ABORTED DELETE_FAILED_USED_SHARED_LIBRARY DELETE_FAILED_APP_PINNED DELETE_FAILED_FOR_CHILD_PROFILE""")})


@pytest.mark.parametrize("text, words", REAL, ids=[t[:40] for t, _w in REAL])
def test_real_errors_get_plain_words_and_a_workaround(text, words):
    found = errors.problem(text, 1)
    assert found.known and words.lower() in str(found).lower(), str(found)
    assert errors.DO in str(found) and adb.looks_failed(1, text)


@pytest.mark.parametrize("code", CODES)
def test_every_install_and_uninstall_code_is_known(code):
    assert errors.problem(f"Failure [{code}: something]", 1).known


@pytest.mark.parametrize("out, code", [("", 1), ("", None), ("", 0), ("", 255), ("", 127), ("", -2), ("   \n\n", 7), ("zork", 1), ("\0\0", 1), ("%s {x} [y] \\1", 3), ("a" * 100000, 1), ("ошибка", 1), ("", 3221225781)])
def test_an_unknown_error_still_gets_an_answer(out, code):
    words = errors.tell(out, code)
    assert errors.DO in words and len(words.split(errors.DO)[1]) > 30 and len(words) < 900
    assert str(errors.of(adb.Result(code or 0, out))) == words


def test_an_unknown_error_repeats_what_the_tool_said_but_not_when_it_is_private():
    text = "Exception occurred while executing 'x':\ncom.maker.OddException: the frobnicator is stuck\n\tat com.maker.X.y(X.java:1)"
    assert "The device said: the frobnicator is stuck." in errors.tell(text, 1)
    assert "frobnicator" not in errors.tell(text, 1, quote=False) and "frobnicator" not in adb.Result(1, text).why_private
    assert "Fastboot said" in errors.tell("odd thing failed", 1, "fastboot")
    assert errors.tool_of([r"C:\x\adb.exe", "-s", "1", "shell", "ls"]) == "shell" and errors.tool_of([r"C:\x\adb.exe", "push", "a", "b"]) == "adb"
    assert errors.tool_of(["cmd.exe", "/d", "/c", r"C:\sdk\apksigner.bat", "verify"]) == "apksigner"


def every_text():
    out = [f"{errors._tidy(what)} {errors._tidy(do)}" for _p, what, do in errors.KNOWN]
    out += [f"{errors._tidy(a)} {errors._tidy(b)}" for a, b in [*errors.CODES.values(), *errors.WINDOWS.values()]]
    return out + [errors.not_installed(t) for t in ("adb", "scrcpy", "winget", "aapt2")] + [errors.NO_ANSWER, errors.tell("", 1), errors.waiting("< waiting for any device >")]


def test_the_words_fit_a_person_who_does_not_see():
    for text in every_text():
        assert not re.search(r"\b(look at|see|click|(?<!double )tap|icon|green|red|screenshot|grayed|blue)\b", text, re.I), text
        assert "[" not in text and "  " not in text and ",." not in text and ",," not in text and text.endswith("."), text
        assert len(text) < 620, text


def test_the_named_commands_pages_and_buttons_exist():
    titles = {c.title for p in catalog.PAGES for c in p.commands}
    for _p, what, do in errors.KNOWN:
        for name in re.findall(r"\[([^\]]+)\]", what + do):
            assert name in titles, name
    from eadh.ui import checkup_page, notices_page, origin_page, pages, removal_page, screen_page
    known = {p.title for p in catalog.PAGES} | {k.title for m in (pages, screen_page, notices_page, checkup_page, removal_page, origin_page) for k in vars(m).values() if isinstance(k, type) and getattr(k, "title", "")}
    for text in every_text():
        for name in re.findall(r"\b(?:the|the page) ((?:[A-Z][\w-]*)(?: [\w-]+){0,6}?) page\b", text):
            assert name in known, (name, text)


def test_windows_and_internet_errors():
    denied = PermissionError(13, "Permission denied")
    denied.winerror = 5
    assert "Documents" in errors.of_exception(denied)
    assert "internet connection" in errors.of_exception(urllib.error.URLError("[Errno 11001] getaddrinfo failed"))
    assert "date and time" in errors.of_exception(urllib.error.URLError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"))
    assert "404" in errors.of_exception(urllib.error.HTTPError("https://x", 404, "Not Found", {}, None))
    assert "Download it again" in errors.of_exception(zipfile.BadZipFile("File is not a zip file"))
    assert "internet connection" in errors.of_exception(TimeoutError("timed out"))
    odd = errors.of_exception(KeyError("abc"))
    assert "This program itself had a problem" in odd and "Save problem report" in odd


def test_a_missing_tool_and_a_tool_that_waits(monkeypatch):
    a = adb.Adb("")
    monkeypatch.setattr(a, "exe", lambda tool="adb": "")            # GitHub's test PCs have this tool
    r = a.run(["x"], tool="aapt2")
    assert not r.ok and "Android Studio" in r.why
    assert "Restart to the bootloader (fastboot)" in errors.tell("< waiting for any device >\n\nerror: the command took too long and was stopped.", 1, "fastboot")
    assert "tool on this PC" in errors.tell("error: unknown subcommand 'x'.\naapt2 [subcommand] [options] files...", 4294967295, "aapt2")
    assert "Unlock" not in errors.tell("zork", 1, "aapt2") and "Unlock" in errors.tell("zork", 1, "adb")
    assert "Escape" in errors.waiting("< waiting for any device >\n") and errors.waiting("Sending 'boot' OKAY") == ""


def test_the_same_advice_comes_only_once_and_the_main_reason_is_found():
    once = errors.Once()
    a, b = (f"{name}: not granted. {errors.tell('INJECT_EVENTS', 1)}" for name in ("Camera", "Microphone"))
    assert once(a) == a and once(b) == "Microphone: not granted. " + errors.what(errors.tell("INJECT_EVENTS", 1))
    odd = "Files: not granted. " + errors.tell("zork", 1)
    assert "Xiaomi" in errors.main_reason([odd, a, b]) and errors.main_reason(["Camera: granted."]) == ""
    assert errors.on_lines(a).splitlines()[1].startswith(errors.DO)
