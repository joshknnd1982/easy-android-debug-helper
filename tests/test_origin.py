"""Appear installed from Google Play, replacing an app, turning debugging off, and downloads."""
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import threading

import pytest
from fake import PERM, FakeAdb, FakePhone, make_apk

from eadh import apkinfo, changes, checkup, downloads, errors, finish, newreader, origin, rescue, screenreader, sideload, swap
from eadh.system import LINUX

SANDFLY, TALKBACK, ESPEAK, GOOGLE, GAME = "io.github.aaron_gh.sandfly", "com.google.android.marvin.talkback", "com.reecedunn.espeak", "com.google.android.tts", "com.example.game"
MENU, PLAY, OPEN = screenreader.SHORTCUT_MENU, origin.PLAY, downloads._open
BOUNCE = "org.accessible.bounceback"


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(newreader, "WAIT", 0)
    monkeypatch.setattr(finish, "WAIT", 0)


class Bench:
    def __init__(self, tmp_path, **more):
        self.phone = FakePhone(**more)
        self.phone.packages[ESPEAK] = dict(system=False, tts=".TtsService")
        self.adb = FakeAdb(self.phone)
        self.raw = lambda c: self.adb.shell(c, self.phone.serial)
        self.book = changes.Book(tmp_path / "changes.json")
        self.recorder = changes.Recorder(self.raw, self.book, self.phone.serial)

    def sh(self, command):
        self.recorder.before(command)
        return self.raw(command)

    def source(self, package):
        return self.phone.packages[package].get("installer")

    def wear(self, package, service):
        """This screen reader is on."""
        self.phone.secure["enabled_accessibility_services"] = f"{package}/{service}"

    @property
    def readers(self):
        return self.phone.secure["enabled_accessibility_services"]

    def install(self, *files, everything=True, flags=()):
        chooser = origin.Chooser(self.raw, everything, lambda package: self.recorder.remember([("source", "", package)]))
        jobs = sideload.plan([str(f) for f in files])
        for job in jobs:
            sideload.install(self.adb, self.phone.serial, job, list(flags), None, chooser)
        return jobs, chooser

    def swap(self, job, chooser, flags=()):
        said = []
        return swap.swap(self.adb, self.raw, self.phone.serial, job, list(flags), chooser, said.append), said


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


# ----- the scripts themselves, in a real shell ---------------------------------------------------------------------

def shell():
    """The shell that comes with Git. The bash of Windows itself is another one, which may not be set up."""
    if LINUX:
        return shutil.which("bash")
    git = shutil.which("git")
    places = [p / "bin" / "bash.exe" for p in pathlib.Path(git).resolve().parents] if git else []
    return next((str(p) for p in places if p.is_file()), "")


STUBS = r'''
getprop() { echo "$SDK"; }
settings() { echo "settings $*" >> log.txt; }
sleep() { :; }
cp() { case "$1" in *full*) echo "cp: No space left on device"; return 1;; esac; echo "$1" > "$2"; }
pm() {
  echo "pm $*" >> log.txt
  case "$1" in
    path) printf "$FILES";;
    uninstall) if [ -n "$KEEP" ]; then echo "Failure [DELETE_FAILED_INTERNAL_ERROR]"; return 1; fi; echo Success;;
    install-create)
      case "$*" in *"$REFUSE"*) echo "Error: Unknown option --odd"; return 1;; esac
      echo "Success: created install session [1234567]";;
    install-write) case "$4" in $BADFILE) echo "Error: failed to write"; return 1;; esac; echo "Success: streamed 5 bytes";;
    install-commit)
      if [ -n "$TOO_OLD" ] && ! tail -n 5 log.txt | grep -q -e --bypass; then echo "Failure [INSTALL_FAILED_DEPRECATED_SDK_VERSION: too old]"; return 1; fi
      if [ -n "$BADAPP" ] && tail -n 3 log.txt | grep -q /new/; then echo "Failure [INSTALL_FAILED_INVALID_APK]"; return 1; fi
      echo Success;;
  esac
}
'''


