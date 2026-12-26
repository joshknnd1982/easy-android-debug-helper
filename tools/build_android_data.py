"""Build the data files in eadh/data from Android's own source code.

Usage: python tools/build_android_data.py <folder with the downloaded sources>

The folder must hold these files from https://android.googlesource.com (branch android17-qpr2-release):
  AndroidManifest.xml  platform/frameworks/base  core/res/AndroidManifest.xml
  strings.xml          platform/frameworks/base  core/res/res/values/strings.xml
  AppOpsManager.java   platform/frameworks/base  core/java/android/app/AppOpsManager.java
  KeyEvent.java        platform/frameworks/base  core/java/android/view/KeyEvent.java
  car.xml              platform/packages/services/Car  service/AndroidManifest.xml
  health.xml           platform/packages/modules/HealthFitness  apk/AndroidManifest.xml

The Android sources are Copyright The Android Open Source Project, Apache License 2.0.
Facts and short descriptions are taken from them; see THIRD_PARTY_NOTICES.txt.
"""
import html
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "eadh" / "data"

# Category id -> (title, regular expression on the short name). The first match wins.
CATEGORIES = [
    ("health", "Health and fitness records", None),
    ("car", "Cars (Android Automotive)", None),
    ("accessibility", "Accessibility, speech and captions",
     r"ACCESSIBILITY|TEXT_TO_SPEECH|SPEECH|TTS|CAPTION|HEARING|VOICE_INTERACTION|HOTWORD|RECOGNITION_SERVICE|TRANSLAT|TEXT_CLASSIF|TALKBACK|BRAILLE"),
    ("policy", "Work, administration and device policy",
     r"DEVICE_POLICY|DEVICE_ADMIN|PROFILE_OWNER|DEVICE_OWNER|MANAGED_PROFILE|MANAGED_PROVISION|PROVISION|DEVICE_LOCK|DEVICE_CONTROLLER|SUPERVISION|PARENTAL"),
    ("contacts", "Contacts and accounts",
     r"CONTACT|ACCOUNT|SOCIAL_STREAM|SYNC_|CREDENTIAL|AUTOFILL"),
    ("calendar", "Calendar", r"CALENDAR"),
    ("sms", "Text messages", r"SMS|MMS|WAP_PUSH|CELL_BROADCAST|RCS|CARRIER_MESSAG"),
    ("calllog", "Call history and voicemail", r"CALL_LOG|VOICEMAIL"),
    ("phone", "Phone calls and mobile service",
     r"PHONE|CALL|TELEPHON|TELECOM|IMS_|SIM_|SIP|CARRIER|EUICC|ESIM|SUBSCRIPTION|EMERGENCY|MODEM|SATELLITE|RADIO|DIAL|MOBILE_DATA|DATA_PLAN|UCE"),
    ("camera", "Camera", r"CAMERA|FLASHLIGHT|IMAGE_CAPTURE"),
    ("audio", "Microphone, sound and music",
     r"AUDIO|MICROPHONE|SOUND|VOLUME|MUSIC|MEDIA_CONTENT_CONTROL|MEDIA_KEY|RINGTONE|MEDIA_ROUT|MEDIA_OUTPUT|CONTROL_MEDIA"),
    ("location", "Location", r"LOCATION|GNSS|GPS|GEOFENCE|COUNTRY_DETECTOR"),
    ("sensors", "Body sensors and activity",
     r"SENSOR|ACTIVITY_RECOGNITION|HEART|FITNESS|AMBIENT_CONTEXT|WEARABLE_SENS|EYE_TRACKING|HAND_TRACKING|HEAD_TRACKING|FACE_TRACKING|SCENE_UNDERSTANDING|XR_"),
    ("notifications", "Notifications and do not disturb", r"NOTIF|DND|ZEN|STATUS_BAR|INTERRUPTION|CONVERSATION|FULL_SCREEN_INTENT|LIVE_UPDATE|PROMOTED"),
    ("storage", "Files, photos and storage",
     r"STORAGE|READ_MEDIA|WRITE_MEDIA|MANAGE_MEDIA|MEDIA_IMAGES|MEDIA_VIDEO|MEDIA_LOCATION|FILESYSTEM|DOCUMENTS|DOWNLOAD|MOUNT_|CACHE|BLOB|OBB|MTP"),
    ("nearby", "Bluetooth, NFC and nearby devices",
     r"BLUETOOTH|NFC|NEARBY|UWB|COMPANION|RANGING|THREAD_NETWORK|VIRTUAL_DEVICE|TRANSCEIVE|SECURE_ELEMENT"),
    ("network", "Wi-Fi, internet and VPN",
     r"WIFI|NETWORK|INTERNET|VPN|TETHER|CONNECTIVITY|ETHERNET|NETD|PACKET|LOWPAN|WIMAX|NETSTATS|LOCAL_MAC|LOOP_RADIO"),
    ("display", "Screen, windows and wallpaper",
     r"DISPLAY|WINDOW|SCREEN|WALLPAPER|BRIGHTNESS|OVERLAY|ALERT|KEYGUARD|DREAM|COLOR|SURFACE|FRAME|ROTATION|TASK_ORGANIZER|ACTIVITY_TASKS|REORDER_TASKS|EXPAND_STATUS|READ_PROJECTION|HDR|VR_|VIRTUAL_REALITY|PICTURE_PROFILE"),
    ("lock", "Screen lock, fingerprints and security keys",
     r"BIOMETRIC|FINGERPRINT|FACE_AUTH|LOCK|TRUST|KEYSTORE|KEY_STORE|CERTIFICATE|CRYPTO|WEAK_ESCROW|SECURITY|SECRET|RESET_FACE|MANAGE_FACE|OEM_UNLOCK|FACTORY_RESET|MASTER_CLEAR|LOST_MODE|INTRUSION|ATTESTATION|VERIF"),
    ("input", "Keyboards, input and automation",
     r"INPUT|KEYBOARD|INJECT|POINTER|TOUCH|STYLUS|GESTURE|KEY_|HARDWARE_TEST|COMPUTER_CONTROL|APP_FUNCTION|AGENT|INTELLIGENCE|ON_DEVICE|SANDBOXED"),
    ("tv", "TV, set-top box and casting",
     r"TV_|TVINPUT|HDMI|TUNER|DVB|CHANNEL|EPG|PARENTAL|REMOTE_DISPLAY|CAST|DESCRAMBL|TIS_"),
    ("power", "Battery, power and running in the background",
     r"BATTERY|POWER|WAKE|IDLE|DOZE|BACKGROUND|FOREGROUND_SERVICE|ALARM|BOOT|SCHEDUL|JOB|EXEMPT|REBOOT|SHUTDOWN|THERMAL|SUSPEND_|HIBERNAT|RESTART_PACKAGES|KILL_|FORCE_STOP|LOW_POWER"),
    ("apps", "Installing apps and app information",
     r"PACKAGE|INSTALL|APPS?_|_APPS?\b|APP_OPS|APPOPS|USAGE|ROLE|PERMISSION|SHORTCUT|LAUNCH|HOME_|DEFAULT_|INSTANT|DOMAIN_|COMPONENT|DEX|ROLLBACK|CLEAR_APP|STATIC_SHARED|SDK_"),
    ("users", "Users and profiles", r"USER|PROFILE"),
    ("settings", "Settings, time and language",
     r"SETTING|CONFIG|TIME|LOCALE|LANGUAGE|FONT|THEME|MODE|PREFERENCE"),
    ("backup", "Backup and recovery", r"BACKUP|RESTORE|RECOVERY|UPDATE_ENGINE|SYSTEM_UPDATE|OTA|BUGREPORT|DUMP|LOG|DEBUG|TRACE|STATS|METRIC|PROFIL|INCIDENT|DIAGNOST"),
    ("hardware", "USB, vibration and hardware",
     r"USB|VIBRAT|HARDWARE|SERIAL|LIGHT|HAL|DEVICE|PRINT|GPIO|IR|LED|CONSUMER_IR|MIDI|ACCESSORY"),
    ("bind", "Services only the system may connect to", r"^BIND_"),
    ("other", "Other system permissions", r"."),
]

