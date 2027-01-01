"""The real window with a simulated phone: names, tab order, keys and the main jobs. Names are read through the same
interface that screen readers use (as_read.py)."""
import os
import pathlib
import re
import time

import pytest
import wx
from as_read import DOWN, LIST_ITEM, SELECTED, TAB, acc, focus, row_text, send_key, send_letter
from fake import FakeAdb, FakePhone, make_apk

from eadh import keys, paths, speech
from eadh.settings import Settings
from eadh.system import LINUX, either
from eadh.ui import pages as P
from eadh.ui.command_page import CommandPage
from eadh.ui.list_view import ListView
from eadh.ui.main import MainWindow

FOCUSABLE = (wx.TextCtrl, wx.ListBox, ListView, wx.Choice, wx.CheckBox, wx.Button, wx.Notebook)


@pytest.fixture(scope="module")
def app():
    a = wx.App(redirect=False)
    yield a


LOOP = []


def pump(until=lambda: False, seconds=0.1):
    """Let the program work, with a real event loop, until something is true or the time is over."""
    end, app = time.monotonic() + seconds, wx.GetApp()
    loop = LOOP[0] if LOOP else wx.GUIEventLoop()
    if not LOOP:
        LOOP.append(loop)                  # one loop for the whole run: making many of them damages wx's memory
    active = wx.EventLoopActivator(loop)
    while True:
        while loop.Pending():
            loop.Dispatch()
        app.ProcessPendingEvents()
        loop.ProcessIdle()
        if until() or time.monotonic() >= end:
            break
        time.sleep(0.003)
    del active
    return until()


class Window(MainWindow):
    """The real window; questions are answered by the test."""
    answer = True

    def tell(self, text):
        self.told.append(text)

    def ask(self, text):
        self.asked.append(text)
        return self.answer

    ask_or_leave = ask


@pytest.fixture
def window(app):
    phone = FakePhone()
    Window.told, Window.asked, Window.answer = [], [], True
    (paths.data_dir() / "changes.json").unlink(missing_ok=True)      # what an earlier test changed
    settings = Settings()
    settings.update(undo_speech={}, good_speech={}, history=[], asked_install=True, focus_output=False)
    w = Window(FakeAdb(phone), settings, poll=False)
    w.phone = phone
    w.Show()
    w.Raise()
    w.set_devices(w.adb.devices(), {"names": [], "debugging": False})
    speech.spoken.clear()
    assert pump(lambda: bool(w.infos), 3)
    pump()
    yield w
    w.closing = True
    w.Destroy()
    pump()


def finish(w, seconds=20):
    assert pump(lambda: w.job is None, seconds)
    pump()


def press(w, code, ctrl=False, shift=False):
    e = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
    e.SetKeyCode(code)
    e.SetControlDown(ctrl)
    e.SetShiftDown(shift)
    w.on_key(e)
    pump(seconds=0.02)


def controls(parent):
    """Everything that takes focus, in tab order."""
    out = []
    for child in parent.GetChildren():
        if isinstance(child, FOCUSABLE):
            out.append(child)
        if isinstance(child, (wx.Panel, wx.Notebook)) and child.IsShown():
            out += controls(child)
    return out


def check(controls_, where):
    problems = []
    last = None
    for c in controls_:
        name, _role, _state = acc(c)
        shown = c.caption.GetLabelText().rstrip(":") if hasattr(c, "caption") else c.GetLabelText()
        if not isinstance(c, wx.Notebook) and (not name.strip() or name.replace("&", "").rstrip(":") != shown):
            problems.append(f"{where}: {type(c).__name__} is read as {name!r}, its label is {shown!r}")
        if not c.IsThisEnabled() or not c.AcceptsFocusFromKeyboard():
            problems.append(f"{where}: {shown} cannot be reached with Tab")
        place = c.GetScreenPosition()
        if last and not isinstance(last, wx.Notebook) and c.GetParent() is last.GetParent() and (place.y + c.GetSize().y <= last.GetScreenPosition().y):
            problems.append(f"{where}: {shown} is above the control before it")
        last = c
    names = [acc(c)[0] for c in controls_ if not isinstance(c, wx.Notebook)]
    for n in {n for n in names if names.count(n) > 1}:
        problems.append(f"{where}: two controls are called {n!r}")
    return problems


def test_every_control_on_every_page_has_a_name_and_a_place(window):
    problems, count = [], 0
    for i, page in enumerate(window.pages):
        window.show_page(i, False)
        pump(seconds=0.02)
        found = controls(page)
        assert page.first is found[0], page.title
        problems += check(found, page.title)
        count += len(found)
        if isinstance(page, CommandPage):
            for command in page.page.commands:
                page.show_command(command)
                window.Update()
                found = controls(page)
                fields = [c for c in found if c.GetParent() is page.fields]
                assert len([c for c in fields if not isinstance(c, wx.Button)]) == len(command.params), command.id
                problems += check(fields, command.id)
                count += len(fields)
                assert page.preview.GetValue(), command.id
    problems += check([c for c in controls(window) if c.GetParent() is window], "window")
    print(count, "controls checked")
    assert count > 800
    assert not problems, "\n".join(problems[:40])


def real_key(w, code):
    before = focus(w)
    send_key(before, code)
    if LINUX:                                               # the key goes a longer way there, through the X server
        pump(lambda: focus(w) not in (None, before), 2 if code == TAB else 0.08)
    pump(seconds=0.02)


