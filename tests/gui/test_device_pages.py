"""The pages that read the device: its screen, its notifications and the check-up. With the real window and a simulated phone."""
import json

import wx
from as_read import PROTECTED
from test_device_tools import NOTES, VIEW
from test_window import acc, app, finish, open_page, press, pump, window  # noqa: F401

from eadh import changes, checkup, speech
from eadh.ui.checkup_page import CheckupPage
from eadh.ui.notices_page import NoticesPage
from eadh.ui.screen_page import ScreenPage


def no_secrets(window, *words):
    """What was on the screen or typed must not be in the command output, and must have used the way that is not logged."""
    window.flush()
    for word in words:
        assert word not in window.output.GetValue() and word not in "".join(window.chunks)
        for call in window.adb.calls:
            assert word not in str(call) or any(call[-1] == command for _what, command in window.adb.private), call


def test_the_screen_is_read_and_used_from_the_pc(window):  # noqa: F811
    page, phone = open_page(window, ScreenPage), window.phone
    phone.view = VIEW
    page.on_run()
    finish(window)
    assert page.list.GetCount() == 8 and window.FindFocus() is page.list and speech.spoken[-1] == "8 items, com.example.shop"
    page.list.SetSelection(2)
    page.describe()
    assert "btn_cart" in page.about.GetValue()

    def other_screen(device, words):
        if words[0] == "tap":
            device.view = VIEW.replace("Shop &amp; more", "Cart")
    phone.after_input = other_screen
    press(window, wx.WXK_RETURN)
    finish(window)
    assert "input tap 990 175" in phone.log and "Cart" in page.list.GetStrings() and window.FindFocus() is page.list
    assert page.list.GetSelection() == 2                                        # the same button is still selected
    phone.after_input = None
    page.scroll(True)
    finish(window)
    assert speech.spoken[-1] == "Nothing on the screen has changed"
    page.kind.SetSelection(3)
    page.fill()
    assert page.list.GetCount() == 2
    page.list.SetSelection(1)
    page.text.SetValue("Zebra 7")
    page.text.SetFocus()
    press(window, wx.WXK_RETURN)
    finish(window)
    assert any("input text Zebra%s7" in x for x in phone.log)
    page.text.SetValue("Größe")
    page.write()
    assert "ö ß" in window.told[-1]
    page.kind.SetSelection(0)
    page.fill()
    page.list.SetSelection(0)
    page.write()
    assert "Select an edit box" in window.told[-1]
    no_secrets(window, "Zebra", "Offers", "Navigate up")


def test_unlocking_keeps_the_pin_secret(window):  # noqa: F811
    page, phone = open_page(window, ScreenPage), window.phone
    phone.view = VIEW
    assert acc(page.code)[0] == "PIN or password of the device:" and acc(page.code)[2] & PROTECTED          # protected: screen readers do not read it out
    page.unlock()
    assert "first" in speech.spoken[-1] and not phone.log[-1:] == ["input text"]
    page.code.SetValue("4711")
    page.code.SetFocus()
    press(window, wx.WXK_RETURN)
    assert page.code.GetValue() == ""
    finish(window)
    assert any("wm dismiss-keyguard" in x and "input text 4711" in x for x in phone.log)
    no_secrets(window, "4711")


def test_a_dark_screen_says_why(window):  # noqa: F811
    page = open_page(window, ScreenPage)
    page.read()
    finish(window)
    assert "may be off" in speech.spoken[-1] and "may be off" in page.list.GetStrings()[0]
    page.tap()
    page.scroll(True)
    page.report()
    page.copy()
    assert "first" in speech.spoken[-1]


def test_report_about_buttons_without_a_name(window, monkeypatch, tmp_path):  # noqa: F811
    page = open_page(window, ScreenPage)
    window.phone.view = VIEW
    window.phone.packages["com.example.shop"] = dict(system=False)
    page.read()
    finish(window)
    monkeypatch.setattr(window, "save_dialog", lambda *_a: str(tmp_path / "r.txt"))
    page.report()
    assert pump(lambda: (tmp_path / "r.txt").exists() and speech.spoken[-1] == "Saved", 5)
    text = (tmp_path / "r.txt").read_text("utf-8")
    assert "btn_cart" in text and "Offers" not in text


