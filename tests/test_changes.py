"""Full access without root or Shizuku, and taking every change back, with a simulated phone."""
import copy
import json
import re
import threading

import pytest
from fake import PERM, FakeAdb, FakePhone

from eadh import changes, newreader, rescue, screenreader

SANDFLY, TALKBACK, ESPEAK, GOOGLE = "io.github.aaron_gh.sandfly", "com.google.android.marvin.talkback", "com.reecedunn.espeak", "com.google.android.tts"


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(newreader, "WAIT", 0)


class Bench:
    """A phone, and the two ways to talk to it: with and without a record."""
    def __init__(self, tmp_path, **more):
        self.phone = FakePhone(**more)
        self.phone.packages[ESPEAK] = dict(system=False, tts=".TtsService", requested={PERM + x for x in ("READ_EXTERNAL_STORAGE", "MANAGE_MEDIA", "READ_SMS")})
        adb = FakeAdb(self.phone)
        self.raw = lambda c: adb.shell(c, self.phone.serial)
        self.path = tmp_path / "changes.json"
        self.book = changes.Book(self.path)

    def job(self):
        """Every job of the program has a recorder of its own."""
        recorder = changes.Recorder(self.raw, self.book, self.phone.serial)

        def sh(command):
            recorder.before(command)
            return self.raw(command)
        return sh

    @property
    def items(self):
        return self.book.items(*changes.identify(self.raw, self.phone.serial))

    def picture(self):
        """Everything on the phone that counts. A switch that is default is the same as one that was never set."""
        p = self.phone
        same = lambda k, v: ":".join(screenreader.full_component(s) for s in v.split(":")) if k == changes.SERVICES else v      # noqa: E731
        return copy.deepcopy({"secure": {k: same(k, v) for k, v in p.secure.items() if v}, "global": p.globals, "system": p.system, "battery": p.whitelist, "listeners": p.listeners, "quiet": p.quiet, "data": p.data, "screen": p.screen,
                              "ops": {k: v for t in (p.ops, p.uid_ops) for k, v in t.items() if v != "default"}, "volumes": p.volumes,
                              "granted": {n: x.get("granted") or set() for n, x in p.packages.items()}, "source": {n: x.get("installer") for n, x in p.packages.items()}, "state": {n: x.get("state", "ready") for n, x in p.packages.items()}})

    def back(self, **more):
        return changes.take_back(self.raw, self.book, self.items, **more)


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


# ----- which commands are understood

@pytest.mark.parametrize("command, keys", [
    ("pm grant a.b android.permission.DUMP", [("permission", "", "a.b", "android.permission.DUMP")]),
    ("cmd package revoke --user 10 a.b x.Y", [("permission", "10", "a.b", "x.Y")]),
    ("appops set --uid a.b MANAGE_EXTERNAL_STORAGE allow", [("op", "", "a.b", "MANAGE_EXTERNAL_STORAGE", "uid")]),
    ("cmd appops set --user 0 a.b PROJECT_MEDIA allow", [("op", "0", "a.b", "PROJECT_MEDIA", "")]),
    ("settings put global x 1; settings delete secure 'y z' && settings put --user 0 system w ''", [("setting", "", "global", "x"), ("setting", "", "secure", "y z"), ("setting", "0", "system", "w")]),
    ("dumpsys deviceidle whitelist +a.b", [("battery", "a.b")]),
    ("cmd netpolicy add restrict-background-whitelist 10123", [("data", "10123")]),
    ("cmd notification allow_listener a.b/.L", [("listener", "a.b/a.b.L")]),
    ("cmd media_session volume --stream 10 --set 5", [("volume", "10")]),
    ("wm density 500", [("density",)]),
    ("pm disable-user --user 0 a.b", [("state", "0", "a.b"), ("setting", "", "secure", changes.SERVICES)]),
    ("settings get secure x", []), ("dumpsys deviceidle whitelist", []), ("pm list packages -3", []), ("cmd media_session volume --stream 3 --get", []), ("echo 'pm grant a.b c'", []), ("it's broken", []), ("", []),
])
def test_what_a_command_changes(command, keys):
    assert changes.touches(command) == keys