@pytest.mark.parametrize("number", [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 17, 26, 35, 36])
def test_real_tab_key_reaches_everything(window, number):
    """Press Tab until the start comes again. Every control of the page and of the window must be met once."""
    pump(window.IsActive, 5 if LINUX else 0)                # there the desktop needs a moment to bring it to the front
    window.show_page(number)
    pump(seconds=0.3)
    if focus(window) is None:
        pytest.skip("no focus on this desktop")
    if window.current is window.any_page:                    # Tab writes a tab in no field: this one is left with Tab too
        assert not window.any_page.line.HasFlag(wx.TE_PROCESS_TAB)
    start, seen = focus(window), []
    for _ in range(80):
        seen.append(focus(window))
        real_key(window, TAB)
        if focus(window) is start:
            break
    names = [acc(c)[0] for c in seen]
    assert focus(window) is start and len(seen) == len(set(seen)), names
    wanted = controls(window.current) + [c for c in controls(window) if c.GetParent() is window and not isinstance(c, wx.Notebook)]      # Ctrl+Tab does its work
    assert not [acc(c)[0] for c in wanted if c not in seen]
    page_order = [c for c in seen if c in controls(window.current)]
    assert page_order == controls(window.current)


def test_ctrl_tab_goes_through_all_pages(window):
    window.show_page(0)
    seen = []
    for _ in window.pages:
        seen.append(window.current.title)
        assert focus(window) is window.current.first
        press(window, wx.WXK_TAB, ctrl=True)
    assert len(set(seen)) == len(window.pages) == 37 and window.current is window.pages[0]
    press(window, wx.WXK_TAB, ctrl=True, shift=True)
    assert window.current is window.pages[-1]
    press(window, wx.WXK_PAGEDOWN, ctrl=True)
    assert window.current is window.pages[0]
    press(window, ord("0"), ctrl=True)
    assert window.current is window.pages[9]
    press(window, ord("2"), ctrl=True)
    assert window.current is window.pages[1]


PRESS = {"next_page": [(wx.WXK_TAB, 1, 0), (wx.WXK_PAGEDOWN, 1, 0)], "previous_page": [(wx.WXK_TAB, 1, 1), (wx.WXK_PAGEUP, 1, 0)], "page_number": [(ord("5"), 1, 0)],
         "go_to_page": [(ord("G"), 1, 0)], "find": [(ord("F"), 1, 0)], "run": [(ord("R"), 1, 0)], "explain": [(ord("E"), 1, 0)], "stop": [(wx.WXK_ESCAPE, 0, 0)],
         "rescue": [(wx.WXK_F9, 0, 0), (ord("S"), 1, 1)], "normal": [(wx.WXK_F3, 0, 0), (ord("V"), 1, 1)], "repair": [(ord("F"), 1, 1)], "setup": [(wx.WXK_F8, 0, 0), (ord("N"), 1, 1)], "full": [(wx.WXK_F7, 0, 0), (ord("A"), 1, 1)], "take_back": [(ord("Z"), 1, 1)], "from_play": [(ord("P"), 1, 1)], "finish": [(ord("D"), 1, 1)], "reset": [(ord("E"), 1, 1)],
         "output": [(wx.WXK_F6, 0, 0), (ord("O"), 1, 0)], "status": [(wx.WXK_F2, 0, 0), (ord("I"), 1, 0)],
         "devices": [(ord("D"), 1, 0)], "refresh": [(wx.WXK_F5, 0, 0), (ord("R"), 1, 1)], "save_output": [(ord("S"), 1, 0)], "clear_output": [(ord("L"), 1, 0)],
         "help": [(wx.WXK_F1, 0, 0), (ord("H"), 1, 0)], "close": [(ord("Q"), 1, 0)]}
METHOD = {"explain": "on_explain", "next_page": "show_page", "previous_page": "show_page", "page_number": "show_page", "go_to_page": "go_to_page", "find": "find", "stop": "stop", "rescue": "rescue_speech", "normal": "normal_speech", "repair": "repair", "setup": "set_up", "full": "full_access", "take_back": "take_back", "from_play": "go_to_origin", "finish": "finish", "reset": "go_to_reset",
          "output": "toggle_output", "status": "say_status", "refresh": "refresh_all", "save_output": "save_output", "clear_output": "clear_output", "help": "help", "close": "Close"}


def test_every_documented_key_works(window, monkeypatch):
    assert set(PRESS) | {"remove", "mark"} == {k.id for k in keys.KEYS}
    hits = []
    for name in set(METHOD.values()) - {"on_explain"}:
        monkeypatch.setattr(window, name, lambda *a, _n=name, **k: hits.append(_n))
    for name in ("on_run", "on_explain"):
        monkeypatch.setattr(window.pages[0], name, lambda _n=name: hits.append(_n))
    for key, ways in PRESS.items():
        for code, ctrl, shift in ways:
            hits.clear()
            press(window, code, bool(ctrl), bool(shift))
            if key == "devices":
                assert focus(window) is window.device_choice
            else:
                assert hits == [METHOD.get(key, "on_run")], (key, code)


def test_run_a_command_and_read_the_output(window):
    page = window.pages[-1]
    window.show_page(len(window.pages) - 1)
    page.line.SetValue("adb shell many")
    press(window, ord("R"), ctrl=True)
    finish(window)
    assert "50 lines. Press F6" in speech.spoken[-1]
    press(window, wx.WXK_F6)
    assert focus(window) is window.output
    line = window.output.PositionToXY(window.output.GetInsertionPoint())[2]
    assert window.output.GetLineText(line).startswith("adb shell many")
    press(window, wx.WXK_F6)
    assert focus(window) is page.line
    page.line.SetValue("fail")
    page.on_run()
    finish(window)
    assert speech.spoken[-1].startswith("Failed.") and "does not have this command" in speech.spoken[-1]
    page.line.SetValue("forever")
    page.on_run()
    pump(seconds=0.3)
    assert window.job
    press(window, wx.WXK_ESCAPE)
    finish(window)
    assert speech.spoken[-1] == "Stopped."


