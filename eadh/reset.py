"""Factory reset from the PC: everything on the device is deleted, and it starts like new.

adb itself may not erase a device. Android's source code shows three ways that work without root:

1. An app that is a device administrator may erase it. A tiny helper app of this program does that. It needs no tap on the
   device and no PIN. Its source is in the folder helper; it goes away together with everything else.
2. The erase page in the device's own settings. The program opens it, reads it and presses its buttons.
3. Android's test mode (Test Harness Mode, Android 10 and later). It erases the device too, but keeps the trust in this PC and
   skips the first setup, so that speech can be set up from here at once.

Nothing here goes into the record of changes: an erased device has nothing that could be taken back. What happens to the
protection against theft is up to Android: this program never touches it, and says beforehand what Android will ask for.
"""
import re
import time
from dataclasses import dataclass

from . import changes, device, errors, paths, screen, system
from .adb import looks_failed, sh_quote

NEW, TEST = "new", "test"
KINDS = [(NEW, "Like new: it starts with its first setup, as on the day it was bought"),
         (TEST, "Ready for this PC: no first setup, and it stays connected. This is Android's test mode, not for everyday use")]
HELPER = "io.github.joshknnd1982.eadh.eraser"
ADMIN, ERASE = f"{HELPER}/.Admin", f"{HELPER}/.Erase"
PAUSE, GONE, GONE_BY_PAGE, BACK = 2.0, 90, 20, 1200     # seconds: between two looks; until the device restarts, by the helper and by its own page; until it is there again

STARTED = ("The factory reset has started. The device restarts and deletes everything. This takes from two to fifteen minutes. Leave it alone, and leave it on power. "
           "This PC is not connected to it any more. The field After the reset, on this page, says how to start speech on it.")
WORKING = "The device is being erased. This takes from two to fifteen minutes. Leave it alone, and leave it on power."
FORBIDDEN = ("Whoever manages this device, for example an employer or a school, does not allow a factory reset. " + errors.DO + "ask them to erase it or to allow it.")
NOTHING = "Nothing was erased. "


def helper_file() -> str:
    return str(paths.package_dir() / "assets" / "helper" / "eraser.apk")


@dataclass
class Facts:
    """What the question has to say about this device."""
    name: str
    mark: str = ""
    kind: str = "phone"
    sdk: int = 0
    google: bool = False
    battery: int = 100
    power: bool = True
    leftover: bool = False          # the helper app of an earlier try is still there


@dataclass
class Outcome:
    ok: bool
    words: str
    started: bool = False           # the device is gone and erases itself


def look(sh):
    """Facts, or None when the device does not answer."""
    info = device.read_info(sh)
    if not info:
        return None
    power = sh("dumpsys battery").out
    level = re.search(r"^\s*level: (\d+)", power, re.M)
    # only the number of accounts comes to the PC, not their names
    accounts = re.search(r"\d+", sh("dumpsys account | grep -c 'Account {name=.*type=com.google}'").out)
    return Facts(device.short(info), changes.identify(sh, "")[1], info["kind"], int(info["sdk"]) if info["sdk"].isdigit() else 0, bool(accounts and int(accounts.group(0))),
                 int(level.group(1)) if level else 100, bool(re.search(r"powered: true", power)) or not level, HELPER in sh(f"pm list packages {HELPER}").out)


def question(facts: Facts, serial: str, kind: str, card: bool, saves: bool, others: int, wireless: bool = False) -> str:
    """Everything a person must know before the last Yes."""
    lines = [f"Erase {facts.name}?", "All apps, accounts, messages, contacts, pictures, music and settings on it will be deleted. Nobody can bring them back from the device. What is saved in an account on the internet stays there."]
    if others:
        lines.append(f"{others + 1} devices are connected. Only this one is erased: {serial}.")
    if card or kind == TEST:
        lines.append("A memory card in it is erased too.")
    if kind == TEST:
        lines.append("Afterwards it is in Android's test mode: it has no screen lock, gets no system updates by itself, and some apps behave differently. Only another factory reset ends that.")
        if wireless:
            lines.append("It is connected over Wi-Fi now, and it forgets its Wi-Fi. So it cannot come back to this PC by itself. With a USB cable it can.")
    else:
        lines.append("Afterwards it does not speak and is not connected to this PC, until somebody starts its screen reader in the first setup.")
    if facts.google:
        lines.append("A Google account is on it. Android can ask for this account, or for the PIN from before, when the device is set up again. So have the e-mail address and the password ready. "
                     "If you want to give the device away, answer No and remove the account in its settings first.")
    if facts.battery < 30 and not facts.power:
        lines.append(f"Its battery has only {facts.battery} percent. Connect it to power first, because it must not run empty while it erases itself.")
    lines.append("Your accessibility settings are saved on this PC first." if saves else "Your accessibility settings are not saved first.")
    return "\n\n".join(lines) + "\n\nErase it now?"


