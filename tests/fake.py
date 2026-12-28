"""A simulated phone. It answers the shell commands the program uses, with the same words as a real Android."""
import re
import shlex
import struct
import zipfile

from eadh import apkinfo
from eadh.adb import Adb, Device, Result

PERM = "android.permission."


class FakePhone:
    def __init__(self, serial="PHONE1", **more):
        self.serial, self.state = serial, "device"
        self.props = {"ro.product.manufacturer": "Google", "ro.product.model": "Pixel 9", "ro.build.version.release": "17", "ro.build.version.sdk": "37",
                      "ro.build.characteristics": "nosdcard", "ro.product.cpu.abilist": "arm64-v8a,armeabi-v7a"}
        self.features = ["android.hardware.telephony", "android.hardware.touchscreen"]
        self.secure = {"tts_default_synth": "com.broken.tts", "enabled_accessibility_services": "com.google.android.marvin.talkback/.TalkBackService", "accessibility_enabled": "1"}
        self.globals, self.system = {}, {}
        # package -> dict(system, state, tts service, accessibility service, listener, requested, granted)
        self.packages = {
            "com.google.android.tts": dict(system=True, tts=".GoogleTTSService"),
            "com.broken.tts": dict(system=False, tts=".Broken"),
            "com.google.android.marvin.talkback": dict(system=True, a11y=".TalkBackService", requested={PERM + "READ_PHONE_STATE"}),
            "io.github.aaron_gh.sandfly": dict(system=False, a11y=".SandflyService", listener=".Listener", requested={
                PERM + x for x in ("DUMP", "MANAGE_ONGOING_CALLS", "WRITE_SECURE_SETTINGS", "READ_CONTACTS", "SYSTEM_ALERT_WINDOW", "INTERNET", "INJECT_EVENTS", "BODY_SENSORS")}),
            "com.example.game": dict(system=False),
            "com.android.vending": dict(system=True),
        }
        self.ops, self.uid_ops, self.volumes = {}, {}, {3: [9, 15], 10: [0, 15]}
        self.quiet, self.old = set(), False      # who may change Do Not Disturb; an Android before 12
        self.data, self.screen, self.kills = {"white": set(), "black": set()}, {}, 0
        self.view, self.after_input, self.notes, self.battery = "", None, "", (80, True)      # the screen's text, what a tap does, the notifications, percent and charging
        self.old, self.slow, self.caches = False, False, 300
        self.unplug = False                     # the cable is pulled during a long command; the device goes on alone
        self.pushed, self.forgets, self.no_store = [], False, False                                               # files copied to it; whether it drops the name of the store
        # factory reset: what the helper app may do (yes, no admin, forbidden, deaf), how many Google accounts, words of the settings app, its pages by command, screen lock
        self.eraser, self.admin, self.accounts, self.words, self.starts, self.lock, self.test_mode, self.erased = "yes", False, 1, {}, {}, "", True, 0
        self.roles, self.web, self.owner = {}, "com.google.android.webview", ""
        self.whitelist, self.listeners, self.log, self.refuse, self.installed_files = set(), set(), [], "", []
        for key, value in more.items():
            setattr(self, key, value)

    def ready(self, name):
        p = self.packages.get(name)
        return p and p.get("state", "ready") == "ready"

    def uid(self, name):
        return str(10100 + list(self.packages).index(name))

    def services(self, key):
        return "\n".join(f"  {n}/{c}" for n, p in self.packages.items() if p.get(key) and self.ready(n) for c in ([p[key]] if isinstance(p[key], str) else p[key]))

    def shell(self, text):
        self.log.append(text)
        if self.state == "gone":
            return 1, f"adb.exe: device '{self.serial}' not found\n"
        if self.state == "unauthorized":
            return 1, "error: device unauthorized.\nThis adb server's $ADB_VENDOR_KEYS is not set"
        if self.unplug and re.search(r"; eadh_(?:source|swap) ", text):
            self.unplug = False
            self.shell(text)
            self.state = "unauthorized"
            return 255, "error: closed\n"
        if text.startswith("echo maker="):
            lines = [f"{m.group(1)}={self.props.get(m.group(2), '')}" for m in re.finditer(r"echo (\w+)=\$\(getprop ([\w.]+)\)", text)]
            return 0, "\n".join(lines + ["features=" + " ".join("feature:" + f for f in self.features)]) + "\n"
        if text.startswith("timeout "):                         # toybox: 124 when the time is over, 127 where there is no such tool
            return (127, "/system/bin/sh: timeout: not found\n") if self.old else (124, "") if self.slow else self.shell(text.split(" ", 2)[2])
        m = re.search(r"; m=;.*?; eadh_source (.*?)(?: && \{ (.*); \})?$", text, re.S)
        if m:                                   # an app is installed over itself, see origin.py. tests/test_origin.py runs the script itself
            package, *options = shlex.split(m.group(1).replace("$m", ""))
            p = self.packages[package]
            if p.get("stubborn"):
                return 1, "Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]\n"
            self.install(package, options)
            return 0, "Success: streamed 1000 bytes\nSuccess\n" + (self.shell(m.group(2))[1] if m.group(2) else "")
        m = re.search(r"; eadh_swap (\S+) ('.*?'|\S+) ?(.*?); r=\$\?; (.*)\[ \$r = 0 \]$", text, re.S)
        if m:                                   # the installed app is replaced, see swap.py
            package, was, options, after = m.groups()
            p = self.packages[package]
            if p.get("stubborn"):
                return 1, "Failure [DELETE_FAILED_INTERNAL_ERROR]\n"
            p.pop("granted", None)
            self.ops = {k: v for k, v in self.ops.items() if k[0] != package}
            for key in ("enabled_accessibility_services", "accessibility_shortcut_target_service"):
                self.secure[key] = ":".join(s for s in self.secure.get(key, "").split(":") if not s.startswith(package + "/"))
            new = apkinfo.read_apk(self.pushed[-1])
            good = "bad" not in self.pushed[-1]
            if good:
                p.update(newer=False, other_key=False, version=new.version_name, **p.pop("becomes", {}))
            if p.get("lost"):
                del self.packages[package]
                return 1, "Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]\neadh: the old app is not back\n"
            self.install(package, shlex.split(options.replace("$m", "")) if good else shlex.split(was)[0].split())
            self.shell(after.strip().rstrip(";"))
            return (0, "Success: streamed 1000 bytes\nSuccess\n") if good else (1, "Failure [INSTALL_PARSE_FAILED_NO_CERTIFICATES]\neadh: the old app is back\n")
        if text.startswith("for p in ") and "overlay lookup" in text:
            return 0, "".join(f"@ {p} {self.packages[p]['label']}\n" for p in text[9:].split(";")[0].split() if self.packages.get(p, {}).get("label"))
        m = re.match(r'for o in (.*?); do echo "@ \$o"; appops get (\S+) \$o 2>&1; done$', text)
        if m:                                   # one switch by name: the value of the app's number first, then the app's own
            out = ""
            for op in m.group(1).split():
                known = re.fullmatch(r"[A-Z_0-9]+", op) and not op.startswith("NOT_THERE")
                uid, own = self.uid_ops.get((m.group(2), op)), self.ops.get((m.group(2), op))
                out += f"@ {op}\n" + ("Error: Unknown operation string: x\n" if not known else (f"Uid mode: {op}: {uid}\n" if uid else "") + (f"{op}: {own}; time=+2h3m ago\n" if own else "")
                                      or "No operations.\nDefault mode: allow\n")
            return 0, out
        out, code = "", 0
        for part in re.split(r";\s*(?![^']*'(?:[^']*'[^']*')*[^']*$)", text):
            code, more = self.one(part.strip())
            out += more
        return code, out

    def erase(self, state="gone"):
        self.erased += 1
        self.packages = {n: p for n, p in self.packages.items() if p["system"]}
        self.secure, self.admin, self.accounts, self.view, self.state = {"android_id": f"bbbbbbbb0000000{self.erased}"}, False, 0, "", state

    def factory(self, a, text):
        """The commands of reset.py, or None."""
        helper = "io.github.joshknnd1982.eadh.eraser"
        if a[:2] == ["dpm", "set-active-admin"]:
            if self.eraser == "no admin":
                return 255, "Exception occurred while executing 'set-active-admin':\njava.lang.SecurityException: Calling identity is not authorized\n"
            self.admin = helper in self.packages
            return (0, "Success: Active admin set to component ComponentInfo{" + a[-1] + "}\n") if self.admin else (255, "java.lang.IllegalArgumentException: Unknown admin\n")
        if a[:2] == ["am", "broadcast"] and helper in text:
            answer = "Broadcasting: Intent { cmp=x }\nBroadcast completed: result=%d, data=\"%s\"\n"
            if not self.admin:
                return 0, answer % (12, "not a device admin")
            if a[a.index("do") + 1] == "leave":
                self.admin = False
                return 0, answer % (11, "left")
            if self.eraser == "forbidden":
                return 0, answer % (12, "java.lang.SecurityException: Cannot wipe data. no_factory_reset restriction is set for user 0")
            if self.eraser != "deaf":
                self.erase()
            return 0, answer % (11, "erasing")
        if a[:2] == ["pm", "uninstall"] and a[-1] == helper and self.admin:
            return 1, "Failure [DELETE_FAILED_DEVICE_POLICY_MANAGER]\n"
        if a[:2] == ["dumpsys", "account"]:
            return 0 if self.accounts else 1, f"{self.accounts}\n"
        if a[:3] == ["cmd", "overlay", "lookup"]:
            word = self.words.get(a[-1].rpartition("/")[2])
            return (0, word + "\n") if word else (255, "Unknown command: lookup\n")
        if a[:2] == ["am", "start"]:
            view = next((v for key, v in self.starts.items() if key in text), "")
            self.view = view or self.view
            return (0, "Starting: Intent { x }\nStatus: ok\nComplete\n") if view else (1, "Starting: Intent { x }\nError: Activity not started, unable to resolve Intent { x }\n") if re.search("reset|privacy|SystemDashboard", text, re.I) else (0, "")
        if a[:3] == ["cmd", "testharness", "enable"]:
            if self.lock:
                return 2, "Test Harness Mode cannot be enabled if there is a lock screen\n"
            if not self.test_mode:
                return 255, "cmd: Can't find service: testharness\n"
            self.erase()
            return 0, ""
        if a[0] == "locksettings":
            if a[1] == "clear":
                if a[-1] != self.lock:
                    return 0, f"Old password '{a[-1]}' didn't match\n"
                self.lock = ""
                return 0, "Lock credential cleared\n"
            self.lock = a[-1]
            return 0, f"Pin set to '{a[-1]}'\n"
        return None

    def install(self, package, options):
        """Android keeps the name of the store only while that store is on the device."""
        store = options[options.index("-i") + 1] if "-i" in options else None
        self.packages.setdefault(package, dict(system=False))["installer"] = store if store in self.packages and not self.forgets else None

    def one(self, text):
        a = shlex.split(text)
        own = self.factory(a, text) if a else None
        if own:
            return own
        if self.refuse and re.search(self.refuse, text):
            return 255, "Exception occurred while executing 'grant':\njava.lang.SecurityException: grantRuntimePermission: Neither user 2000 nor current process has android.permission.GRANT_RUNTIME_PERMISSIONS.\n"
        if a and a[0] == "input" and self.after_input:
            self.after_input(self, a[1:])
        if not a or a[0] in ("trap", "sleep", "input", "rm") or a[:2] in (["cmd", "statusbar"], ["wm", "dismiss-keyguard"]):
            return 0, ""
        if a[0] == "uiautomator":
            return 0, "UI hierchary dumped to: /data/local/tmp/eadh_screen.xml\n" if self.view else "ERROR: null root node returned by UiTestAutomationBridge.\n"
        if a[0] == "cat":
            return (0, self.view) if self.view else (1, "")
        if a[0] == "date":
            return 0, "1800000000\n"
        if a[:2] == ["dumpsys", "battery"]:
            return 0, f"Current Battery Service state:\n  AC powered: false\n  USB powered: {str(self.battery[1]).lower()}\n  level: {self.battery[0]}\n  scale: 100\n"
        if a[:3] == ["dumpsys", "activity", "activities"]:
            return 0, "    topResumedActivity=ActivityRecord{1a2b u0 com.example.shop/.MainActivity t12}\n"
        if a[:3] == ["pm", "list", "features"]:
            return 0, "".join(f"feature:{f}\n" for f in self.features)
        if a[:3] == ["dumpsys", "notification", "--noredact"]:
            return 0, self.notes or "Current Notification Manager state:\n"
        if a[0] == "settings":
            table = {"secure": self.secure, "global": self.globals, "system": self.system}[a[2]] if len(a) > 2 else {}
            if a[1] == "get":
                return 0, table.get(a[3], "null") + "\n"
            if a[1] == "put":
                table[a[3]] = a[4]
                return 0, ""
            if a[1] == "delete":
                return 0, f"Deleted {int(table.pop(a[3], None) is not None)} rows\n"
            return 0, "".join(f"{k}={v}\n" for k, v in table.items())
        if a[0] == "getprop":
            return 0, self.props.get(a[1], "") + "\n" if len(a) > 1 else "".join(f"[{k}]: [{v}]\n" for k, v in self.props.items())
        if a[:3] == ["cmd", "package", "query-services"]:
            key = "tts" if "TTS_SERVICE" in text else "a11y" if "AccessibilityService" in text else "listener"
            found = self.services(key)
            return 0, f"{len(found.splitlines())} services found:\n{found}\n" if found else "No services found\n"
        if a[:4] == ["pm", "list", "packages", "--uid"]:
            return 0, "".join(f"package:{n} uid:{a[4]}\n" for n in self.packages if self.uid(n) == a[4])
        if a[:3] == ["pm", "list", "packages"] and "-i" in a:
            words = [w for w in a[3:] if not w.startswith("-")]
            return 0, "".join(f"package:{n}  installer={p.get('installer') or 'null'}\n" for n, p in self.packages.items()
                              if p.get("state", "ready") != "removed" and all(w in n for w in words) and not ("-3" in a and p["system"]))
        if a[:3] == ["pm", "list", "packages"]:
            flags = [w for w in a[3:] if w.startswith("-") and w != "--user"]
            def fits(n, p):
                state = p.get("state", "ready")
                kind = {"-3": not p["system"], "-s": p["system"], "-d": state == "disabled"}
                return all(kind.get(f, True) for f in flags) and (state != "removed" or "-u" in flags)
            return 0, "".join(f"package:{n}" + (f" uid:{p.get('uid', self.uid(n))}" if "-U" in flags else "") + "\n" for n, p in self.packages.items() if fits(n, p))
        if a[:3] in (["cmd", "package", "query-activities"], ["cmd", "package", "resolve-activity"]):
            key = "home" if "category.HOME" in text else "tv" if "LEANBACK" in text else "screen"
            return 0, "".join(f"priority=0 match=0x108000\n{n}/.Main\n" for n, p in self.packages.items() if p.get(key) and self.ready(n)) or "No activity found\n"
        if a[:3] == ["cmd", "role", "get-role-holders"]:
            return 0, self.roles.get(a[-1].rsplit(".", 1)[-1], "") + "\n"
        if a[:2] == ["dumpsys", "webviewupdate"]:
            return 0, f"Current WebView Update Service state\n  Current WebView package (name, version): ({self.web}, 130.0.1)\n"
        if a[:2] == ["dpm", "list-owners"] and self.owner:
            return 0, f"1 owner:\nUser  0: admin={self.owner}/.Admin,DeviceOwner\n"
        if a[:3] == ["cmd", "package", "install-existing"]:
            self.packages[a[-1]]["state"] = "ready"
            return 0, f"Package {a[-1]} installed for user: 0\n"
        if a[:2] == ["pm", "enable"]:
            self.packages[a[-1]]["state"] = "ready"
            return 0, f"Package {a[-1]} new state: enabled\n"
        if a[0] == "pm" and a[1] in ("grant", "revoke"):
            p = self.packages.get(a[-2])
            if p is None:
                return 255, f"Exception occurred while executing 'grant':\njava.lang.IllegalArgumentException: Unknown package: {a[-2]}\n"
            if a[-1] not in p.get("requested", ()):
                return 255, f"Exception occurred while executing 'grant':\njava.lang.SecurityException: Package {a[-2]} has not requested permission {a[-1]}\n"
            if a[-1].endswith(("INTERNET", "INJECT_EVENTS")):
                return 255, f"Exception occurred while executing 'grant':\njava.lang.SecurityException: Permission {a[-1]} requested by {a[-2]} is not a changeable permission type\n"
            granted = p.setdefault("granted", set())
            if a[1] == "revoke" and a[-1] in granted:
                self.kills += 1                 # Android ends an app that loses a permission
            granted.add(a[-1]) if a[1] == "grant" else granted.discard(a[-1])
            return 0, ""
        if a[:2] == ["pm", "uninstall"] and self.packages.get(a[-1], {}).get("stubborn"):
            return 1, "Failure [DELETE_FAILED_INTERNAL_ERROR]\n"
        if a[:2] == ["pm", "uninstall"] and a[-1] not in self.packages:
            return 1, "Failure [not installed for 0]\n"
        if a[0] == "pm" and a[1] in ("disable-user", "uninstall"):
            if a[1] == "disable-user" or "--user" in a:
                self.packages[a[-1]]["state"] = "disabled" if a[1] == "disable-user" else "removed"
            else:
                del self.packages[a[-1]]
            if a[1] == "disable-user":
                return 0, f"Package {a[-1]} new state: disabled-user\n"
            return 0, "Success\n"
        if a[:2] == ["df", "-k"]:
            return 0, f"Filesystem     1K-blocks     Used Available Use% Mounted on\n/dev/block/dm-9 115000000 90000000  {(9000 - self.caches) * 1024}  91% /data\n"
        if a[:2] == ["pm", "trim-caches"]:
            self.caches = 0
            return 0, ""
        if a[:2] == ["pm", "clear"]:
            self.packages[a[-1]].pop("granted", None)            # Android takes the permissions away with the data
            on = self.secure.get("enabled_accessibility_services", "").split(":")
            self.secure["enabled_accessibility_services"] = ":".join(s for s in on if not s.startswith(a[-1] + "/"))
            return 0, "Success\n"
        if a[:2] == ["pm", "path"]:
            return (0, f"package:/data/app/{a[2]}/base.apk\n") if a[2] in self.packages else (1, "")
        if a[:3] == ["cmd", "netpolicy", "list"]:
            uids = self.data["white" if "white" in a[3] else "black"]
            return 0, "Restrict background whitelisted UIDs: " + (" ".join(sorted(uids)) or "none") + " \n"
        if a[:2] == ["cmd", "netpolicy"]:
            color = "white" if "white" in a[3] else "black"
            if a[2] == "remove" and a[4] not in self.data[color]:
                return 255, f"Error: UID {a[4]} not {color}listed\n"
            for uids in self.data.values():
                uids.discard(a[4])
            if a[2] == "add":
                self.data[color].add(a[4])
            return 0, ""
        if a[0] == "wm":
            if len(a) > 2:
                self.screen.pop(a[1], None) if a[2] == "reset" else self.screen.update({a[1]: a[2]})
                return 0, ""
            return 0, f"Physical {a[1]}: 420\n" + (f"Override {a[1]}: {self.screen[a[1]]}\n" if a[1] in self.screen else "")
        if a[:3] == ["dumpsys", "activity", "services"]:
            on = self.secure.get("enabled_accessibility_services", "").split(":")
            package = a[3].split("/")[0]
            full = [s if "/." not in s else s.replace("/.", f"/{s.split('/')[0]}.") for s in on]
            alive = a[3] in full and not self.packages[package].get("blocked")
            return 0, f"  * ServiceRecord{{1a2b u0 {a[3]}}}\n    app=ProcessRecord{{9f 1234:{package}/u0a1}}\n" if alive else "  (nothing)\n"
        if a[:2] == ["dumpsys", "accessibility"]:
            crashed = [f"{{{n}/{p['a11y'][0] if isinstance(p['a11y'], list) else p['a11y']}}}" for n, p in self.packages.items() if p.get("blocked") == "crash"]
            on = {s.split("/")[0]: s for s in self.secure.get("enabled_accessibility_services", "").split(":") if s}
            bound = [f"Service[label={self.packages[n].get('label', n)}, feedbackType[{'FEEDBACK_SPOKEN' if self.packages[n].get('speaks', True) else 'FEEDBACK_GENERIC'}], "
                     f"capabilities={3 if self.packages[n].get('speaks', True) else 1}, eventTypes=TYPES_ALL_MASK, notificationTimeout=0, requestA11yBtn=false]"
                     for n in on if n in self.packages and not self.packages[n].get("blocked")]
            return 0, "User state[\n     Bound services:{" + ", ".join(bound) + "}\n     Crashed services:{" + ", ".join(crashed) + "}\n]\n"
        if a[0] == "dpm":
            return 0, "no owners\n"
        if a[0] == "monkey":
            return 0, "Events injected: 1\n"
        if a[0] == "dumpsys" and "packages" in a[:5]:              # everything that is installed, made shorter by grep
            wanted = re.search(r"\|([\w\\.]+): granted=true", text).group(1).replace("\\", "")
            return 0, "".join(f"  Package [{n}] (1a2b3c):\n" + (f"        {wanted}: granted=true, flags=[ USER_SET ]\n" if wanted in p.get("granted", ()) else "") for n, p in self.packages.items()) + "Hidden system packages:\n"
        if a[:3] == ["cmd", "appops", "query-op"]:
            return 0, "".join(f"{n}\n" for (n, op), mode in self.ops.items() if op == a[3] and mode == a[4]) or "No operations.\n"
        if a[:2] == ["dumpsys", "package"]:
            p = self.packages.get(a[2])
            if not p:
                return 0, f"Unable to find package: {a[2]}\n"
            asked = "".join(f"      {x}\n" for x in sorted(p.get("requested", ())))
            given = "".join(f"      {x}: granted={'true' if x in p.get('granted', ()) else 'false'}\n" for x in sorted(p.get("requested", ())))
            return 0, f"Packages:\n  Package [{a[2]}] (1a2b3c):\n    userId={self.uid(a[2])}\n    versionName=1.0\n    flags=[ SYSTEM HAS_CODE {'PERSISTENT ' if p.get('persistent') else ''}]\n" + (f"    requested permissions:\n{asked}    install permissions:\n{given}" if asked else "")
        if a[0] == "appops" or a[:2] == ["cmd", "appops"]:
            a = a[a.index("appops") + 1:]
            table = self.uid_ops if "--uid" in a else self.ops
            a = [x for x in a if x != "--uid"]
            if a[0] == "set":
                table[(a[1], a[2])] = a[3]
                return 0, ""
            own = lambda t: "".join(f"{op}: {mode}\n" for (n, op), mode in t.items() if n == a[1])      # noqa: E731
            return 0, ("Uid mode: " + own(self.uid_ops) if own(self.uid_ops) else "") + own(self.ops) or "No operations.\n"        # said once, as Android does
        if a[:3] == ["dumpsys", "deviceidle", "whitelist"]:
            if len(a) > 3:
                (self.whitelist.add if a[3][0] == "+" else self.whitelist.discard)(a[3][1:])
                return 0, ("Added: " if a[3][0] == "+" else "Removed: ") + a[3][1:] + "\n"
            return 0, "".join(f"user,{n},10123\n" for n in self.whitelist)
        if a[:2] == ["cmd", "notification"]:
            if a[2] in ("allow_listener", "disallow_listener"):
                (self.listeners.add if a[2] == "allow_listener" else self.listeners.discard)(a[3])
            if a[2] in ("allow_dnd", "disallow_dnd"):
                (self.quiet.add if a[2] == "allow_dnd" else self.quiet.discard)(a[3])
            if self.old:                        # newer ones write the first of these later, and the second never
                self.secure["enabled_notification_listeners"] = ":".join(sorted(self.listeners))
                self.secure["enabled_notification_policy_access_packages"] = ":".join(sorted(self.quiet))
            return 0, ""
        if a == ["am", "get-current-user"]:
            return 0, "0\n"
        if a[:2] == ["dumpsys", "notification"]:
            if self.old:
                return 1, ""
            return 0, (f"    Allowed notification listeners:\n      {':'.join(sorted(self.listeners))} (user: 0 isPrimary: true)\n      com.work.app/com.work.app.L (user: 10 isPrimary: true)\n"
                       "    Allowed notification assistants:\n      com.google.android.ext.services (user: 0 isPrimary: true)\n"
                       f"    Allowed condition providers:\n      {':'.join(sorted(self.quiet))} (user: 0 isPrimary: true isUserChanged: true)\n      {':'.join(sorted(x.split('/')[0] for x in self.listeners))} (user: 0 isPrimary: false)\n")
        if a[:3] == ["cmd", "media_session", "volume"]:
            stream = int(a[a.index("--stream") + 1])
            if "--set" in a:
                self.volumes[stream][0] = int(a[a.index("--set") + 1])
                return 0, ""
            level, top = self.volumes[stream]
            return 0, f"[V] will control stream={stream}\n[V] will get volume\n[V] volume is {level} in range [0..{top}]\n"
        if a[:2] == ["am", "force-stop"]:
            return 0, ""
        if a[0] == "cmd" and a[1] == "-l":
            return 0, "Currently running services:\n  activity\n  package\n  wifi\n"
        if a[0] == "echo":
            return 0, text[5:] + "\n"
        if a[0] == "many":
            return 0, "".join(f"line {i}\n" for i in range(50))
        if a[0] == "odd":
            return 1, "Exception occurred while executing 'odd':\ncom.maker.OddException: the frobnicator is stuck\n\tat com.maker.X.y(X.java:1)\n"
        if a[0] == "nothing":
            return 1, ""
        if a[0] == "fail":
            return 1, "/system/bin/sh: fail: inaccessible or not found\n"
        return 0, ""


