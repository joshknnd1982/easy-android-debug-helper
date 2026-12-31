"""The device's screen, its notifications, the check-up, the settings file and the explained permissions."""
import pathlib
import re

import pytest
from fake import PERM, FakeAdb, FakePhone

from eadh import changes, checkup, log, notices, permissions, screen
from eadh.system import LINUX

DATA = pathlib.Path(__file__).parent / "data"
VIEW = (DATA / "screen.xml").read_text("utf-8")


def connect(**more):
    phone = FakePhone(**more)
    a = FakeAdb(phone)
    return phone, a, lambda c: a.shell(c, phone.serial)


# ----- the screen

def test_screen_is_read_like_a_screen_reader_does():
    s = screen.parse(VIEW)
    assert s.app == "com.example.shop" and s.size == (1080, 2400) and not s.problem
    assert [i.line for i in s.items] == [
        "Navigate up, button", "Shop & more", "No name, button", "Offers by mail, Once a week, can be tapped", "Offers, switch, on", "Your name, edit box, the cursor is here",
        "Password, password edit box, filled in", "Buynow, button, not available"]
    assert "hunter2" not in repr(s)                                       # a password that Android gives is never shown
    row = s.items[3]
    assert row.point == (270, 400) and row.holds and row.scroll == (0, 300, 1080, 1500)      # the middle belongs to the switch in this row
    assert [i.inner for i in screen.show(s.items, "nameless")] == ["btn_cart"] and "btn_cart" in s.items[2].about
    assert [len(screen.show(s.items, k)) for k, _t in screen.FILTERS] == [8, 7, 1, 2, 1]
    assert s.items[5].value == "" and "empty" in s.items[5].about           # the hint is no text


@pytest.mark.parametrize("text, words", [
    ("ERROR: null root node returned by UiTestAutomationBridge.\n", "may be off"), ("ERROR: could not get idle state.\n", "moves all the time"),
    ("/system/bin/sh: uiautomator: inaccessible or not found\n", "no program"), (VIEW[:900], "cut off"), ("Killed\n", "Killed"),
    ("<?xml version='1.0'?><hierarchy rotation=\"0\"></hierarchy>", "nothing on the screen")])
def test_screen_that_cannot_be_read_gives_the_reason(text, words):
    s = screen.parse(text)
    assert words in s.problem and not s.items


def test_commands_for_the_screen():
    s = screen.parse(VIEW)
    assert screen.READ.startswith("rm -f ") and screen.READ.endswith("rm -f " + screen.FILE)       # never an old screen, and nothing stays on the device
    assert screen.tap(s.items[0]) == "input tap 75 175" and screen.hold(s.items[0]) == "input swipe 75 175 75 175 1000"
    assert screen.scroll(s, s.items[3], True) == "input swipe 540 1260 540 540 500" and screen.scroll(s, None, False) == "input swipe 540 540 540 1260 500"
    assert screen.type_text("100%sure it's") == ["input text 100%", "input text 'sure%sit'\\''s'"]
    assert screen.can_type("abc €é1") == "€é" and screen.can_type("a ~!") == ""
    s.items[5].value = "x" * 60
    text = screen.fill(s.items[5], "Ann", True)
    assert text.count("KEYCODE_DEL") == 60 and text.endswith("input text Ann; input keyevent KEYCODE_ENTER")
    assert "KEYCODE_DEL" not in screen.fill(screen.Item(edits=True), "Ann", False)
    assert screen.unlock("12 34").count("input text 12%s34") == 1
    assert screen.key("notifications") == "cmd statusbar expand-notifications" and screen.key("KEYCODE_TAB") == "input keyevent KEYCODE_TAB"


def test_report_for_the_apps_maker_holds_nothing_private():
    phone, _a, sh = connect()
    phone.packages["com.example.shop"] = dict(system=False)
    s = screen.parse(VIEW)
    assert screen.origin(sh, s.app) == ("1.0", ".MainActivity")
    text = screen.report(s, *screen.origin(sh, s.app), "Pixel 9")
    assert "1 of 7 things" in text and "btn_cart" in text and "contentDescription" in text and "version 1.0" in text
    assert not any(w in text for w in ("Offers", "Buy", "Shop &", "Your name"))


