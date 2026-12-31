"""Which list with columns can a screen reader read? probe.py window: the window. probe.py orca|linda READER...: what is heard in it."""
import sys

import desk

if sys.argv[1] == "window":
    import wx
    import wx.dataview as dv
    sys.path.insert(0, desk.ROOT)
    from eadh.ui import gtk, list_view, widgets as w
    gtk.prepare()
    app = wx.App(redirect=False)
    d = wx.Dialog(None, title="Probe", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.DIALOG_NO_PARENT)
    box = wx.BoxSizer(wx.VERTICAL)
    ROWS = [("Camera", "Granted", "Take pictures"), ("Contacts", "Not granted", "Read names"), ("Microphone", "Granted", ""), ("Phone", "", "Make calls")]
    COLUMNS = [("Permission", 200), ("State", 120), ("What it is", 200)]
    w.text(d, box, "First field", "abc")
    old = w.labeled(d, box, "Old list", lambda p: list_view.WindowsListView(p, COLUMNS, 110))
    old.set_rows(ROWS)
    new = w.labeled(d, box, "New list", lambda p: list_view.ListView(p, COLUMNS, 110))
    new.set_rows(ROWS)
    simple = w.listbox(d, box, "Simple list", ["Alpha", "Beta", "Gamma", "Gamble"], 90)
    simple.SetSelection(1)
    ch = w.choice(d, box, "Choice", ["One", "Two", "Three"], 1)
    plain = wx.Choice(d, choices=["Red", "Blue"])
    r = w.reading_box(d, box, "Reading box", 60, 0, "Line one\nLine two\nLine three")
    c = w.check(d, box, "Check me")
    b = w.buttons(d, box, ("&Push me", lambda: print("pushed", flush=True)), ("Set list to Gamma", lambda: (simple.SetFocus(), simple.SetSelection(2))))
    d.Bind(wx.EVT_CHAR_HOOK, gtk.dialog_key)
    ch.Bind(wx.EVT_CHOICE, lambda e: print("choice", ch.GetSelection(), flush=True))
    simple.Bind(wx.EVT_LISTBOX, lambda e: print("listbox", simple.GetSelection(), flush=True))
    simple.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: print("dclick", flush=True))
    new.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: print("row", new.GetSelection(), flush=True))
    new.Bind(wx.EVT_KEY_DOWN, lambda e: (print("key", e.GetKeyCode(), flush=True), e.Skip()))
    d.SetSizer(box)
    d.SetClientSize((700, 850))
    d.Show()
    app.MainLoop()
else:
    import time
    folder = desk.fresh_folder("probe-" + sys.argv[1])
    desk.accessible()
    reader = desk.Reader(sys.argv[1], sys.argv[2:], folder)
    print("ready:", reader.ready(), desk.read(reader.printed)[-800:])
    p = desk.Program([sys.executable, __file__, "window"], folder)
    print("window:", p.wait_for_window("Probe"), p.printed())
    time.sleep(2)
    print("start:", reader.new())
    for step in ("shift+Tab Down Up t o o End Home space Down Return Escape shift+Tab Down Up End Home g g g - a - space shift+Tab Down Down Up End Home - p - m shift+Tab Down Up shift+Tab "
                 "Tab Tab Tab Tab Tab Tab Down Tab space alt+p Tab space Down").split():
        print(f"{step:7}", reader.after(lambda: desk.key(step) if step != "-" else time.sleep(1)), flush=True)
    import atspi
    app = atspi.program("easy-android-debug-helper")
    print(app.get_toolkit_name(), app.get_toolkit_version())
    for n in atspi.walk(app):
        print(atspi.role(n), "|", atspi.name(n), "|", n.get_name(), "|", atspi.labels(n), "|", "focusable" if atspi.has(n, atspi.S.FOCUSABLE) else "", "|", atspi.rows(n) if atspi.role(n) in ("tree table", "table", "tree") else "")
    sys.path.insert(0, desk.ROOT)
    from eadh import linux
    print("reader:", linux.reader(), linux.service())
    print("message:", reader.after(lambda: print(linux.speak("This is a message of the program.", False))))
    print("two:", reader.after(lambda: (linux.speak("A long message that goes on and on, so that something is there to be stopped, and on and on it goes.", False), time.sleep(0.2), linux.speak("The second one stops it.", True))))
    if sys.argv[1] == "orca":
        print(desk.read(reader.record)[-1500:])
    print("printed:", p.printed())
    print("log tail:", desk.read(reader.log)[-2500:])