class FakeAdb(Adb):
    """Adb without any real program: everything goes to the simulated phones."""

    def __init__(self, *phones, installed=True):
        super().__init__("C:\\fake")
        self.phones, self.calls, self.private, self.installed, self.server_stopped = list(phones), [], [], installed, False

    @property
    def available(self):
        return self.installed

    def exe(self, tool="adb"):
        return tool if self.installed else ""

    def ensure_server(self):
        pass

    def stop_server(self):
        self.server_stopped = True

    def devices(self):
        return [Device(p.serial, p.state, p.props["ro.product.model"].replace(" ", "_")) for p in self.phones if p.state not in ("bootloader", "gone")]

    def fastboot_devices(self):
        return [Device(p.serial, "bootloader") for p in self.phones if p.state == "bootloader"]

    def stream(self, argv, on_text, stop=None, timeout=None, private=""):
        self.calls.append(argv)
        if private:
            self.private.append((private, argv[-1]))
        args, phone = list(argv[1:]), self.phones[0] if self.phones else None
        if args[:1] == ["-s"]:
            phone = next(p for p in self.phones if p.serial == args[1])
            args = args[2:]
        if args[0] == "shell":
            if args[1] == "forever":
                while not (stop and stop.wait(0.05)):
                    pass
                code, out = 1, ""
            else:
                code, out = phone.shell(args[1])
        elif args[0].startswith("install"):
            files = [a for a in args if a.lower().endswith(".apk")]
            phone.installed_files.append((args[0], files))
            options = [a for a in args[1:] if a not in files]
            package = apkinfo.read_apk(files[0]).package if files and zipfile.is_zipfile(files[0]) else ""
            there = phone.packages.get(package, {})
            if "--package-source" in options and int(phone.props["ro.build.version.sdk"]) < 35 or "-i" in options and phone.no_store:
                code, out = 1, "adb.exe: failed to install: java.lang.IllegalArgumentException: Unknown option --package-source\n"
            elif any("bad" in f for f in files) or there.get("other_key"):
                code, out = 1, "Performing Streamed Install\nadb.exe: failed to install bad.apk: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: signatures do not match]\n"
            elif there.get("newer"):
                code, out = 1, "Performing Streamed Install\nadb.exe: failed to install a.apk: Failure [INSTALL_FAILED_VERSION_DOWNGRADE: Downgrade detected]\n"
            else:
                code, out = 0, "Performing Streamed Install\nSuccess\n"
                if package:
                    phone.install(package, options)
        elif args[0] == "push":
            phone.pushed.append(args[1])
            code, out = 0, f"{args[1]}: 1 file pushed, 0 skipped.\n"
        elif args[0] == "connect":
            code, out = (1, f"cannot connect to {args[1]}: No connection could be made because the target machine actively refused it. (10061)\n") if args[1].endswith(":1") else (0, f"connected to {args[1]}\n")
        elif args[0] == "pair":
            code, out = (0, f"Successfully paired to {args[1]} [guid=adb-1]\n") if args[2] == "123456" else (1, "error: protocol fault (couldn't read status message): No error\n")
        else:
            code, out = 0, f"{' '.join(args)}\n"
        if on_text and out:
            on_text(out)
        return Result(code, out, argv)


