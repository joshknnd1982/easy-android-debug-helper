"""Only on Linux: what wxPython's windows there leave out, so that they are for a screen reader and the keyboard what they are on Windows.

- Every control gets its label as its accessible name. Windows takes the text before a control as its name; GTK does not.
- A list keeps GTK's own cursor on the selected entry, so that the arrow keys go on from there and the screen reader hears it.
- Letters find an entry in a list or a choice.
- A mistake of GTK that ends the program is kept away from long texts.
- Enter in a list reaches the program.
- Enter in a choice or a check box presses the default button of a dialog, and a window starts in the control it was told to.
- Messages and questions are read with their text, and Y and N answer them.
- Orca starts in the first column of a list.

wxPython has no calls for some of this, so GTK itself is asked. wxPython has loaded it already.
"""
import ctypes
import time

import wx

from .. import APP_NAME, linux, log

AROUND = {"filler", "scroll pane", "panel"}                 # boxes that wx puts around a control ...
BESIDE = {"scroll bar", "label", "separator"}               # ... and what else is inside them
POLITE, AT_ONCE = 1, 2                                      # how a notification wants to be spoken
PROGRAM = "easy-android-debug-helper"


class _List(ctypes.Structure):
    pass


_List._fields_ = [("data", ctypes.c_void_p), ("next", ctypes.POINTER(_List)), ("prev", ctypes.POINTER(_List))]
_HowMany, _Which = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p), ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)


class _Selection(ctypes.Structure):
    """AtkSelectionIface: what a list answers when a screen reader asks what is selected in it."""
    _fields_ = [("types", ctypes.c_size_t * 2), ("add", ctypes.c_void_p), ("clear", ctypes.c_void_p), ("which", _Which), ("how_many", _HowMany)]


class _Gtk:
    def __init__(self):
        pointer, number, text, size = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_size_t
        library = {n: ctypes.CDLL(f"lib{n}.so.0") for n in ("gtk-3", "gdk-3", "atk-1.0", "gobject-2.0", "glib-2.0")}
        for source, name, result, arguments in (
                ("gtk-3", "gtk_widget_get_accessible", pointer, (pointer,)),
                ("gtk-3", "gtk_container_get_type", size, ()),
                ("gtk-3", "gtk_container_get_children", ctypes.POINTER(_List), (pointer,)),
                ("gtk-3", "gtk_label_get_type", size, ()),
                ("gtk-3", "gtk_label_set_mnemonic_widget", None, (pointer, pointer)),
                ("gtk-3", "gtk_window_get_focus", pointer, (pointer,)),
                ("gtk-3", "gtk_widget_is_ancestor", number, (pointer, pointer)),
                ("gtk-3", "gtk_text_view_get_buffer", pointer, (pointer,)),
                ("gtk-3", "gtk_text_buffer_get_start_iter", None, (pointer, pointer)),
                ("gtk-3", "gtk_text_view_get_iter_location", None, (pointer, pointer, pointer)),
                ("gtk-3", "gtk_text_view_get_indent", number, (pointer,)),
                ("gtk-3", "gtk_text_view_set_indent", None, (pointer, number)),
                ("gtk-3", "gtk_tree_path_new_from_string", pointer, (text,)),
                ("gtk-3", "gtk_tree_path_free", None, (pointer,)),
                ("gtk-3", "gtk_get_current_event", pointer, ()),
                ("gtk-3", "gtk_get_current_event_state", number, (pointer,)),
                ("gdk-3", "gdk_event_free", None, (pointer,)),
                ("gtk-3", "gtk_tree_view_set_cursor", None, (pointer, pointer, pointer, number)),
                ("atk-1.0", "atk_object_get_type", size, ()),
                ("atk-1.0", "atk_selection_get_type", size, ()),
                ("atk-1.0", "atk_table_get_n_columns", number, (pointer,)),
                ("atk-1.0", "atk_object_get_role", number, (pointer,)),
                ("atk-1.0", "atk_role_get_name", text, (number,)),
                ("atk-1.0", "atk_object_set_name", None, (pointer, text)),
                ("atk-1.0", "atk_object_add_relationship", number, (pointer, number, pointer)),
                ("atk-1.0", "atk_relation_type_for_name", number, (text,)),
                ("gobject-2.0", "g_type_check_instance_is_a", number, (pointer, size)),
                ("gobject-2.0", "g_type_interface_peek", pointer, (pointer, size)),
                ("gobject-2.0", "g_signal_lookup", ctypes.c_uint, (text, size)),
                ("gobject-2.0", "g_signal_emit_by_name", None, (pointer, text, text, number)),
                ("glib-2.0", "g_set_prgname", None, (text,)),
                ("glib-2.0", "g_set_application_name", None, (text,)),
                ("glib-2.0", "g_list_free", None, (pointer,))):
            function = getattr(library[source], name)
            function.restype, function.argtypes = result, arguments
            setattr(self, name, function)
        self.labelled_by, self.label_for = (self.atk_relation_type_for_name(n) for n in (b"labelled-by", b"label-for"))

    def role(self, widget) -> str:
        return (self.atk_role_get_name(self.atk_object_get_role(self.gtk_widget_get_accessible(widget))) or b"").decode()

    def children(self, widget) -> list:
        if not self.g_type_check_instance_is_a(widget, self.gtk_container_get_type()):
            return []
        first = node = self.gtk_container_get_children(widget)
        out = []
        while node:
            out.append(node.contents.data)
            node = node.contents.next
        self.g_list_free(first)
        return out

    def inside(self, widget):
        """The control itself, inside the boxes that wx puts around a list or a long text."""
        for _depth in range(4):
            inner = [c for c in self.children(widget) if self.role(c) not in BESIDE] if self.role(widget) in AROUND else []
            if not inner:
                break
            widget = inner[0]
        return widget