def test_every_power_and_every_known_change_can_be_taken_back(bench):
    """No kind of access may be added that the program cannot undo."""
    reader = screenreader.Reader(bench.raw, SANDFLY)
    reader.refresh()
    reader.requested = {p for power in screenreader.POWERS for p in (*power.perms, power.needs, PERM + "ACCESS_NOTIFICATION_POLICY") if p}
    for power in screenreader.POWERS:
        for on in (True, False):
            for command in reader.commands(power, on) or screenreader.service_commands(["a/b"]):
                assert changes.touches(command), (power.key, command)


# ----- full access

def test_full_access_for_the_present_reader_and_engine(bench):
    phone = bench.phone
    phone.secure.update({"enabled_accessibility_services": SANDFLY + "/.SandflyService", "tts_default_synth": ESPEAK, "tts_default_locale": "deu"})
    r = newreader.set_up(bench.job(), SANDFLY, ESPEAK, False, full=True, hidden=True)
    assert r.ok and not r.changed_speech, r.summary                         # the same ones speak, so nobody has to be asked
    assert phone.globals["hidden_api_policy"] == "1"
    assert {PERM + x for x in ("DUMP", "WRITE_SECURE_SETTINGS", "READ_CONTACTS")} <= phone.packages[SANDFLY]["granted"]
    assert PERM + "READ_SMS" in phone.packages[ESPEAK]["granted"] and phone.ops[(ESPEAK, "MANAGE_MEDIA")] == "allow"       # both ways to give what the engine asks for
    assert phone.ops[(ESPEAK, "PLAY_AUDIO")] == "allow" and {ESPEAK, SANDFLY} <= phone.whitelist and {phone.uid(ESPEAK), phone.uid(SANDFLY)} <= phone.data["white"]
    assert (ESPEAK, "PROJECT_MEDIA") not in phone.ops and (ESPEAK, "RECEIVE_SENSITIVE_NOTIFICATIONS") not in phone.ops and phone.ops[(SANDFLY, "PROJECT_MEDIA")] == "allow"
    assert phone.secure["tts_default_locale"] == "deu"                      # a choice of the person stays
    assert not any("shizuku" in c.lower() and "pm path" not in c for c in phone.log)
    assert "kinds of access" in r.summary and "eSpeak NG has" in r.summary
    puts = [c for c in phone.log if "put secure enabled_accessibility_services" in c]
    assert any(c.startswith("trap") for c in puts)                          # started again, so that it sees its new access


def test_full_access_never_speaks_of_shizuku_when_it_is_missing(bench):
    bench.phone.packages[SANDFLY]["requested"].add(screenreader.SHIZUKU_PERMISSION)
    reader = screenreader.Reader(bench.raw, SANDFLY)
    reader.refresh()
    assert not any("Shizuku" in t for _ok, t in reader.turn_on_everything())
    bench.phone.packages[screenreader.SHIZUKU] = dict(system=False)
    assert any("Shizuku" in t for _ok, t in reader.turn_on_everything())


# ----- taking everything back

def test_everything_comes_back_exactly(bench):
    before = bench.picture()
    r = newreader.set_up(bench.job(), SANDFLY, ESPEAK, True, full=True, hidden=True)
    assert r.ok and r.changed_speech
    sh = bench.job()
    for command in ("settings put system font_scale 1.3", "wm density 500", "pm disable-user --user 0 com.example.game", "cmd media_session volume --stream 3 --set 4", "settings put global window_animation_scale 0"):
        sh(command)
    assert rescue.prepare(sh)[0]
    middle = bench.picture()
    assert middle != before
    bench.book = changes.Book(bench.path)                                   # the program was closed in between
    told = []
    r = bench.back(report=told.append)
    assert r.ok and r.speaks, (r.summary, told)
    assert bench.picture() == before
    assert "TalkBack is on" in r.summary and not bench.items and "changes taken back" in r.summary
    assert bench.back().summary == "Nothing had to be put back."


