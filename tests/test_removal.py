"""Uninstalling apps: what is offered, what is protected, and the way back."""
import re

import pytest
from fake import FakeAdb, FakePhone

from eadh import changes, removal

SAMPLE = {      # built-in unless mine
    "com.facebook.appmanager": dict(system=True), "com.facebook.katana": dict(system=True, screen=True), "com.netflix.mediaclient": dict(system=True, screen=True),
    "com.google.android.apps.maps": dict(system=True, screen=True), "com.android.chrome": dict(system=True, screen=True),
    "com.carrier.store": dict(system=True, screen=True, label="Carrier Store"), "com.carrier.agent": dict(system=True),
    "com.android.systemui": dict(system=True), "com.android.settings": dict(system=True, screen=True), "com.qualcomm.qti.telephony": dict(system=True),
    "com.sec.android.app.launcher": dict(system=True, home=True), "com.samsung.android.dialer": dict(system=True, screen=True), "com.samsung.unknown.thing": dict(system=True, screen=True),
    "com.google.android.webview": dict(system=True), "com.strange.radio": dict(system=True, screen=True, uid=1001), "com.always.on": dict(system=True, screen=True, persistent=True),
    "com.example.game": dict(system=False, screen=True, label="Space Game"), "com.my.keyboard": dict(system=False, screen=True),
    "com.google.android.tts": dict(system=True, tts=".GoogleTTSService"), "com.google.android.marvin.talkback": dict(system=True, a11y=".TalkBackService"),
    "io.github.aaron_gh.sandfly": dict(system=False, a11y=".SandflyService"),
}


def connect(**more):
    phone = FakePhone(**more)
    phone.packages = {k: dict(v) for k, v in SAMPLE.items()}
    phone.secure.update(tts_default_synth="com.google.android.tts", default_input_method="com.my.keyboard/.Ime")
    adb = FakeAdb(phone)
    return phone, adb, lambda c: adb.shell(c, phone.serial)


def kinds(sh):
    return {a.package: a for a in removal.look(sh)[1]}


def test_every_app_gets_its_place_and_its_name():
    _phone, _adb, sh = connect()
    found = kinds(sh)
    assert {p: a.kind for p, a in found.items()} == {
        "com.facebook.appmanager": "bloat", "com.facebook.katana": "bloat", "com.netflix.mediaclient": "bloat", "com.google.android.apps.maps": "extra", "com.android.chrome": "extra",
        "com.carrier.store": "other", "com.carrier.agent": "kept", "com.android.systemui": "kept", "com.android.settings": "kept", "com.qualcomm.qti.telephony": "kept",
        "com.sec.android.app.launcher": "kept", "com.samsung.android.dialer": "kept", "com.samsung.unknown.thing": "kept", "com.google.android.webview": "kept", "com.strange.radio": "kept",
        "com.always.on": "other", "com.example.game": "mine", "com.my.keyboard": "kept", "com.google.android.tts": "kept", "com.google.android.marvin.talkback": "kept",
        "io.github.aaron_gh.sandfly": "mine"}
    assert found["com.facebook.appmanager"].name == "Facebook App Manager" and found["com.example.game"].name == "Space Game" and found["com.carrier.store"].name == "Carrier Store"
    assert "speaks now" in found["com.google.android.marvin.talkback"].reason and "driver" in found["com.qualcomm.qti.telephony"].reason and "keyboard in use" in found["com.my.keyboard"].reason
    for a in found.values():
        assert a.about.endswith(a.package) and a.note and (a.kind == "kept") == bool(a.reason)
        assert a.kind != "kept" or "What you can do: " in a.about


def test_what_is_in_use_is_protected_even_when_it_is_on_the_list():
    phone, _adb, sh = connect(roles={"DIALER": "com.carrier.store"}, web="com.android.chrome", owner="com.example.game")
    found = kinds(sh)
    assert found["com.android.chrome"].kind == found["com.carrier.store"].kind == found["com.example.game"].kind == "kept"
    phone.secure["enabled_accessibility_services"] = "io.github.aaron_gh.sandfly/.SandflyService"
    found = kinds(sh)
    assert found["io.github.aaron_gh.sandfly"].kind == "kept" and "speaks now" in found["io.github.aaron_gh.sandfly"].reason
    assert found["com.google.android.marvin.talkback"].kind == "kept"               # the rescue needs a built-in one
    phone.packages["com.bitwarden"] = dict(system=False, a11y=".Service")           # an accessibility app that is no screen reader may go
    phone.secure["enabled_accessibility_services"] += ":com.bitwarden/.Service"
    assert kinds(sh)["com.bitwarden"].kind == "mine"


def test_the_only_speech_engine_stays():
    phone, _adb, sh = connect()
    del phone.packages["com.google.android.tts"]
    phone.packages["com.reecedunn.espeak"] = dict(system=False, tts=".TtsService")
    del phone.secure["tts_default_synth"]                                            # Android's own choice
    assert kinds(sh)["com.reecedunn.espeak"].kind == "kept"


