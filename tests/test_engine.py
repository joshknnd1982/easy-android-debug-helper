"""adb, speech rescue, screen reader access, sideloading, permissions, tools and the log, with a simulated phone."""
import re
import socket
import threading
import zipfile

import pytest
from fake import PERM, FakeAdb, FakePhone, make_apk

from eadh import adb, apkinfo, device, log, newreader, permissions, rescue, screenreader, setup_help, sideload, tools_install
from eadh.system import LINUX


def connect(**more):
    phone = FakePhone(**more)
    a = FakeAdb(phone)
    return phone, a, lambda c: a.shell(c, phone.serial)


# ----- adb

def test_device_list():
    found = adb.parse_devices("* daemon started successfully\nList of devices attached\n"
                              "emulator-5554          device product:sdk model:sdk_gphone transport_id:1\n"
                              "adb-39-abc._adb-tls-connect._tcp device model:Pixel_9 transport_id:4\n"
                              "R5CT unauthorized usb:1-1 transport_id:2\n192.168.1.4:5555 offline transport_id:3\n")
    assert [(d.state, d.wireless) for d in found] == [("device", False), ("device", True), ("unauthorized", False), ("offline", True)]
    assert "allow this computer" in found[2].describe() and "Pixel 9, ready, Wi-Fi" in found[1].describe()


def test_question_to_the_adb_server(monkeypatch):
    server = socket.create_server(("127.0.0.1", 0))
    monkeypatch.setenv("ANDROID_ADB_SERVER_PORT", str(server.getsockname()[1]))

    def answer():
        for reply in (b"OKAY000bABC\tdevice\n"[:19], b"FAIL0004oops"):
            c, _ = server.accept()
            c.recv(100)
            c.sendall(reply)
            c.close()
    threading.Thread(target=answer, daemon=True).start()
    assert adb.parse_devices(adb.ask_server("host:devices-l"))[0].serial == "ABC"
    with pytest.raises(OSError):
        adb.ask_server("host:devices-l")
    server.close()


def test_errors_are_seen_and_explained():
    for text in ("Failure [INSTALL_FAILED]", "java.lang.SecurityException: x", "cmd: Can't find service: foo", "error: closed"):
        assert adb.looks_failed(0, text)
    assert not adb.looks_failed(0, "Success") and adb.looks_failed(1, "")
    assert "Always allow" in adb.Result(1, "error: device unauthorized.").why
    assert "does not ask" in adb.Result(255, "Package x has not requested permission y").why
    assert adb.sh_quote("it's") == "'it'\\''s'" and adb.sh_quote("") == "''"


# ----- speech rescue

def test_rescue_from_a_broken_engine_and_undo():
    phone, _a, sh = connect()
    before = dict(phone.secure)
    r = rescue.rescue(sh)
    assert r.ok and phone.secure["tts_default_synth"] == "com.google.android.tts"
    assert phone.volumes[10][0] >= 9 and phone.volumes[3][0] == 9
    assert phone.secure["enabled_accessibility_services"] == before["enabled_accessibility_services"]
    assert any("notification post" in c for c in phone.log)
    assert all(ok for ok, _t in rescue.undo(sh, r.undo))
    assert phone.secure["tts_default_synth"] == "com.broken.tts" and phone.volumes[10][0] == 0


def test_normal_speech_and_undo():
    phone, _a, sh = connect()
    phone.secure.update(tts_default_synth="com.google.android.tts", tts_default_rate="20", tts_default_pitch="400", tts_default_locale="com.google.android.tts:zho-CHN")
    before = {**phone.secure}
    r = rescue.normal_speech(sh)
    assert r.ok and not {"tts_default_rate", "tts_default_pitch", "tts_default_locale"} & set(phone.secure)
    assert phone.secure["tts_default_synth"] == before["tts_default_synth"] and phone.secure["enabled_accessibility_services"] == before["enabled_accessibility_services"]
    assert phone.volumes[10][0] == 9 and phone.volumes[3][0] == 9 and "am force-stop com.google.android.tts" in phone.log
    assert all(ok for ok, _t in rescue.undo(sh, r.undo)) and phone.secure == before and phone.volumes[10][0] == 0
    again = rescue.normal_speech(sh)
    assert any("rate was 20 percent" in t for _ok, t in again.steps)
    assert sum("already normal" in t for _ok, t in rescue.normal_speech(sh).steps) == 2


