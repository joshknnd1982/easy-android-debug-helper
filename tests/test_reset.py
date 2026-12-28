"""Factory reset with a simulated phone: the three ways, every refusal, and that nobody is ever told something wrong."""
import re
import threading

import pytest
from fake import FakeAdb, FakePhone

from eadh import apkinfo, reset, setup_help
from eadh.adb import Device

SETTINGS = "com.android.settings"
OLD_MARK = {"android_id": "aaaaaaaa11111111"}
OPEN = "FACTORY_RESET"


def view(*things, app=SETTINGS):
    """A screen: (text, more attributes) for each button."""
    rows = "".join(f'<node text="{text}" class="android.widget.Button" package="{app}" clickable="true" enabled="true" bounds="[0,{100 * n}][1000,{100 * n + 90}]" {more}/>'.replace(
        'enabled="true"', "" if "enabled=" in more else 'enabled="true"') for n, (text, more) in enumerate(things, 1))
    return f'<?xml version="1.0"?><hierarchy rotation="0"><node class="android.widget.FrameLayout" package="{app}" bounds="[0,0][1000,2000]">{rows}</node></hierarchy>'


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    for name, value in (("PAUSE", 0.002), ("GONE", 0.05), ("GONE_BY_PAGE", 0.05), ("BACK", 0.3)):
        monkeypatch.setattr(reset, name, value)


class Case:
    def __init__(self, codes=(), **more):
        self.phone = FakePhone(**more)
        self.phone.secure.update(OLD_MARK)
        self.adb, self.stop, self.told, self.asked, self.codes = FakeAdb(self.phone), threading.Event(), [], [], list(codes)
        self.facts = reset.look(self.raw)
        self.job = reset.Reset(self.adb, "PHONE1", self.raw, lambda c, what: self.adb.shell(c, "PHONE1", private=what), self.code, self.told.append, self.stop, self.told.append)

    def raw(self, command):
        return self.adb.shell(command, self.phone.serial)

    def code(self, words):
        self.asked.append(words)
        return self.codes.pop(0) if self.codes else ""

    def run(self, kind=reset.NEW, card=False):
        return self.job.run(kind, card, self.facts)

    def ran(self, part):
        return [c for c in self.phone.log if part in c]


# ----- 1. the helper app -------------------------------------------------------------------------------------------

def test_the_helper_app_in_the_program_is_the_right_one():
    app = apkinfo.read_apk(reset.helper_file())
    assert app.package == reset.HELPER


@pytest.mark.parametrize("card", [False, True])
def test_the_helper_app_erases_without_a_touch(card):
    c = Case()
    out = c.run(card=card)
    assert out.ok and out.started and out.words == reset.STARTED and c.phone.erased == 1
    assert not c.asked and not c.ran("input ") and not c.ran("am start")
    assert ("--ez card true" in c.ran("do erase")[0]) == card
    assert not c.ran("RESET_PROTECTION") and not c.ran("oem")


def test_a_manager_forbids_it():
    c = Case(eraser="forbidden", starts={OPEN: view(("Erase all data", ""))})
    out = c.run()
    assert not out.ok and not out.started and out.words == reset.NOTHING + reset.FORBIDDEN and not c.phone.erased
    assert reset.HELPER not in c.phone.packages and not c.ran("am start")               # it does not try to get around the manager


def test_nothing_happens_and_no_page_either():
    c = Case(eraser="deaf")
    out = c.run()
    assert not out.ok and not out.started and out.words.startswith(reset.NOTHING) and "What you can do: " in out.words and "Device screen" in out.words
    assert reset.HELPER not in c.phone.packages and not c.phone.admin


# ----- 2. the device's own page ------------------------------------------------------------------------------------

def pages(*views):
    """Every tap leads to the next screen; the last one erases."""
    rest = list(views)

    def after(phone, args):
        if args[0] == "tap":
            phone.view = rest.pop(0) if rest else ""
            if not phone.view:
                phone.erase()
    return after


