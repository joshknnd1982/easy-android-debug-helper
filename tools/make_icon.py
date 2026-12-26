"""Draw the program's icon: a phone that speaks. python tools/make_icon.py"""
import io
import pathlib
import struct

import wx

TARGET = pathlib.Path(__file__).resolve().parent.parent / "eadh" / "assets" / "app.ico"


def picture(size):
    big = 512                                      # drawn large, then made smaller, for smooth edges
    image = wx.Image(big, big)
    image.InitAlpha()
    image.SetAlpha(bytes(big * big))
    bitmap = wx.Bitmap(image)
    dc = wx.MemoryDC(bitmap)
    gc = wx.GraphicsContext.Create(dc)
    gc.SetAntialiasMode(wx.ANTIALIAS_DEFAULT)
    gc.SetPen(wx.TRANSPARENT_PEN)
    gc.SetBrush(wx.Brush(wx.Colour(0, 60, 110)))
    gc.DrawRoundedRectangle(0, 0, big, big, 96)
    gc.SetBrush(wx.Brush(wx.WHITE))
    gc.DrawRoundedRectangle(80, 60, 200, 392, 36)
    gc.SetBrush(wx.Brush(wx.Colour(0, 60, 110)))
    gc.DrawRectangle(104, 108, 152, 280)
    gc.DrawEllipse(166, 402, 28, 28)
    pen = gc.CreatePen(wx.GraphicsPenInfo(wx.Colour(255, 210, 60)).Width(34).Cap(wx.CAP_ROUND))
    gc.SetPen(pen)
    for radius in (60, 120, 180):
        path = gc.CreatePath()
        path.AddArc(270, 256, radius, -0.8, 0.8, True)
        gc.StrokePath(path)
    del gc
    dc.SelectObject(wx.NullBitmap)
    small = bitmap.ConvertToImage().Scale(size, size, wx.IMAGE_QUALITY_HIGH)
    out = io.BytesIO()
    small.SaveFile(out, wx.BITMAP_TYPE_PNG)
    return out.getvalue()


if __name__ == "__main__":
    app = wx.App()
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    pictures = [picture(s) for s in sizes]
    head, place = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
    for s, data in zip(sizes, pictures):
        head += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), place)
        place += len(data)
    TARGET.write_bytes(head + b"".join(pictures))
    print(TARGET, place)