def test_commands_from_a_web_page_can_be_pasted(window):
    assert P.read_line("adb shell pm grant io.github.aaron_gh.sandfly android.permission.DUMP", "shell") == ("shell", ["pm grant io.github.aaron_gh.sandfly android.permission.DUMP"])
    assert P.read_line('adb.exe -d shell "settings get secure x"', "shell") == ("shell", ["settings get secure x"])
    assert P.read_line('$ adb push "C:\\a b\\c.txt" /sdcard/', "shell") == ("adb", ["push", "C:\\a b\\c.txt", "/sdcard/"])
    assert P.read_line("ls -la /sdcard", "shell") == ("shell", ["ls -la /sdcard"])
    page = window.any_page
    window.show_page(len(window.pages) - 1)
    page.line.SetValue("adb shell pm grant io.github.aaron_gh.sandfly android.permission.DUMP\nadb shell appops set io.github.aaron_gh.sandfly MANAGE_ONGOING_CALLS allow")
    page.on_run()
    finish(window)
    assert ("io.github.aaron_gh.sandfly", "MANAGE_ONGOING_CALLS") in window.phone.ops
    window.answer = False
    page.line.SetValue("rm -rf /sdcard")
    page.on_run()
    assert window.asked and not window.job


def test_f9_brings_speech_back_and_undo(window):
    window.show_page(20)
    press(window, wx.WXK_F9)
    finish(window)
    assert window.phone.secure["tts_default_synth"] == "com.google.android.tts"
    assert speech.spoken[-1].startswith("Finished.")
    window.show_page(1)
    pump(lambda: window.pages[1].found, 3)
    window.pages[1].undo()
    finish(window)
    assert window.phone.secure["tts_default_synth"] == "com.broken.tts"


def test_reader_page(window):
    page = window.pages[2]
    window.show_page(2)
    assert pump(lambda: page.reader is not None, 5)
    assert "TalkBack" in page.app.GetString(0)
    page.app.SetSelection(page.packages.index("io.github.aaron_gh.sandfly"))
    page.load()
    assert pump(lambda: page.reader and page.reader.package.endswith("sandfly"), 5)
    page.switch_question = lambda package: True
    page.everything()
    finish(window)
    granted = window.phone.packages["io.github.aaron_gh.sandfly"]["granted"]
    assert "android.permission.DUMP" in granted and "turned on" in speech.spoken[-1]
    page.all_readers()
    finish(window)
    assert "android.permission.READ_PHONE_STATE" in window.phone.packages["com.google.android.marvin.talkback"]["granted"]


def test_permission_page(window):
    page = window.pages[3]
    window.show_page(3)
    page.set_app("io.github.aaron_gh.sandfly")
    assert pump(lambda: page.reader is not None, 5)
    assert page.group.GetStringSelection() == "Permissions the chosen app asks for"
    page.filter.SetValue("read contacts")
    assert pump(lambda: len(page.shown_now) == 1, 3)
    assert page.current["name"].endswith("READ_CONTACTS") and page.list.text() == "Read contacts, Not granted"
    page.change(True)
    finish(window)
    assert pump(lambda: page.list.text() == "Read contacts, Granted", 5)
    page.group.SetSelection(1)
    page.filter.SetValue("")
    page.fill()
    assert len(page.shown_now) > 1500 and page.list.GetItemCount() == len(page.shown_now)


def test_permissions_are_explained_only_when_asked(window):
    """The explanation waits in the box after the list. It is spoken with Ctrl+E, never by moving through the list."""
    from eadh import permissions
    page = window.pages[3]
    window.show_page(3)
    page.group.SetSelection(1)
    page.fill()
    page.list.choose(0)
    page.list.SetFocus()
    pump(seconds=0.6)
    speech.spoken.clear()
    real_key(window, DOWN)
    real_key(window, DOWN)
    pump(seconds=0.6)
    assert page.list.GetSelection() == 2 and speech.spoken == []
    name, role, state, more = row_text(page.list, 2)
    assert name == permissions.title(page.current["name"]) and role == LIST_ITEM and state & SELECTED and "State: " in more
    assert page.about.GetValue().startswith(permissions.plain(page.current))
    press(window, ord("E"), ctrl=True)
    assert permissions.plain(page.current) in speech.spoken[-1] and focus(window) is page.list
    order = controls(page)
    assert order[order.index(page.list) + 1] is page.about      # the explanation is one Tab after the list
    page.filter.SetValue("braille")                             # words of the explanation find a permission too
    assert pump(lambda: 0 < len(page.shown_now) < 20, 3)
    assert "Bluetooth connect" in [r[0] for r in page.list.rows]
    page.filter.SetValue("zzqx")
    assert pump(lambda: not page.shown_now, 3) and page.about.GetValue() == "No permission fits."
    page.change(True)
    page.on_explain()
    assert speech.spoken[-1] == "No permission is selected"


def test_a_changed_word_in_a_list_is_told(window):
    """A screen reader must not read the old state of a permission after it was given."""
    window.show_page(3)
    view = window.pages[3].list
    before = view.rows
    view.set_rows([("Camera", "Not granted"), ("Contacts", "Not granted")])
    pump(seconds=0.3)
    assert "Not granted" in row_text(view, 1)[3]
    view.set_rows([("Camera", "Not granted"), ("Contacts", "Granted")])
    pump(seconds=0.3)
    assert "Granted" in row_text(view, 1)[3] and "Not granted" in row_text(view, 0)[3]
    view.set_rows(before)


@pytest.mark.skipif(not LINUX, reason="only wx for GTK remembers an old focus")
def test_the_focus_is_the_real_one(window, monkeypatch):
    window.show_page(0)
    pump(seconds=0.3)
    first = window.current.first
    monkeypatch.setattr(window, "FindFocus", lambda: window.output, raising=False)
    assert focus(window) is first


def test_letters_find_a_permission(window):
    page = window.pages[3]
    window.show_page(3)
    page.group.SetSelection(1)
    page.fill()
    page.list.SetFocus()
    pump(seconds=0.3)
    for letter in "vib":
        send_letter(page.list, letter)
        pump(seconds=0.08 if LINUX else 0.02)
    assert page.list.rows[page.list.GetSelection()][0].lower().startswith("vib")


