"""The Check-up page: is the device ready for a blind person, and what can this PC put right."""
import wx

from .. import checkup, device, errors
from . import widgets as w
from .base import BasePage

NOTHING = "Not checked yet"


class CheckupPage(BasePage):
    title = "Check-up"
    intro = "Find out whether speech, sound and the screen reader on the device are in order, and put right what is not. Also takes your accessibility settings to another device."
    ABOUT = ("Press Check the device. The program looks at the speech engine, the screen reader, the volume key shortcut, volumes, Do Not Disturb, the battery saver, how long messages stay, and more. "
             "Problems come first in the list, then tips, then what is fine. The box after the list explains the selected line and says what the fix does.\n"
             "Enter fixes the selected line. Fix all problems leaves the tips alone, because they are a matter of taste.\n"
             "What is changed here can be taken back with Ctrl+Shift+Z, unless the fix says otherwise.\n"
             "For a new phone: save the accessibility settings of the old phone to a file, connect the new phone, and put the settings from the file on it. "
             "The file holds the speech engine, speed and pitch, which accessibility services are on, the volume key shortcut, text size and similar settings. "
             "Install the same screen reader and speech engine on the new phone first. What the screen reader stores itself, such as its gestures and labels, is not in the file. Many screen readers can save that in their own settings.")

    def build(self):
        self.found = []
        self.go = self.first = w.buttons(self, self.box, ("&Check the device", self.check))[0]
        self.list = w.listbox(self, self.box, "Results", [NOTHING], 200, 3)
        self.about = w.reading_box(self, self.box, "About the selected result", 100, 2)
        w.buttons(self, self.box, ("Fi&x the selected one", self.fix), ("Fix &all problems", self.fix_all), ("Save the &results...", self.save))
        w.buttons(self, self.box, ("Save my acc&essibility settings to a file...", self.save_settings), ("Put settings from a file on this &device...", self.load_settings))
        w.reading_box(self, self.box, "How this works", 100, 1, self.ABOUT)
        self.list.Bind(wx.EVT_LISTBOX, lambda e: self.describe())

    def device_changed(self):
        self.found = []
        self.fill()

    def refresh(self):
        if self.found and self.main.device and self.main.device.ready:
            self.check()

    @property
    def current(self):
        i = self.list.GetSelection()
        return self.found[i] if 0 <= i < len(self.found) else None

    def fill(self):
        w.set_items(self.list, [f.line for f in self.found] or [NOTHING], 0)
        self.describe()

    def describe(self):
        text = self.current.about if self.current else "Press Check the device."
        if text != self.about.GetValue():
            self.about.SetValue(text)

    def check(self, focus=True, say=None):
        """say: words about a fix that come before the result."""
        def work(job):
            job.result = checkup.run(job.sh, job.stop)
            if job.result is None:
                return False, errors.NO_ANSWER
            for f in job.result:
                job.report(f.line)
            return True, " ".join(x for x in (say, count(job.result)) if x)

        def done(_ok):
            if job.result is not None:
                self.found = job.result
                self.fill()
                if focus:
                    self.list.SetFocus()
        if self.main.ready() and self.main.start_job("Checking the device", work, done, say is None):
            job = self.main.job

    def repair(self, findings, title):
        def work(job):
            job.result = checkup.repair(job.sh, findings, job.report, job.stop)
            return job.result

        def done(_ok):
            self.check(False, job.result[1])
            if any(f.speech for f in findings):
                wx.CallLater(4000, self.ask_when_free)
        if self.main.ready() and self.main.start_job(title, work, done):
            job = self.main.job

    def ask_when_free(self):
        """The check after a fix may still run. The question whether the device speaks waits for its end."""
        if self and not self.main.closing:
            if self.main.job:
                wx.CallLater(1000, self.ask_when_free)
            else:
                self.main.ask_still_speaks()

    def fix(self):
        f = self.current
        if not f:
            self.main.say("Check the device first")
        elif not f.fix:
            self.main.say("There is nothing to fix here" if f.level == checkup.FINE else "This program cannot change it for you. " + f.text, True)
        elif self.main.ask(f"{f.title}.\n\n{f.fix_words}\n\nContinue?"):
            self.repair([f], "Fixing")

    def fix_all(self):
        chosen = [f for f in self.found if f.level == checkup.PROBLEM and f.fix]
        if not self.found:
            self.main.say("Check the device first")
        elif not chosen:
            self.main.say("There is no problem that this program can fix")
        elif self.main.ask("This will be done:\n\n" + "\n".join(f.fix_words for f in chosen) + "\n\nContinue?"):
            self.repair(chosen, "Fixing all problems")

    def save(self):
        if not self.found:
            self.main.say("Check the device first")
            return
        path = self.main.save_dialog("Save the results", "check-up.txt", "Text files (*.txt)|*.txt")
        if path:
            self.main.write_file(path, checkup.as_text(self.found, self.name()))

    def name(self):
        return device.short(self.main.info) if self.main.info else "Android device"

    # ----- settings in a file --------------------------------------------------------------------------------------

    def save_settings(self):
        if not self.main.ready():
            return
        path, serial, name = self.main.save_dialog("Save the accessibility settings", "accessibility settings.json", "Settings files (*.json)|*.json"), self.main.serial, self.name()
        if path:
            self.main.background(lambda: checkup.collect(lambda c: self.main.adb.shell(c, serial), name), lambda text: self.main.write_file(path, text) if text else self.main.tell("Nothing was saved. " + errors.NO_ANSWER))

    def open_dialog(self):
        with wx.FileDialog(self, "Choose the settings file", "", "", "Settings files (*.json)|*.json", wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as d:
            return d.GetPath() if d.ShowModal() == wx.ID_OK else ""

    def load_settings(self):
        if not self.main.ready():
            return
        path = self.open_dialog()
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                values = checkup.read_file(f.read(1_000_000))
        except (OSError, ValueError):
            self.main.tell("This is not a file with accessibility settings from this program, or it cannot be read. What you can do: choose the file that the button for saving the settings made.")
            return
        if not values:
            self.main.tell("There are no settings in this file.")
            return
        if not self.main.ask(f"{len(values)} settings from the file will be put on {self.name()}: speech, screen reader, text size, sound and others. "
                             "You can take them back with Ctrl+Shift+Z. Continue?"):
            return

        def work(job):
            ok, words, job.result = checkup.restore(job.sh, values, job.report, job.stop)
            return ok, words

        def done(_ok):
            if job.result:
                wx.CallLater(2500, self.ask_when_free)
        if self.main.start_job("Putting the settings on the device", work, done):
            job = self.main.job

    def on_enter(self, control):
        if control is self.list:
            self.fix()
        return control is self.list

    def on_run(self):
        self.check()


def count(found):
    problems, tips = (sum(f.level == level for f in found) for level in (checkup.PROBLEM, checkup.TIP))
    if not problems and not tips:
        return "Everything is fine."
    return f"{problems or 'No'} problem{'s' if problems != 1 else ''}, {tips or 'no'} tip{'s' if tips != 1 else ''}."