def test_the_page_in_the_settings_erases():
    c = Case(eraser="no admin", starts={OPEN: view(("Erase all data", 'resource-id="com.android.settings:id/initiate_main_clear"'))}, after_input=pages(view(("Erase all data", 'resource-id="com.android.settings:id/execute_main_clear"'))))
    out = c.run()
    assert out.ok and out.started and c.phone.erased == 1 and len(c.ran("input tap")) == 2
    assert "Pressing Erase all data" in c.told and c.told[-1] != reset.STARTED


def test_from_the_page_system_in_another_language():
    words = {"main_clear_button_text": "Alle Daten löschen", "main_clear_title": "Alle Daten löschen (Werkseinstellungen)", "reset_dashboard_title": "Optionen zum Zurücksetzen"}
    c = Case(eraser="deaf", words=words, starts={"SystemDashboard": view(("Sprachen", ""), ("Optionen zum Zurücksetzen", ""))},
             after_input=pages(view(("WLAN zurücksetzen", ""), ("Alle Daten löschen (Werkseinstellungen)", "")), view(("ALLE DATEN LÖSCHEN", "")), view(("Alle Daten löschen", ""))))
    out = c.run()
    assert out.ok and c.phone.erased == 1 and [c_.split()[-1] for c_ in c.ran("input tap")] == ["245", "245", "145", "145"]


def test_the_button_works_only_at_the_end_of_the_text():
    first, last = view(("Erase all data", 'enabled="false"')), view(("Erase all data", ""))

    def after(phone, args):
        if args[0] == "swipe":
            phone.view = last
        elif args[0] == "tap":
            phone.erase()
    c = Case(eraser="deaf", starts={OPEN: first}, after_input=after)
    assert c.run().started and c.ran("input swipe") and len(c.ran("input tap")) == 1


def test_a_pin_on_the_way_is_private():
    ask = view(("", 'password="true" class="android.widget.EditText"')).replace('class="android.widget.Button" ', "")

    def after(phone, args):
        if args[0] == "tap":
            phone.view = ask if phone.view == start else ""
            if not phone.view:
                phone.erase()
        if args[0] == "text":
            phone.typed = args[1]
        if args[:2] == ["keyevent", "KEYCODE_ENTER"] and phone.typed == "4321":
            phone.view = view(("Erase all data", "x=''"))
    start = view(("Erase all data", ""))
    c = Case(["1111", "4321"], eraser="deaf", starts={OPEN: start}, after_input=after)
    assert c.run().started and c.asked == ["", "This is not right. "]
    typed = [command for _what, command in c.adb.private if "4321" in command or "1111" in command]
    assert len(typed) == 2 and len(c.ran("4321")) == 1 and not any("4321" in t or "1111" in t for t in c.told)


@pytest.mark.parametrize("codes, words", [([], "none was given"), (["1", "2", "3", "4"], "wrong three times")])
def test_no_pin_or_a_wrong_one(codes, words):
    ask = view(("", 'password="true" class="android.widget.EditText"')).replace('class="android.widget.Button" ', "")
    c = Case(codes, eraser="deaf", starts={OPEN: ask})
    out = c.run()
    assert not out.ok and not out.started and words in out.words and not c.phone.erased and c.ran("KEYCODE_HOME")


def test_never_presses_a_button_in_another_app():
    c = Case(eraser="deaf", starts={OPEN: view(("Erase all data", ""), ("Reset", ""), app="com.example.game")})
    out = c.run()
    assert not out.ok and not c.ran("input tap") and "did not find its way" in out.words