_gtk = None


def gtk():
    global _gtk
    if _gtk is None:
        _gtk = _Gtk()
    return _gtk


def widget(window) -> int:
    return int(window.GetGtkWidget())


def prepare() -> None:
    """Before the first window: the name of the program for the window manager and for screen readers."""
    try:
        gtk().g_set_prgname(PROGRAM.encode())
        gtk().g_set_application_name(APP_NAME.encode())
        wx.MessageBox = message_box
    except (OSError, AttributeError):
        log.error("GTK could not be asked")


def name(control, text: str, label=None) -> None:
    """Give a control its name, and tell the screen reader which text on the screen is its label."""
    g, inner = gtk(), None
    inner = g.inside(widget(control))
    accessible = g.gtk_widget_get_accessible(inner)
    if not isinstance(control, wx.Choice):                  # the name of a choice is the chosen entry; there the label counts
        g.atk_object_set_name(accessible, text.encode())
    if label and g.g_type_check_instance_is_a(widget(label), g.gtk_label_get_type()):
        words = g.gtk_widget_get_accessible(widget(label))
        g.atk_object_add_relationship(accessible, g.labelled_by, words)
        g.atk_object_add_relationship(words, g.label_for, accessible)
        g.gtk_label_set_mnemonic_widget(widget(label), inner)


def notify(window: int, text: str, interrupt: bool) -> bool:
    """For a screen reader that offers no service of its own: an accessibility notification from the window."""
    g = gtk()
    accessible = g.gtk_widget_get_accessible(window) if window else None
    if not accessible or not g.g_signal_lookup(b"notification", g.atk_object_get_type()):
        return False
    g.g_signal_emit_by_name(accessible, b"notification", text.encode(), AT_ONCE if interrupt else POLITE)
    return True


def focused(window):
    """The control with the focus, as GTK knows it. What wx remembers can be an older one, for example after the list of a choice was open."""
    g, top, found = gtk(), wx.GetTopLevelParent(window), window.FindFocus()
    inner = g.gtk_window_get_focus(widget(top))
    if not inner:
        return found

    def holds(control):
        return widget(control) == inner or g.gtk_widget_is_ancestor(inner, widget(control))
    if found and not found.GetChildren() and holds(found):
        return found
    found, waiting = None, list(top.GetChildren())
    while waiting:
        child = waiting.pop()
        if not child.IsTopLevel() and holds(child):
            found, waiting = child, list(child.GetChildren())
    return found


class TextCtrl(wx.TextCtrl):
    """GTK remembers the line that it measured last, and still does so when that line is gone before it was drawn. The next move of the cursor
    then ends the whole program. A line goes away with a new text, and also when wx freezes a text, because wx puts an empty one in its
    place meanwhile. So GTK is made to forget the line before and after that."""

    def forget(self):
        if self.IsMultiLine():
            g = gtk()
            view, start, place = g.inside(widget(self)), ctypes.create_string_buffer(256), (ctypes.c_int * 4)()
            g.gtk_text_buffer_get_start_iter(g.gtk_text_view_get_buffer(view), start)
            g.gtk_text_view_get_iter_location(view, start, place)       # now it remembers the first line of the present text ...
            indent = g.gtk_text_view_get_indent(view)                   # ... and a changed indent makes it forget all lines of that
            g.gtk_text_view_set_indent(view, indent + 1)
            g.gtk_text_view_set_indent(view, indent)

    def SetValue(self, text):
        self.forget()
        super().SetValue(text)

    def Freeze(self):
        self.forget()
        super().Freeze()

    def Thaw(self):
        super().Thaw()
        self.forget()