def test_notifications_are_read_and_copied(window):  # noqa: F811
    page, copied = open_page(window, NoticesPage), []
    window.copy_text = lambda text, words: copied.append(text)
    window.phone.notes = NOTES
    page.on_run()
    finish(window)
    assert speech.spoken[-1] == "4 notifications" and page.list.GetStrings()[0].startswith("Ann, First line") and window.FindFocus() is page.list
    press(window, wx.WXK_RETURN)
    assert copied == ["First line\n\nCode=1 (second)"]
    no_secrets(window, "First line", "Singer")
    window.phone.notes = ""
    page.read()
    finish(window)
    assert page.list.GetStrings() == ["The device has no notifications"]


def test_checkup_and_repair(window, monkeypatch):  # noqa: F811
    page, phone, heard = open_page(window, CheckupPage), window.phone, []
    monkeypatch.setattr(window, "ask_still_speaks", lambda: heard.append(1))
    phone.secure["tts_default_rate"] = "9999"
    page.on_run()
    finish(window)
    lines = page.list.GetStrings()
    assert lines[0].startswith("Problem: ") and lines[-1].startswith("Fine: ") and window.FindFocus() is page.list and "problem" in speech.spoken[-1] and "tip" in speech.spoken[-1]
    page.list.SetSelection(next(i for i, x in enumerate(lines) if "speech speed" in x))
    page.describe()
    assert "Fix: Set the speech speed to normal." in page.about.GetValue()
    press(window, wx.WXK_RETURN)
    assert pump(lambda: window.job is None and not any("speech speed" in x for x in page.list.GetStrings()), 10)
    assert phone.secure["tts_default_rate"] == "100" and speech.spoken[-1].startswith("Done. Set the speech speed to normal.") and window.asked
    assert pump(lambda: heard, 8)
    page.fix_all()
    assert pump(lambda: window.job is None and not any(x.startswith("Problem") for x in page.list.GetStrings()), 10)
    page.fix_all()
    assert speech.spoken[-1] == "There is no problem that this program can fix"
    changed = window.book_of_changes.items(*changes.identify(lambda c: window.adb.shell(c, phone.serial), phone.serial))
    assert any(k[-1] == "tts_default_rate" for k in changed), "a repair must be written down, so that it can be taken back"


def test_accessibility_settings_to_and_from_a_file(window, monkeypatch, tmp_path):  # noqa: F811
    page, phone, target = open_page(window, CheckupPage), window.phone, tmp_path / "s.json"
    monkeypatch.setattr(window, "ask_still_speaks", lambda: None)
    phone.system["font_scale"] = "1.3"
    monkeypatch.setattr(window, "save_dialog", lambda *_a: str(target))
    page.save_settings()
    assert pump(lambda: target.exists() and speech.spoken[-1] == "Saved", 5)
    assert json.loads(target.read_text("utf-8"))["kind"] == checkup.KIND
    phone.system["font_scale"] = "1.0"
    monkeypatch.setattr(page, "open_dialog", lambda: str(target))
    page.load_settings()
    finish(window)
    assert phone.system["font_scale"] == "1.3" and speech.spoken[-1] == "1 setting changed."
    target.write_text("hello")
    page.load_settings()
    assert "not a file" in window.told[-1]


def test_pages_forget_a_device_that_is_gone(window):  # noqa: F811
    pages = [open_page(window, kind) for kind in (ScreenPage, NoticesPage, CheckupPage)]
    window.phone.view, window.phone.notes = VIEW, NOTES
    for page in pages:
        page.on_run()
        finish(window)
        assert page.list.GetCount() > 3
    pages[0].code.SetValue("4711")
    window.set_devices([], {"names": [], "debugging": False})
    assert pages[0].code.GetValue() == "" and [page.list.GetCount() for page in pages] == [1, 1, 1]
    for page in pages:
        page.refresh()
        page.on_run()
    assert len(window.told) == 3 and window.job is None
