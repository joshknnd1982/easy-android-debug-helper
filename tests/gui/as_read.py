"""What a screen reader gets from a control, and real key presses for it. On Windows that is MSAA and the message queue; on Linux
it is ATK, the accessibility interface of GTK, and the X server. Both give the same answers, so the tests are the same."""
import ctypes
import subprocess

import wx

from eadh.system import LINUX

LIST_ITEM, SELECTED, PROTECTED = 34, 0x2, 0x20000000        # MSAA's numbers
TAB, DOWN = 0x09, 0x28                                      # Windows' numbers for keys

if LINUX:
    from eadh.ui import gtk

    NAMES = {TAB: "Tab", DOWN: "Down"}

    class _Pointers(ctypes.Structure):
        _fields_ = [("items", ctypes.POINTER(ctypes.c_void_p)), ("count", ctypes.c_uint)]

    def _atk(name, result, *arguments):
        function = getattr(ctypes.CDLL("libatk-1.0.so.0"), name)
        function.restype, function.argtypes = result, arguments
        return function

    _p, _i, _s = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
    _name, _role = _atk("atk_object_get_name", _s, _p), _atk("atk_object_get_role", _i, _p)
    _relations, _relation = _atk("atk_object_ref_relation_set", _p, _p), _atk("atk_relation_set_get_relation_by_type", _p, _p, _i)
    _targets = _atk("atk_relation_get_target", ctypes.POINTER(_Pointers), _p)
    _states, _has, _state = _atk("atk_object_ref_state_set", _p, _p), _atk("atk_state_set_contains_state", _i, _p, _i), _atk("atk_state_type_for_name", _i, _s)
    _cell, _header = _atk("atk_table_ref_at", _p, _p, _i, _i), _atk("atk_table_get_column_header", _p, _p, _i)

    def _object(control):
        g = gtk.gtk()
        return g.gtk_widget_get_accessible(g.inside(gtk.widget(control)))

    def _role_name(accessible):
        return gtk.gtk().atk_role_get_name(_role(accessible)).decode()

    def acc(control):
        """(name, role, states) as a screen reader gets them. A choice is named by the label that belongs to it, as Orca and Linda do it."""
        accessible, name = _object(control), ""
        relation = _relation(_relations(accessible), gtk.gtk().labelled_by)
        if relation:
            targets = _targets(relation).contents
            name = " ".join((_name(targets.items[i]) or b"").decode() for i in range(targets.count))
        own = (_name(accessible) or b"").decode()
        if name and not isinstance(control, wx.Choice):
            assert own == name, f"the label says {name!r}, the name is {own!r}"
        role = _role_name(accessible)
        return name or own, role, PROTECTED if role == "password text" else 0

    def row_text(view, index):
        """One row as a screen reader gets it from the list: the first column, then the others with their headings."""
        table, cells = _object(view), []
        for column in range(view.GetColumnCount()):
            cell = _cell(table, index, column)
            cells.append(((_name(_header(table, column)) or b"").decode(), (_name(cell) or b"").decode()))
            if column == 0:
                selected = _has(_states(cell), _state(b"selected"))
                role = _role_name(cell)
        assert role == "table cell", role
        return cells[0][1], LIST_ITEM, SELECTED if selected else 0, "; ".join(f"{h}: {t}" for h, t in cells[1:] if t)

    def focus(window):
        """The control with the focus."""
        return gtk.focused(window)

    def send_key(control, code):
        subprocess.run(["xdotool", "key", NAMES[code]], check=True)

    def send_letter(control, letter):
        subprocess.run(["xdotool", "key", letter], check=True)
else:
    import comtypes
    from comtypes.automation import VARIANT

    comtypes.CoInitialize()
    from comtypes.client import GetModule

    GetModule("oleacc.dll")
    from comtypes.gen.Accessibility import IAccessible

    def _pointer(control):
        pointer = ctypes.POINTER(IAccessible)()
        ctypes.oledll.oleacc.AccessibleObjectFromWindow(ctypes.c_void_p(control.GetHandle()), 0xFFFFFFFC, ctypes.byref(IAccessible._iid_), ctypes.byref(pointer))
        return pointer

    def acc(control):
        """(name, role, states) as a screen reader gets them."""
        pointer, me = _pointer(control), VARIANT(0)
        return (pointer.accName(me) or "", pointer.accRole(me), pointer.accState(me))

    def row_text(view, index):
        """One row as a screen reader gets it from the list view."""
        pointer, child = _pointer(view), VARIANT(index + 1)
        return pointer.accName(child) or "", pointer.accRole(child), pointer.accState(child), pointer.accDescription(child) or ""

    def focus(window):
        """The control with the focus."""
        return window.FindFocus()

    def send_key(control, code):
        """The message that Windows sends when a key is pressed."""
        ctypes.windll.user32.PostMessageW(ctypes.c_void_p(control.GetHandle()), 0x100, code, 1)

    def send_letter(control, letter):
        ctypes.windll.user32.PostMessageW(ctypes.c_void_p(control.GetHandle()), 0x102, ord(letter), 1)
