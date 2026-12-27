"""Read the facts the sideloader needs from an APK file, without any Android tool.

An APK is a zip file. Its AndroidManifest.xml is stored in Android's binary XML format, which is parsed here.
"""
import struct
import tempfile
import zipfile
from dataclasses import dataclass, field


class NotAnApk(Exception):
    pass


@dataclass
class ApkInfo:
    package: str = ""
    version_code: int = 0
    version_name: str = ""
    split: str = ""                 # empty for the main file of an app
    min_sdk: int = 0
    permissions: list = field(default_factory=list)
    services: list = field(default_factory=list)      # (name, permission that guards it)
    speech_engine: bool = False                       # it says that it can speak for other apps


# Attribute names by resource number, for files whose attribute names were removed.
ATTR = {0x01010003: "name", 0x01010006: "permission", 0x0101021B: "versionCode", 0x0101021C: "versionName",
        0x0101020C: "minSdkVersion", 0x010103D7: "canRequestTouchExplorationMode"}


def _strings(data: bytes, start: int) -> list:
    head, size, count, _styles, flags, first = struct.unpack_from("<HxxIIIII", data, start)
    header = struct.unpack_from("<H", data, start + 2)[0]
    out = []
    for i in range(count):
        pos = start + first + struct.unpack_from("<I", data, start + header + 4 * i)[0]
        if flags & 0x100:                                    # UTF-8: length in characters, length in bytes, text
            pos += 2 if data[pos] & 0x80 else 1
            length = data[pos]
            pos += 1
            if length & 0x80:
                length = (length & 0x7F) << 8 | data[pos]
                pos += 1
            out.append(data[pos:pos + length].decode("utf-8", "replace"))
        else:
            length = struct.unpack_from("<H", data, pos)[0]
            pos += 2
            if length & 0x8000:
                length = (length & 0x7FFF) << 16 | struct.unpack_from("<H", data, pos)[0]
                pos += 2
            out.append(data[pos:pos + 2 * length].decode("utf-16-le", "replace"))
    return out


def parse_manifest(data: bytes) -> ApkInfo:
    try:
        return _parse(data)
    except (struct.error, IndexError, ValueError) as e:
        raise NotAnApk("the app description inside the file is damaged") from e


def _parse(data: bytes) -> ApkInfo:
    if len(data) < 8 or struct.unpack_from("<H", data)[0] != 0x0003:
        raise NotAnApk("the app description inside the file is not in Android's format")
    info = ApkInfo()
    for tag, attrs in _elements(data):
        _element(info, tag, attrs)
    if not info.package:
        raise NotAnApk("the file does not name its app")
    return info


def _elements(data: bytes):
    """Every element of a binary XML file: (name, attributes)."""
    strings, ids = [], []
    pos, end = struct.unpack_from("<H", data, 2)[0], min(len(data), struct.unpack_from("<I", data, 4)[0])
    while pos + 8 <= end:
        kind, header, size = struct.unpack_from("<HHI", data, pos)
        if size < 8:
            break
        if kind == 0x0001:
            strings = _strings(data, pos)
        elif kind == 0x0180:
            ids = list(struct.unpack_from(f"<{(size - header) // 4}I", data, pos + header))
        elif kind == 0x0102:
            body = pos + header
            _ns, name, a_start, a_size, a_count = struct.unpack_from("<IIHHH", data, body)
            attrs = {}
            for i in range(a_count):
                at = body + a_start + i * a_size
                _ans, a_name, raw, _sz, _zero, a_type, value = struct.unpack_from("<IIIHBBI", data, at)
                key = ATTR.get(ids[a_name]) if a_name < len(ids) else None
                key = key or (strings[a_name] if a_name < len(strings) else "")
                attrs[key] = strings[raw] if raw < len(strings) else strings[value] if a_type == 3 and value < len(strings) else value
            yield strings[name], attrs
        pos += size


def _number(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _element(info: ApkInfo, tag: str, attrs: dict) -> None:
    if tag == "manifest" and not info.package:
        info.package = str(attrs.get("package", ""))
        info.split = str(attrs.get("split", "") or "")
        info.version_code = _number(attrs.get("versionCode"))
        name = attrs.get("versionName", "")
        info.version_name = name if isinstance(name, str) else ""
    elif tag == "uses-sdk":
        info.min_sdk = _number(attrs.get("minSdkVersion"))
    elif tag in ("uses-permission", "uses-permission-sdk-23") and isinstance(attrs.get("name"), str):
        info.permissions.append(attrs["name"])
    elif tag == "service":
        info.services.append((str(attrs.get("name", "")), str(attrs.get("permission", ""))))
    elif tag == "action" and attrs.get("name") == "android.intent.action.TTS_SERVICE":
        info.speech_engine = True


def read_apk(source) -> ApkInfo:
    """source: a path or an open binary file."""
    try:
        with zipfile.ZipFile(source) as z:
            with z.open("AndroidManifest.xml") as f:
                return parse_manifest(f.read(20_000_000))
    except KeyError as e:
        raise NotAnApk("the file holds no Android app") from e
    except (zipfile.BadZipFile, OSError, EOFError, NotImplementedError, RuntimeError) as e:
        raise NotAnApk("the file is damaged or is not an APK file") from e


def is_screen_reader(source) -> bool:
    """True when the app describes an accessibility service that may use explore by touch. Screen readers ask for that;
    password managers, automation apps and the like do not. source: an APK or a bundle of APKs, a path or an open file."""
    words = [b"accessibility-service", "accessibility-service".encode("utf-16-le")]
    try:
        with zipfile.ZipFile(source) as z:
            small = [i for i in z.infolist() if i.filename.startswith("res/") and i.filename.endswith(".xml") and i.file_size < 20_000]
            for item in sorted(small, key=lambda i: not i.filename.startswith("res/xml")):
                data = z.read(item)
                if any(w in data for w in words) and any(tag == "accessibility-service" and attrs.get("canRequestTouchExplorationMode") for tag, attrs in _elements(data)):
                    return True
            for name in z.namelist():
                if name.lower().endswith(".apk") and "config." not in name:
                    with z.open(name) as inside, tempfile.TemporaryFile() as copy:
                        while block := inside.read(1 << 20):
                            copy.write(block)
                        if is_screen_reader(copy):
                            return True
    except (zipfile.BadZipFile, OSError, EOFError, NotImplementedError, RuntimeError, struct.error, IndexError, ValueError):
        pass
    return False


def is_speech_engine(source) -> bool:
    """True when the app offers a voice to other apps. source: an APK or a bundle of APKs, a path."""
    try:
        with zipfile.ZipFile(source) as z:
            if "AndroidManifest.xml" in z.namelist():
                return read_apk(source).speech_engine
            for name in z.namelist():
                if name.lower().endswith(".apk") and "config." not in name:
                    with z.open(name) as inside, tempfile.TemporaryFile() as copy:
                        while block := inside.read(1 << 20):
                            copy.write(block)
                        if read_apk(copy).speech_engine:
                            return True
    except (NotAnApk, zipfile.BadZipFile, OSError, EOFError, NotImplementedError, RuntimeError):
        pass
    return False


def speaks(source) -> bool:
    """A screen reader or a speech engine."""
    return is_speech_engine(source) or is_screen_reader(source)
