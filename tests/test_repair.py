"""Fixing speech and sound problems: caches, sound settings and a fresh speech engine."""
import re

from fake import FakeAdb, FakePhone

from eadh import catalog, errors, newreader, repair, screenreader
from eadh.catalog.core import build

GOOGLE, TALKBACK = "com.google.android.tts", "com.google.android.marvin.talkback"


def connect(**more):
    phone = FakePhone(**more)
    phone.secure["tts_default_synth"] = GOOGLE
    adb = FakeAdb(phone)
    return phone, lambda c: adb.shell(c, phone.serial)


def reader(phone):
    return [screenreader.full_component(s) for s in screenreader.split_services(phone.secure["enabled_accessibility_services"])]


def words(result):
    return " ".join(t for _ok, t in result.steps)


def test_everything_at_once():
    phone, sh = connect()
    phone.secure.update(tts_default_rate="500")
    phone.system["master_balance"], phone.globals["zen_mode"], phone.globals["encoded_surround_output"] = "0.9", "2", "2"
    engine = phone.packages[GOOGLE]
    engine.update(requested={"android.permission.READ_PHONE_STATE"}, granted={"android.permission.READ_PHONE_STATE"})
    r = repair.repair(sh, {repair.SPEECH, repair.SOUND, repair.CACHE, repair.VOICE})
    text = words(r)
    assert r.ok, text
    assert "300 megabytes are free again" in text and "moved to the right side. It is in the middle again" in text and "total silence" in text and "Surround sound" in text and "rate was 500 percent" in text
    assert phone.caches == 0 and float(phone.system["master_balance"]) == 0 and phone.globals["encoded_surround_output"] == "0" and "tts_default_rate" not in phone.secure
    assert f"pm clear {GOOGLE}" in phone.log and engine["granted"] == {"android.permission.READ_PHONE_STATE"} and phone.secure["tts_default_synth"] == GOOGLE
    assert "talkback" in phone.secure["enabled_accessibility_services"] and r.undo["tts_default_rate"] == "500"


def test_only_what_was_chosen():
    phone, sh = connect()
    phone.secure.update(tts_default_rate="500")
    phone.system["master_balance"] = "1"
    r = repair.repair(sh, {repair.CACHE})
    assert r.ok and phone.secure["tts_default_rate"] == "500" and phone.system["master_balance"] == "1" and not any("pm clear" in c for c in phone.log)
    assert "started again" in words(r)
    phone.log.clear()
    assert "already normal" in words(repair.repair(connect()[1], {repair.SOUND}))


def test_cache_limits_have_words():
    phone, sh = connect()
    phone.slow = True
    assert repair.clear_caches(sh) == (True, "Android is still clearing the caches of the apps. It goes on by itself, also when the device is disconnected.")
    phone.slow, phone.old = False, True                          # Android 6 has no tool for time limits
    assert repair.clear_caches(sh)[0] and phone.caches == 0
    ok, text = repair.clear_caches(connect(refuse="trim-caches")[1])
    assert not ok and errors.DO in text


def test_a_missing_engine_is_replaced():
    phone, sh = connect()
    phone.secure["tts_default_synth"] = "com.gone.engine"
    r = repair.repair(sh, {repair.SPEECH, repair.VOICE})
    assert phone.secure["tts_default_synth"] == GOOGLE and "another one is chosen" in words(r) and "none was reset" in words(r)
    assert not any("pm clear" in c for c in phone.log)


def test_a_silent_device_gives_a_reason():
    phone, sh = connect()
    phone.state = "unauthorized"
    r = repair.repair(sh, {repair.CACHE})
    assert not r.ok and "Always allow" in r.summary


def test_the_cache_of_one_app_never_costs_its_data():
    """Up to Android 12, pm does not know --cache-only and would delete everything. The command asks for the version first."""
    c = next(c for _p, c in catalog.search("only an app's cache"))
    (tool, (text,)), = build(c, {"package": "com.example.game", "user": ""})
    assert tool == "shell" and re.match(r'if \[ "\$\(getprop ro\.build\.version\.sdk\)" -ge 33 \]; then timeout 20 pm clear --cache-only +com\.example\.game; else echo ', text)
    assert "nothing was deleted" in errors.tell("Error: clearing only the cache needs Android 13", 1) and "one app" in errors.tell("", 124)


def test_a_pulled_cable_while_a_reader_is_reset_costs_no_speech(monkeypatch):
    """Only the one command that deletes the settings reaches the device. The screen reader is on all the same."""
    monkeypatch.setattr(newreader, "WAIT", 0)
    phone, sh = connect()
    before = reader(phone)

    def cable(command):
        if any("pm clear" in c for c in phone.log):
            return type(sh("true"))(1, "error: device 'PHONE1' not found")
        return sh(command)
    newreader.fresh_reader(cable, TALKBACK)
    assert reader(phone) == before


def test_a_refused_reset_leaves_the_reader_on():
    phone, sh = connect(refuse="pm clear")
    before = reader(phone)
    ok, text = newreader.fresh_reader(sh, TALKBACK)
    assert not ok and errors.DO in text and reader(phone) == before
