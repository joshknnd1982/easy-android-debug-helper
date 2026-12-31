"""Labeled controls and small dialogs. A label is always created directly before its control: that is how screen
readers find the name of a control on Windows, and creation order is also the tab order. On Linux gtk.py gives the name."""
import ctypes
from ctypes import wintypes

import wx

from ..system import LINUX

if LINUX:
    from . import gtk
ListBox, TextCtrl = (gtk.ListBox, gtk.TextCtrl) if LINUX else (wx.ListBox, wx.TextCtrl)

GAP, WM_SIZE = 6, 5


def labeled(parent, sizer, text, make, proportion=0):
    """Create a label and, directly after it, the control made by make(parent)."""
    label = wx.StaticText(parent)
    label.SetLabelText(text + ":")
    control = make(parent)
    control.SetName(text)
    control.caption = label
    if LINUX:
        gtk.name(control, text + ":", label)
    sizer.Add(label, 0, wx.LEFT | wx.RIGHT | wx.TOP, GAP)
    sizer.Add(control, proportion, wx.EXPAND | wx.LEFT | wx.RIGHT, GAP)
    return control


def text(parent, sizer, label, value="", style=0):
    return labeled(parent, sizer, label, lambda p: TextCtrl(p, value=value, style=style))


def reading_box(parent, sizer, label, height=70, proportion=0, value=""):
    """Text to read: it can be reached with Tab and read with the arrow keys."""
    box = labeled(parent, sizer, label, lambda p: TextCtrl(p, value=value, style=wx.TE_MULTILINE | wx.TE_READONLY,
                                                           size=wx.Size(-1, parent.FromDIP(height))), proportion)
    box.Bind(wx.EVT_SET_FOCUS, lambda e: (e.Skip(), wx.CallAfter(_no_selection, box)))
    return box


class Timer(wx.Timer):
    """Calls action, until its window is gone. A plain wx.Timer(window) that is still waiting when its window closes
    sends its event to memory that is no longer a window, and that ends the whole program."""
    def __init__(self, window, action):
        super().__init__()
        self.window, self.action = window, action

    def Notify(self):
        if self.window:                     # false as soon as wx has destroyed the window
            self.action()
        else:
            self.Stop()


def _no_selection(box):
    if box and box.GetSelection()[0] != box.GetSelection()[1]:
        box.SetInsertionPoint(0)


def choice(parent, sizer, label, items, selected=0):
    control = labeled(parent, sizer, label, lambda p: wx.Choice(p, choices=items))
    if items:
        control.SetSelection(selected)
    return control


def listbox(parent, sizer, label, items=(), height=150, proportion=1):
    return labeled(parent, sizer, label, lambda p: ListBox(p, choices=list(items), style=wx.LB_SINGLE | wx.LB_NEEDED_SB,
                                                          size=wx.Size(-1, parent.FromDIP(height))), proportion)