def test_which_apps_have_a_permission(window, monkeypatch):
    page = window.pages[3]
    window.show_page(3)
    window.phone.packages["com.example.game"].update(requested={"android.permission.READ_CONTACTS"}, granted={"android.permission.READ_CONTACTS"})
    seen = []
    monkeypatch.setattr(P.w, "pick", lambda parent, title, items, say, **more: seen.append((title, items)) or "com.example.game")
    page.filter.SetValue("read contacts")
    page.group.SetSelection(1)
    page.fill()
    page.who()
    assert pump(lambda: page.reader is not None, 5)
    assert seen == [("Apps with the permission Read contacts", [("com.example.game", "com.example.game")])]
    assert page.app.GetValue() == "com.example.game"
    page.group.SetSelection(1)
    page.filter.SetValue("read sms")
    page.fill()
    page.who()
    assert pump(lambda: any("No app on this device" in t for t in window.told), 5)


def test_sideload_page(window, tmp_path):
    for name in ("one", "two", "bad"):
        make_apk(tmp_path / f"{name}.apk", f"com.example.{name}")
    page, window.answer = window.pages[4], False
    window.show_page(4)
    page.add([str(p) for p in tmp_path.iterdir()])
    assert pump(lambda: len(page.jobs) == 3, 5)
    page.on_run()
    finish(window)
    assert speech.spoken[-1].startswith("2 of 3 installed. 2 appear installed from Google Play. 1 failed. The same app from another maker") and speech.spoken[-1].endswith("Press F6 for each reason.")
    assert any("Uninstall the installed one first" in s for s in page.list.GetStrings())
    page.list.SetFocus()
    page.remove()
    assert len(page.jobs) == 2 and "removed from the list" in speech.spoken[-1]


def test_a_sideloaded_reader_is_set_up(window, tmp_path, monkeypatch):
    """Install a screen reader and a speech engine from files; the program offers the rest and does it."""
    from eadh import newreader
    monkeypatch.setattr(newreader, "WAIT", 0)
    window.phone.packages["com.reecedunn.espeak"] = dict(system=False, tts=".TtsService")
    make_apk(tmp_path / "reader.apk", "io.github.aaron_gh.sandfly")
    make_apk(tmp_path / "voice.apk", "com.reecedunn.espeak")
    page, offered = window.pages[4], []
    window.show_page(4)
    page.add([str(p) for p in tmp_path.iterdir()])
    assert pump(lambda: len(page.jobs) == 2, 5)

    def answer(found, new):
        offered.append(new)
        return "io.github.aaron_gh.sandfly", "com.reecedunn.espeak", True
    window.ask_setup = answer
    page.on_run()
    assert pump(lambda: "sandfly" in window.phone.secure["enabled_accessibility_services"], 20)
    assert offered == [{"io.github.aaron_gh.sandfly", "com.reecedunn.espeak"}]
    assert pump(lambda: any("Does the device speak" in t for t in window.asked), 8)
    assert window.phone.secure["tts_default_synth"] == "com.reecedunn.espeak" and "PHONE1" not in window.settings["undo_speech"]
    assert "sandfly" in window.phone.secure["accessibility_shortcut_target_service"] and "keeps its permissions" in window.asked[-1]
    window.answer = False                                       # no speech: the reader, its volume key shortcut and the engine go back
    window.ask_heard("PHONE1", "", {"tts_default_synth": "com.google.android.tts", "enabled_accessibility_services": "com.google.android.marvin.talkback/.TalkBackService",
                                    "accessibility_shortcut_target_service": None})
    finish(window)
    assert "accessibility_shortcut_target_service" not in window.phone.secure
    assert "talkback" in window.phone.secure["enabled_accessibility_services"]


def test_other_accessibility_apps_are_not_offered(window, tmp_path):
    """A sideloaded password manager has an accessibility service too, but it is no screen reader."""
    window.phone.packages["com.pass.words"] = dict(system=False, a11y=".FillService", speaks=False)
    window.phone.packages["org.unknown.voice"] = dict(system=False, a11y=".MainService")
    window.ask_setup = lambda found, new: window.told.append(new)
    window.set_up({"com.pass.words": [make_apk(tmp_path / "p.apk", "com.pass.words", touch=False)]})
    pump(seconds=1)
    assert window.told == []
    window.set_up({"org.unknown.voice": [make_apk(tmp_path / "r.apk", "org.unknown.voice", touch=True)]})
    assert pump(lambda: window.told == [{"org.unknown.voice"}], 5)


def test_setup_window(window):
    """The real window that asks what to set up: names, order, and new apps already chosen."""
    seen = []

    def look_and_close(d):
        seen.extend(check(controls(d), "set up"))
        seen.append([c.GetStringSelection() for c in controls(d) if isinstance(c, wx.Choice)])
        d.EndModal(wx.ID_OK)
    found = {"readers": ["com.google.android.marvin.talkback", "org.new.reader"], "engines": ["com.google.android.tts", "com.new.voice"], "on": ["com.google.android.marvin.talkback"], "engine": "com.google.android.tts", "known": {"com.google.android.marvin.talkback", "org.new.reader"}}
    in_dialog("Set up a screen reader", look_and_close)
    assert window.ask_setup(found, {"org.new.reader", "com.new.voice"}) == ("org.new.reader", "com.new.voice", True, "")
    assert seen == [["org.new.reader, just installed", "com.new.voice, just installed", "The new screen reader, if you choose one above"]]
    seen.clear()
    found["readers"].append(MENU)
    in_dialog("Set up a screen reader", look_and_close)                           # Shortcut Menu is no screen reader: it is only offered for the volume keys
    assert window.ask_setup(found, {MENU}) == ("", "", True, MENU) and seen == [["Keep the present one", "Keep the present one", "Shortcut Menu"]]