def test_normal_speech_that_is_refused_says_why():
    phone, _a, sh = connect(refuse="settings delete")
    phone.secure["tts_default_rate"] = "600"
    r = rescue.normal_speech(sh)
    assert not r.ok and "Not everything" in r.summary and "What you can do: " in r.summary
    phone.state = "unauthorized"
    assert "Always allow" in rescue.normal_speech(sh).summary


@pytest.mark.parametrize("state", ["disabled", "removed"])
def test_rescue_turns_the_built_in_engine_on_again(state):
    phone, _a, sh = connect()
    phone.packages["com.google.android.tts"]["state"] = state
    r = rescue.rescue(sh)
    assert r.ok and r.engine == "com.google.android.tts" and phone.ready(r.engine)


def test_rescue_uses_the_makers_engine():
    phone, _a, sh = connect()
    del phone.packages["com.google.android.tts"]
    phone.packages["com.samsung.SMT"] = dict(system=True, tts=".SamsungTTSService")
    assert rescue.rescue(sh).engine == "com.samsung.SMT"


def test_rescue_starts_a_reader_when_none_is_on():
    phone, _a, sh = connect()
    phone.secure["enabled_accessibility_services"] = ""
    r = rescue.rescue(sh)
    assert r.ok and "talkback" in phone.secure["enabled_accessibility_services"]
    phone.secure["enabled_accessibility_services"] = ""
    rescue.rescue(sh, remembered={"services": ["io.github.aaron_gh.sandfly/io.github.aaron_gh.sandfly.SandflyService"]})
    assert "sandfly" in phone.secure["enabled_accessibility_services"]


def test_rescue_says_why_it_cannot_help():
    phone, _a, sh = connect()
    phone.state = "unauthorized"
    r = rescue.rescue(sh)
    assert not r.ok and "Always allow" in r.summary
    phone, _a, sh = connect()
    for name in ("com.google.android.tts", "com.broken.tts"):
        del phone.packages[name]
    r = rescue.rescue(sh)
    assert not r.ok and "install one" in r.summary


def test_prepare():
    phone, _a, sh = connect()
    phone.secure["tts_default_synth"] = "com.google.android.tts"
    ok, _text, values = rescue.prepare(sh)
    assert ok and phone.globals["adb_allowed_connection_time"] == "0" and values["services"]
    assert rescue.unprepare(sh)[0] and not phone.globals


# ----- screen reader access

SANDFLY = "io.github.aaron_gh.sandfly"


def test_everything_for_sandfly():
    phone, _a, sh = connect()
    reader = screenreader.Reader(sh, SANDFLY)
    assert reader.refresh()
    results = reader.turn_on_everything()
    assert f"pm grant {SANDFLY} android.permission.DUMP" in phone.log
    assert f"appops set {SANDFLY} MANAGE_ONGOING_CALLS allow" in phone.log
    granted = phone.packages[SANDFLY]["granted"]
    assert {PERM + x for x in ("DUMP", "WRITE_SECURE_SETTINGS", "READ_CONTACTS", "BODY_SENSORS")} <= granted
    assert SANDFLY in phone.whitelist and phone.listeners
    services = phone.secure["enabled_accessibility_services"]
    assert "sandfly" in services and "talkback" not in services          # two readers never speak at once
    assert any("TalkBack" in t and "off" in t for _ok, t in results)
    assert not any("INJECT_EVENTS" in c for c in phone.log)
    reader.refresh()
    assert reader.state(screenreader.POWERS[0]) and "on" in reader.describe(screenreader.POWERS[0])


def test_everything_without_switching():
    phone, _a, sh = connect()
    reader = screenreader.Reader(sh, SANDFLY)
    reader.refresh()
    reader.turn_on_everything(switch=False)
    assert "talkback" in phone.secure["enabled_accessibility_services"] and "accessibility_shortcut_target_service" not in phone.secure


def test_other_accessibility_services_stay_on():
    phone, _a, sh = connect()
    phone.packages["com.google.voiceaccess"] = dict(system=False, a11y=".VoiceAccess")
    phone.secure["enabled_accessibility_services"] += ":com.google.voiceaccess/.VoiceAccess"
    reader = screenreader.Reader(sh, SANDFLY)
    reader.refresh()
    assert reader.change(screenreader.POWERS[0], True)[0]
    assert "voiceaccess" in phone.secure["enabled_accessibility_services"]