class Reset:
    """One factory reset. raw(command) and private(command, what) talk to the device; private leaves nothing in the log.
    ask_code(words) returns the PIN or password that the person types, or an empty string. say(text) is for what a person must hear at once."""

    def __init__(self, adb, serial: str, raw, private, ask_code, report=None, stop=None, say=None):
        self.adb, self.serial, self.raw, self.private, self.ask_code = adb, serial, raw, private, ask_code
        self.tell, self.stop = report or (lambda text: None), stop
        self.say, self.message = say or self.tell, ""          # message: what Android itself shows over the erase page

    # ----- waiting -------------------------------------------------------------------------------------------------

    @property
    def stopped(self) -> bool:
        return bool(self.stop and self.stop.is_set())

    def pause(self, times: float = 1) -> None:
        self.stop.wait(PAUSE * times) if self.stop else time.sleep(PAUSE * times)

    @property
    def here(self) -> bool:
        return any(d.serial == self.serial and d.ready for d in self.adb.devices())

    def wait_for(self, here: bool, seconds: float, anyway: bool = False) -> bool:
        """Two looks in a row must agree, because adb loses a device for a moment now and then.
        anyway: the device has its order already, so Escape cannot stop it any more and the answer is still needed."""
        end, before = time.monotonic() + seconds, None
        while anyway or not self.stopped:
            now = self.here
            if now == here == before:
                return True
            if time.monotonic() >= end and now != here:
                break
            before = now
            time.sleep(PAUSE) if anyway else self.pause()
        return False

    # ----- the whole job -------------------------------------------------------------------------------------------

    def run(self, kind: str, card: bool, facts: Facts) -> Outcome:
        if self.stopped:
            return Outcome(False, NOTHING + "Stopped.")
        if kind == TEST:
            return self.test_mode(facts)
        if facts.leftover:                                  # it can be signed with another key, and Android would refuse the new one
            self.clean()
        why = self.with_helper(card)
        if not why:
            return Outcome(True, STARTED, True)
        if self.stopped or why == FORBIDDEN:
            return Outcome(False, NOTHING + why)
        self.tell(f"The helper app could not start it. {why}")
        self.say("Now the program uses the erase page in the device's own settings.")
        by_page = self.with_page(facts)
        if not by_page:
            return Outcome(True, STARTED, True)
        return Outcome(False, NOTHING + by_page)

    # ----- 1. the helper app ---------------------------------------------------------------------------------------

    def with_helper(self, card: bool) -> str:
        """Returns "" when the device erases itself, or the reason why not."""
        self.tell("Putting the helper app on the device")
        r = self.adb.run(["install", "-r", helper_file()], self.serial, timeout=120)
        if looks_failed(r.code, r.out) or "Success" not in r.out:
            return r.why
        r = self.raw(f"dpm set-active-admin --user 0 {ADMIN}")
        if "Success" not in r.out and "already" not in r.out:
            self.clean()
            return r.why
        if self.stopped:
            self.clean()
            return "Stopped."
        self.tell("Starting the factory reset")
        r = self.raw(f"am broadcast --include-stopped-packages -n {ERASE} --es do erase" + (" --ez card true" if card else ""))
        refused = re.search(r'result=12, data="(.*)"', r.out, re.S)
        if refused:
            self.clean()
            return FORBIDDEN if "no_factory_reset" in refused.group(1) else errors.tell(refused.group(1))
        if self.wait_for(False, GONE, True):
            return ""
        # Android tells the helper nothing when its recovery system does not take the request. The device is simply still there.
        self.clean()
        return "Android took the request, but the device did not restart. " + errors.DO + "restart it yourself, unlock it, and try again."

    def clean(self) -> bool:
        """Take the helper app off the device again. Android needs a moment until it lets an administrator go."""
        self.raw(f"am broadcast --include-stopped-packages -n {ERASE} --es do leave")
        for _attempt in range(6):
            self.raw(f"pm uninstall {HELPER}")
            if HELPER not in self.raw(f"pm list packages {HELPER}").out:
                return True
            time.sleep(PAUSE)
        self.tell("The helper app, called Easy Android Debug Helper, factory reset, is still on the device. It does nothing by itself. The next factory reset uses it again and removes it.")
        return False

    # ----- 2. the device's own page --------------------------------------------------------------------------------

    def with_page(self, facts: Facts) -> str:
        """Returns "" when the device erases itself, or the reason why not. One way in after the other, until one leads to the button."""
        words = page_words(self.raw)
        self.raw(screen.WAKE)
        why = "The program found no erase page in the settings of this device. " + BY_HAND
        for command in TV_PAGES if facts.kind == "tv" else PAGES:
            r = self.raw(command)
            if looks_failed(r.code, r.out) or "Error" in r.out:
                continue
            why, presses, last = self.walk(words)
            # "Nothing was erased" must be true. After a press only a device that stays proves it.
            if why and presses and self.wait_for(False, GONE if self.message else GONE_BY_PAGE, True):
                return ""
            if last or presses:
                break
        if why:
            self.raw("input keyevent KEYCODE_HOME")         # no erase page stays open for a finger that finds it by accident
        return why

    def walk(self, words: list) -> tuple:
        """From the open page to the end. Returns (reason or "", how many buttons were pressed, True when no other way in is worth a try)."""
        presses, blind, codes, waits, before, pressed = 0, 0, 0, 0, None, []
        for _step in range(60):
            self.pause()
            if self.stopped:
                return "Stopped.", presses, True
            if not self.here and self.wait_for(False, 0):
                return "", presses, True
            now = screen.parse(self.private(screen.READ, "read the erase page").out)
            if not now.items:
                blind += 1
                if blind > 5:
                    return "The erase page could not be read. " + BY_HAND, presses, False
                continue
            blind, asks, system = 0, any("password" in i.kind for i in now.items), now.app == "com.android.systemui"
            if system and presses and not asks:             # no lock screen: "Factory data reset, restarting", or "Verify that it's you" with a finger
                words_now = ", ".join(i.name for i in now.items if i.name)[:200] or "please wait"
                if words_now != self.message:
                    self.say(f"The device says: {words_now}")
                self.message, waits = words_now, waits + 1
                if waits > 25:
                    break
                continue
            self.message = ""
            if system or asks:
                if codes == 3:
                    return "The PIN or password was wrong three times. " + errors.DO + "wait some minutes, because the device blocks more tries for a while.", presses, True
                code = self.ask_code("This is not right. " if codes else "")
                if not code:
                    return "The device asks for its PIN or password, and none was given. " + errors.DO + "try again and type it, or erase the device on its own.", presses, True
                codes += 1
                self.private(screen.unlock(code) if system else "; ".join([*screen.type_text(code), "input keyevent KEYCODE_ENTER"]), "type the PIN or password")
                before = None
                continue
            button = pick(now, words)
            looks = [i.line for i in now.items]
            if button and "not available" not in button.states and presses < 10 and pressed.count(looks) < 3:       # three times on the same screen: it does nothing
                pressed.append(looks)
                self.tell(f"Pressing {button.name}")
                self.raw(screen.tap(button))
                presses += 1
                before = None
            elif looks != before and "settings" in now.app:
                before = looks                              # the button waits further down, or can be used only at the end of the text
                self.raw(screen.scroll(now, None, True))
            else:
                break
        return "The program did not find its way through the erase page of this device. " + BY_HAND, presses, False

    # ----- 3. test mode --------------------------------------------------------------------------------------------

    def test_mode(self, facts: Facts) -> Outcome:
        if facts.sdk < 29:
            return Outcome(False, NOTHING + "The test mode needs Android 10 or later. " + errors.DO + "choose Like new instead.")
        code, wireless = "", any(d.serial == self.serial and d.wireless for d in self.adb.devices())
        r = self.raw("cmd testharness enable")
        if "lock screen" in r.out:
            code = self.remove_lock()
            if not code:
                return Outcome(False, NOTHING + "The test mode needs a device without a screen lock. " + errors.DO + "try again with the right PIN or password. For a pattern or if you do not know it, choose Like new.")
            r = self.raw("cmd testharness enable")
        failed = looks_failed(0, r.out) or "ailed" in r.out or "lock screen" in r.out           # the number alone says little: the line also ends with an error when the device restarts
        if failed or not self.wait_for(False, GONE, True):
            if code:                                        # the device must not stay without its lock
                back = self.private(f"locksettings {'set-pin' if code.isdigit() else 'set-password'} {sh_quote(code)}", "put the screen lock back")
                self.tell("The screen lock is on again." if " set to " in back.out else "The screen lock is off now. Turn it on again in the device's settings.")
            return Outcome(False, NOTHING + "This device does not have Android's test mode. " + errors.DO + "choose Like new instead.")
        if wireless:
            return Outcome(True, WORKING + " It has forgotten its Wi-Fi. When it has finished, connect it to this PC with a USB cable and press F8.", True)
        self.tell(WORKING + " The program waits until it is back.")
        if not self.wait_for(True, BACK):
            return Outcome(True, "The factory reset has started, but the device is not back yet. " + errors.DO + "wait until it is, then press F5.", True)
        for _attempt in range(60):                          # adb is there before Android has finished its start
            if self.stopped or self.raw("getprop sys.boot_completed").out.strip() == "1":
                break
            self.pause()
        self.pause()
        if facts.mark and changes.identify(self.raw, self.serial)[1] == facts.mark:
            return Outcome(False, NOT_ERASED)
        return Outcome(True, "The device is erased, and it is connected again. Now choose its screen reader and speech engine.", True)

    def remove_lock(self) -> str:
        """The code that was right, or "" ."""
        for attempt in range(3):
            code = self.ask_code("This is not right. " if attempt else "")
            if not code or self.stopped:
                return ""
            if "cleared" in self.private(f"locksettings clear --old {sh_quote(code)}", "remove the screen lock").out:
                return code
        return ""