def test_several_new_readers_and_engines_ask_for_the_combination(window, tmp_path, monkeypatch):
    """Two screen readers and two engines at once: the window asks which two belong together. After No another combination can be chosen."""
    from eadh import newreader
    monkeypatch.setattr(newreader, "WAIT", 0)
    window.phone.packages["com.reecedunn.espeak"] = dict(system=False, tts=".TtsService")
    window.phone.packages["com.github.olga_yakovleva.rhvoice.android"] = dict(system=False, tts=".RHVoiceService")
    window.phone.packages["org.unknown.voice"] = dict(system=False, a11y=".MainService")
    names = ["io.github.aaron_gh.sandfly", "org.unknown.voice", "com.reecedunn.espeak", "com.github.olga_yakovleva.rhvoice.android"]
    files = [str(make_apk(tmp_path / f"{i}.apk", n, touch=True) if n == "org.unknown.voice" else make_apk(tmp_path / f"{i}.apk", n)) for i, n in enumerate(names)]
    page, seen = window.pages[4], []
    window.show_page(4)
    page.add(files)
    assert pump(lambda: len(page.jobs) == 4, 5)

    def choose():
        d = next((x for x in wx.GetTopLevelWindows() if "want to use together" in x.GetTitle()), None)
        if not d:
            wx.CallLater(200, choose)
            return
        reader, engine, _keys = [c for c in controls(d) if isinstance(c, wx.Choice)]
        seen.append((check(controls(d), "combination"), sum("just installed" in s for s in reader.GetStrings()), sum("just installed" in s for s in engine.GetStrings())))
        reader.SetSelection(next(i for i, s in enumerate(reader.GetStrings()) if "sandfly" in s.lower()))
        engine.SetSelection(next(i for i, s in enumerate(engine.GetStrings()) if "rhvoice" in s.lower()))
        d.EndModal(wx.ID_OK)
    wx.CallLater(200, choose)
    page.on_run()
    assert pump(lambda: seen, 15) and seen == [([], 2, 2)]
    assert any(s.startswith("2 new screen readers and 2 new speech engines are on the device.") for s in speech.spoken)
    assert pump(lambda: window.phone.secure.get("tts_default_synth") == "com.github.olga_yakovleva.rhvoice.android", 10)
    assert pump(lambda: any("Does the device speak" in t for t in window.asked), 10) and "sandfly" in window.phone.secure["enabled_accessibility_services"]
    again = []
    monkeypatch.setattr(window, "set_up", lambda new=None: again.append(new))
    monkeypatch.setattr(window, "ask", lambda text: "another combination of" in text)
    monkeypatch.setattr(window, "ask_or_leave", lambda text: False)
    window.ask_heard("PHONE1", "", {"tts_default_synth": "com.google.android.tts"})
    assert pump(lambda: again == [None], 10)


def test_install_commands_ask_too(window, tmp_path, monkeypatch):
    """Not only the Sideload apps page: after adb's own install commands the same question comes."""
    asked = []
    monkeypatch.setattr(window, "set_up", lambda new=None: asked.append(new))
    file = str(make_apk(tmp_path / "v.apk", "com.reecedunn.espeak"))
    window.offer_new([("adb", ["install", "-r", file])])
    window.offer_new([("adb", ["push", file, "/sdcard/"])])
    window.offer_new([("shell", ["pm list packages"])])
    window.offer_new([("adb", ["install", str(tmp_path / "gone.apk")])])
    assert asked == [{"com.reecedunn.espeak": [file]}]


def test_fix_speech_and_sound(window, monkeypatch):
    phone = window.phone
    phone.secure.update(tts_default_synth="com.google.android.tts", tts_default_rate="400")
    phone.system["master_balance"] = "-1.0"
    seen, answers = [], [False, False, True]                     # keep the voices; it does not work yet; restart

    def choose(d):
        boxes = [c for c in controls(d) if isinstance(c, wx.CheckBox)]
        seen.extend(check(controls(d), "repair") + [b.GetValue() for b in boxes])
        boxes[3].SetValue(True)
        d.EndModal(wx.ID_OK)
    monkeypatch.setattr(window, "ask", lambda text: window.asked.append(text) or answers.pop(0))
    steps = []
    monkeypatch.setattr(window, "run_steps", lambda title, s: steps.append(s))
    in_dialog("Fix speech and sound", choose)
    window.repair()
    finish(window)
    assert seen == [True, True, True, False] and "voices" in window.asked[0]
    assert speech.spoken[-1] == "Finished. Everything that you chose is done." and phone.caches == 0
    assert float(phone.system["master_balance"]) == 0 and "tts_default_rate" not in phone.secure and not any("pm clear" in c for c in phone.log)
    assert window.settings["undo_speech"]["PHONE1"]["tts_default_rate"] == "400"
    assert pump(lambda: steps == [[("adb", ["reboot"])]], 6) and "PIN" in window.asked[2]


MENU = "io.github.aaron_gh.shortcutmenu"
SANDFLY, TALKBACK, GOOGLE = "io.github.aaron_gh.sandfly", "com.google.android.marvin.talkback", "com.google.android.tts"


def open_page(window, kind):
    page = next(p for p in window.pages if isinstance(p, kind))
    window.show_page(window.pages.index(page))
    return page


def in_dialog(title, act):
    """Do something in a window that waits for an answer."""
    def look():
        d = next((x for x in wx.GetTopLevelWindows() if x.GetTitle().startswith(title)), None)
        if d and d.IsModal():
            act(d)
        else:
            wx.CallLater(50, look)
    wx.CallLater(100, look)


def labels(d, kind):
    return [c for c in controls(d) if isinstance(c, kind)]