def test_makers_block_is_explained():
    phone, _a, sh = connect(refuse="pm grant")
    reader = screenreader.Reader(sh, SANDFLY)
    reader.refresh()
    ok, text = reader.change(next(p for p in screenreader.POWERS if p.key == "DUMP"), True)
    assert not ok and "Xiaomi" in text


def test_any_reader_is_found():
    phone, _a, sh = connect()
    phone.packages["org.new.reader"] = dict(system=False, a11y=".MyScreenReaderService")
    found = screenreader.accessibility_services(sh)
    assert any(s.startswith("org.new.reader/") for s in found) and screenreader.is_reader("org.new.reader/.MyScreenReaderService")


# ----- a newly installed screen reader and speech engine

@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(newreader, "WAIT", 0)


def new_engine(phone):
    phone.packages["com.reecedunn.espeak"] = dict(system=False, tts=".TtsService", requested={PERM + "READ_EXTERNAL_STORAGE"})


def test_new_reader_and_engine_in_one_go(quick):
    phone, _a, sh = connect()
    new_engine(phone)
    found = newreader.look(sh)
    assert SANDFLY in found["readers"] and "com.reecedunn.espeak" in found["engines"]
    told = []
    r = newreader.set_up(sh, SANDFLY, "com.reecedunn.espeak", True, told.append)
    assert r.ok and r.changed_speech and "SandFly is running" in r.summary and "eSpeak NG is the speech engine" in r.summary
    assert phone.secure["tts_default_synth"] == "com.reecedunn.espeak"
    assert phone.secure["enabled_accessibility_services"].startswith(SANDFLY)
    restricted = phone.log.index(f"appops set {SANDFLY} ACCESS_RESTRICTED_SETTINGS allow")
    turned_on = next(i for i, c in enumerate(phone.log) if "put secure enabled_accessibility_services" in c)
    assert restricted < turned_on                                    # the block is lifted before the service is turned on
    assert phone.packages["com.reecedunn.espeak"]["granted"] and "com.reecedunn.espeak" in phone.whitelist
    assert ("com.reecedunn.espeak", "PROJECT_MEDIA") not in phone.ops     # a speech engine may not look at the screen
    assert any(c.startswith(f"monkey -p {SANDFLY}") for c in phone.log)
    rescue.undo(sh, r.undo)
    assert "talkback" in phone.secure["enabled_accessibility_services"] and phone.secure["tts_default_synth"] == "com.broken.tts"


@pytest.mark.parametrize("target, lock", [(None, None), ("com.google.android.marvin.talkback/.TalkBackService", "0")])
@pytest.mark.parametrize("how", ["no speech", "crash", "policy", "not a reader", "stopped"])
def test_the_volume_keys_start_the_old_reader_again(quick, how, target, lock):
    """Whatever ends a setup, holding both volume keys must do what it did before."""
    phone, _a, sh = connect()
    keys = ("accessibility_shortcut_target_service", "accessibility_shortcut_on_lock_screen")
    for key, value in zip(keys, (target, lock)):
        phone.secure.pop(key, None)
        if value is not None:
            phone.secure[key] = value
    before = dict(phone.secure)
    phone.packages[SANDFLY].update({"crash": {"blocked": "crash"}, "policy": {"blocked": "policy"}, "not a reader": {"speaks": False}}.get(how, {}))
    stop = threading.Event()
    r = newreader.set_up(sh, SANDFLY, report=(lambda text: "running" in text or stop.set()) if how == "stopped" else None, stop=stop)
    if how == "stopped":
        assert "Stopped" in r.summary
    if how == "no speech":
        assert r.ok and "sandfly" in phone.secure[keys[0]] and phone.secure[keys[1]] == "1"      # while it works, the keys are the new reader's
        assert all(ok for ok, _t in rescue.undo(sh, r.undo))
    else:
        assert not r.ok
    assert any(f"put secure {keys[0]}" in c and "sandfly" in c for c in phone.log) or how == "stopped"
    for key in ("enabled_accessibility_services", *keys):
        assert phone.secure.get(key) == before.get(key), key
    if how == "no speech":
        assert phone.packages[SANDFLY]["granted"]                                                  # said so in the question and the read me


