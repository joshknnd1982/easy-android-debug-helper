"""The window side of: appear installed from Google Play, replacing an app, downloads, and turning debugging off."""
import pytest
import wx
from fake import make_apk
from test_window import MENU, SANDFLY, TALKBACK, acc, app, check, controls, finish, in_dialog, open_page, press, pump, window  # noqa: F401

from eadh import downloads, newreader, origin, speech
from eadh import finish as finishing
from eadh.ui import pages as P
from eadh.ui.origin_page import OriginPage

PLAY, GAME, ESPEAK = origin.PLAY, "com.example.game", "com.reecedunn.espeak"


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(newreader, "WAIT", 0)
    monkeypatch.setattr(finishing, "WAIT", 0.05)


def source(w, package):
    return w.phone.packages[package].get("installer")


def test_the_page_with_the_keyboard(window):  # noqa: F811
    press(window, ord("P"), ctrl=True, shift=True)
    page = window.current
    assert isinstance(page, OriginPage) and window.pages.index(page) == 10
    assert pump(lambda: len(page.shown_apps) == 3, 5)
    assert not check(controls(page), page.title)
    assert [page.list.text(i) for i in range(3)] == ["com.broken.tts, no store", f"SandFly, no store, {SANDFLY}", f"{GAME}, no store"]
    assert "names no store" in page.about.GetValue() and acc(page.list)[0].startswith("Installed apps")
    page.list.SetFocus()
    page.list.choose(2)
    pump()
    press(window, wx.WXK_RETURN)                                    # Enter works on the selected app
    finish(window)
    assert source(window, GAME) == PLAY and speech.spoken[-1] == f"{GAME} now appears installed from Google Play."
    assert pump(lambda: page.list.text(2) == f"{GAME}, Google Play", 5)
    page.show.SetSelection(2)
    page.fill(True)
    assert len(page.shown_apps) == 2
    page.list.choose(0)
    pump()
    page.toggle()
    assert speech.spoken[-1] == "Marked. 1 app marked" and "marked" in page.list.text(0)
    page.list.choose(1)
    pump()
    page.toggle()
    page.on_run()
    finish(window)
    assert speech.spoken[-1] == "2 of 2 apps appear installed from Google Play." and not page.marked
    assert pump(lambda: page.answered and page.list.text(0) == "No app of this kind is on the device", 5)
    page.show.SetSelection(1)
    page.fill(True)
    page.back()
    finish(window)
    assert source(window, "com.broken.tts") is None and source(window, SANDFLY) == PLAY
    page.all_speech()
    finish(window)
    assert source(window, "com.broken.tts") == PLAY


def test_no_google_play_and_no_device(window):  # noqa: F811
    del window.phone.packages[PLAY]
    page = open_page(window, OriginPage)
    assert pump(lambda: page.apps, 5) and page.about.GetValue().startswith("This device has no Google Play")
    page.on_run()
    assert window.told[-1] == origin.NO_PLAY and not window.job
    window.set_devices([], {"names": [], "debugging": False})
    assert pump(lambda: page.list.text(0) == "No device is ready", 3)
    page.on_run()
    assert "No Android device" in window.told[-1]


def test_a_newer_app_is_replaced_after_a_question(window, tmp_path):  # noqa: F811
    """The whole way: Install all, the question, the replacement; and with No nothing is removed."""
    phone = window.phone
    phone.packages[SANDFLY].update(newer=True, granted={"android.permission.DUMP"})
    phone.secure["enabled_accessibility_services"] = f"{SANDFLY}/.SandflyService"
    page = open_page(window, P.SideloadPage)
    page.after.SetValue(False)
    page.add([make_apk(tmp_path / "reader.apk", SANDFLY)])
    assert pump(lambda: len(page.jobs) == 1, 5)
    window.answer = False
    page.on_run()
    finish(window)
    assert "deletes its data and settings and cannot be undone" in window.asked[-1] and "turned on again" in window.asked[-1]
    assert not any("eadh_swap" in c for c in phone.log) and page.jobs[0].status == "failed"
    window.answer = True
    page.on_run()
    assert pump(lambda: any("eadh_swap " in c for c in phone.log), 10)
    finish(window)
    assert speech.spoken[-1] == "1 of 1 replaced." and "has its access" in page.list.GetString(0)
    assert phone.packages[SANDFLY]["granted"] == {"android.permission.DUMP"} and SANDFLY in phone.secure["enabled_accessibility_services"] and source(window, SANDFLY) == PLAY


def test_the_check_box_is_only_for_other_apps(window, tmp_path):  # noqa: F811
    page = open_page(window, P.SideloadPage)
    page.after.SetValue(False)
    page.play.SetValue(False)
    page.keep_choice()
    assert window.settings["from_play"] is False
    page.add([make_apk(tmp_path / "1.apk", SANDFLY), make_apk(tmp_path / "2.apk", GAME)])
    assert pump(lambda: len(page.jobs) == 2, 5)
    page.on_run()
    finish(window)
    assert source(window, SANDFLY) == PLAY and source(window, GAME) is None and "1 appears installed from Google Play" in speech.spoken[-1]
    window.settings["from_play"] = True
    window.settings.save()


