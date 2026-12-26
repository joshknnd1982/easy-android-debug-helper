"""A list view with columns. It is the standard Windows control, so screen readers know it: they read the first column,
then the others with their headings, and NVDA and JAWS can go through the columns one by one."""
import wx

from .widgets import labeled


class ListView(wx.ListCtrl):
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

    def text(self, index=None):
        """One row as it is read."""
        index = self.GetSelection() if index is None else index
        return ", ".join(x for x in self.rows[index] if x) if 0 <= index < len(self.rows) else ""


def list_view(parent, sizer, label, columns, height=190, proportion=1):
    return labeled(parent, sizer, label, lambda p: ListView(p, columns, height), proportion)
