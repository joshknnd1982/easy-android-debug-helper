"""The Notifications page: what the device wants to tell, read on this PC."""
import wx

from .. import notices
from . import widgets as w
from .base import BasePage
from .screen_page import app_name

NOTHING = "Not read yet"


class NoticesPage(BasePage):
    title = "Notifications on the device"
    intro = "Read the device's notifications on this PC, and copy a code or a message."
    ABOUT = ("Press Read the notifications. The newest one is first. Those that stay until something ends, such as music or a download, are at the end.\n"
             "Enter copies the text of the selected notification, for example a login code, so that you can paste it into a window on this PC.\n"
             "A PC cannot remove one notification. The button Open them on the device opens them there, and the Device screen page can then read them and tap one.\n"
             "Notifications are private. They are not written into the command output, the log or a problem report, and this page forgets them when the device is disconnected.")

    def build(self):
        self.found = []
        self.go = self.first = w.buttons(self, self.box, ("&Read the notifications", self.read))[0]
        self.list = w.listbox(self, self.box, "Notifications", [NOTHING], 200, 3)
        self.about = w.reading_box(self, self.box, "The selected notification", 110, 2)
        w.buttons(self, self.box, ("&Copy the text", self.copy), ("Open them on the &device", self.open_there))
        w.reading_box(self, self.box, "How this works", 90, 1, self.ABOUT)
        self.list.Bind(wx.EVT_LISTBOX, lambda e: self.describe())

    def device_changed(self):
        self.found = []
        self.fill(NOTHING)

    def refresh(self):
        if self.found and self.main.device and self.main.device.ready:
            self.read()

    @property
    def current(self):
        i = self.list.GetSelection()
        return self.found[i] if 0 <= i < len(self.found) else None

    def fill(self, nothing="The device has no notifications"):
        w.set_items(self.list, [n.line(app_name) for n in self.found] or [nothing])
        self.describe()

    def describe(self):
        text = self.current.about(app_name) if self.current else "Press Read the notifications."
        if text != self.about.GetValue():
            self.about.SetValue(text)

    def read(self):
        def work(job):
            r = job.private(notices.READ, "read the device's notifications")
            job.result = None if r.code or "Permission Denial" in r.out[:500] or "otification" not in r.out else notices.parse(r.out)
            if job.result is None:
                return False, "The device did not give its notifications. " + r.why_private
            n = len(job.result)
            return True, f"{n} notification{'s' if n != 1 else ''}" if n else "The device has no notifications"

        def done(_ok):
            if job.result is not None:
                self.found = job.result
                self.fill()
                self.list.SetFocus()
        if self.main.ready() and self.main.start_job("Reading the notifications", work, done):
            job = self.main.job

    def copy(self):
        n = self.current
        if n:
            self.main.copy_text(n.more or n.text or n.title, "The text is copied")
        else:
            self.main.say("Read the notifications first")

    def open_there(self):
        if self.main.ready():
            self.main.run_steps("Open the notifications on the device", [("shell", ["input keyevent KEYCODE_WAKEUP; cmd statusbar expand-notifications"])])

    def on_enter(self, control):
        if control is self.list:
            self.copy()
        return control is self.list

    def on_run(self):
        self.read()