def test_full_access_and_take_back(window, monkeypatch):
    """The whole way with the keyboard: F7, the window, its button; then Ctrl+Shift+Z, and the phone is as it was."""
    from eadh import newreader
    monkeypatch.setattr(newreader, "WAIT", 0)
    phone, seen = window.phone, []
    phone.packages["com.reecedunn.espeak"] = dict(system=False, tts=".TtsService", requested={"android.permission.READ_EXTERNAL_STORAGE"})
    window.show_page(9)

    def choose(d):
        seen.extend(check(controls(d), "full access"))
        text = labels(d, wx.TextCtrl)[0].GetValue()
        reader, engine = labels(d, wx.Choice)
        seen.append((reader.GetStringSelection(), engine.GetStringSelection(), labels(d, wx.CheckBox)[0].GetValue(), "trust" in text and "Ctrl+Shift+Z" in text))
        reader.SetStringSelection(f"SandFly, {SANDFLY}")
        engine.SetStringSelection("eSpeak NG, com.reecedunn.espeak")
        d.EndModal(wx.ID_OK)
    in_dialog("Full access", choose)
    press(window, wx.WXK_F7)
    assert pump(lambda: "DUMP" in str(phone.packages[SANDFLY].get("granted")) and window.job is None, 20), (seen, window.told)
    assert seen == [(f"TalkBack, {TALKBACK}, in use", "com.broken.tts, in use", True, True)]
    assert "kinds of access" in speech.spoken[-1] and phone.globals["hidden_api_policy"] == "1" and phone.secure["tts_default_synth"] == "com.reecedunn.espeak"
    assert pump(lambda: any("Does the device speak now" in t for t in window.asked), 8)         # another screen reader, so somebody has to listen

    seen.clear()

    def agree(d):
        seen.extend(check(controls(d), "take back"))
        seen.append(labels(d, wx.TextCtrl)[0].GetValue())
        seen.append(labels(d, wx.Choice)[0].GetStrings())
        assert not labels(d, wx.CheckBox)
        d.EndModal(wx.ID_OK)
    in_dialog("Take back all", agree)
    press(window, ord("Z"), ctrl=True, shift=True)
    assert pump(lambda: "talkback" in phone.secure["enabled_accessibility_services"] and window.job is None, 20), (seen, window.told)
    assert "SandFly: Read contacts, was off, is on" in seen[0] and "changes will be put back as before" in seen[0]
    assert seen[1] == ["As it was before: TalkBack, speech engine com.broken.tts", "Keep what speaks now: SandFly, speech engine eSpeak NG"]
    assert not phone.packages[SANDFLY]["granted"] and "hidden_api_policy" not in phone.globals and phone.secure["tts_default_synth"] == "com.broken.tts"
    assert "taken back" in speech.spoken[-1] and pump(lambda: "still speak" in window.asked[-1], 8)
    press(window, ord("Z"), ctrl=True, shift=True)
    assert pump(lambda: window.told and "nothing to take back" in window.told[-1], 8)


def test_no_speech_after_taking_back_starts_the_rescue(window):
    window.answer = False
    window.ask_still_speaks()
    finish(window)
    assert window.phone.secure["tts_default_synth"] == GOOGLE


def test_escape_changes_nothing_on_the_device(window):
    """Neither question whose No does something does it when the person only closes it."""
    window.answer, before = None, dict(window.phone.secure)
    window.settings["undo_speech"]["PHONE1"] = undo = {"tts_default_synth": GOOGLE}
    window.ask_still_speaks()
    window.ask_heard("PHONE1", "", undo)
    assert len(window.asked) == 2 and all("Cancel: nothing is changed" in text for text in window.asked)
    assert not window.job and window.phone.secure == before and window.settings["undo_speech"]["PHONE1"] == undo


def test_changes_page(window):
    phone, page = window.phone, open_page(window, P.ChangesPage)
    assert pump(lambda: page.list.GetString(0) == "No changes by this program", 5) and focus(window) is page.list
    window.any_page.open()
    for line in ("adb shell settings put system font_scale 1.3", "wm density 500"):               # also what is typed by hand
        window.show_page(window.pages.index(window.any_page))
        window.any_page.line.SetValue(line)
        window.any_page.on_run()
        finish(window)
    assert phone.system["font_scale"] == "1.3" and phone.screen["density"] == "500"
    page = open_page(window, P.ChangesPage)
    assert pump(lambda: page.list.GetCount() == 2, 5), page.list.GetStrings()
    page.list.SetSelection(next(i for i, t in enumerate(page.list.GetStrings()) if "font_scale" in t))
    window.answer = False
    page.one()
    assert "font_scale" in window.asked[-1] and phone.system["font_scale"] == "1.3" and not window.job       # No changes nothing
    window.answer = True
    page.one()
    finish(window)
    assert "font_scale" not in phone.system and phone.screen and pump(lambda: page.list.GetCount() == 1, 5)
    phone.state = "offline"
    window.set_devices(window.adb.devices(), {"names": [], "debugging": False})
    assert pump(lambda: page.list.GetString(0) == "No device is ready", 5)


def test_reset_one_app(window, monkeypatch):
    phone, page = window.phone, open_page(window, P.ChangesPage)
    phone.packages[SANDFLY]["granted"] = {"android.permission.READ_CONTACTS"}                           # given by an older version
    monkeypatch.setattr(window, "pick_app", lambda use: use(SANDFLY))
    page.reset()
    finish(window)
    assert "keeps its data" in window.asked[-1] and not phone.packages[SANDFLY]["granted"] and "taken away from SandFly" in speech.spoken[-1]


def test_installed_apps_are_remembered_and_stay_unless_chosen(window, tmp_path):
    make_apk(tmp_path / "game.apk", "com.new.game")
    make_apk(tmp_path / "old.apk", "com.example.game")                                                  # was there before: only an update
    page = open_page(window, P.SideloadPage)
    page.add([str(p) for p in tmp_path.iterdir()])
    assert pump(lambda: len(page.jobs) == 2, 5)
    page.on_run()
    finish(window)
    page = open_page(window, P.ChangesPage)
    assert pump(lambda: page.list.GetStrings() == ["com.example.game: Appears installed from, was no store, is Google Play", "com.new.game: the app was installed by this program"], 5)
    page.list.SetSelection(1)
    seen = []

    def look(d):
        seen.append((check(controls(d), "take back"), labels(d, wx.CheckBox)[0].GetValue(), labels(d, wx.TextCtrl)[0].GetValue()))
        d.EndModal(wx.ID_CANCEL)
    in_dialog("Take back all", look)
    window.take_back()
    assert pump(lambda: seen, 8) and seen[0][:2] == ([], False) and "They stay, unless" in seen[0][2]
    pump(seconds=0.3)
    assert not window.job and "com.new.game" in window.phone.packages
    page.one()
    finish(window)
    assert "with its data" in window.asked[-1] and "com.new.game" not in window.phone.packages


