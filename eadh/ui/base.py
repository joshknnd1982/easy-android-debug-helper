"""What every page has in common."""
import wx
import wx.lib.scrolledpanel as scrolled

from ..system import LINUX

if LINUX:
    from . import gtk


class BasePage(scrolled.ScrolledPanel):
    title = ""

    def __init__(self, parent, main):
        super().__init__(parent, style=wx.TAB_TRAVERSAL)
        self.main, self.built, self.first = main, False, None
        self.SetName(self.title)

    def open(self):
        """Create the controls the first time the page is shown."""
        if not self.built:
            self.built = True
            self.box = wx.BoxSizer(wx.VERTICAL)
            self.Freeze()
            self.build()
            self.SetSizer(self.box)
            self.SetupScrolling(scroll_x=False, scrollToTop=False)
            self.Layout()
            self.Thaw()
            if LINUX:
                gtk.thawed(self)
        self.shown()

    def build(self):
        raise NotImplementedError

    def shown(self):
        """The page came to the front."""

    def device_changed(self):
        """Another device was chosen, or it became ready."""

    def refresh(self):
        """F5."""

    def on_enter(self, control) -> bool:
        """Enter was pressed in a control that is not a button. True when the page used it."""
        return False

    def on_run(self):
        self.main.say("Nothing to run on this page")

    def on_explain(self):
        """Ctrl+E: speak the explanation of the selected item, without leaving it."""
        box = getattr(self, "about", None)
        text = box.GetValue() if isinstance(box, wx.TextCtrl) else ""
        self.main.say(text or self.intro_text(), True)

    def intro_text(self):
        return getattr(self, "intro", "") or self.title