# Shown in the extra category "Screen reader essentials", in this order.
SCREEN_READER = """WRITE_SECURE_SETTINGS WRITE_SETTINGS READ_LOGS DUMP PACKAGE_USAGE_STATS SYSTEM_ALERT_WINDOW
POST_NOTIFICATIONS ACCESS_NOTIFICATION_POLICY BIND_ACCESSIBILITY_SERVICE BIND_NOTIFICATION_LISTENER_SERVICE
MANAGE_ACCESSIBILITY MODIFY_ACCESSIBILITY_DATA CHANGE_ACCESSIBILITY_VOLUME ACCESSIBILITY_MOTION_EVENT_OBSERVING
ACT_AS_PACKAGE_FOR_ACCESSIBILITY REVIEW_ACCESSIBILITY_SERVICES INTERACT_ACROSS_USERS INTERACT_ACROSS_USERS_FULL
QUERY_ALL_PACKAGES GET_TASKS REAL_GET_TASKS REORDER_TASKS READ_FRAME_BUFFER CAPTURE_VIDEO_OUTPUT CAPTURE_AUDIO_OUTPUT
RECORD_AUDIO CAMERA READ_PHONE_STATE ANSWER_PHONE_CALLS CALL_PHONE READ_CALL_LOG READ_CONTACTS READ_SMS
READ_EXTERNAL_STORAGE MANAGE_EXTERNAL_STORAGE BLUETOOTH_CONNECT BLUETOOTH_SCAN ACCESS_COARSE_LOCATION
MODIFY_AUDIO_SETTINGS MODIFY_PHONE_STATE CHANGE_CONFIGURATION SET_ANIMATION_SCALE BATTERY_STATS
REQUEST_IGNORE_BATTERY_OPTIMIZATIONS FOREGROUND_SERVICE FOREGROUND_SERVICE_SPECIAL_USE FOREGROUND_SERVICE_MEDIA_PLAYBACK
SCHEDULE_EXACT_ALARM USE_FULL_SCREEN_INTENT RECEIVE_BOOT_COMPLETED WAKE_LOCK DISABLE_KEYGUARD EXPAND_STATUS_BAR
INJECT_EVENTS INTERNAL_SYSTEM_WINDOW STATUS_BAR VIBRATE USE_FINGERPRINT USE_BIOMETRIC INTERNET""".split()