@pytest.mark.parametrize("escape", [False, True])
def test_the_message_of_the_restart_is_no_lock_screen(escape):
    """Seen on Google's virtual Android 17 phone. The program said Nothing was erased while the device was erasing itself."""
    restart = ('<?xml version="1.0"?><hierarchy rotation="0"><node class="android.widget.FrameLayout" package="com.android.systemui" bounds="[0,0][1000,2000]"><node text="Factory data reset" class="android.widget.TextView" '
               'package="com.android.systemui" enabled="true" bounds="[0,100][1000,190]"/><node text="Restarting…" class="android.widget.TextView" package="com.android.systemui" enabled="true" bounds="[0,200][1000,290]"/></node></hierarchy>')

    def after(phone, args):
        if args[0] == "tap":
            phone.view = restart
            threading.Timer(0.02, phone.erase).start()
            if escape:
                c.stop.set()
    c = Case(["4321"], eraser="deaf", starts={OPEN: view(("Erase all data", ""))}, after_input=after)
    out = c.run()
    assert out.ok and out.started and out.words == reset.STARTED and not c.asked


def test_a_finger_is_wanted():
    """Identity Check: Android's own window over the page. The person hears it, and then it goes on by itself."""
    first, wanted, last = view(("Erase all data", "")), view(("Verify that it’s you", ""), app="com.android.systemui"), view(("Erase all data", "x=''"))

    def after(phone, args):
        if args[0] == "tap" and phone.view == last:
            phone.erase()
        elif args[0] == "tap":
            phone.view = wanted
            threading.Timer(0.05, lambda: setattr(phone, "view", last)).start()
    c = Case(eraser="deaf", starts={OPEN: first}, after_input=after)
    assert c.run().started and c.told.count("The device says: Verify that it’s you") == 1 and not c.asked


def test_a_lock_screen_before_the_first_press():
    lock = view(("", 'password="true" class="android.widget.EditText"'), app="com.android.systemui").replace('class="android.widget.Button" ', "")

    def after(phone, args):
        if args[:2] == ["keyevent", "KEYCODE_ENTER"]:
            phone.view = view(("Erase all data", ""))
        elif args[0] == "tap":
            phone.erase()
    c = Case(["4321"], eraser="deaf", starts={OPEN: lock}, after_input=after)
    assert c.run().started and c.asked == [""]


def test_a_button_that_does_nothing():
    """Seen on Google's virtual Android 14 phone: Android's own button does nothing without a certain storage area."""
    c = Case(eraser="deaf", starts={OPEN: view(("ERASE ALL DATA", ""))})
    out = c.run()
    assert not out.ok and len(c.ran("input tap")) == 3 and "did not find its way" in out.words and c.phone.log[-1] == "input keyevent KEYCODE_HOME"


def test_an_unknown_page_is_handed_over():
    c = Case(eraser="deaf", starts={OPEN: view(("Something new", ""))})
    out = c.run()
    assert not out.ok and not c.ran("input tap") and "Device screen" in out.words


def test_the_next_way_in_when_the_first_leads_nowhere():
    c = Case(eraser="deaf", starts={OPEN: view(("Something new", "")), "PRIVACY": view(("Factory data reset", ""))}, after_input=pages(view(("Erase everything", ""))))
    assert c.run().started and len(c.ran("input tap")) == 2


def test_reset_options_hidden_behind_advanced():
    """The page System of a real Android 11 emulator."""
    def rows(*names):
        return "".join(f'<node class="android.widget.LinearLayout" package="{SETTINGS}" clickable="true" enabled="true" bounds="[0,{80 * n}][320,{80 * n + 70}]"><node text="{title}" class="android.widget.TextView" package="{SETTINGS}" '
                       f'enabled="true" bounds="[72,{80 * n + 5}][300,{80 * n + 30}]"/><node text="{more}" class="android.widget.TextView" package="{SETTINGS}" enabled="true" bounds="[72,{80 * n + 35}][300,{80 * n + 60}]"/></node>'
                       for n, (title, more) in enumerate(names, 1))
    def page(*names):
        return f'<?xml version="1.0"?><hierarchy rotation="0"><node class="android.widget.FrameLayout" package="{SETTINGS}" bounds="[0,0][320,640]">{rows(*names)}</node></hierarchy>'
    top = [("Languages\u00a0&amp; input", "Gboard"), ("Date &amp; time", "GMT+00:00"), ("Backup", "Off")]
    c = Case(eraser="deaf", starts={"SystemDashboard": page(*top, ("Advanced", "Reset options, Multiple users, System update"))},
             after_input=pages(page(*top, ("Reset options", "Network, apps, or device can be reset"), ("System update", "")), page(("Reset Wi-Fi, mobile &amp; Bluetooth", ""), ("Erase all data (factory reset)", "")), view(("Erase all data", "")), view(("Erase all data", ""))))
    assert c.run().started and [t for t in c.told if t.startswith("Pressing")][0].startswith("Pressing Advanced") and len(c.ran("input tap")) == 5