def test_remove_and_take_back():
    phone, adb, sh = connect()
    book = changes.Book(path=__import__("pathlib").Path("does-not-exist.json"))
    book.save = lambda: None
    recorder = changes.Recorder(sh, book, phone.serial)

    def do(command):
        recorder.before(command)
        return sh(command)
    found = kinds(sh)
    speech = dict(phone.secure)
    ok, words, gone = removal.remove(do, "0", [found["com.facebook.katana"], found["com.netflix.mediaclient"], found["com.example.game"]])
    assert ok and words == "3 apps removed." and len(gone) == 3
    assert phone.packages["com.facebook.katana"]["state"] == "removed" and "com.example.game" not in phone.packages and phone.secure == speech
    items = book.items(*changes.identify(sh, phone.serial))
    assert set(changes.pending(sh, items)) >= {("removed", "0", "com.facebook.katana"), ("removed", "0", "com.netflix.mediaclient")}
    found = kinds(sh)
    assert found["com.facebook.katana"].kind == "gone" and found["com.facebook.katana"].note == "removed"
    ok, words = removal.put_back(do, "0", [found["com.facebook.katana"]])
    assert ok and words == "1 app is on the device again." and kinds(sh)["com.facebook.katana"].kind == "bloat"
    assert set(changes.pending(sh, items)) == {("removed", "0", "com.netflix.mediaclient")}
    assert changes.take_back(sh, book, items).ok and phone.packages["com.netflix.mediaclient"]["state"] == "ready"


def test_an_app_that_cannot_be_removed_is_turned_off():
    phone, _adb, sh = connect()
    phone.packages["com.facebook.katana"]["stubborn"] = True
    ok, words, _gone = removal.remove(sh, "0", [kinds(sh)["com.facebook.katana"]])
    assert ok and words == "1 turned off, because this device does not let it be removed." and phone.packages["com.facebook.katana"]["state"] == "disabled"
    again = kinds(sh)["com.facebook.katana"]
    assert again.kind == "gone" and again.note == "turned off" and removal.put_back(sh, "0", [again])[0] and phone.ready("com.facebook.katana")


def test_protected_apps_are_refused_even_when_the_window_is_out_of_date():
    phone, _adb, sh = connect()
    found = kinds(sh)
    phone.secure["default_input_method"] = "com.example.game/.Ime"                   # changed on the device after the list was read
    before = {k: dict(v) for k, v in phone.packages.items()}
    phone.log.clear()
    ok, words, gone = removal.remove(sh, "0", [found["com.example.game"], found["com.android.systemui"], found["com.always.on"], removal.App("com.android.phone", "Phone", "bloat"), found["com.google.android.tts"]])
    assert not ok and not gone and "5 not changed. " in words and "What you can do: " in words
    assert phone.packages == before and not any(re.search(r"uninstall|disable", c) for c in phone.log)


def test_speech_comes_back_when_a_removal_disturbs_it():
    phone, _adb, sh = connect()
    found = kinds(sh)

    def disturbing(command):
        r = sh(command)
        if "pm uninstall" in command:
            phone.secure["enabled_accessibility_services"] = ""
        return r
    removal.remove(disturbing, "0", [found["com.facebook.katana"]])
    assert "talkback" in phone.secure["enabled_accessibility_services"]


def test_a_refusal_and_a_silent_device_have_words():
    phone, _adb, sh = connect(refuse="pm (uninstall|disable-user)")
    ok, words, _gone = removal.remove(sh, "0", [kinds(sh)["com.facebook.katana"]])
    assert not ok and words.startswith("0 apps removed. 1 not changed. ") and "What you can do: " in words
    phone.state = "unauthorized"
    assert removal.look(sh) is None


def test_the_list_of_known_apps_is_safe():
    table = removal.known()
    assert len(table) > 280 and list(table) == sorted(table)
    for package, (level, name, what) in table.items():
        assert re.fullmatch(r"[A-Za-z][\w]*(\.[\w]+)+", package) and level in ("bloat", "extra") and name and what.endswith("."), package
        assert len(what) < 150 and not re.search(r"talkback|\.tts|\.SMT|com\.android\.systemui|settings|telephony|bluetooth|webview", package), package
        assert removal.important(package) == ""


@pytest.mark.parametrize("package", ["android", "com.android.systemui", "com.android.settings", "com.android.phone", "com.android.providers.telephony", "com.android.server.telecom", "com.android.bluetooth", "com.android.nfc",
                                     "com.google.android.gms", "com.google.android.gsf", "com.android.vending", "com.google.android.packageinstaller", "com.google.android.permissioncontroller", "com.google.android.networkstack",
                                     "com.google.android.ext.services", "com.qualcomm.qti.cne", "com.qti.phone", "vendor.qti.iwlan", "com.mediatek.ims", "org.codeaurora.ims", "com.sec.imsservice", "com.sec.phone", "com.sec.epdg",
                                     "com.samsung.android.incallui", "com.samsung.android.honeyboard", "com.miui.securitycenter", "com.xiaomi.finddevice", "com.xiaomi.xmsf", "com.miui.home", "com.huawei.systemmanager",
                                     "com.android.wifi.resources", "com.google.android.overlay.gmsconfig.common", "com.google.android.tts", "com.samsung.SMT", "com.google.android.marvin.talkback", "com.samsung.android.accessibility.talkback"])
def test_important_parts_are_protected_by_name(package):
    assert removal.important(package)
    for command in (f"pm uninstall --user 0 {package}", f"pm disable-user {package}", f"cmd package uninstall -k --user 0 '{package}'", f"pm suspend {package}"):
        assert "protected" in removal.refuse("shell", [command])
    assert removal.refuse("adb", ["uninstall", package])


def test_other_commands_are_not_touched():
    for tool, args in (("shell", ["pm uninstall --user 0 com.facebook.katana"]), ("shell", ["pm enable com.android.settings"]), ("shell", ["pm list packages"]), ("adb", ["uninstall", "com.example.game"]), ("adb", ["install", "x.apk"])):
        assert removal.refuse(tool, args) == ""