# Opening the erase page. Android 12 to 14 let a PC open it at once. Later ones ask for a right that adb does not have, so the way
# goes through the page System. Android 7 has it on the page about backups.
PAGES = ["am start -W -a com.android.settings.action.FACTORY_RESET", "am start -W -n 'com.android.settings/.Settings$SystemDashboardActivity'", "am start -W -a android.settings.PRIVACY_SETTINGS"]
TV_PAGES = ["am start -W -a android.settings.FACTORY_RESET_TV_OEM_LINK", *PAGES[:1]]
BY_HAND = (errors.DO + "open Settings on the device and search for reset, or do it from this PC on the page Device screen: read the screen there and press the buttons yourself.")
NOT_ERASED = ("The device restarted, but it was not erased: everything is still on it. " + errors.DO + "try again. If it goes on, use the erase page in the device's own settings.")
# the names that Android's own settings app gives its buttons and rows, the last step first
IDS = ("execute_main_clear", "execute_master_clear", "initiate_main_clear", "initiate_master_clear", "positive_button")
STRINGS = ("main_clear_button_text", "main_clear_title", "reset_dashboard_title")
ENGLISH = ("erase all data", "erase everything", "delete all", "reset phone", "reset tablet", "reset device", "erase all data (factory reset)", "factory data reset", "factory reset", "reset options", "reset")


