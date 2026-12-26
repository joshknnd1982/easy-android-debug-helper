"""The Device screen page: read what is on the device's screen, and use it, from the PC."""
import wx

from .. import device, rescue, screen
from ..adb import looks_failed
from ..screenreader import KNOWN_READERS
from . import widgets as w
from .base import BasePage

NOTHING = "The screen is not read yet"


class ScreenPage(BasePage):
    title = "Device screen"
    intro = "Read what is on the device's screen, on this PC, and tap, scroll and type from here. It also works when the device does not speak or its touch screen is broken."
    ABOUT = ("Press Read the screen. Everything on the screen comes into the list, in the order in which a screen reader on the device would read it. Go through it with the arrow keys. "
             "Enter taps the selected item. After each step the screen is read again.\n"
             "While the screen is read, Android itself pauses the screen reader on the device for a few seconds, and starts it again after that. This is normal. If it does not come back, press F9.\n"
             "To write into an edit box, select it in the list, write your text in the field Text to type, and press the button Type it. This replaces the text that was there. "
             "Android lets a PC type only the letters, digits and signs of an English keyboard.\n"
             "To unlock the device, write your PIN or password in the field for it and press Unlock. A pattern cannot be typed. The program types it once and does not keep it. "
             "After several wrong ones a device makes you wait.\n"
             "Some apps leave buttons without a name. Select Buttons without a name under Show, or press Save a report for the app's maker: that file has only those buttons, nothing else from your screen.\n"
             "What is on your screen is private. It is not written into the command output, the log or a problem report.")

    def build(self):
        self.screen, self.rows = screen.Screen(), []
        self.go = self.first = w.buttons(self, self.box, ("&Read the screen", self.read), ("&Wake the screen", self.wake))[0]
        self.kind = w.choice(self, self.box, "Show", [t for _k, t in screen.FILTERS])
        self.list = w.listbox(self, self.box, "On the screen", [NOTHING], 200, 3)
        self.about = w.reading_box(self, self.box, "The selected item", 70, 1)
        w.buttons(self, self.box, ("T&ap", self.tap), ("&Long press", self.hold), ("Scroll &down", lambda: self.scroll(True)), ("Scroll &up", lambda: self.scroll(False)),
                  ("&Back", lambda: self.press("KEYCODE_BACK", "Back")), ("Ho&me", lambda: self.press("KEYCODE_HOME", "Home")))
        self.text = w.text(self, self.box, "Text to type into the selected edit box")
        self.enter = w.check(self, self.box, "Press Enter after the text", False)
        w.buttons(self, self.box, ("T&ype it", self.write), ("&Copy the selected item", self.copy))
        self.key = w.choice(self, self.box, "Other keys", [t for _k, t in screen.KEYS])
        w.buttons(self, self.box, ("Press this &key", self.other))
        self.code = w.text(self, self.box, "PIN or password of the device", style=wx.TE_PASSWORD)
        w.buttons(self, self.box, ("U&nlock", self.unlock), ("Save a report for the app's maker...", self.report))
        w.reading_box(self, self.box, "How this works", 110, 1, self.ABOUT)
        self.kind.Bind(wx.EVT_CHOICE, lambda e: self.fill())
        self.list.Bind(wx.EVT_LISTBOX, lambda e: self.describe())

    def device_changed(self):
        self.screen = screen.Screen()
        self.code.SetValue("")
        self.fill()

    def refresh(self):
        if self.screen.items and self.main.device and self.main.device.ready:
            self.read()

    @property
    def current(self):
        i = self.list.GetSelection()
        return self.rows[i] if 0 <= i < len(self.rows) else None

    def fill(self):
        before = self.current
        self.rows = screen.show(self.screen.items, screen.FILTERS[self.kind.GetSelection()][0])
        lines = [i.line for i in self.rows]
        same = next((n for n, i in enumerate(self.rows) if before and (i.name, i.kind, i.box) == (before.name, before.kind, before.box)), 0)
        w.set_items(self.list, lines or [self.screen.problem or ("Nothing of this kind is on the screen" if self.screen.items else NOTHING)], same)
        self.describe()

    def describe(self):
        text = self.current.about if self.current else self.screen.problem or "Press Read the screen."
        if text != self.about.GetValue():
            self.about.SetValue(text)

    # ----- reading and doing ---------------------------------------------------------------------------------------

    def act(self, title, command="", failed=""):
        """Do something on the device, then read the screen again."""
        def work(job):
            job.result = None
            if command:
                r = job.private(command, f"{title} on the device's screen")
                if looks_failed(r.code, r.out):
                    return False, failed or "The device refused it. " + r.why_private
                if job.stop.wait(0.6):
                    return False, "Stopped."
            job.result = screen.parse(job.private(screen.READ, "read the device's screen").out)
            found = job.result
            if found.problem and not found.items:
                return False, found.problem
            return True, f"{len(found.items)} items, {app_name(found.app)}"

        def done(_ok):
            if job.result:
                before = [i.line for i in self.screen.items]
                self.screen = job.result
                self.fill()
                if command and before == [i.line for i in self.screen.items]:
                    self.main.say("Nothing on the screen has changed")
                if not command and self.rows:
                    self.list.SetFocus()
        if self.main.ready() and self.main.start_job(title, work, done):
            job = self.main.job

    def read(self):
        self.act("Reading the screen")

    def wake(self):
        self.act("Waking the screen", "input keyevent KEYCODE_WAKEUP; sleep 1")

    def chosen(self, edit=False):
        """The selected item, or None after saying what is missing."""
        item = self.current
        if not item:
            self.main.say("Read the screen first, then select something in the list")
        elif edit and not item.edits:
            self.main.tell("Select an edit box in the list first. To find one, choose Edit boxes under Show.")
        else:
            return item
        return None

    def tap(self):
        item = self.chosen()
        if item:
            self.act("Tap", screen.tap(item))

    def hold(self):
        item = self.chosen()
        if item:
            self.act("Long press", screen.hold(item))

    def scroll(self, forward):
        if not self.screen.items:
            self.main.say("Read the screen first")
            return
        self.act("Scroll down" if forward else "Scroll up", screen.scroll(self.screen, self.current, forward))

    def press(self, code, title):
        self.act(title, screen.key(code))

    def other(self):
        self.press(*screen.KEYS[self.key.GetSelection()])

    def write(self):
        item, text = self.chosen(edit=True), self.text.GetValue()
        if not item:
            return
        wrong = screen.can_type(text)
        if wrong:
            self.main.tell(f"Android cannot type these signs from a PC: {' '.join(wrong[:20])}\n\nIt takes only the letters, digits and signs of an English keyboard.")
            self.text.SetFocus()
        elif not text:
            self.main.say("There is no text to type")
            self.text.SetFocus()
        else:
            self.act("Type", screen.fill(item, text, self.enter.GetValue()))

    def unlock(self):
        code = self.code.GetValue()
        if screen.can_type(code):
            self.main.tell("Android can type only the letters, digits and signs of an English keyboard from a PC.")
        elif not code:
            self.main.say("Write the PIN or password first")
            self.code.SetFocus()
        elif self.main.ready():
            self.code.SetValue("")                       # it is used once and not kept
            self.act("Unlocking", screen.unlock(code), "The device refused it. What you can do: wake the screen first with the button Wake the screen, then try again. After several wrong codes the device makes you wait.")

    def on_enter(self, control):
        if control is self.list:
            self.tap()
        elif control is self.text:
            self.write()
        elif control is self.code:
            self.unlock()
        else:
            return False
        return True

    def on_run(self):
        self.read()

    def copy(self):
        item = self.chosen()
        if item:
            self.main.copy_text(item.value or item.name or item.line, "The text is copied")

    def report(self):
        """A file for the maker of the app, with the buttons that have no name."""
        shown, serial = self.screen, self.main.serial
        if not shown.items:
            self.main.say("Read the screen first")
        elif not any(i.nameless for i in shown.items):
            self.main.tell("Every button on this screen has a name. There is nothing to report.")
        elif self.main.ready():
            path = self.main.save_dialog("Save a report for the app's maker", f"buttons without a name in {shown.app}.txt", "Text files (*.txt)|*.txt")
            if path:
                info = self.main.info
                self.main.background(lambda: screen.origin(lambda c: self.main.adb.shell(c, serial), shown.app),
                                     lambda found: self.main.write_file(path, screen.report(shown, *(found or ("", "")), device.short(info) if info else "Android device")))


def app_name(package):
    return KNOWN_READERS.get(package) or rescue.ENGINE_NAMES.get(package) or package