def test_catalog_page_runs_and_asks(window):
    index, page = next((i, p) for i, p in enumerate(window.pages) if p.title == "Files and storage")
    window.show_page(index)
    page.show_command(next(c for c in page.page.commands if c.title == "Delete a file"))
    page.on_run()
    assert window.told and focus(window) is page.controls["remote"]
    page.controls["remote"].SetValue("/sdcard/it's.txt")
    window.answer = False
    page.on_run()
    assert "for ever" in window.asked[-1] and not window.job
    window.answer = True
    page.on_run()
    finish(window)
    assert "rm '/sdcard/it'\\''s.txt'" in window.phone.log


def test_no_device_and_no_tools(app):
    Window.told, Window.asked = [], []
    w = Window(FakeAdb(), Settings(), poll=False)
    w.set_devices([], {"names": ["Pixel 9"], "debugging": False})
    assert "USB debugging is off" in w.status.GetValue()
    w.set_devices([], {"names": [], "debugging": False})
    assert "No Android device" in w.status.GetValue()
    w.rescue_speech()
    assert w.told and not w.job
    w.adb.installed = False
    w.set_devices([], {"names": [], "debugging": False})
    assert "not installed" in w.status.GetValue()
    w.closing = True
    w.Destroy()


def test_wireless_pairing(window):
    page = window.pages[0]
    window.show_page(0)
    page.pair_address.SetValue("192.168.1.20")
    page.pair()
    assert "port" in window.told[-1]
    page.pair_address.SetValue("192.168.1.20:37123")
    page.pair_code.SetValue("123 456")
    page.pair()
    finish(window)
    assert speech.spoken[-1].startswith("Paired.") and page.address.GetValue() == "192.168.1.20:"
    page.address.SetValue("192.168.1.20:40001")
    page.connect()
    finish(window)
    assert speech.spoken[-1].startswith("Connected to")


def test_dialogs_have_names(window):
    from eadh.ui import widgets
    d = widgets.Picker(window, "Choose", [("a", "Alpha"), ("b", "Beta")], window.say, extra=("More", False, lambda *_: None))
    assert not check(controls(d), "picker")
    d.query.SetValue("bet")
    assert d.value == "b"
    d.Destroy()
    r = widgets.Reader(window, "Help", window.help_text())
    assert not check(controls(r), "help") and "F9" in window.help_text()
    r.Destroy()


def test_long_output_stays_readable(window):
    for _ in range(30):
        window.write("x" * 99 + "\n" * 1 + ("y" * 99 + "\n") * 999)
    pump()
    assert window.output.GetLastPosition() < 1_300_000 and window.kept > 2_900_000


def test_close_stops_everything(app):
    w = Window(FakeAdb(FakePhone()), Settings(), poll=True)
    w.Show()
    assert pump(lambda: bool(w.devices), 8)
    thread = w.poll_thread
    w.adb.stop_server()
    w.adb.server_stopped = False
    w.Close()
    pump(seconds=0.2)
    assert w.adb.server_stopped if w else True
    assert not thread.is_alive()


def test_a_window_may_close_while_its_timer_waits(app):
    """This once ended the whole program: a timer spoke to a window that was gone."""
    from eadh.ui import widgets as w
    spoken = []
    for _round in range(40):
        dialogs = [wx.Dialog(None, title="x") for _ in range(12)]
        for d in dialogs:
            for i in range(6):
                wx.Button(d, label=str(i))
            d.timer = w.Timer(d, lambda: spoken.append(1))
            d.timer.Start(3)
        pump(seconds=0.02)
        for d in dialogs:
            d.Destroy()
        pump(seconds=0.03)                     # wx destroys them at its next quiet moment
        assert not any(dialogs)
        count = len(spoken)
        pump(seconds=0.03)
        assert count and len(spoken) == count


def test_errors_are_told_in_plain_words_with_a_workaround(window, monkeypatch):
    """A known error, an unknown one, one without words, a search that finds nothing, a tool that waits, and a problem of the program."""
    page = window.any_page
    window.show_page(len(window.pages) - 1)

    def run(line):
        page.line.SetValue(line)
        page.on_run()
        finish(window)
        return speech.spoken[-1]
    assert "Android version does not have this command. What you can do: " in run("fail")
    rows = window.output.GetValue().splitlines()
    assert any(s.startswith("Failed. This device") for s in rows) and any(s.startswith("What you can do: If you typed") for s in rows)
    words = run("odd")
    assert words.startswith("Failed. The device said: the frobnicator is stuck.") and "What you can do: " in words and "Save problem report" in words
    assert "gave no reason, only the error number 1. What you can do: " in run("nothing")
    assert run("nothing | grep word") == "Nothing was found."

    real = window.adb.stream

    def waits(argv, on_text, stop=None, timeout=None, private=""):
        on_text("< waiting for any device >\n")
        return real([argv[0], "shell", "forever"], None, stop)
    monkeypatch.setattr(window.adb, "stream", waits)
    page.line.SetValue("adb wait-for-device")
    page.on_run()
    assert pump(lambda: any("Press Escape to stop" in s for s in speech.spoken), 3) and window.job
    press(window, wx.WXK_ESCAPE)
    finish(window)

    def breaks(*_a, **_k):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(window.adb, "stream", breaks)
    assert f"{either('Windows', 'Linux')} did not allow it. What you can do: " in run("fail")
    monkeypatch.setattr(window.adb, "exe", lambda tool="adb": "")
    page.line.SetValue("aapt2 dump x")
    page.on_run()
    assert "aapt2 is not installed on this PC. What you can do: " in window.told[-1]