@pytest.mark.parametrize("blocked, mode, reason", [("crash", "0", "crashed"), ("policy", "1", "Advanced Protection"), ("policy", "0", "did not start it")])
def test_a_reader_that_does_not_start_gives_the_old_one_back(quick, blocked, mode, reason):
    phone, _a, sh = connect()
    phone.packages[SANDFLY]["blocked"] = blocked
    phone.secure["advanced_protection_mode"] = mode
    before = phone.secure["enabled_accessibility_services"]
    r = newreader.set_up(sh, SANDFLY)
    assert not r.ok and reason in r.summary and "TalkBack is on again" in r.summary
    assert phone.secure["enabled_accessibility_services"] == before


def test_a_password_manager_never_replaces_the_screen_reader(quick, tmp_path):
    phone, _a, sh = connect()
    phone.packages["com.pass.words"] = dict(system=False, a11y=".FillService", speaks=False)
    before = phone.secure["enabled_accessibility_services"]
    r = newreader.set_up(sh, "com.pass.words")
    assert not r.ok and "not a screen reader" in r.summary and phone.secure["enabled_accessibility_services"] == before
    assert "com.pass.words" not in newreader.look(sh)["known"]
    assert not apkinfo.is_screen_reader(make_apk(tmp_path / "p.apk", "com.pass.words", touch=False)) and not apkinfo.is_screen_reader(make_apk(tmp_path / "g.apk", "a.game"))
    new = make_apk(tmp_path / "r.apk", "org.new.thing", touch=True)
    with zipfile.ZipFile(tmp_path / "r.apks", "w") as z:
        z.write(new, "base.apk")
    assert apkinfo.is_screen_reader(new) and apkinfo.is_screen_reader(str(tmp_path / "r.apks")) and not apkinfo.is_screen_reader(__file__)


TALKBACK = "com.google.android.marvin.talkback"
SELECT = TALKBACK + "/com.google.android.accessibility.selecttospeak.SelectToSpeakService"


def full_talkback(phone):
    """Google's real package: TalkBack and three helpers in one app."""
    phone.packages[TALKBACK]["a11y"] = ["com.google.android.accessibility.accessibilitymenu.AccessibilityMenuService", SELECT.split("/")[1],
                                        "com.google.android.accessibility.switchaccess.SwitchAccessService", ".TalkBackService"]


def test_the_screen_reader_is_chosen_not_its_helpers(quick):
    phone, _a, sh = connect()
    full_talkback(phone)
    phone.secure["enabled_accessibility_services"] = SELECT + ":" + SANDFLY + "/.SandflyService"
    r = newreader.set_up(sh, TALKBACK)
    assert r.ok and "TalkBack is running" in r.summary
    on = phone.secure["enabled_accessibility_services"]
    assert "TalkBackService" in on and SELECT in on and "sandfly" not in on and "AccessibilityMenu" not in on
    reader = screenreader.Reader(sh, TALKBACK)
    reader.refresh()
    power = screenreader.POWERS[0]
    assert reader.state(power)
    reader.change(power, False)
    assert phone.secure["enabled_accessibility_services"] == SELECT                       # Select to Speak stays on
    reader.refresh()
    assert not reader.state(power)


def test_rescue_starts_a_reader_when_only_a_helper_is_on():
    phone, _a, sh = connect()
    full_talkback(phone)
    phone.secure["enabled_accessibility_services"] = SELECT
    r = rescue.rescue(sh)
    assert r.ok and "TalkBackService" in phone.secure["enabled_accessibility_services"] and SELECT in phone.secure["enabled_accessibility_services"]


def test_stopping_the_setup_halfway_leaves_the_old_reader_on(quick):
    phone, _a, sh = connect()
    before, stop = phone.secure["enabled_accessibility_services"], threading.Event()
    r = newreader.set_up(sh, SANDFLY, report=lambda text: stop.set(), stop=stop)
    assert not r.ok and "Stopped" in r.summary and phone.secure["enabled_accessibility_services"] == before


def test_only_a_new_engine_restarts_the_reader(quick):
    phone, _a, sh = connect()
    new_engine(phone)
    r = newreader.set_up(sh, engine="com.reecedunn.espeak")
    assert r.ok and "restarted" in r.summary and "talkback" in phone.secure["enabled_accessibility_services"]
    assert not newreader.set_up(sh, engine="com.not.there").ok and not newreader.set_up(sh, reader="com.example.game").ok


# ----- sideloading