def thawed(page):
    """A page was frozen while its controls were made."""
    for control in page.GetChildren():
        if isinstance(control, TextCtrl):
            control.forget()


def put_cursor(control, index):
    """GTK's cursor in a list. The arrow keys start from it, and the screen reader follows it."""
    g = gtk()
    path = g.gtk_tree_path_new_from_string(str(index).encode())
    g.gtk_tree_view_set_cursor(g.inside(widget(control)), path, None, 0)
    g.gtk_tree_path_free(path)


_answers = []                                               # GTK keeps calling these, so they must live on


def first_cells(control) -> None:
    """GTK tells every cell of the selected row as selected, and Orca begins with any one of them when the Tab key comes to the list. So
    a list with columns tells the first cell of the row, and Orca begins with the name and not with the state. This counts for all lists."""
    g = gtk()
    accessible = g.gtk_widget_get_accessible(g.inside(widget(control)))
    ways = g.g_type_interface_peek(ctypes.c_void_p.from_address(accessible).value, g.atk_selection_get_type())
    if _answers or not ways:
        return
    ways = _Selection.from_address(ways)
    cells, cell = _HowMany(ctypes.cast(ways.how_many, ctypes.c_void_p).value), _Which(ctypes.cast(ways.which, ctypes.c_void_p).value)
    _answers.extend((_HowMany(lambda it: cells(it) // max(1, g.atk_table_get_n_columns(it))), _Which(lambda it, n: cell(it, n * g.atk_table_get_n_columns(it)))))
    ways.how_many, ways.which = _answers


KEY_PRESS, SHIFT_CTRL_ALT = 8, 0x1 | 0x4 | 0x8            # GDK's numbers


class ListBox(wx.ListBox):
    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.Bind(wx.EVT_LISTBOX_DCLICK, self.enter)        # a page that wants the double click binds it later, and then gets it instead

    def enter(self, event):
        """wx makes a double click of the Enter key in a list and tells no window about the key. So the window gets the key from here."""
        g, state = gtk(), ctypes.c_uint(0)
        now = g.gtk_get_current_event()
        if not now:
            return
        kind = ctypes.c_int.from_address(now).value
        g.gdk_event_free(now)
        g.gtk_get_current_event_state(ctypes.byref(state))
        if kind == KEY_PRESS and not state.value & SHIFT_CTRL_ALT:
            key = wx.KeyEvent(wx.wxEVT_CHAR_HOOK)
            key.SetKeyCode(wx.WXK_RETURN)
            key.SetEventObject(self)
            self.GetEventHandler().ProcessEvent(key)

    def SetSelection(self, index):
        """wx only marks the entry and leaves the cursor where it was."""
        if 0 <= index < self.GetCount():
            with wx.EventBlocker(self, wx.wxEVT_LISTBOX):
                put_cursor(self, index)
        super().SetSelection(index)


# ----- letters in lists --------------------------------------------------------------------------------------------

PAUSE = 1.0
_typed = {"text": "", "when": 0.0, "where": None}


def _go_on(control, index):
    """Select, and tell the program about it, as if an arrow key had done it."""
    if not isinstance(control, (wx.ListBox, wx.Choice)):
        control.choose(index)                               # a ListView tells it by itself
        return
    control.SetSelection(index)
    event = wx.CommandEvent(wx.wxEVT_CHOICE if isinstance(control, wx.Choice) else wx.wxEVT_LISTBOX, control.GetId())
    event.SetEventObject(control)
    event.SetInt(index)
    event.SetString(control.GetString(index))
    control.GetEventHandler().ProcessEvent(event)


def typed(event, control) -> bool:
    """A letter in a list goes to the next entry that starts with it; more letters soon after make a longer beginning. True when the key is used."""
    from .list_view import ListView
    kinds = isinstance(control, wx.ListBox), isinstance(control, wx.Choice), isinstance(control, ListView)
    if not any(kinds) or event.ControlDown() or event.AltDown() or event.MetaDown():
        return False
    code = event.GetUnicodeKey()
    letter = chr(code).casefold() if code and code > 32 and code != wx.WXK_DELETE else " " if event.GetKeyCode() == wx.WXK_SPACE else ""
    going_on = _typed["where"] == id(control) and time.monotonic() - _typed["when"] < PAUSE and _typed["text"]
    if letter == " " and not (going_on and not kinds[2]):
        return kinds[0]                                     # GTK takes Space in a list for Enter, which would run a command. Windows does nothing.
    if not letter:
        return False
    text = _typed["text"] + letter if going_on else letter
    _typed.update(text=text, when=time.monotonic(), where=id(control))
    entries = [r[0] for r in control.rows] if kinds[2] else control.GetStrings()
    if not entries:
        return True
    start, same = max(0, control.GetSelection()), len(set(text)) == 1
    order = [(start + n) % len(entries) for n in range(1 if same else 0, len(entries) + 1)]
    for beginning in dict.fromkeys([text, text[0]] if same else [text]):
        found = next((i for i in order if entries[i].casefold().startswith(beginning)), None)
        if found is not None:
            if found != control.GetSelection():
                _go_on(control, found)
            break
    return True


# ----- dialogs -----------------------------------------------------------------------------------------------------

def start_with(window, focus) -> None:
    """GTK may give the focus to something else when a window comes up, for example to the default button. focus() puts it where the window wants it."""
    def put():
        if window and not window.IsBeingDeleted():
            focus()

    def active(event):
        event.Skip()
        if event.GetActive():
            window.Unbind(wx.EVT_ACTIVATE, handler=active)
            wx.CallAfter(put)
    if window.IsActive():
        wx.CallAfter(put)
    else:
        window.Bind(wx.EVT_ACTIVATE, active)


ANSWERS = [(wx.YES, wx.ID_YES, "&Yes"), (wx.NO, wx.ID_NO, "&No"), (wx.OK, wx.ID_OK, "OK"), (wx.CANCEL, wx.ID_CANCEL, "Cancel")]


def message_box(text, title, style=wx.OK, parent=None) -> int:
    """In place of wx.MessageBox. As on Windows, Y and N answer a question, and Escape is Cancel, OK, or No. Linda reads the text of such a
    window. Orca reads only its title and its button, so it gets the text as a message, after it has read those."""
    from .widgets import Timer
    window = wx.Dialog(parent, title=title)
    outer, row = wx.BoxSizer(wx.VERTICAL), wx.BoxSizer(wx.HORIZONTAL)
    words = wx.StaticText(window, label=text.replace("&", "&&"))
    words.Wrap(window.FromDIP(560))
    outer.Add(words, 1, wx.EXPAND | wx.ALL, 16)
    buttons = {}
    for answer, number, label in ANSWERS:
        if style & answer:
            buttons[answer] = wx.Button(window, number, label)
            buttons[answer].Bind(wx.EVT_BUTTON, lambda e, a=answer: window.EndModal(a))
            row.Add(buttons[answer], 0, wx.LEFT, 8)
    outer.Add(row, 0, wx.ALIGN_RIGHT | wx.ALL, 12)
    window.SetSizerAndFit(outer)
    window.CentreOnParent()
    way_out = next(a for a in (wx.CANCEL, wx.OK, wx.NO) if a in buttons)
    window.SetEscapeId(next(n for a, n, _l in ANSWERS if a == way_out))
    start = buttons[wx.NO] if style & wx.NO_DEFAULT and wx.NO in buttons else next(iter(buttons.values()))
    start.SetDefault()
    reads = Timer(window, lambda: linux.reader() == "orca" and linux.speak(text, False))
    start_with(window, lambda: (start.SetFocus(), reads.StartOnce(700)))

    def key(event):
        answer = {ord("Y"): wx.YES, ord("N"): wx.NO}.get(event.GetKeyCode())
        if answer in buttons and not event.HasAnyModifiers():
            window.EndModal(answer)
        else:
            event.Skip()
    window.Bind(wx.EVT_CHAR_HOOK, key)
    answer = window.ShowModal()
    window.Destroy()
    return {wx.ID_CANCEL: way_out}.get(answer, answer)


def dialog_key(event) -> None:
    """Letters in lists, and Enter for the default button, as in every dialog of Windows."""
    dialog = event.GetEventObject()
    dialog = wx.GetTopLevelParent(dialog) if isinstance(dialog, wx.Window) else None
    control = focused(dialog) if dialog else None
    if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and not event.HasAnyModifiers() and isinstance(control, (wx.Choice, wx.CheckBox)):
        button = dialog.GetDefaultItem() or dialog.FindWindow(dialog.GetAffirmativeId())
        if isinstance(button, wx.Button) and button.IsEnabled():
            press = wx.CommandEvent(wx.wxEVT_BUTTON, button.GetId())
            press.SetEventObject(button)
            button.GetEventHandler().ProcessEvent(press)
            return
    if not typed(event, control):
        event.Skip()
