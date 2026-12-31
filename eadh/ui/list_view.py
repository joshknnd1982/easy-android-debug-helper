"""A list view with columns. It is the standard Windows control, so screen readers know it: they read the first column,
then the others with their headings, and NVDA and JAWS can go through the columns one by one.

On Linux wx draws that control itself, and a screen reader hears no headings there. So Linux gets GTK's own list with columns,
which Linda and Orca know."""
import wx

from ..system import LINUX
from .widgets import labeled


class _Rows:
    """What both kinds have in common. rows holds the words of each row."""

    def text(self, index=None):
        """One row as it is read."""
        index = self.GetSelection() if index is None else index
        return ", ".join(x for x in self.rows[index] if x) if 0 <= index < len(self.rows) else ""


class WindowsListView(_Rows, wx.ListCtrl):
    def __init__(self, parent, columns, height=190):
        super().__init__(parent, style=wx.LC_REPORT | wx.LC_SINGLE_SEL, size=wx.Size(-1, parent.FromDIP(height)))
        for i, (heading, width) in enumerate(columns):
            self.InsertColumn(i, heading, width=parent.FromDIP(width))
        self.rows = []

    def set_rows(self, rows, select=0):
        """Show these rows. When only a few words changed, only those are written, so that a screen reader is not disturbed."""
        rows = [tuple(r) for r in rows]
        if rows == self.rows:
            return
        if len(rows) == len(self.rows) and all(a[0] == b[0] for a, b in zip(rows, self.rows)):
            for i, (new, old) in enumerate(zip(rows, self.rows)):
                for c, text in enumerate(new):
                    if text != old[c]:
                        self.SetItem(i, c, text)
            self.rows = rows
            return
        self.Freeze()
        self.DeleteAllItems()
        for i, row in enumerate(rows):
            self.InsertItem(i, row[0])
            for c, text in enumerate(row[1:], 1):
                self.SetItem(i, c, text)
        self.rows = rows
        self.Thaw()
        self.choose(select)

    def choose(self, index):
        if self.rows:
            index = max(0, min(index, len(self.rows) - 1))
            self.Select(index)
            self.Focus(index)

    def GetSelection(self):
        return self.GetFirstSelected()


if LINUX:
    import wx.dataview as dv

    from . import gtk

    class ListView(_Rows, dv.DataViewListCtrl):
        """The same for the pages: it tells them about a new selection with the event of a ListCtrl, also when the program made it."""

        def __init__(self, parent, columns, height=190):
            super().__init__(parent, style=dv.DV_SINGLE | dv.DV_ROW_LINES, size=wx.Size(-1, parent.FromDIP(height)))
            for heading, width in columns:
                self.AppendTextColumn(heading, width=parent.FromDIP(width), flags=dv.DATAVIEW_COL_RESIZABLE)
            self.rows, self.quiet = [], False
            gtk.first_cells(self)
            self.Bind(wx.EVT_IDLE, self.plain_headings)
            self.Bind(dv.EVT_DATAVIEW_SELECTION_CHANGED, lambda e: None if self.quiet else self.selected())

        def plain_headings(self, event):
            """wx makes buttons of the headings when the list comes up, and the Tab key would stop at them. They do nothing here."""
            event.Skip()
            buttons = [c for c in self.GetColumns() if c.IsSortable()]
            for column in buttons:
                column.SetSortable(False)
            if buttons:
                self.Unbind(wx.EVT_IDLE)

        def selected(self):
            event = wx.ListEvent(wx.wxEVT_LIST_ITEM_SELECTED, self.GetId())
            event.SetEventObject(self)
            event.SetIndex(self.GetSelection())
            self.GetEventHandler().ProcessEvent(event)

        def set_rows(self, rows, select=0):
            rows = [tuple(r) for r in rows]
            if rows == self.rows:
                return
            if len(rows) == len(self.rows) and all(a[0] == b[0] for a, b in zip(rows, self.rows)):
                for i, (new, old) in enumerate(zip(rows, self.rows)):
                    for c, text in enumerate(new):
                        if text != old[c]:
                            self.SetTextValue(text, i, c)
                    if new != old:
                        self.GetStore().RowChanged(i)       # wx only paints the new words; this also tells GTK, and so the screen reader
                self.rows = rows
                return
            self.quiet = True
            self.DeleteAllItems()
            for row in rows:
                self.AppendItem(list(row))
            self.rows, self.quiet = rows, False
            self.choose(select)

        def choose(self, index):
            if self.rows:
                index = max(0, min(index, len(self.rows) - 1))
                self.quiet = True
                gtk.put_cursor(self, index)
                self.SelectRow(index)
                self.quiet = False
                self.selected()

        def GetSelection(self):
            return self.GetSelectedRow()
else:
    ListView = WindowsListView


def list_view(parent, sizer, label, columns, height=190, proportion=1):
    return labeled(parent, sizer, label, lambda p: ListView(p, columns, height), proportion)