def test_uninstall_page(window, monkeypatch):
    """Bloatware is marked with one button, one app is kept with Space, the rest goes and comes back; the system stays."""
    from eadh.ui.removal_page import RemovalPage
    phone = window.phone
    for name in ("com.facebook.katana", "com.facebook.appmanager", "com.netflix.mediaclient", "com.android.systemui", "com.android.settings"):
        phone.packages[name] = dict(system=True)
    page = open_page(window, RemovalPage)
    assert pump(lambda: len(page.shown_apps) == 3, 5)
    assert [a.name for a in page.shown_apps] == ["Facebook", "Facebook App Manager", "Netflix"]
    page.mark_all()
    assert focus(window) is page.list and speech.spoken[-1].startswith("3 apps marked.") and page.list.text(0).startswith("Facebook, marked, The Facebook app.")
    page.list.choose(2)
    page.toggle()
    assert speech.spoken[-1] == "Not marked. 2 apps marked" and "marked" not in page.list.text(2)
    page.uninstall()
    finish(window)
    assert "2 built-in apps will be removed" in window.asked[-1] and "Netflix" not in window.asked[-1]
    assert speech.spoken[-1] == "2 apps removed." and phone.packages["com.facebook.katana"]["state"] == "removed" and phone.ready("com.netflix.mediaclient")
    assert pump(lambda: len(page.shown_apps) == 1, 5)
    page.show.SetSelection(4)
    page.fill(True)
    assert [a.name for a in page.shown_apps] == ["Facebook", "Facebook App Manager"]
    page.on_run()                                                                   # in this list Ctrl+R puts back
    finish(window)
    assert speech.spoken[-1] == "1 app is on the device again." and phone.ready("com.facebook.katana")
    assert pump(lambda: len(page.shown_apps) == 1, 5)
    page.show.SetSelection(5)
    page.words.SetValue("systemui")
    page.fill(True)
    assert page.list.text().startswith("com.android.systemui, protected")
    page.toggle()
    assert "protected and cannot be marked" in speech.spoken[-1] and not page.marked
    page.on_enter(page.list)
    assert "is protected" in window.told[-1] and "What you can do: " in window.told[-1] and not window.job
    page.on_explain()
    assert "part of Android" in speech.spoken[-1]
    page.show.SetSelection(3)
    page.words.SetValue("game")
    page.fill(True)
    page.uninstall()
    finish(window)
    assert "This cannot be undone:\ncom.example.game" in window.asked[-1] and "com.example.game" not in phone.packages
    window.answer = False
    page.words.SetValue("")
    page.show.SetSelection(0)
    page.fill(True)
    page.uninstall()
    assert not window.job and phone.ready("com.netflix.mediaclient")


def test_speech_that_cannot_be_understood(window, monkeypatch):
    """F3: rate, pitch and volume are normal. After two times No the screen reader's own settings are new, and it keeps its access."""
    from eadh import newreader
    monkeypatch.setattr(newreader, "WAIT", 0)
    phone = window.phone
    talkback, right = phone.packages["com.google.android.marvin.talkback"], "android.permission.READ_PHONE_STATE"
    talkback["granted"] = {right}
    phone.secure.update(tts_default_synth="com.google.android.tts", tts_default_rate="600", tts_default_pitch="25")
    phone.volumes[3][0] = 15
    answers = [False, True, True]
    monkeypatch.setattr(window, "ask", lambda text: window.asked.append(text) or answers.pop(0))
    press(window, wx.WXK_F3)
    finish(window)
    assert speech.spoken[-1] == "Finished. Speech rate, pitch and volume are normal."
    assert "tts_default_rate" not in phone.secure and "tts_default_pitch" not in phone.secure and phone.volumes[3][0] == 9 and phone.volumes[10][0] == 9
    assert "speech rate was 600 percent" in window.output.GetValue()
    assert pump(lambda: len(answers) == 0 and window.job is None, 12)
    assert "Can you understand" in window.asked[0] and "Reset TalkBack now?" in window.asked[1] and "Can you understand" in window.asked[2]
    assert any(re.match(r"trap '' HUP; pm clear com\.google\.android\.marvin\.talkback; .*enabled_accessibility_services", c) for c in phone.log) and talkback["granted"] == {right}
    assert "talkback" in phone.secure["enabled_accessibility_services"].lower()
    window.show_page(1)
    answers.append(True)
    window.pages[1].undo()
    finish(window)
    assert phone.secure["tts_default_rate"] == "600" and phone.secure["tts_default_pitch"] == "25" and phone.volumes[3][0] == 15


def test_single_commands_protect_the_system(window):
    page = next(p for p in window.pages if isinstance(p, CommandPage) and p.page.id == "apps")
    window.show_page(window.pages.index(page))
    page.show_command(next(c for c in page.page.commands if c.title == "Remove a built-in app for the present user"))
    page.controls["package"].SetValue("com.android.systemui")
    page.on_run()
    assert "com.android.systemui is protected" in window.told[-1] and not window.job


def test_connection_errors_and_lost_devices_have_a_workaround(window):
    page = window.pages[0]
    window.show_page(0)
    page.address.SetValue("192.168.1.9:1")
    page.connect()
    finish(window)
    assert speech.spoken[-1].startswith("Not connected. The device did not answer at that address. What you can do: ")
    page.pair_address.SetValue("192.168.1.9:37000")
    page.pair_code.SetValue("000000")
    page.pair()
    finish(window)
    assert "What you can do: On the device, open Pair device with pairing code again" in speech.spoken[-1]
    window.phone.state = "offline"
    window.set_devices(window.adb.devices(), {"names": [], "debugging": False})
    assert "not answering. What you can do: " in window.status.GetValue().replace("\n", " ")