def test_one_many_and_folder(tmp_path):
    make_apk(tmp_path / "one.apk", "com.one", permissions=[PERM + "INTERNET"])
    inside = tmp_path / "more"
    inside.mkdir()
    make_apk(inside / "bad.apk", "com.bad")
    make_apk(inside / "base.apk", "com.big", version=7)
    make_apk(inside / "split_arm.apk", "com.big", version=7, split="config.arm64_v8a")
    (inside / "broken.apk").write_bytes(b"not an app")
    assert len(sideload.scan_folder(str(tmp_path), False)) == 1
    files = sideload.scan_folder(str(tmp_path), True)
    assert len(files) == 5
    jobs = sideload.plan(files + files)
    assert len(jobs) == 4
    phone, a, _sh = connect()
    for j in jobs:
        sideload.install(a, phone.serial, j, [])
    assert sideload.summary(jobs).startswith("2 of 4 installed. 2 failed. ") and "What you can do: " in sideload.summary(jobs)
    assert ("install-multiple" in [v for v, _f in phone.installed_files])
    assert any("Uninstall the installed one first" in j.message for j in jobs)
    info = apkinfo.read_apk(str(tmp_path / "one.apk"))
    assert info.package == "com.one" and info.permissions == [PERM + "INTERNET"]


def test_bundle_takes_the_right_processor(tmp_path):
    parts = {"base.apk": "", "arm64.apk": "config.arm64_v8a", "x86.apk": "config.x86_64", "en.apk": "config.en"}
    bundle = tmp_path / "app.apks"
    with zipfile.ZipFile(bundle, "w") as z:
        for name, split in parts.items():
            z.write(make_apk(tmp_path / name, "com.big", split=split), "splits/" + name)
        z.writestr("Android/obb/com.big/main.1.com.big.obb", b"data")
    phone, a, _sh = connect()
    job = sideload.plan([str(bundle)])[0]
    assert sideload.install(a, phone.serial, job, [])
    verb, files = phone.installed_files[0]
    assert verb == "install-multiple" and len(files) == 3 and not any("x86" in f for f in files)
    assert any("push" in c for c in a.calls)


# ----- the rest

def test_permissions():
    assert len(permissions.data()["permissions"]) > 1500
    assert permissions.in_category("reader") and all(permissions.in_category(c) for c, _t in permissions.categories())
    p = permissions.by_name()[PERM + "DUMP"]
    assert permissions.commands(p, "a.b", True) == ["pm grant a.b android.permission.DUMP"]
    assert not permissions.commands(permissions.by_name()[PERM + "INJECT_EVENTS"], "a.b", True)
    for p in permissions.data()["permissions"]:
        assert permissions.details(p)
    known = {o["name"] for o in permissions.appops()}
    for power in screenreader.POWERS:
        assert set(power.ops) <= known
        assert power.key == "shizuku" or all("grant" in permissions.by_name()[x]["how"] for x in power.perms), power.key
    own = permissions.from_device("All Permissions:\n\n+ permission:com.maker.SECRET\n  package:com.maker\n  label:Secret\n  description:null\n  protectionLevel:dangerous\n+ permission:android.permission.DUMP\n  protectionLevel:signature\n")
    assert [(p["name"], p["how"]) for p in own] == [("com.maker.SECRET", ["grant"])]


@pytest.mark.parametrize("features, traits, kind", [
    (["android.software.leanback"], "tv", "tv"), (["android.hardware.type.watch"], "watch", "watch"), (["android.hardware.type.automotive"], "automotive", "car"),
    ([], "tablet", "tablet"), (["amazon.hardware.fire_tv"], "", "tv"), (["android.hardware.telephony"], "default", "phone"), ([], "", "device")])
def test_kinds_of_devices(features, traits, kind):
    phone, _a, sh = connect(features=features)
    phone.props["ro.build.characteristics"] = traits
    info = device.read_info(sh)
    assert info["kind"] == kind and "Android 17" in device.short(info)


