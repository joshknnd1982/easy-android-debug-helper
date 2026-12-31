"""The window side of the factory reset: the page, the question, the PIN, and what is said when the device is gone and back."""
import json

import pytest
import wx
from as_read import focus
from fake import FakePhone
from test_window import acc, app, check, controls, finish, in_dialog, labels, open_page, press, pump, window  # noqa: F401

from eadh import paths, reset, speech
from eadh.ui import reset_page
from eadh.ui.reset_page import ResetPage

NOTHING_USB = {"names": [], "debugging": False}


@pytest.fixture(autouse=True)
def quick(monkeypatch, tmp_path):
    for name, value in (("PAUSE", 0.005), ("GONE", 0.1), ("GONE_BY_PAGE", 0.1), ("BACK", 2)):
        monkeypatch.setattr(reset, name, value)
    monkeypatch.setattr(paths, "documents_dir", lambda: tmp_path)


def start(window):  # noqa: F811
    window.phone.secure["android_id"] = "aaaaaaaa11111111"
    page = open_page(window, ResetPage)
    asked = len(window.asked)
    page.on_run()
    assert pump(lambda: len(window.asked) > asked or window.told, 5)
    return page


def test_the_page_with_the_keyboard(window):  # noqa: F811
    press(window, ord("E"), ctrl=True, shift=True)
    page = window.current
    assert isinstance(page, ResetPage) and window.pages.index(page) == 11 and focus(window) is page.kind      # the key only opens the page
    assert not check(controls(page), page.title) and not window.asked and not window.phone.erased
    assert page.kind.GetSelection() == 0 and page.save.GetValue() and not page.card.GetValue()
    assert "both volume buttons" in page.after.GetValue()
    window.infos[window.serial] = {**window.info, "kind": "tv"}
    page.device_changed()
    assert "Back and Down" in page.after.GetValue()


def test_no_is_no(window):  # noqa: F811
    window.answer = False
    start(window)
    pump()
    assert window.asked[-1].startswith("Erase Google Pixel 9") and not window.phone.erased and not window.job and speech.spoken[-1] == "Nothing was erased"


def test_yes_and_the_pc_does_the_rest(window, tmp_path):  # noqa: F811
    serial = window.serial
    window.settings["undo_speech"][serial] = {"x": 1}
    start(window)
    finish(window)
    assert window.phone.erased == 1 and len(window.asked) == 1 and speech.spoken[-1] == reset.STARTED
    files = list(tmp_path.glob("accessibility settings of *.json"))
    assert len(files) == 1 and json.loads(files[0].read_text("utf-8"))["settings"]["secure"]["tts_default_synth"] == "com.broken.tts"
    assert serial not in window.settings["undo_speech"] and str(files[0]) in window.output.GetValue()
    window.set_devices([], NOTHING_USB)
    assert window.status.GetValue() == reset.WORKING and window.erasing
    window.phone.state = "device"                                       # erased, and debugging is on again
    window.set_devices(window.adb.devices(), NOTHING_USB)
    assert pump(lambda: "is erased and connected again" in " ".join(speech.spoken), 5) and window.erasing is None


def test_it_came_back_with_everything_on_it(window):  # noqa: F811
    start(window)
    finish(window)
    window.set_devices([], NOTHING_USB)
    window.phone.state, window.phone.secure["android_id"] = "device", "aaaaaaaa11111111"
    window.set_devices(window.adb.devices(), NOTHING_USB)
    assert pump(lambda: reset.NOT_ERASED in window.told, 5) and window.erasing is None


def test_windows_sees_the_device_again(window):  # noqa: F811
    start(window)
    finish(window)
    window.set_devices([], NOTHING_USB)
    window.erasing.start -= 100
    window.set_devices([], {"names": ["Pixel 9"], "debugging": False})
    assert window.erasing is None and reset.Watch.SEEN in speech.spoken


def test_nothing_is_erased_when_the_settings_cannot_be_saved(window, monkeypatch):  # noqa: F811
    monkeypatch.setattr(reset_page, "save_settings", lambda *a: "")
    page = start(window)
    finish(window)
    assert not window.phone.erased and speech.spoken[-1].startswith("Nothing was erased. Your accessibility settings could not be saved")
    page.save.SetValue(False)
    page.on_run()
    assert pump(lambda: len(window.asked) == 2, 5) and "not saved first" in window.asked[-1]
    finish(window)
    assert window.phone.erased == 1