def clean(text):
    text = re.sub(r"\{@(?:link|linkplain|code)\s+([^}]*)\}", lambda m: m.group(1).split("#")[-1].split(".")[-1].strip(), text)
    text = re.sub(r"</?[a-zA-Z][^>]*>", " ", text)
    text = re.sub(r"@(?:SystemApi|TestApi|hide|deprecated|FlaggedApi\([^)]*\)|FlaggedApi)\b", " ", text)
    text = re.sub(r"\bTODO.*", " ", text)
    text = html.unescape(text).replace("@", "")
    return re.sub(r"\s+", " ", text).strip(" -*")


def shorten(text, limit=320):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    stop = max(cut.rfind(". "), cut.rfind("! "))
    return cut[:stop + 1] if stop > 80 else cut[:cut.rfind(" ")] + " and more."


def load_strings(path):
    out = {}
    for m in re.finditer(r'<string name="([^"]+)"[^>]*>(.*?)</string>', path.read_text("utf-8"), re.S):
        text = re.sub(r"<[^>]+>", "", m.group(2)).replace("\\'", "'").replace('\\"', '"').replace("\\n", " ")
        out[m.group(1)] = re.sub(r"\s+", " ", html.unescape(text)).strip().strip('"')
    return out


def appop_table(path):
    """Return a list of {name, permission, default}."""
    text = path.read_text("utf-8")
    ops = []
    for part in text.split("new AppOpInfo.Builder(")[1:]:
        head = re.match(r'\s*\w+,\s*(?:\w+|null),\s*"([^"]+)"', part)
        if not head:
            continue
        perm = re.search(r"setPermission\(\s*(?:android\.)?Manifest\s*\.permission\s*\.(\w+)", part)
        mode = re.search(r"setDefaultMode\(\s*(?:AppOpsManager\.)?MODE_(\w+)", part)
        ops.append({"name": head.group(1), "permission": perm.group(1) if perm else "",
                    "default": mode.group(1).lower() if mode else ""})
    return ops