def test_private_commands_stay_out_of_the_log(monkeypatch):
    from eadh import adb
    lines = []
    monkeypatch.setattr(log, "info", lines.append)
    a = adb.Adb()
    echo = ["echo"] if LINUX else ["cmd.exe", "/c", "echo"]
    r = a.stream([*echo, "secret4711"], None, private="typed something")
    assert "secret4711" in r.out and "typed something" in " ".join(lines) and "secret4711" not in " ".join(lines)
    a.stream([*echo, "open5"], None)
    assert "open5" in lines[-1]


# ----- notifications

def record(app, key, title, text, seconds, flags="0x10", more=""):
    return (f"    NotificationRecord(0x0a1b: pkg={app} user=UserHandle{{0}} id=1 tag=a:b importance=4 key={key}: Notification(channel=c shortcut=null flags={flags} color=0x0 vis=PRIVATE))\n"
            f"      uid=10123 userId=0\n      flags={flags}\n      extras={{\n        android.title=String ({title})\n        android.reduced.images=Boolean (true)\n        android.text=SpannableString ({text})\n{more}"
            f"        android.progress=Integer (0)\n        android.subText=null\n      }}\n      mCreationTimeMs=1\n      mUpdateTimeMs={(1800000000 - seconds) * 1000}\n")


NOTES = ("1800000000\nCurrent Notification Manager state:\n  Notification List:\n" + record("com.chat", "0|com.chat|1|a:b|10", "Ann", "First line\n\nCode=1 (second)", 120)
         + record("com.chat", "0|com.chat|1|a:c|10", "Bob", "Short", 7300, more="        android.bigText=String (Short and long)\n")
         + record("com.chat", "0|com.chat|0|g|10", "3 new messages", "", 5, "GROUP_SUMMARY|AUTO_CANCEL")
         + record("com.mail", "0|com.mail|1|x|10", "Mail", "", 90000, more="        android.textLines=CharSequence[] (2)\n          [0] One\n          [1] Two\n")
         + record("com.music", "0|com.music|1|x|10", "Song", "Singer", 3, "0x2") + "  Enqueued Notification List:\n" + record("com.chat", "0|com.chat|1|a:b|10", "Ann", "again", 1))


def test_notifications_are_read():
    found = notices.parse(NOTES)
    assert [(n.title, n.app, n.ago) for n in found] == [("Ann", "com.chat", "2 minutes ago"), ("Bob", "com.chat", "2 hours ago"), ("Mail", "com.mail", "1 day ago"), ("Song", "com.music", "just now")]
    assert found[0].text == "First line\n\nCode=1 (second)" and "\n" not in found[0].line(str)
    assert found[1].about(str) == "Bob\nShort and long\nFrom com.chat, 2 hours ago" and found[2].more == "One\nTwo" and "stays until it ends" in found[3].line(str)
    assert notices.parse("Current Notification Manager state:\n") == []


# ----- check-up

def by_title(found, words):
    return next(f for f in found if words in f.title)


def test_checkup_finds_problems_and_repairs_them():
    phone, _a, sh = connect()
    phone.system["screen_off_timeout"], phone.globals["zen_mode"], phone.secure["tts_default_rate"] = "30000", "2", "5000"
    phone.packages["com.broken.tts"]["state"] = "disabled"
    before = {k: dict(v) for k, v in (("secure", phone.secure), ("system", phone.system), ("global", phone.globals))}
    found = checkup.run(sh)
    assert [f.level for f in found] == sorted((f.level for f in found), key=[checkup.PROBLEM, checkup.TIP, checkup.FINE].index)
    problems = {f.title for f in found if f.level == checkup.PROBLEM}
    assert problems == {"The speech engine that is set does not work", "The speech speed has an impossible value", "The accessibility volume is off", "Do Not Disturb is on: total silence"}
    assert before == {"secure": phone.secure, "system": phone.system, "global": phone.globals}, "looking must change nothing"
    assert all(f.fix_words and f.fix_words in f.about for f in found if f.fix) and all(f.text for f in found)
    ok, words = checkup.repair(sh, [f for f in found if f.fix])
    assert ok and "fixed" in words
    assert phone.secure["tts_default_synth"] == "com.google.android.tts" and phone.secure["tts_default_rate"] == "100" and phone.volumes[10][0] > 0
    assert phone.system["screen_off_timeout"] == "120000" and phone.secure["incall_power_button_behavior"] == "2" and "cmd notification set_dnd off" in phone.log
    phone.globals["zen_mode"] = "0"
    again = checkup.run(sh)
    assert not [f.title for f in again if f.level != checkup.FINE]