def test_two_devices_and_no_device(window):  # noqa: F811
    other = FakePhone("PHONE2")
    window.adb.phones.append(other)
    window.set_devices(window.adb.devices(), NOTHING_USB)
    assert window.serial == "PHONE1"
    start(window)
    finish(window)
    assert "2 devices are connected. Only this one is erased: PHONE1" in window.asked[-1] and window.phone.erased == 1 and not other.erased
    window.adb.phones.clear()
    window.set_devices([], NOTHING_USB)
    window.erasing = None
    window.current.on_run()
    assert window.told and len(window.asked) == 1


def test_the_device_leaves_while_the_question_is_open(window):  # noqa: F811
    """Yes was meant for the device that was named. The next one in the list must never get it."""
    other = FakePhone("PHONE2")
    window.adb.phones.append(other)
    window.set_devices(window.adb.devices(), NOTHING_USB)

    def ask(text):
        window.asked.append(text)
        window.phone.state = "gone"
        window.set_devices(window.adb.devices(), NOTHING_USB)
        window.phone.state = "device"
        assert window.serial == "PHONE2"
        return True
    window.ask = ask
    start(window)
    assert pump(lambda: window.told, 5) and window.told[-1] == reset_page.OTHER
    finish(window)
    assert not other.erased and not window.phone.erased and not [c for c in other.log + window.phone.log if "set-active-admin" in c]


def test_another_device_is_chosen_while_it_works(window, monkeypatch):  # noqa: F811
    other, real = FakePhone("PHONE2"), reset_page.save_settings
    window.adb.phones.append(other)
    window.set_devices(window.adb.devices(), NOTHING_USB)

    def save(sh, name):                                     # the first thing the job does
        window.serial = window.job.serial = "PHONE2"
        return real(sh, name)
    monkeypatch.setattr(reset_page, "save_settings", save)
    start(window)
    finish(window)
    assert window.phone.erased == 1 and not other.erased and not [c for c in other.log if "eraser" in c]


def test_the_pin_dialog(window):  # noqa: F811
    """Test mode on a device with a screen lock: a wrong sign is refused, the PIN is typed once and is nowhere to be read."""
    window.phone.lock = "4321"
    real = window.adb.devices

    def devices():
        if window.phone.state == "gone":
            window.phone.away = getattr(window.phone, "away", 0) + 1
            if window.phone.away > 5:
                window.phone.state, window.phone.props["sys.boot_completed"] = "device", "1"
        return real()
    window.adb.devices = devices
    seen = []

    def act(d):
        code = labels(d, wx.TextCtrl)[1]
        seen.append((acc(code)[0], check(controls(d), "PIN"), focus(window) is code or d.FindFocus() is code, code.HasFlag(wx.TE_PASSWORD)))
        code.SetValue("4321")
        d.EndModal(wx.ID_OK)
    page = open_page(window, ResetPage)
    page.kind.SetSelection(1)
    offered = []
    window.set_up = lambda *a: offered.append(1)
    in_dialog("PIN or password", act)
    start(window)
    finish(window)
    assert seen == [("PIN or password:", [], True, True)] or seen == [("PIN or password", [], True, True)]
    assert window.phone.erased == 1 and "connected again" in speech.spoken[-1] and "4321" not in window.output.GetValue()
    assert pump(lambda: offered, 6)


def test_escape_in_the_pin_dialog(window):  # noqa: F811
    window.phone.lock = "4321"
    open_page(window, ResetPage).kind.SetSelection(1)
    in_dialog("PIN or password", lambda d: d.EndModal(wx.ID_CANCEL))
    start(window)
    finish(window)
    assert not window.phone.erased and window.phone.lock == "4321" and speech.spoken[-1].startswith("Nothing was erased.")


def test_find_hub_opens_in_the_browser(window, monkeypatch):  # noqa: F811
    opened = []
    monkeypatch.setattr(reset_page.webbrowser, "open", opened.append)
    page = open_page(window, ResetPage)
    button = next(c for c in controls(page) if "Find Hub" in c.GetLabelText())
    button.GetEventHandler().ProcessEvent(wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId()))
    assert opened == [reset_page.FIND_HUB]