def buttons(parent, sizer, *pairs):
    """One row of buttons. pairs are (label, action)."""
    row, made = wx.WrapSizer(wx.HORIZONTAL), []
    for label, action in pairs:
        b = wx.Button(parent, label=label)
        b.Bind(wx.EVT_BUTTON, lambda e, a=action: a())
        row.Add(b, 0, wx.ALL, GAP // 2)
        made.append(b)
    sizer.Add(row, 0, wx.LEFT | wx.RIGHT, GAP // 2)
    return made


def check(parent, sizer, label, value=False):
    box = wx.CheckBox(parent, label=label)
    box.SetValue(value)
    sizer.Add(box, 0, wx.LEFT | wx.RIGHT | wx.TOP, GAP)
    return box


def set_items(box, items, select=0):
    """Fill a list only when something changed, so a screen reader is not disturbed."""
    if list(box.GetStrings()) != list(items):
        box.Freeze()
        box.Set(list(items))
        box.Thaw()
        if items:
            box.SetSelection(max(0, min(select, len(items) - 1)))


def arrange_once(book):
    """Each page that is added to a notebook with rows of tabs leaves a message to arrange all pages again. With this many pages
    that takes more than a second when the program starts. Only the last of these messages is needed."""
    if LINUX:
        return
    message, last, user32 = wintypes.MSG(), None, ctypes.windll.user32
    handle = ctypes.c_void_p(book.GetHandle())
    while user32.PeekMessageW(ctypes.byref(message), handle, WM_SIZE, WM_SIZE, 1):
        last = message.wParam, message.lParam
    if last:
        user32.PostMessageW(handle, WM_SIZE, ctypes.c_size_t(last[0]), ctypes.c_ssize_t(last[1]))


def focused(window):
    """The control with the focus, or None."""
    return gtk.focused(window) if LINUX else window.FindFocus()


def typed(event, control) -> bool:
    """A letter that finds an entry in a list. Windows does that by itself."""
    return LINUX and gtk.typed(event, control)


def name_ending(path: str, ending: str) -> str:
    """Windows adds the ending of the chosen kind of file to a name without one. GTK does not."""
    return path + ending if LINUX and path and "." not in path.replace("\\", "/").rsplit("/", 1)[-1] else path


class Dialog(wx.Dialog):
    """A resizable dialog with an own sizer in self.box and standard buttons at the end."""

    def __init__(self, parent, title, size=(620, 480)):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.box = wx.BoxSizer(wx.VERTICAL)
        self.size = size
        if LINUX:
            gtk.is_dialog(self)
            self.Bind(wx.EVT_CHAR_HOOK, gtk.dialog_key)

    def finish(self, flags=wx.OK | wx.CANCEL, first=None):
        row = self.CreateStdDialogButtonSizer(flags)
        self.box.Add(row, 0, wx.EXPAND | wx.ALL, GAP)
        self.SetSizer(self.box)
        self.SetClientSize(self.FromDIP(wx.Size(*self.size)))
        self.CentreOnParent()
        if first:
            self.start_in(first)

    def start_in(self, control):
        """Where the focus is when the window opens."""
        control.SetFocus()
        if LINUX:
            gtk.start_with(self, control.SetFocus)


class Picker(Dialog):
    """Choose one item from a long list. Typing in the search field makes the list shorter."""

    def __init__(self, parent, title, items, say, list_label="Results", start="", extra=None):
        super().__init__(parent, title)
        self.items, self.say, self.shown = items, say, []
        self.query = text(self, self.box, "Search")
        self.list = listbox(self, self.box, list_label)
        if extra:
            self.extra = check(self, self.box, extra[0], extra[1])
            self.extra.Bind(wx.EVT_CHECKBOX, lambda e: extra[2](self, self.extra.GetValue()))
        self.finish()
        self.query.Bind(wx.EVT_TEXT, lambda e: self.fill(True))
        self.query.Bind(wx.EVT_KEY_DOWN, self.on_key)
        self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.EndModal(wx.ID_OK))
        self.timer = Timer(self, lambda: self.say(f"{len(self.shown)} found" if self.shown else "nothing found"))
        self.Bind(wx.EVT_BUTTON, self.on_ok, id=wx.ID_OK)
        self.fill(False)
        values = [v for v, _t in self.shown]
        if start in values:
            self.list.SetSelection(values.index(start))
        self.start_in(self.list if start in values else self.query)

    def fill(self, announce):
        words = self.query.GetValue().lower().split()
        self.shown = [(v, t) for v, t in self.items if all(w in t.lower() or w in str(v).lower() for w in words)]
        set_items(self.list, [t for _v, t in self.shown])
        if announce:
            self.timer.StartOnce(600)

    def replace(self, items):
        self.items = items
        self.fill(True)

    def on_key(self, event):
        if event.GetKeyCode() in (wx.WXK_DOWN, wx.WXK_UP) and self.shown:
            self.list.SetFocus()
        else:
            event.Skip()

    def on_ok(self, event):
        if self.value is None:
            self.say("Nothing is selected")
        else:
            event.Skip()

    @property
    def value(self):
        i = self.list.GetSelection()
        return self.shown[i][0] if 0 <= i < len(self.shown) else None


def pick(parent, title, items, say, **more):
    """Returns the chosen value or None."""
    with Picker(parent, title, items, say, **more) as d:
        return d.value if d.ShowModal() == wx.ID_OK else None


class Reader(Dialog):
    """A window with text to read."""

    def __init__(self, parent, title, value):
        super().__init__(parent, title, (720, 560))
        box = reading_box(self, self.box, title, 400, 1, value)
        self.finish(wx.OK, box)
        box.SetInsertionPoint(0)
        self.SetEscapeId(wx.ID_OK)