@pytest.mark.parametrize("old", [False, True])
def test_notification_and_do_not_disturb_access(bench, old):
    """Newer Android versions do not write these into the settings any more, so the notification service is asked."""
    phone = bench.phone
    phone.old = old
    phone.packages[SANDFLY]["requested"].add(PERM + "ACCESS_NOTIFICATION_POLICY")
    bench.raw("cmd notification allow_dnd com.example.game")                # not ours: it stays
    before = bench.picture()
    newreader.set_up(bench.job(), SANDFLY, full=True)
    reader = screenreader.Reader(bench.raw, SANDFLY)
    reader.refresh()
    state = {p.key: reader.state(p) for p in screenreader.POWERS if p.key in ("dnd", "listener")}
    assert state == {"dnd": True, "listener": True} and SANDFLY in phone.quiet
    lines = [g.text for g in changes.rows(changes.pending(bench.raw, bench.items), bench.items)]
    assert "SandFly: Control Do Not Disturb, was off, is on" in lines and "SandFly: Read notifications, was off, is on" in lines
    assert bench.back().ok and not phone.listeners and phone.quiet == {"com.example.game"}
    after = bench.picture()
    for p in (before, after):                                               # an empty list is the same as none
        p["secure"].pop("enabled_notification_listeners", None)
    assert after == before


def test_the_first_state_counts_and_not_the_one_in_between(bench):
    before = bench.picture()
    newreader.set_up(bench.job(), SANDFLY, ESPEAK, full=True)
    rescue.rescue(bench.job())
    newreader.set_up(bench.job(), TALKBACK, GOOGLE, full=True)
    assert bench.back().ok
    after = bench.picture()
    assert after["volumes"][10][0] > 0                                      # it was 0 before the rescue: that stays, so that speech is heard
    after["volumes"] = before["volumes"]
    assert after == before


def test_the_reader_is_on_before_anything_is_taken_away(bench):
    newreader.set_up(bench.job(), SANDFLY, ESPEAK, full=True)
    bench.phone.log.clear()
    bench.back()
    on = next(i for i, c in enumerate(bench.phone.log) if "put secure enabled_accessibility_services" in c and "talkback" in c)
    assert on < next(i for i, c in enumerate(bench.phone.log) if c.startswith("pm revoke"))


def test_keep_what_speaks_now(bench):
    newreader.set_up(bench.job(), SANDFLY, ESPEAK, full=True)
    r = bench.back(keep_speech=True)
    phone = bench.phone
    assert r.ok and r.speaks and "SandFly is on" in r.summary, r.summary
    assert not phone.packages[SANDFLY]["granted"] and not phone.whitelist and phone.secure["tts_default_synth"] == ESPEAK
    assert "sandfly" in phone.secure["enabled_accessibility_services"]
    assert phone.ops[(SANDFLY, "ACCESS_RESTRICTED_SETTINGS")] == "allow" and "stay, because speech or the connection needs them" in r.summary      # without it Android may turn the reader off
    last = max(i for i, c in enumerate(phone.log) if c.startswith("pm revoke"))
    assert any(c.startswith("trap") for c in phone.log[last:])              # it was ended by Android, so it is started again
    r = bench.back()                                                        # the rest can still be taken back later
    assert r.ok and "talkback" in phone.secure["enabled_accessibility_services"] and phone.ops[(SANDFLY, "ACCESS_RESTRICTED_SETTINGS")] == "default"


def test_one_change_only(bench):
    newreader.set_up(bench.job(), SANDFLY, full=True)
    found = changes.pending(bench.raw, bench.items)
    row = next(g for g in changes.rows(found, bench.items) if "Read contacts" in g.text)
    assert row.text == "SandFly: Read contacts, was off, is on"
    assert bench.back(keys=set(row.keys)).ok
    granted = bench.phone.packages[SANDFLY]["granted"]
    assert PERM + "READ_CONTACTS" not in granted and PERM + "DUMP" in granted and bench.items


def test_the_old_reader_is_gone(bench):
    """TalkBack was replaced and removed: something else must speak, and the engine that is gone is not chosen."""
    phone = bench.phone
    newreader.set_up(bench.job(), SANDFLY, ESPEAK, full=True)
    del phone.packages[TALKBACK], phone.packages["com.broken.tts"]
    r = bench.back()
    assert r.speaks and "sandfly" in phone.secure["enabled_accessibility_services"] and "tts_default_synth" not in phone.secure, r.summary
    assert not phone.packages[SANDFLY]["granted"]


