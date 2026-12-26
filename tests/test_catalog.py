"""Rules r1, r3 and r4: nothing adb or fastboot offers may be missing, and every command must be complete."""
import pathlib
import re
import shutil
import subprocess

import pytest

from eadh import catalog, keys
from eadh.catalog.core import Missing, build, preview

DATA = pathlib.Path(__file__).parent / "data"
COMMANDS = [c for p in catalog.PAGES for c in p.commands]
SAMPLE = {"text": "it's a \"test\" $x", "number": "7", "package": "com.example.app", "permission": "android.permission.DUMP", "appop": "RUN_IN_BACKGROUND", "key": "3",
          "raw": "-a b", "remote": "/sdcard/a b", "open": "C:\\a b\\x.apk", "open_many": ["C:\\a b\\x.apk", "C:\\y.apk"], "save": "C:\\o.zip", "folder": "C:\\f"}


def filled(c, flags=True):
    return {p.key: (flags if p.kind == "flag" else p.choices[-1][0] if p.kind == "choice" else SAMPLE[p.kind]) for p in c.params}


def words(tool):
    return " \n".join(t for c in COMMANDS for x, t in c.steps if x == tool)


def in_catalog(verb, text):
    return re.search(r"(^|\s)" + re.escape(verb) + r"(\s|$|-)", text, re.M)


def test_every_adb_command_is_there():
    text = (DATA / "adb_help.txt").read_text("utf-8")
    verbs = set(re.findall(r"^ ([a-z][\w-]+)", text, re.M)) - {"shell"}
    assert len(verbs) > 35
    have = words("adb") + " " + " ".join(p[0] for c in COMMANDS for x in c.params for p in x.choices)
    have += "\nlogcat " * ("logcat -d" in words("shell"))               # the same program, run through the shell
    missing = {v for v in verbs if not in_catalog(v, have)}
    assert not missing


def test_every_adb_install_option_is_there():
    text = (DATA / "adb_help.txt").read_text("utf-8")
    part = text[text.index("app installation"):text.index(" uninstall")]
    have = str([(x.fmt, x.choices) for c in COMMANDS if c.page == "installing" for x in c.params])
    options = set(re.findall(r"^\s+(-{1,2}[\w-]+)[: \[]", part, re.M)) - {"--fastdeploy", "--force-agent", "--date-check-agent", "--version-check-agent", "--local-agent"}
    assert {o for o in options if o not in have} == set()


def test_every_fastboot_command_is_there():
    text = (DATA / "fastboot_help.txt").read_text("utf-8")
    verbs = set(re.findall(r"^ ([a-z][\w-]+)", text, re.M))
    assert len(verbs) > 18
    have = words("fastboot") + " " + " ".join(p[0] for c in COMMANDS if c.page == "fastboot" for x in c.params for p in x.choices)
    assert not {v for v in verbs if not in_catalog(v, have)}


def test_ids_and_texts():
    ids = [c.id for c in COMMANDS]
    assert len(ids) == len(set(ids)) > 500
    for page in catalog.PAGES:
        assert page.intro and page.commands
        titles = [c.title for c in page.commands]
        assert len(titles) == len(set(titles)), page.title
    for c in COMMANDS:
        used = set(re.findall(r"\{(\w+)\}", " ".join(t for _x, t in c.steps)))
        assert used == {p.key for p in c.params}, c.id
        assert all(p.label for p in c.params) and len({p.label for p in c.params}) == len(c.params), c.id


@pytest.mark.parametrize("flags", [True, False])
def test_every_command_builds(flags):
    for c in COMMANDS:
        for tool, args in build(c, filled(c, flags)):
            assert args and all(isinstance(a, str) and "{" not in a.replace("{}", "") for a in args), c.id
        assert preview(c, filled(c), "ABC")


def test_device_commands_are_valid_shell():
    """Ask a real shell to check the syntax of every device command, with difficult values."""
    sh = shutil.which("sh") or shutil.which("bash") or next((p for p in (r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files\Git\bin\bash.exe") if pathlib.Path(p).exists()), None)
    if not sh:
        pytest.skip("no shell on this PC")
    lines = [args[0] for c in COMMANDS for tool, args in build(c, filled(c)) if tool == "shell"]
    r = subprocess.run([sh, "-n"], input="\n".join(lines).encode(), capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr.decode()


def test_values_are_quoted_and_checked():
    c = next(c for c in COMMANDS if c.title == "Type text")
    assert build(c, {"text": "a'; reboot"})[0][1] == ["input text 'a'\\''; reboot'"]
    with pytest.raises(Missing):
        build(c, {"text": ""})
    c = next(c for c in COMMANDS if c.title == "Uninstall an app")
    with pytest.raises(Missing):
        build(c, {"package": "a; b", "keep": False})


def test_dangerous_commands_ask():
    pattern = re.compile(r"\b(rm|erase|format|remove-user|pm clear(?= )|uninstall|flash|unlock|wipe-super|testharness|disable-user)\b")
    for c in COMMANDS:
        text = " ".join(t for _x, t in c.steps)
        if pattern.search(text) and not re.search(r"get_unlock|cache-only|rm /sdcard/eadh_|dismiss|^getprop", text):
            assert c.warn, c.id


def test_search():
    found = [c.title for _p, c in catalog.search("screenshot")]
    assert found[0].startswith("Take a screenshot")
    assert catalog.search("speech engine") and not catalog.search("") and not catalog.search("zzzz")


def test_key_list_has_no_doubles():
    pressed = [k for key in keys.KEYS for k in key.keys]
    assert len(pressed) == len(set(pressed))
    assert all(len(k.keys) > 1 for k in keys.KEYS if k.keys[0].startswith("F"))            # laptops without F keys