def test_every_install_command_marks_speech_apps(window, tmp_path):  # noqa: F811
    window.phone.packages[ESPEAK] = dict(system=False, tts=".TtsService")
    window.ask_setup = lambda found, new: None
    file = make_apk(tmp_path / "v.apk", ESPEAK)
    window.run_steps("Install one app file", [("adb", ["install", "-r", file])])
    finish(window)
    assert source(window, ESPEAK) == PLAY
    pump(seconds=0.5)
    window.run_steps("Install one app file", [("adb", ["install", "-r", make_apk(tmp_path / "g.apk", GAME)])])
    finish(window)
    assert source(window, GAME) is None


def test_a_download_goes_to_the_list(window, tmp_path, monkeypatch):  # noqa: F811
    seen, file = [], make_apk(tmp_path / "shortcut-menu.apk", MENU)

    def get(item, watch, progress, stop):
        seen.append((item.key, watch))
        progress(50, "Downloading")
        return file, "Shortcut Menu 1", True
    monkeypatch.setattr(downloads, "get", get)
    page = open_page(window, P.SideloadPage)

    def choose(d):
        seen.append(check(controls(d), "download"))
        d.list.SetSelection(2)
        d.EndModal(wx.ID_OK)
    in_dialog("Download from", choose)
    page.download()
    finish(window)
    assert seen == [[], ("shortcut-menu", False)] and "Shortcut Menu 1 is downloaded" in speech.spoken[-1]
    assert pump(lambda: len(page.jobs) == 1, 5) and page.jobs[0].package == MENU
    monkeypatch.setattr(downloads, "get", lambda *a: (_ for _ in ()).throw(downloads.DownloadError("No internet. What you can do: wait.")))
    in_dialog("Download from", choose)
    page.download()
    finish(window)
    assert speech.spoken[-1].startswith("No internet") and len(page.jobs) == 1


def test_shortcut_menu_is_offered_for_the_volume_keys(window, tmp_path):  # noqa: F811
    window.phone.packages[MENU] = dict(system=False, a11y=".ShortcutMenuService", requested={"android.permission.WRITE_SECURE_SETTINGS"})
    window.phone.packages[TALKBACK]["tts"] = ()
    page = open_page(window, P.SideloadPage)
    page.add([make_apk(tmp_path / "m.apk", MENU)])
    assert pump(lambda: len(page.jobs) == 1, 5)
    seen = []

    def look(d):
        seen.append([c.GetStringSelection() for c in controls(d) if isinstance(c, wx.Choice)])
        d.EndModal(wx.ID_OK)
    in_dialog("Set up a screen reader", look)
    page.on_run()
    assert pump(lambda: window.phone.secure.get("accessibility_shortcut_target_service", "").startswith(MENU), 10), (seen, window.told)
    finish(window)
    assert seen == [["Keep the present one", "Keep the present one", "Shortcut Menu"]] and "talkback" in window.phone.secure["enabled_accessibility_services"]
    assert source(window, MENU) == PLAY and window.phone.secure["accessibility_shortcut_dialog_shown"] == "1"


def test_debugging_off_with_the_key(window):  # noqa: F811
    g = window.phone.globals
    g.update(adb_enabled="1", development_settings_enabled="1")
    window.answer = False
    press(window, ord("D"), ctrl=True, shift=True)
    assert "cannot reach the device any more" in window.asked[-1] and not window.job and g["adb_enabled"] == "1"
    window.answer = True
    window.adb.devices = lambda real=window.adb.devices: real() if g["adb_enabled"] == "1" else []
    press(window, ord("D"), ctrl=True, shift=True)
    finish(window)
    assert set(g.values()) == {"0"} and "not connected any more" in speech.spoken[-1]


def test_bounceback_gets_its_permission_and_its_store(window, tmp_path):  # noqa: F811
    """Its guide asks for one permission from a PC. It is no accessibility app, so the Permissions page is the place for it."""
    bounce, secure = "org.accessible.bounceback", "android.permission.WRITE_SECURE_SETTINGS"
    page = open_page(window, P.SideloadPage)
    page.play.SetValue(False)
    page.after.SetValue(False)
    page.add([make_apk(tmp_path / "b.apk", bounce), make_apk(tmp_path / "g.apk", GAME)])
    assert pump(lambda: len(page.jobs) == 2, 5)
    page.on_run()
    finish(window)
    assert source(window, bounce) == PLAY and source(window, GAME) is None and "1 appears installed from Google Play" in speech.spoken[-1]
    window.phone.packages[bounce]["requested"] = {secure, "android.permission.MODIFY_AUDIO_SETTINGS"}
    page = open_page(window, P.PermissionPage)
    assert page.app_name(bounce) == f"BounceBack, {bounce}"
    page.set_app(bounce)
    assert pump(lambda: page.reader is not None, 5)
    row = [p["name"] for p in page.shown_now].index(secure)
    page.list.choose(row)
    pump()
    assert page.list.text() == "Write secure settings, Not granted"
    page.list.SetFocus()
    press(window, wx.WXK_RETURN)
    finish(window)
    assert secure in window.phone.packages[bounce]["granted"] and pump(lambda: page.list.text(row) == "Write secure settings, Granted", 5)