def test_a_tv():
    c = Case(eraser="deaf", starts={"TV_OEM_LINK": view(("Cancel", ""), ("Go on", 'resource-id="com.android.tv.settings:id/positive_button"'), app="com.android.tv.settings")},
             after_input=pages(view(("Go on", 'resource-id="com.android.tv.settings:id/positive_button"'), app="com.android.tv.settings")))
    c.facts.kind = "tv"
    assert c.run().started and [t.split()[-1] for t in c.ran("input tap")] == ["245", "145"]


# ----- 3. test mode ------------------------------------------------------------------------------------------------

def comes_back(c, monkeypatch, looks=8, mark=None):
    left = [looks]
    real = c.adb.devices

    def devices():
        if c.phone.state == "gone":
            left[0] -= 1
            if left[0] < 0:
                c.phone.state = "device"
                c.phone.props["sys.boot_completed"] = "1"
                c.phone.secure.update(mark or {})
        return real()
    monkeypatch.setattr(c.adb, "devices", devices)


def test_test_mode_comes_back(monkeypatch):
    c = Case()
    comes_back(c, monkeypatch)
    out = c.run(reset.TEST)
    assert out.ok and out.started and c.phone.erased == 1 and "connected again" in out.words and not c.asked and not c.ran("do erase")


def test_test_mode_with_a_screen_lock(monkeypatch):
    c = Case(["1111", "4321"], lock="4321")
    comes_back(c, monkeypatch)
    assert c.run(reset.TEST).ok and c.asked == ["", "This is not right. "] and all("4321" not in t for t in c.told)
    assert [what for what, _c in c.adb.private] == ["remove the screen lock"] * 2


def test_test_mode_is_missing_and_the_lock_comes_back():
    c = Case(["4321"], lock="4321", test_mode=False)
    out = c.run(reset.TEST)
    assert not out.ok and not out.started and out.words.startswith(reset.NOTHING) and c.phone.lock == "4321" and "The screen lock is on again." in c.told


def test_test_mode_refusals(monkeypatch):
    c = Case(lock="4321")
    out = c.run(reset.TEST)
    assert not out.started and "without a screen lock" in out.words and c.phone.lock == "4321"
    c = Case()
    c.facts.sdk = 28
    assert "Android 10" in c.run(reset.TEST).words and not c.phone.erased
    c = Case()                                                      # it only restarted
    comes_back(c, monkeypatch, mark=OLD_MARK)
    out = c.run(reset.TEST)
    assert not out.ok and out.words == reset.NOT_ERASED
    c = Case()                                                      # not back in time
    out = c.run(reset.TEST)
    assert out.ok and out.started and "not back yet" in out.words


def test_a_helper_app_from_an_earlier_try_goes_first():
    c = Case()
    c.phone.packages[reset.HELPER], c.phone.admin = dict(system=False, other_key=True), True
    c.facts = reset.look(c.raw)
    assert c.facts.leftover and c.run().started and c.phone.erased == 1


def test_test_mode_over_wifi_does_not_wait(monkeypatch):
    c = Case(serial="192.168.1.30:5555")
    monkeypatch.setattr(reset, "BACK", 60)
    c.job.serial = c.phone.serial
    c.job.raw = lambda command: c.adb.shell(command, c.phone.serial)
    out = c.run(reset.TEST)
    assert out.ok and out.started and "USB cable" in out.words