def test_setup_steps_speak_the_language_of_each_screen_reader():
    """Every device, connection and screen reader: complete, with the right gestures, and nothing that needs sight."""
    for i, (key, _name, _make, kind) in enumerate(setup_help.DEVICES):
        for how in (0, 1):
            for r, (reader, _n, _note) in enumerate(setup_help.READERS):
                text = setup_help.instructions(i, how, r, "nvda")
                assert "Developer mode" in text and "1. " in text and "NVDA+Down Arrow" in text and "{" not in text and ".." not in text, (key, reader)
                assert "  " not in text, (key, reader)
                if reader != "none" and kind == "touch":
                    assert "double tap it seven times" in text and "wipe right until you hear" in text, (key, reader)
                    assert not re.search(r"\btap (it|the|on)\b(?! with)", re.sub(r"[Dd]ouble tap", "", text)), (key, reader)
                if kind == "remote":
                    assert "press OK on it seven times" in text and "wipe right" not in text and "ouble tap" not in text, (key, reader)
                assert not re.search(r"\b(click|look at|you see|icon|gear|top right|top left|three lines|under it|blue|green|red|swipe up from)\b", text, re.I), (key, reader)
    assert "Caps Lock+A" in setup_help.instructions(0, 0, 0, "jaws") and "Narrator+Down" in setup_help.instructions(0, 0, 0, "narrator")


FEED = """<sdk><remotePackage path="platform-tools"><revision><major>99</major><minor>0</minor><micro>0</micro></revision><channelRef ref="channel-2"/>
<archives><archive><complete><size>5</size><checksum type="sha1">aa</checksum><url>new-win.zip</url></complete><host-os>windows</host-os></archive></archives></remotePackage>
<remotePackage path="platform-tools"><revision><major>37</major><minor>0</minor><micro>3</micro></revision><channelRef ref="channel-0"/><archives>
<archive><complete><size>5</size><checksum type="sha1">bb</checksum><url>pt-linux.zip</url></complete><host-os>linux</host-os></archive>
<archive><complete><size>6</size><checksum type="sha1">cc</checksum><url>pt-win.zip</url></complete><host-os>windows</host-os></archive></archives></remotePackage></sdk>"""


def test_tools_download_choice_and_safety(tmp_path):
    for host, file, checksum in (("windows", "pt-win.zip", "cc"), ("linux", "pt-linux.zip", "bb")):
        p = tools_install.pick_package(FEED, host)
        assert p["version"] == (37, 0, 3) and p["url"].endswith(file) and p["checksum"] == checksum
    assert tools_install.pick_package(FEED) == tools_install.pick_package(FEED, "linux" if LINUX else "windows")
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("../../outside.txt", "x")
    with pytest.raises(tools_install.InstallError):
        tools_install.unpack(evil, tmp_path / "out")
    old, new = tmp_path / "tools", tmp_path / "new"
    for folder, text in ((old, "old"), (new, "new")):
        folder.mkdir()
        (folder / "adb.exe").write_text(text)
    tools_install.replace_folder(new, old)
    assert (old / "adb.exe").read_text() == "new" and not (tmp_path / "tools.old").exists()


def test_log_hides_private_things():
    text = log.redact("run ['adb', 'pair', '192.168.1.2:37000', '123456'] me@example.com cmd wifi connect-network home wpa2 'my secret'")
    assert "123456" not in text and "example.com" not in text and "my secret" not in text


@pytest.mark.parametrize("line", [
    "run ['adb', '-s', 'X1', 'shell', 'locksettings set-pin --old 7391 8264']", "run ['adb', 'shell', \"locksettings clear --old '7391 b'\"]",
    "locksettings verify --old 7391", "locksettings set-password --old 8264 7391", "locksettings set-pattern 7391",
    "done code=0 in 0.31s, 20 characters: \"Pin set to '7391'\\n\"", "done code=0 in 0.31s, 9 characters: \"Old password '7391' didn't match\\n\"",
    "run ['adb', 'shell', 'input text 7391']", "run ['adb', 'shell', 'input -d 2 text 7391']", "run ['adb', 'shell', 'input keyboard text 7391']"])
def test_log_hides_the_lock_and_typed_text(line):
    assert "7391" not in log.redact(line) and "8264" not in log.redact(line)


def test_log_keeps_what_is_not_private():
    for line in ("locksettings get-disabled", "input keyevent 26", "input tap 100 200", "the input was no text", "cmd input text"):
        assert log.redact(line) == line


def test_an_older_log_is_cleaned(tmp_path):
    (tmp_path / "debug.log").write_text("first\nrun locksettings set-pin 7391\nlast\n", "utf-8")
    (tmp_path / "debug.log.1").write_text("nothing private\n", "utf-8")
    log._clean(tmp_path)
    text = (tmp_path / "debug.log").read_text("utf-8")
    assert "7391" not in text and text.startswith("first\n") and text.endswith("\nlast\n")
    assert (tmp_path / "debug.log.1").read_text("utf-8") == "nothing private\n"
