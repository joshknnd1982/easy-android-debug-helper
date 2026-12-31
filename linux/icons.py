"""Writes the pictures inside app.ico to the places where a Linux desktop looks for them: icons.py APP.ICO SHARE/ICONS NAME"""
import pathlib
import struct
import sys

source, target, name = pathlib.Path(sys.argv[1]).read_bytes(), pathlib.Path(sys.argv[2]), sys.argv[3]
for i in range(struct.unpack_from("<H", source, 4)[0]):
    wide, _high, _colors, _none, _planes, _bits, size, start = struct.unpack_from("<4B2H2I", source, 6 + 16 * i)
    if wide in (0, 16, 24, 32, 48, 64, 128):                # 0 means 256
        folder = target / "hicolor" / "{0}x{0}".format(wide or 256) / "apps"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.png").write_bytes(source[start:start + size])