def test_checkup_of_the_screen_reader():
    phone, _a, sh = connect()
    phone.packages["com.google.android.marvin.talkback"]["blocked"] = "crash"
    f = by_title(checkup.run(sh), "does not run")
    assert "crashed" in f.text and f.speech and len(f.fix) == 1                 # one command: a pulled cable cannot leave speech off
    phone.packages["com.google.android.marvin.talkback"].pop("blocked")
    phone.secure["enabled_accessibility_services"] = ""
    f = by_title(checkup.run(sh), "No screen reader is on")
    assert checkup.repair(sh, [f])[0] and "TalkBack" in phone.secure["enabled_accessibility_services"]
    phone.secure["enabled_accessibility_services"] += ":io.github.aaron_gh.sandfly/.SandflyService"
    found = checkup.run(sh)
    assert by_title(found, "Two screen readers") and by_title(found, "battery saver may stop SandFly").fix == ["dumpsys deviceidle whitelist +io.github.aaron_gh.sandfly"]
    phone.packages["com.new.voice"] = dict(system=False, a11y=".Main", label="New Voice")
    phone.secure["enabled_accessibility_services"] = "com.new.voice/.Main"
    f = by_title(checkup.run(sh), "that this program knows")                    # perhaps it is the person's screen reader: no second one is offered
    assert f.level == checkup.TIP and "New Voice" in f.text and not f.fix
    phone.secure["enabled_accessibility_services"] = "com.gone.app/.Service"
    assert by_title(checkup.run(sh), "No screen reader is on").fix
    phone.state = "unauthorized"
    assert checkup.run(sh) is None


def test_every_fix_can_be_taken_back_or_says_so():
    phone, _a, sh = connect()
    phone.globals.update(zen_mode="2", mode_ringer="0")
    phone.system.update(master_balance="-1.0", screen_off_timeout="15000")
    phone.secure.update(tts_default_pitch="x", accessibility_enabled="0")
    for f in checkup.run(sh):
        for command in f.fix:
            assert changes.touches(command) or "Take back all changes does not" in f.fix_words, command


def test_a_fix_that_the_device_refuses_is_told():
    phone, _a, sh = connect()
    phone.refuse = "incall_power"
    found = checkup.run(sh)
    said = []
    ok, words = checkup.repair(sh, [f for f in found if f.fix], said.append)
    assert not ok and "1 refused by the device: The power button does not end calls" in words and any("not changed" in s for s in said)


def test_settings_go_to_another_device():
    _phone, _a, sh = connect(secure={"tts_default_synth": "com.reecedunn.espeak", "tts_default_rate": "250", "enabled_accessibility_services": "io.github.aaron_gh.sandfly/.SandflyService", "accessibility_enabled": "1",
                                     "accessibility_shortcut_target_service": "io.github.aaron_gh.sandfly/.SandflyService"}, system={"font_scale": "1.3"})
    text = checkup.collect(sh, "Pixel 9")
    assert "\"font_scale\": \"1.3\"" in text
    values = checkup.read_file(text)
    new, _a, sh2 = connect()
    ok, words, speech = checkup.restore(sh2, values)
    assert ok and speech and "eSpeak NG" in words                               # it is not on the new phone
    assert new.secure["tts_default_synth"] == "com.broken.tts" and new.secure["tts_default_rate"] == "250" and new.system["font_scale"] == "1.3"
    assert new.secure["enabled_accessibility_services"] == "io.github.aaron_gh.sandfly/io.github.aaron_gh.sandfly.SandflyService"
    assert checkup.restore(sh2, {k: v for k, v in values.items() if k[1] != "tts_default_synth"})[1] == "Every setting was already so."
    values[("secure", "enabled_accessibility_services")] = "com.not.here/.Service"
    checkup.restore(sh2, values)
    assert "sandfly" in new.secure["enabled_accessibility_services"], "the present screen reader must stay on"