def run(tmp_path, command, **env):
    if not shell():
        pytest.skip("Git's shell is not on this PC")
    values = {"SDK": "36", "FILES": r"package:/data/app/~~a==/x-1/base.apk\npackage:/data/app/~~a==/x-1/split_de.apk\n", "REFUSE": "no such text", "BADFILE": "none", "KEEP": "", "TOO_OLD": "", "BADAPP": "", **env}
    (tmp_path / "log.txt").write_text("")
    r = subprocess.run([shell(), "-c", STUBS + command.replace(swap.FOLDER, "swapping")], cwd=tmp_path, env={**os.environ, **values}, capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout + r.stderr, (tmp_path / "log.txt").read_text().splitlines()


def test_the_device_installs_an_app_over_itself(tmp_path):
    code, out, log = run(tmp_path, origin.command("com.x.y", PLAY, ["com.x.y/.S"]))
    assert code == 0 and origin.finished(out), out
    assert log[:6] == ["pm path com.x.y", f"pm install-create -r -t --user current -i {PLAY} --package-source 2", "pm install-write 1234567 0.apk /data/app/~~a==/x-1/base.apk",
                       "pm install-write 1234567 1.apk /data/app/~~a==/x-1/split_de.apk", "pm install-commit 1234567", "settings put secure enabled_accessibility_services "]
    assert log[6:] == ["settings put secure enabled_accessibility_services com.x.y/.S", "settings put secure accessibility_enabled 1"]


@pytest.mark.parametrize("installer, sdk, options", [(PLAY, "34", f" -i {PLAY}"), (PLAY, "", f" -i {PLAY}"), (None, "36", ""), ("com.some.browser", "36", " -i com.some.browser")])
def test_only_newer_devices_get_the_mark_of_a_store(tmp_path, installer, sdk, options):
    code, out, log = run(tmp_path, origin.command("com.x.y", installer), SDK=sdk)
    assert code == 0 and origin.finished(out) and log[1] == "pm install-create -r -t --user current" + options, (out, log)


def test_an_app_older_than_the_rules_is_installed_again_all_the_same(tmp_path):
    code, out, log = run(tmp_path, origin.command("com.x.y", PLAY), TOO_OLD="1")
    assert code == 0 and origin.finished(out) and "DEPRECATED" not in out
    assert "--bypass-low-target-sdk-block" in log[5]


@pytest.mark.parametrize("env, word", [({"FILES": ""}, "no app file"), ({"REFUSE": "-i"}, "Unknown option"), ({"BADFILE": "*split*"}, "failed to write")])
def test_a_refusal_leaves_the_app_alone(tmp_path, env, word):
    code, out, log = run(tmp_path, origin.command("com.x.y", PLAY, ["com.x.y/.S"]), **env)
    assert code != 0 and not origin.finished(out) and word in out
    assert not any("commit" in s or "settings" in s for s in log)
    assert any("abandon" in s for s in log) == (word != "Unknown option")


def swapping(tmp_path, **env):
    folder = tmp_path / "swapping" / "new"
    folder.mkdir(parents=True)
    (folder / "0.apk").write_text("new")
    line = swap.command("com.x.y", "org.fdroid.fdroid", ["-i", PLAY], {"tts_default_synth": "com.x.y", "accessibility_shortcut_target_service": "com.other/.S"}, ["com.x.y/.S"])
    return (*run(tmp_path, line, **env), tmp_path / "swapping")


def test_the_device_replaces_an_app(tmp_path):
    code, out, log, folder = swapping(tmp_path)
    assert code == 0 and re.search(r"^Success$", out, re.M) and swap.OLD_IS_BACK not in out and not folder.exists(), out
    assert log[1:5] == ["pm uninstall com.x.y", f"pm install-create -r -t --user current -i {PLAY}", "pm install-write 1234567 0.apk swapping/new/0.apk", "pm install-commit 1234567"]
    assert log[5] == "settings put secure tts_default_synth com.x.y" and log[7].endswith("services com.x.y/.S") and not any("com.other" in s for s in log)


def test_the_old_app_comes_back_when_the_new_one_does_not_go_in(tmp_path):
    code, out, log, folder = swapping(tmp_path, BADAPP="1")
    assert code != 0 and swap.OLD_IS_BACK in out and "INVALID_APK" in out and not folder.exists()
    assert "pm install-create -r -t --user current -i org.fdroid.fdroid" in log and "pm install-write 1234567 1.apk swapping/old/1.apk" in log
    assert log[-2].endswith("services com.x.y/.S")                                             # and it speaks again


@pytest.mark.parametrize("env, word", [({"KEEP": "1"}, "DELETE_FAILED"), ({"FILES": "package:/data/full.apk"}, "space"), ({"FILES": ""}, "not found")])
def test_nothing_is_removed_when_it_would_not_work(tmp_path, env, word):
    code, out, log, folder = swapping(tmp_path, **env)
    assert code != 0 and word in out and not any("install-create" in s for s in log) and not folder.exists()
    assert ("pm uninstall com.x.y" in log) == ("KEEP" in env)


# ----- installed apps ----------------------------------------------------------------------------------------------

def test_an_installed_app_appears_installed_from_google_play_and_back(bench):
    ok, words = origin.set_source(bench.sh, GAME, PLAY)
    assert ok and words == f"{GAME} now appears installed from Google Play." and bench.source(GAME) == PLAY
    assert bench.recorder.items == {("source", "", GAME): {"was": None, "name": ""}}
    assert origin.set_source(bench.sh, GAME, PLAY) == (True, f"{GAME} already appears installed from Google Play.")
    assert [r.text for r in changes.rows(changes.pending(bench.raw, bench.recorder.items), bench.recorder.items)] == [f"{GAME}: Appears installed from, was no store, is Google Play"]
    r = changes.take_back(bench.raw, bench.book, bench.recorder.items)
    assert r.ok and bench.source(GAME) is None and not bench.recorder.items


def test_the_former_store_comes_back(bench):
    bench.phone.packages["org.fdroid.fdroid"] = dict(system=False)
    bench.phone.packages[GAME]["installer"] = "org.fdroid.fdroid"
    apps, play = origin.look(bench.raw)
    app = next(a for a in apps if a.package == GAME)
    assert play and origin.source_name(app.installer) == "F-Droid" and not app.speech and "F-Droid" in app.about
    assert origin.set_all(bench.sh, [app], PLAY)[0] and bench.source(GAME) == PLAY
    assert origin.put_back(bench.sh, [app], bench.recorder.items) == (True, f"{GAME} now appears installed from F-Droid.")
    assert bench.source(GAME) == "org.fdroid.fdroid"


def test_a_screen_reader_in_use_starts_again(bench):
    bench.wear(SANDFLY, ".SandflyService")
    assert origin.set_source(bench.sh, SANDFLY, PLAY) == (True, "SandFly now appears installed from Google Play.")
    line = next(c for c in bench.phone.log if "eadh_source" in c)
    assert "&& { trap '' HUP; settings put secure enabled_accessibility_services" in line and SANDFLY in bench.readers
    bench.phone.packages[SANDFLY].update(installer=None, blocked=True)
    ok, words = origin.set_source(bench.sh, SANDFLY, PLAY)
    assert not ok and "press F9" in words


def test_what_cannot_be_done_is_told(bench):
    assert origin.set_source(bench.sh, "com.not.there", PLAY)[0] is False
    assert "came with the device" in origin.set_source(bench.sh, TALKBACK, PLAY)[1] and bench.source(TALKBACK) is None
    bench.phone.packages[GAME]["stubborn"] = True
    ok, words = origin.set_source(bench.sh, GAME, PLAY)
    assert not ok and "free space" in words and errors.DO in words
    bench.phone.packages[GAME]["stubborn"], bench.phone.forgets = False, True
    ok, words = origin.set_source(bench.sh, GAME, PLAY)
    assert not ok and "did not keep the name" in words
    del bench.phone.packages[PLAY]                                                             # Fire TV and others
    assert origin.set_source(bench.sh, GAME, PLAY) == (False, origin.NO_PLAY)
    assert not any("eadh_source" in c for c in bench.phone.log[-3:])


def test_a_pulled_cable_is_not_taken_for_a_lost_app(bench, tmp_path):
    bench.wear(SANDFLY, ".SandflyService")
    bench.phone.unplug = True
    ok, words = origin.set_source(bench.sh, SANDFLY, PLAY)
    assert not ok and "finishes this by itself" in words and "F9" not in words and bench.source(SANDFLY) == PLAY and SANDFLY in bench.readers
    bench.phone.state = "device"
    bench.phone.packages[SANDFLY]["newer"] = True
    jobs, chooser = bench.install(make_apk(tmp_path / "a.apk", SANDFLY))
    bench.phone.unplug = True
    ok, _said = bench.swap(jobs[0], chooser)
    assert not ok and "finishes this by itself" in jobs[0].message and "gone" not in jobs[0].message and "F7" in jobs[0].message
    assert SANDFLY in bench.readers and not swap.clashes(jobs[0])


def test_all_speech_apps_at_once_with_the_speaking_one_last(bench):
    bench.wear(SANDFLY, ".SandflyService")
    apps, _play = origin.look(bench.raw)
    speech = [a for a in apps if a.speech]
    assert {a.package for a in speech} == {SANDFLY, ESPEAK, "com.broken.tts"} and apps[:3] == speech
    ok, words = origin.set_all(bench.sh, speech, PLAY)
    assert ok and words == "3 of 3 apps appear installed from Google Play."
    done = [re.search(r"; eadh_source (\S+)", c).group(1) for c in bench.phone.log if "; eadh_source " in c]
    assert done[0] == ESPEAK and set(done[1:]) == {SANDFLY, "com.broken.tts"}
    stop = threading.Event()
    stop.set()
    assert "0 of 3" in origin.set_all(bench.sh, speech, None, None, stop)[1]
    bench.phone.state = "unauthorized"
    assert origin.look(bench.raw) is None


# ----- installing from files ---------------------------------------------------------------------------------------

def test_speech_apps_always_appear_from_google_play(bench, tmp_path):
    """Known ones, a new screen reader and a new engine. Another app only when it is wanted."""
    bench.phone.packages["org.fdroid.fdroid"] = dict(system=False)
    files = [make_apk(tmp_path / "1.apk", SANDFLY), make_apk(tmp_path / "2.apk", "org.new.reader", touch=True), make_apk(tmp_path / "3.apk", "org.new.voice", engine=True), make_apk(tmp_path / "4.apk", GAME)]
    bench.phone.packages[GAME]["installer"] = "org.fdroid.fdroid"
    jobs, chooser = bench.install(*files, everything=False)
    assert all(j.status == "installed" for j in jobs), jobs
    assert [bench.source(p) for p in (SANDFLY, "org.new.reader", "org.new.voice", GAME)] == [PLAY, PLAY, PLAY, "org.fdroid.fdroid"]       # an update keeps the store from before
    assert [j.play for j in jobs] == ["yes", "yes", "yes", ""] and "appears installed from Google Play" in jobs[0].message
    assert sideload.summary(jobs, chooser) == "4 of 4 installed. 3 appear installed from Google Play."
    assert bench.recorder.items == {("source", "", SANDFLY): {"was": None, "name": ""}, ("source", "", GAME): {"was": "org.fdroid.fdroid", "name": ""}}
    jobs, _chooser = bench.install(files[3])
    assert bench.source(GAME) == PLAY
    changes.take_back(bench.raw, bench.book, bench.recorder.items)
    assert bench.source(GAME) == "org.fdroid.fdroid" and bench.source(SANDFLY) is None


def test_bounceback_always_appears_from_google_play(bench, tmp_path):
    """The switcher has no accessibility service, so its file does not tell that it belongs to the screen readers."""
    file = make_apk(tmp_path / "BounceBack.apk", BOUNCE)
    assert not apkinfo.speaks(file)
    jobs, _chooser = bench.install(file, make_apk(tmp_path / "game.apk", GAME), everything=False)
    assert [j.status for j in jobs] == ["installed", "installed"] and [j.play for j in jobs] == ["yes", ""]
    assert bench.source(BOUNCE) == PLAY and bench.source(GAME) is None
    app = next(a for a in origin.look(bench.raw)[0] if a.package == BOUNCE)
    assert app.speech and app.name == "BounceBack" and "works together with screen readers" in app.about


@pytest.mark.parametrize("reader, engine, full", [(SANDFLY, ESPEAK, True), (SANDFLY, "", False), ("", ESPEAK, False)])
def test_a_setup_also_marks_bounceback(bench, reader, engine, full):
    """F7 and F8, for a BounceBack that came to the device in another way. One from a real store keeps its store."""
    assert newreader.set_up(bench.sh, reader, engine, full=full).ok and BOUNCE not in bench.phone.packages      # nothing happens without it
    bench.phone.packages[BOUNCE] = dict(system=False)
    bench.recorder = changes.Recorder(bench.raw, bench.book, bench.phone.serial)                # every job of the program has its own
    assert newreader.set_up(bench.sh, reader, engine, full=full).ok and bench.source(BOUNCE) == PLAY
    assert any(r.text == "BounceBack: Appears installed from, was no store, is Google Play" for r in changes.rows(changes.pending(bench.raw, bench.recorder.items), bench.recorder.items))
    changes.take_back(bench.raw, bench.book, bench.recorder.items)
    assert bench.source(BOUNCE) is None
    bench.phone.packages["org.fdroid.fdroid"] = dict(system=False)
    bench.phone.packages[BOUNCE]["installer"] = "org.fdroid.fdroid"
    assert newreader.set_up(bench.sh, reader, engine, full=full).ok and bench.source(BOUNCE) == "org.fdroid.fdroid"
    bench.phone.packages[BOUNCE].update(installer=None, stubborn=True)                          # it never stops a setup
    assert newreader.set_up(bench.sh, reader, engine, full=full).ok


@pytest.mark.parametrize("sdk, mark", [("37", True), ("35", True), ("34", False), ("28", False)])
def test_the_mark_of_a_store_fits_the_android_version(bench, tmp_path, sdk, mark):
    bench.phone.props["ro.build.version.sdk"] = sdk
    jobs, _c = bench.install(make_apk(tmp_path / "1.apk", GAME))
    assert jobs[0].play == "yes" and ("--package-source" in bench.adb.calls[-2]) == mark


def test_the_app_is_more_important_than_its_mark(bench, tmp_path):
    bench.phone.no_store = True
    jobs, chooser = bench.install(make_apk(tmp_path / "1.apk", GAME))
    assert jobs[0].status == "installed" and jobs[0].play == "no" and "did not let it" in jobs[0].message
    assert "1 could not be made to appear" in sideload.summary(jobs, chooser)
    del bench.phone.packages[PLAY]
    jobs, chooser = bench.install(make_apk(tmp_path / "1.apk", GAME))
    assert jobs[0].status == "installed" and jobs[0].message == "installed" and "has no Google Play" in sideload.summary(jobs, chooser)


def test_engines_are_known_by_what_they_say(tmp_path):
    assert apkinfo.is_speech_engine(make_apk(tmp_path / "v.apk", "org.new.voice", engine=True)) and not apkinfo.is_speech_engine(make_apk(tmp_path / "g.apk", GAME))
    import zipfile
    with zipfile.ZipFile(tmp_path / "all.apks", "w") as z:
        z.write(tmp_path / "v.apk", "base.apk")
    assert apkinfo.speaks(tmp_path / "all.apks") and not apkinfo.speaks(tmp_path / "missing.apk")


def test_a_setup_marks_what_came_from_a_file(bench):
    """F8 and F7: a screen reader that was sideloaded with another program. One from a real store keeps its store."""
    result = newreader.set_up(bench.sh, SANDFLY, ESPEAK)
    assert result.ok and bench.source(SANDFLY) == bench.source(ESPEAK) == PLAY, result.summary
    bench.phone.packages["org.fdroid.fdroid"] = dict(system=False)
    bench.phone.packages[ESPEAK]["installer"] = "org.fdroid.fdroid"
    assert newreader.set_up(bench.sh, "", ESPEAK).ok and bench.source(ESPEAK) == "org.fdroid.fdroid"
    bench.phone.packages[SANDFLY].update(installer=None, stubborn=True)                         # it never stops a setup
    assert newreader.set_up(bench.sh, SANDFLY, "").ok
    changes.take_back(bench.raw, bench.book, bench.recorder.items)
    assert bench.source(SANDFLY) is None and TALKBACK in bench.readers


def test_the_check_up_finds_a_reader_without_a_store(bench):
    bench.wear(SANDFLY, ".SandflyService")
    found = next(f for f in checkup.run(bench.raw) if "SandFly does not name a store" in f.title)
    assert found.level == checkup.TIP and checkup.repair(bench.sh, [found])
    assert bench.source(SANDFLY) == PLAY and any("SandFly appears installed from Google Play" in f.title for f in checkup.run(bench.raw))


# ----- the volume keys ---------------------------------------------------------------------------------------------

def test_the_volume_keys(bench):
    bench.phone.packages[MENU] = dict(system=False, a11y=".ShortcutMenuService", requested={PERM + "WRITE_SECURE_SETTINGS"})
    s = bench.phone.secure
    assert newreader.set_up(bench.sh, SANDFLY, "", shortcut=newreader.KEEP).ok and "accessibility_shortcut_target_service" not in s
    r = newreader.set_up(bench.sh, SANDFLY, "", shortcut=MENU)
    assert r.ok and s["accessibility_shortcut_target_service"].startswith(MENU) and "starts Shortcut Menu" in r.summary
    assert s["accessibility_shortcut_dialog_shown"] == "1" and PERM + "WRITE_SECURE_SETTINGS" in bench.phone.packages[MENU]["granted"]
    assert SANDFLY in bench.readers and MENU not in bench.readers and bench.source(SANDFLY) == PLAY
    rescue.undo(bench.raw, r.undo)
    assert "accessibility_shortcut_target_service" not in s and "accessibility_shortcut_dialog_shown" not in s
    assert newreader.set_up(bench.sh, SANDFLY, "").ok and s["accessibility_shortcut_target_service"].startswith(SANDFLY)
    del bench.phone.packages[MENU]
    assert "were not changed" in newreader.set_up(bench.sh, "", "", shortcut=MENU).summary


# ----- replacing an app --------------------------------------------------------------------------------------------

def test_a_newer_reader_in_use_is_replaced_and_speaks_again(bench, tmp_path):
    bench.wear(SANDFLY, ".SandflyService")
    old = bench.phone.packages[SANDFLY]
    old.update(newer=True, granted={PERM + "DUMP", PERM + "READ_CONTACTS"})
    bench.phone.ops[(SANDFLY, "SYSTEM_ALERT_WINDOW")] = "allow"
    bench.phone.whitelist.add(SANDFLY)
    bench.phone.secure["accessibility_shortcut_target_service"] = f"{SANDFLY}/.SandflyService"
    jobs, chooser = bench.install(make_apk(tmp_path / "old.apk", SANDFLY))
    assert jobs[0].status == "failed" and swap.clashes(jobs[0]) and "newer version" in jobs[0].message
    ok, said = bench.swap(jobs[0], chooser, ["-g"])
    assert ok and jobs[0].status == "installed" and jobs[0].play == "yes" and "has its access" in jobs[0].message, jobs[0].message
    assert old["granted"] == {PERM + "DUMP", PERM + "READ_CONTACTS"} and bench.phone.ops[(SANDFLY, "SYSTEM_ALERT_WINDOW")] == "allow"
    assert SANDFLY in bench.readers and SANDFLY in bench.phone.secure["accessibility_shortcut_target_service"] and said[-1] == "SandFly is on again."
    assert " -g -i com.android.vending --package-source 2; r=$?" in next(c for c in bench.phone.log if "eadh_swap " in c)


def test_the_new_version_may_name_its_service_differently(bench, tmp_path):
    bench.wear(SANDFLY, ".SandflyService")
    bench.phone.packages[SANDFLY].update(other_key=True, becomes={"a11y": ".NewService"})
    jobs, chooser = bench.install(make_apk(tmp_path / "a.apk", SANDFLY))
    assert bench.swap(jobs[0], chooser)[0] and bench.readers.endswith(".NewService")


def test_a_reader_that_does_not_start_after_the_swap_gives_way_to_another(bench, tmp_path):
    bench.wear(SANDFLY, ".SandflyService")
    bench.phone.packages[SANDFLY].update(newer=True, becomes={"blocked": True})
    jobs, chooser = bench.install(make_apk(tmp_path / "a.apk", SANDFLY))
    ok, said = bench.swap(jobs[0], chooser)
    assert ok and "TalkBack was turned on" in said[-1] and TALKBACK in bench.readers and SANDFLY not in bench.readers


def test_a_swap_that_fails_says_what_is_on_the_device(bench, tmp_path):
    bench.phone.secure["tts_default_synth"] = ESPEAK
    p = bench.phone.packages[ESPEAK]
    p.update(other_key=True, installer=PLAY)
    jobs, chooser = bench.install(make_apk(tmp_path / "bad.apk", ESPEAK))
    ok, said = bench.swap(jobs[0], chooser)
    assert not ok and "old app is on the device again, but without its data" in jobs[0].message and "not signed" in jobs[0].message
    assert bench.source(ESPEAK) == PLAY and said[-1] == "eSpeak NG is the speech engine again."
    p["stubborn"] = True
    assert not bench.swap(jobs[0], chooser)[0] and "The old app was not removed" in jobs[0].message
    p.update(stubborn=False, lost=True)
    assert not bench.swap(jobs[0], chooser)[0] and swap.FOLDER in jobs[0].message and "not enough free space" in jobs[0].message


def test_built_in_apps_are_not_swapped(bench, tmp_path):
    bench.phone.packages[TALKBACK]["newer"] = True
    jobs, chooser = bench.install(make_apk(tmp_path / "a.apk", TALKBACK), make_apk(tmp_path / "broken.apk", GAME))
    assert not bench.swap(jobs[0], chooser)[0] and "came with the device" in jobs[0].message and not swap.clashes(jobs[1])
    assert not bench.phone.pushed and not any("eadh_swap" in c for c in bench.phone.log)


# ----- turning debugging off ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("wireless, last", [(False, "adb_enabled"), (True, "adb_wifi_enabled")])
def test_debugging_is_turned_off_with_the_connection_last(bench, wireless, last):
    g = bench.phone.globals
    g.update(adb_enabled="1", adb_wifi_enabled="1", development_settings_enabled="1")
    ok, words = finish.turn_off(bench.raw, lambda: g[last] == "1", wireless)
    assert ok and "not connected any more" in words and set(g.values()) == {"0"}
    assert finish.command(wireless).endswith(f"{last} 0")


def test_debugging_that_stays_on_is_told(bench):
    g = bench.phone.globals
    g.update(adb_enabled="1", development_settings_enabled="1")
    bench.phone.refuse = "settings put global"
    ok, words = finish.turn_off(bench.raw, lambda: True, False)
    assert not ok and "still on" in words and errors.DO in words
    bench.phone.refuse = ""
    ok, words = finish.turn_off(bench.raw, lambda: True, False)
    assert ok and "unplug the cable" in words
    bench.phone.state = "unauthorized"
    assert not finish.turn_off(bench.raw, lambda: True, False)[0]


# ----- downloads ---------------------------------------------------------------------------------------------------

DATA = b"an app" * 1000


def release(name="sandfly.apk", digest=True, size=len(DATA)):
    return {"name": "SandFly 9", "tag_name": "v9", "assets": [{"name": "notes.txt", "size": 1, "browser_download_url": "https://x/notes.txt"},
            {"name": name, "size": size, "browser_download_url": "https://x/" + name, "digest": "sha256:" + hashlib.sha256(DATA).hexdigest() if digest else None}]}


@pytest.fixture
def web(monkeypatch, tmp_path):
    monkeypatch.setattr(downloads, "folder", lambda: tmp_path / "downloads")
    pages, asked = {}, []

    def answer(url):
        asked.append(url)
        if isinstance(pages[url.split("/")[2]], Exception):
            raise pages[url.split("/")[2]]
        return io.BytesIO(pages[url.split("/")[2]])
    monkeypatch.setattr(downloads, "_open", answer)
    pages.update({"api.github.com": json.dumps(release()).encode(), "x": DATA})
    return pages, asked


def test_a_download_is_checked_and_kept(web, tmp_path):
    pages, asked = web
    percents = []
    path, version, checked = downloads.get(downloads.ITEMS[0], False, lambda p, words: percents.append(p))
    assert pathlib.Path(path).read_bytes() == DATA and version == "SandFly 9" and checked and percents[-1] == 100
    assert downloads.get(downloads.ITEMS[0])[0] == path and len(asked) == 3                    # the same file is not downloaded twice
    pages["api.github.com"] = json.dumps(release(digest=False)).encode()
    assert downloads.get(downloads.ITEMS[0])[2] is False
    assert [p.name for p in (tmp_path / "downloads" / "sandfly").iterdir()] == ["sandfly.apk"]


@pytest.mark.parametrize("change, word", [({"x": DATA[:-1]}, "damaged"), ({"x": b"X" * len(DATA)}, "damaged"), ({"x": OSError("timed out")}, "internet"), ({"api.github.com": b"<html>"}, errors.DO),
                                          ({"api.github.com": json.dumps(release("other.apk")).encode()}, "no file for this device")])
def test_a_bad_download_is_thrown_away(web, tmp_path, change, word):
    web[0].update(change)
    with pytest.raises(downloads.DownloadError) as e:
        downloads.get(downloads.ITEMS[0])
    assert word in str(e.value) and errors.DO in str(e.value)
    assert not [p for p in (tmp_path / "downloads").rglob("*") if p.is_file()]


def test_a_watch_gets_its_own_file_and_escape_stops(web):
    assert downloads.pick(release("sandfly-wear.apk"), downloads.ITEMS[0], True)["name"] == "sandfly-wear.apk"
    stop = threading.Event()
    stop.set()
    with pytest.raises(downloads.DownloadError, match="Stopped"):
        downloads.get(downloads.ITEMS[0], stop=stop)
    with pytest.raises(downloads.DownloadError, match="not secure"):
        OPEN("http://example.com/a.apk")