# ----- stopping, and a connection that hiccups ------------------------------------------------------------------------

def test_escape():
    c = Case()
    c.stop.set()
    out = c.run()
    assert not out.started and out.words == reset.NOTHING + "Stopped." and not c.phone.log[len(c.phone.log):] and not c.ran("dpm")
    c = Case()                                                      # while the helper app goes onto the device
    c.job.tell = lambda t: c.stop.set()
    assert not c.run().started and not c.phone.erased and reset.HELPER not in c.phone.packages
    c = Case()                                                      # too late: the truth counts, not the wish
    c.job.tell = lambda t: c.stop.set() if t == "Starting the factory reset" else None
    assert c.run().started and c.phone.erased == 1


def test_one_missed_answer_is_not_a_restart(monkeypatch):
    c = Case(eraser="deaf")
    real, count = c.adb.devices, [0]

    def devices():
        count[0] += 1
        return [] if count[0] % 3 == 0 else real()
    monkeypatch.setattr(c.adb, "devices", devices)
    assert not c.run().started


# ----- the question and what is said afterwards ------------------------------------------------------------------------

def test_the_question_holds_what_matters():
    c = Case(accounts=2, battery=(12, False))
    assert c.facts.google and c.facts.battery == 12 and not c.facts.power
    text = reset.question(c.facts, "PHONE1", reset.NEW, True, True, 1)
    assert text.startswith("Erase Google Pixel 9") and text.endswith("Erase it now?")
    for part in ("Nobody can bring them back", "2 devices are connected", "PHONE1", "memory card", "Google account", "12 percent", "saved on this PC first"):
        assert part in text, part
    c = Case(accounts=0)
    text = reset.question(c.facts, "PHONE1", reset.TEST, False, False, 0)
    assert "Google account" not in text and "devices are connected" not in text and "percent" not in text and "test mode" in text and "not saved first" in text


def test_test_mode_over_wifi_says_that_it_cannot_come_back():
    facts = Case().facts
    assert "forgets its Wi-Fi" in reset.question(facts, "x", reset.TEST, False, True, 0, True) and "forgets" not in reset.question(facts, "x", reset.NEW, False, True, 0, True)


def test_only_the_number_of_accounts_leaves_the_device():
    assert all("grep -c" in x for x in Case().ran("dumpsys account"))


def test_the_watch():
    here, away = [Device("PHONE1", "device", "Pixel")], []
    facts = Case().facts
    w = reset.Watch("PHONE1", facts)
    assert not w.back(here) and not w.back(away) and not w.back([Device("OTHER", "device", "x")]) and w.back(here)
    assert w.words(facts.mark) == reset.NOT_ERASED and "is erased" in w.words("other") and "is erased" in w.words("")
    w = reset.Watch("PHONE1", facts)
    assert not w.plugged(["Pixel"]) and not w.plugged([]) and not w.plugged(["Pixel"])          # still the restart
    w.start -= w.SOON + 1
    assert w.plugged(["Pixel"])


def test_the_steps_afterwards_need_no_sight():
    keys = {("phone", False): "both volume buttons", ("tablet", True): "power button three times", ("tv", False): "Back and Down", ("tv", True): "Back and Menu", ("watch", False): "guide"}
    for (kind, fire), way in keys.items():
        text = setup_help.after_reset(kind, fire)
        assert way in text and "F8" in text and "Check-up" in text and text.startswith("1. "), kind
    for text in [setup_help.after_reset(k, f) for k, f in keys] + [reset.STARTED, reset.NOT_ERASED, reset.BY_HAND, reset.FORBIDDEN, reset.Watch.SEEN]:
        assert not re.search(r"\b(click|look at|you see|icon|gear|top right|top left|blue|green|red|swipe up from)\b", text, re.I), text
        assert not re.search(r"\btap\b", re.sub(r"[Dd]ouble tap", "", text)), text