def page_words(raw) -> list:
    """What the buttons are called in the language of the device. Android 12 and later tell it; for others the English words must do."""
    found = [raw(f"cmd overlay lookup com.android.settings com.android.settings:string/{name}") for name in STRINGS]
    own = [r.out.strip().casefold() for r in found if r.code == 0 and r.out.strip() and not looks_failed(r.code, r.out) and "\n" not in r.out.strip()]
    return list(dict.fromkeys([*own, *ENGLISH]))


def pick(now: screen.Screen, words: list):
    """The button or row that leads on, or None. Only in a settings app, and only one of the known names."""
    if "settings" not in now.app:
        return None
    can = [i for i in now.items if i.taps and not i.edits]
    for inner in IDS:
        for i in can:
            if i.inner == inner:
                return i
    for word in words:
        for i in can:
            if i.name.casefold() == word or i.name.casefold().startswith(word + ", "):
                return i
    for word in words:                      # Android 8 to 11 hide the row behind another: Advanced, Reset options, Multiple users
        for i in can:
            if word in i.name.casefold().split(", ")[1:]:
                return i
    return None


class Watch:
    """After the start: notices by itself when the device is back, so that nobody has to guess when it has finished."""
    SOON = 45                       # seconds; what is seen earlier belongs to the restart

    def __init__(self, serial: str, facts: Facts):
        self.serial, self.facts, self.start = serial, facts, time.monotonic()
        self.left_adb = self.left_usb = False

    def back(self, devices: list) -> bool:
        """It is connected with debugging on. Most devices are not after a reset; TV boxes can be, and one that was not erased is."""
        here = any(d.serial == self.serial and d.ready for d in devices)
        self.left_adb |= not here
        return here and self.left_adb

    def plugged(self, names: list) -> bool:
        """Windows sees it again, without debugging: its first setup is there."""
        self.left_usb |= not names
        return bool(names) and self.left_usb and time.monotonic() - self.start > self.SOON

    def words(self, mark: str) -> str:
        """It is connected again. mark is from changes.identify."""
        return NOT_ERASED if mark and mark == self.facts.mark else f"{self.facts.name} is erased and connected again. Press F8 to set up its screen reader and speech engine."

    SEEN = system.either("Windows", "Linux") + " sees the device again, so the factory reset has probably finished. Now start its screen reader. The field After the reset, on the Factory reset page, says how."