def test_a_strange_settings_file_does_no_harm():
    for text in ("", "[]", "{}", '{"kind": "other", "settings": {}}'):
        with pytest.raises(ValueError):
            checkup.read_file(text)
    kind = '{"kind": "%s", "settings": {"secure": {"adb_enabled": "0", "tts_default_rate": "1; reboot", "tts_default_pitch": "120"}, "system": 5}}' % checkup.KIND
    assert checkup.read_file(kind) == {("secure", "tts_default_pitch"): "120"}


# ----- permissions in plain words

def test_every_permission_has_an_explanation_of_its_own():
    everything, words = permissions.in_category("all"), permissions.plain_words()
    assert len(everything) > 1500 and {p["name"] for p in everything} == set(words)
    assert len(set(words.values())) == len(words)
    for name, text in words.items():
        assert 25 <= len(text) <= 420 and text[0].isupper() and text[-1] in ".!?", (name, text)
        assert not re.search(r"\b(API|OEM|signature|Protection level|SystemApi|TODO)\b", text), (name, text)


def test_explanations_come_before_the_technical_part():
    p = permissions.by_name()[PERM + "READ_SMS"]
    text = permissions.details(p)
    assert text.startswith(permissions.plain(p)) and text.index("Technical details") > len(permissions.plain(p))
    assert permissions.title(PERM + "READ_SMS") == "Read SMS"
    own = {"name": "com.maker.permission.STRANGE", "label": "", "text": "Lets an app do strange things", "level": "normal", "how": ["grant"], "cat": ""}
    assert "strange things" in permissions.plain(own) or "maker" in permissions.plain(own).lower()


def test_permissions_are_found_by_what_they_do():
    items = permissions.in_category("all")
    assert permissions.find(items, "read sms")[0]["name"] == PERM + "READ_SMS"                    # a name comes before an explanation
    assert any(p["name"] == PERM + "BLUETOOTH_CONNECT" for p in permissions.find(items, "braille"))
    assert len(permissions.find(items, "")) == len(items) and permissions.find(items, "zzqx") == []


def test_apps_that_have_a_permission():
    phone, _a, sh = connect()
    p = permissions.by_name()[PERM + "READ_CONTACTS"]
    assert permissions.holders(sh, p) == []
    phone.packages["io.github.aaron_gh.sandfly"]["granted"] = {PERM + "READ_CONTACTS"}
    assert permissions.holders(sh, p) == ["io.github.aaron_gh.sandfly"]


def test_closing_while_adb_starts_leaves_no_server(monkeypatch):
    """The window can be closed while adb's server is still starting. It must be ended all the same, and a server of somebody else must stay."""
    import threading
    import time

    from eadh import adb
    a, calls, up = adb.Adb(""), [], threading.Event()
    monkeypatch.setattr(a, "exe", lambda tool="adb": "adb.exe")
    monkeypatch.setattr(adb.Adb, "available", property(lambda self: True))

    def run(argv, **_more):
        calls.append(argv[1])
        if argv[1] == "start-server":
            time.sleep(0.5)
            up.set()
        elif calls.count("kill-server") == 2:                   # the first try is lost, as on a very busy PC
            up.clear()
    monkeypatch.setattr(adb.subprocess, "run", run)
    monkeypatch.setattr(adb, "server_running", up.is_set)
    starting = threading.Thread(target=a.ensure_server)
    starting.start()
    time.sleep(0.1)
    a.stop_server()
    starting.join()
    assert calls == ["start-server", "kill-server", "kill-server"] and not up.is_set()
    up.set()
    calls.clear()
    a.ensure_server()
    a.stop_server()
    assert calls == [] and up.is_set()