def parse_permissions(path, strings):
    text = path.read_text("utf-8")
    for m in re.finditer(r"(?:<!--((?:(?!-->).)*)-->\s*)?<permission\s([^>]*?)/?>", text, re.S):
        attrs = dict(re.findall(r'android:(\w+)="([^"]*)"', m.group(2)))
        name = attrs.get("name", "")
        if not name:
            continue
        label = strings.get(attrs.get("label", "").split("/")[-1], "")
        desc = strings.get(attrs.get("description", "").split("/")[-1], "")
        comment = clean(m.group(1) or "")
        if comment.startswith("=") or len(comment) < 8:
            comment = ""
        yield {"name": name, "label": label, "text": shorten(desc or comment),
               "level": attrs.get("protectionLevel", "normal") or "normal"}


def category_for(name):
    if ".health." in name:
        return "health"
    if name.startswith("android.car."):
        return "car"
    short = name.split(".")[-1].upper()
    for cid, _title, pattern in CATEGORIES:
        if pattern and re.search(pattern, short):
            return cid
    return "other"


def main(folder):
    src = Path(folder)
    strings = load_strings(src / "strings.xml")
    ops = appop_table(src / "AppOpsManager.java")
    op_by_perm = {}
    for op in ops:
        if op["permission"]:
            op_by_perm.setdefault(op["permission"], op["name"])
    op_names = {o["name"] for o in ops}
    seen, perms = set(), []
    for file in ("AndroidManifest.xml", "car.xml", "health.xml"):
        for p in parse_permissions(src / file, strings):
            if p["name"] in seen:
                continue
            seen.add(p["name"])
            short = p["name"].split(".")[-1]
            flags = set(p["level"].split("|"))
            how = []
            if "dangerous" in flags or "development" in flags:
                how.append("grant")
            if "appop" in flags:
                op = op_by_perm.get(short) or (short if short in op_names else "")
                if op:
                    how.append("appop")
                    p["op"] = op
            if not how:
                how = ["auto"] if "normal" in flags else ["system"]
            p["how"] = how
            p["cat"] = category_for(p["name"])
            perms.append(p)
    known = {p["name"] for p in perms}
    reader = [n for n in ("android.permission." + s for s in SCREEN_READER) if n in known]
    missing = [s for s in SCREEN_READER if "android.permission." + s not in known]
    used = {p["cat"] for p in perms}
    data = {
        "source": "Android Open Source Project, branch android17-qpr2-release, Apache License 2.0",
        "categories": [[c, t] for c, t, _ in CATEGORIES if c in used],
        "screen_reader": reader,
        "permissions": sorted(perms, key=lambda p: p["name"]),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "permissions.json").write_text(json.dumps(data, indent=0, ensure_ascii=False), "utf-8", newline="\n")
    (OUT / "appops.json").write_text(json.dumps(ops, indent=0), "utf-8", newline="\n")
    keys = [[int(n), k] for k, n in re.findall(r"public static final int KEYCODE_(\w+)\s*=\s*(\d+);",
                                              (src / "KeyEvent.java").read_text("utf-8"))]
    (OUT / "keycodes.json").write_text(json.dumps(sorted(keys)), "utf-8", newline="\n")
    print(len(perms), "permissions,", len(ops), "app-ops,", len(keys), "keys; not in this Android version:", missing)
    count = {}
    for p in perms:
        count[p["cat"]] = count.get(p["cat"], 0) + 1
    print(sorted(count.items(), key=lambda i: -i[1]))
    print("no description:", sum(1 for p in perms if not p["text"]))
    for want in ("grant", "appop", "auto", "system"):
        print(want, sum(1 for p in perms if want in p["how"]))


if __name__ == "__main__":
    main(sys.argv[1])