def test_the_old_reader_does_not_start(bench):
    phone = bench.phone
    newreader.set_up(bench.job(), SANDFLY, ESPEAK, full=True)
    phone.packages[TALKBACK]["blocked"] = "crash"
    granted = set(phone.packages[SANDFLY]["granted"])
    r = bench.back()
    assert not r.ok and r.speaks and "did not start" in r.summary
    assert "sandfly" in phone.secure["enabled_accessibility_services"] and phone.secure["tts_default_synth"] == ESPEAK
    assert phone.packages[SANDFLY]["granted"] == granted and bench.items    # nothing lost, nothing forgotten


def test_a_pulled_cable_forgets_nothing(bench):
    newreader.set_up(bench.job(), SANDFLY, ESPEAK, full=True)
    saved, count = bench.path.read_text(), [0]
    items = bench.items

    def sh(command):
        count[0] += 1
        if count[0] > 60:
            bench.phone.state = "unauthorized"                              # any answer that is none
        return bench.raw(command)
    r = changes.take_back(sh, bench.book, items)
    assert not r.ok and "Nothing is forgotten" in r.summary and bench.path.read_text() == saved
    bench.phone.state = "device"
    assert bench.back().ok and not bench.phone.packages[SANDFLY]["granted"]


def test_the_wifi_connection_is_not_cut(bench):
    """Without it nobody could ask whether the device still speaks, or start the rescue."""
    sh = bench.job()
    sh("settings put global adb_wifi_enabled 1")
    sh("settings put system font_scale 1.3")
    told = []
    r = bench.back(report=told.append, wireless=True)
    assert r.ok and "1 change taken back. 1 stays, because" in r.summary and any("Wireless debugging: stays" in t for t in told)
    assert bench.phone.globals["adb_wifi_enabled"] == "1" and "font_scale" not in bench.phone.system
    sh("settings put system font_scale 1.3")
    bench.phone.log.clear()
    assert bench.back().ok and "adb_wifi_enabled" not in bench.phone.globals and not bench.items
    last = [c for c in bench.phone.log if c.startswith("settings delete")][-1]
    assert "adb_wifi_enabled" in last                                       # with a cable it goes back too, as the last one


def test_a_refusal_is_told_and_remembered(bench):
    newreader.set_up(bench.job(), SANDFLY, full=True)
    bench.phone.refuse = "pm revoke .*DUMP"
    told = []
    r = bench.back(report=told.append)
    assert not r.ok and "1 could not be taken back" in r.summary and any("Read system state: not changed" in t for t in told)
    assert [k for k in bench.items if k[0] == "permission"] == [("permission", "", SANDFLY, PERM + "DUMP")]


def test_stop_in_the_middle(bench):
    newreader.set_up(bench.job(), SANDFLY, full=True)
    stop = threading.Event()
    r = bench.back(report=lambda t: "Speech:" in t or stop.set(), stop=stop)
    assert "Stopped" in r.summary and r.speaks and bench.items
    assert bench.back().ok and not bench.phone.packages[SANDFLY]["granted"]


def test_apps_of_this_program_only_when_asked(bench):
    recorder = changes.Recorder(bench.raw, bench.book, "PHONE1")
    recorder.installed("com.example.game")
    assert changes.rows(changes.pending(bench.raw, bench.items), bench.items)[0].text.endswith("installed by this program")
    bench.back()
    assert "com.example.game" in bench.phone.packages and bench.items
    assert bench.back(remove_apps=True).ok and "com.example.game" not in bench.phone.packages and not bench.items