# ----- small app files ---------------------------------------------------------------------------------------------

def manifest(package, version=1, name="1.0", split="", permissions=(), engine=False):
    """A binary AndroidManifest.xml like the ones in real app files."""
    def build(tag, ns):
        top = [(ns, "versionCode", version), (ns, "versionName", name), (-1, "package", package)]
        if split:
            top.append((-1, "split", split))
        yield tag(0x0102, "manifest", top)
        for p in permissions:
            yield tag(0x0102, "uses-permission", [(ns, "name", p)]) + tag(0x0103, "uses-permission")
        if engine:                              # a service that offers a voice to other apps
            yield tag(0x0102, "service", [(ns, "name", ".Voice")]) + tag(0x0102, "action", [(ns, "name", "android.intent.action.TTS_SERVICE")]) + tag(0x0103, "action") + tag(0x0103, "service")
        yield tag(0x0103, "manifest")
    return binary_xml(build)


def service_config(touch):
    """The file in which an accessibility service says what it does."""
    return binary_xml(lambda tag, ns: [tag(0x0102, "accessibility-service", [(ns, "canRequestTouchExplorationMode", -1 if touch else 0)]), tag(0x0103, "accessibility-service")])


def binary_xml(build):
    strings, resources = ["versionCode", "versionName", "name", "canRequestTouchExplorationMode"], [0x0101021B, 0x0101021C, 0x01010003, 0x010103D7]

    def s(text):
        if text not in strings:
            strings.append(text)
        return strings.index(text)

    ns = s("http://schemas.android.com/apk/res/android")

    def tag(kind, element, attributes=()):
        head = struct.pack("<II", 1, 0xFFFFFFFF)
        if kind == 0x0102:
            data = struct.pack("<iIHHHHHH", -1, s(element), 20, 20, len(attributes), 0, 0, 0)
            for space, key, value in attributes:
                if isinstance(value, int):
                    data += struct.pack("<iIiHBBi", space, s(key), -1, 8, 0, 0x10, value)
                else:
                    data += struct.pack("<iIiHBBI", space, s(key), s(value), 8, 0, 3, s(value))
        else:
            data = struct.pack("<iI", -1, s(element))
        return struct.pack("<HHI", kind, 16, 8 + len(head) + len(data)) + head + data

    body = b"".join(build(tag, ns))
    data, offsets = b"", []
    for text in strings:
        offsets.append(len(data))
        data += struct.pack("<H", len(text)) + text.encode("utf-16-le") + b"\0\0"
    data += b"\0" * (-len(data) % 4)
    start = 28 + 4 * len(strings)
    pool = struct.pack("<HHIIIIII", 1, 28, start + len(data), len(strings), 0, 0, start, 0) + b"".join(struct.pack("<I", o) for o in offsets) + data
    ids = struct.pack("<HHI", 0x0180, 8, 8 + 4 * len(resources)) + b"".join(struct.pack("<I", r) for r in resources)
    whole = pool + ids + body
    return struct.pack("<HHI", 3, 8, 8 + len(whole)) + whole


def make_apk(path, package, touch=None, **more):
    with zipfile.ZipFile(path, "w") as z:
        if touch is not None:
            z.writestr("res/xml/service.xml", service_config(touch))
        z.writestr("AndroidManifest.xml", manifest(package, **more))
        z.writestr("classes.dex", b"dex")
    return str(path)