def test_what_was_on_before_is_turned_on_again(bench):
    phone = bench.phone
    phone.packages[SANDFLY]["granted"], phone.whitelist = {PERM + "DUMP"}, {SANDFLY}
    phone.data["black"].add(phone.uid(SANDFLY))
    phone.uid_ops[(SANDFLY, "MANAGE_EXTERNAL_STORAGE")] = "deny"
    before, sh = bench.picture(), bench.job()
    for command in (f"pm revoke {SANDFLY} {PERM}DUMP", f"dumpsys deviceidle whitelist -{SANDFLY}", f"cmd netpolicy add restrict-background-whitelist {phone.uid(SANDFLY)}", f"appops set --uid {SANDFLY} MANAGE_EXTERNAL_STORAGE allow"):
        sh(command)
    assert bench.picture() != before and bench.back().ok and bench.picture() == before


# ----- the record

def test_the_same_phone_over_usb_and_wifi_and_after_an_erase(bench):
    bench.phone.props["ro.serialno"], bench.phone.secure["android_id"] = "R5CT1234", "0123456789abcdef"
    bench.job()("settings put system font_scale 1.3")
    assert changes.identify(bench.raw, "192.168.1.4:5555")[0] == "R5CT1234" and bench.items
    assert "0123456789abcdef" not in bench.path.read_text()                 # only a mark of the number is kept
    bench.phone.secure["android_id"] = "fedcba9876543210"                   # erased and set up anew
    assert not bench.items


def test_a_damaged_record_is_kept_as_a_copy(tmp_path):
    path = tmp_path / "changes.json"
    path.write_text('{"PHONE1": 5}')
    assert changes.Book(path).devices == {} and (tmp_path / "changes.damaged.json").exists()


def test_recording_never_stops_a_rescue(bench, monkeypatch):
    monkeypatch.setattr(changes.Book, "save", lambda self: 1 / 0)
    assert rescue.rescue(bench.job()).ok


def test_the_record_is_written_before_the_change(bench):
    seen = []
    raw = bench.raw
    bench.raw = lambda c: (seen.append((c, bench.path.exists() and "font_scale" in bench.path.read_text())), raw(c))[1]
    bench.job()("settings put system font_scale 1.3")
    assert seen[-1] == ("settings put system font_scale 1.3", True)
    assert json.loads(bench.path.read_text())["PHONE1"]["items"][0]["was"] is None


def test_permissions_of_the_right_user():
    dump = ("  Package [a.b] (1):\n    install permissions:\n      x.INSTALL: granted=true\n    User 0: installed=true\n      runtime permissions:\n        x.ONE: granted=true, flags=[ ]\n        x.TWO: granted=false\n"
            "    User 10: installed=true\n      runtime permissions:\n        x.TWO: granted=true\n\nHidden system packages:\n  Package [a.b] (2):\n      x.OLD: granted=true\n")
    assert changes.granted_for(dump) == {"x.INSTALL", "x.ONE"} and changes.granted_for(dump, "10") == {"x.INSTALL", "x.TWO"}


# ----- one app as new, for changes that were never recorded

def test_reset_one_app(bench):
    phone = bench.phone
    newreader.set_up(bench.raw, SANDFLY, full=True)                         # as version 1.0.1 did: without a record
    assert not bench.items
    r = changes.reset_app(bench.raw, bench.book, bench.items, SANDFLY)
    assert r.ok and r.speaks and "taken away from SandFly" in r.summary
    assert not phone.packages[SANDFLY]["granted"] and not phone.whitelist and not phone.listeners and not phone.data["white"]
    left = {op for (n, op), mode in {**phone.ops, **phone.uid_ops}.items() if n == SANDFLY and mode != "default"}
    assert left == set(changes.KEEP_OPS)                                    # it is the running screen reader
    assert "sandfly" in phone.secure["enabled_accessibility_services"]
    assert not changes.reset_app(bench.raw, bench.book, bench.items, "not.there").ok


def test_texts_need_no_sight(bench):
    newreader.set_up(bench.job(), SANDFLY, ESPEAK, full=True, hidden=True)
    lines = [g.text for g in changes.rows(changes.pending(bench.raw, bench.items), bench.items)]
    assert lines[0].startswith(("Screen reader", "Speech", "Volume key")) and len(lines) > 30
    assert "Screen reader and other accessibility services: was TalkBack, is SandFly" in lines
    assert not any(re.search(r"android\.permission|None|True|False|_", t) for t in lines), lines
