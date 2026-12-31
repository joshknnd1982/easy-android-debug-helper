"""How to turn on developer mode, USB debugging and wireless debugging (rule r2), written for people who use a screen reader.

Every step says what to do in the commands of the chosen screen reader, and what the person will hear. Gestures come from
Google's TalkBack help and from SandFly's user guide. Steps never depend on seeing where something is on the screen.
"""
from .system import either

READERS = [          # (id, name, what its gestures are like)
    ("talkback", "TalkBack", ""),
    ("sandfly", "SandFly", "These are SandFly's own gestures. If you chose the VoiceOver layout in SandFly, next, previous and double tap are the same, but others differ."),
    ("sreader", "SReader", "SReader's gestures are close to VoiceOver on the iPhone. Swiping right or left and double tapping work as described here. For its other gestures see SReader's own settings."),
    ("jieshuo", "Jieshuo, also called Commentary", "Jieshuo lets you change every gesture. The steps use the usual ones: swipe right or left, and double tap. For others see its own gesture settings."),
    ("voiceview", "VoiceView, Amazon's screen reader", "On a Fire tablet, swipe right or left to move and double tap to activate."),
    ("other", "Another screen reader", "The steps use the usual gestures: swipe right or left to move, and double tap to activate. For others see your screen reader's own settings."),
    ("none", "None, or somebody helps me who can see", ""),
]
CONNECTIONS = ["USB cable", "Wi-Fi or network"]

# ----- words for doing things ----------------------------------------------------------------------------------------

TOUCH = {
    "find": "swipe right until you hear", "Find": "Swipe right until you hear", "open": "double tap", "Open": "Double tap",
    "seven": "double tap it seven times. Every double tap counts as one press. Leave a short pause between them, and do not wait until the speech ends",
    "on": "Double tap it, so that you hear on", "skip": "swipe right",
    "searchbox": "Near the top, find Search settings and double tap it", "typeit": "Type {words} with the screen keyboard. Then swipe right through the results until you hear {result}, and double tap it",
}
EYES = {
    "find": "find", "Find": "Find", "open": "tap", "Open": "Tap", "seven": "tap it seven times", "on": "Turn it on", "skip": "go on",
    "searchbox": "At the top, tap Search settings", "typeit": "Type {words} and tap the result {result}",
}
REMOTE = {
    "find": "press Down or Up on the remote until you hear", "Find": "Press Down or Up on the remote until you hear", "open": "press OK", "Open": "Press OK",
    "seven": "press OK on it seven times, with a short pause between", "on": "Press OK, so that you hear on", "skip": "press Down",
    "searchbox": "", "typeit": "",
}
GESTURES = {
    "talkback": ["Next item: swipe right with one finger. Previous item: swipe left.", "Activate the item: double tap anywhere on the screen.",
                 "Scroll: swipe up or down with two fingers.", "Go back: swipe down then left in one movement. Go home: swipe up then left.",
                 "Search the screen for words: swipe left then down.",
                 "Move by headings: swipe up then down in one movement until you hear Headings. Then each swipe down with one finger goes to the next heading.",
                 "Stop speech and go on: tap with two fingers."],
    "sandfly": ["Next item: swipe right with one finger. Previous item: swipe left.", "Activate the item: double tap anywhere on the screen.",
                "Scroll: swipe up or down with two fingers.", "Go back: swipe down then left. Go home: swipe up then left.", "Search the screen for words: swipe left then down.",
                "Move by headings: swipe down with three fingers until you hear Headings. Then each swipe down with one finger goes to the next heading.",
                "Stop speech and go on: tap with two fingers."],
}
BASIC = ["Next item: swipe right with one finger. Previous item: swipe left.", "Activate the item: double tap anywhere on the screen."]

PC_KEYS = {
    "nvda": "NVDA reads this text from here to the end with NVDA+Down Arrow, or NVDA+A in the laptop layout.",
    "jaws": "JAWS reads this text from here to the end with Insert+Down Arrow, or Caps Lock+A in the laptop layout.",
    "narrator": "Narrator reads this text from here to the end with Narrator+Down Arrow. The Narrator key is Caps Lock or Insert.",
    "linda": "Linda reads this text from here to the end with Linda+Down Arrow, or Linda+A in the laptop layout. The Linda key is Insert, or Caps Lock when you chose that.",
    "orca": "Orca reads this text from here to the end with the Plus key of the number pad, or Orca+Semicolon in the laptop layout. The Orca key is Insert, or Caps Lock in the laptop layout.",
}

# ----- the question on the device --------------------------------------------------------------------------------------

ALLOW_SHORT = "On the device, unlock it. Swipe right past the long key to Always allow from this computer and double tap it, then swipe right to Allow and double tap. On a TV, use the arrow buttons and OK."


def allow(do, remote):
    if remote:
        return ("The TV asks: Allow USB debugging? It may read a long key of letters and numbers; you can ignore that. Press Down until you hear Always allow from this computer, and press OK, so that you hear checked. "
                "Then move to Allow, or OK, and press OK. The question appears once for each computer.")
    if do is EYES:
        return "Unlock the device. It asks: Allow USB debugging? Turn on Always allow from this computer, then tap Allow. The question appears once for each computer."
    return ("Unlock the device. After a few seconds you hear: Allow USB debugging? It then reads a long key of letters and numbers. You can skip that: swipe right. "
            "You hear Always allow from this computer, check box, not checked. Double tap, so that you hear checked. Swipe right past Cancel until you hear Allow, button, and double tap. "
            "This computer then says that the device is ready. The question appears once for each computer.")


CABLE = "Connect the device to this PC with a USB cable. Use a cable that can carry data: many cheap cables only charge. " + either("Windows plays a sound when it notices the device.", "Sona Linux plays a sound when it notices the device.")


def usb_switch(do):
    return (f"In Developer options, {do['find']} USB debugging. It is under the heading Debugging. {do['on']}. "
            f"A question opens: Allow USB debugging? {do['Find']} OK and {do['open']}." + ("" if do is EYES else " Go back to USB debugging to check: you hear on."))


def wifi_steps(do, remote):
    hold = "" if do is EYES else (" To hear the code digit by digit, " + ("listen to it again by moving up and down once." if remote else "choose the reading control Characters and swipe down once for each digit."))
    return [
        "The device and this PC must be in the same home network.",
        f"In Developer options, {do['find']} Wireless debugging. " + ("Press OK." if remote else
         f"On most phones the name and the switch next to it are two things: {do['open']} the name, not the switch. That opens its own page.") +
        f" There {do['find']} Use wireless debugging. {do['on']}. A question about this network opens: choose Always allow on this network, then Allow.",
        f"On the same page {do['find']} Pair device with pairing code, and {do['open']}. A window opens with a six digit pairing code, followed by an IP address and port." + hold,
        "Leave that window open, and do not let the device lock itself.",
        "On this PC, in this program: press Tab until you reach the button Find devices on the network, and press Enter. Choose the device that is ready to pair. "
        "The address is filled in for you and you are in the field Pairing code. Type the six digits and press Enter. If the search finds nothing, type the address and port yourself in the field Pairing address.",
        "When you hear Paired, press Find devices on the network again, choose the device that is ready to connect, and press Enter in the field Connection address. "
        "You can also type that address yourself: it is on the Wireless debugging page of the device, and its port is not the pairing port.",
        "Pairing is needed only once. The port of the connection address changes, so search again next time.",
    ]


WIFI_OLD = "Android 10 and older have no Wireless debugging. Connect once with a USB cable, then press the button Switch this USB device to Wi-Fi in this program. That lasts until the device restarts."


# ----- phones and tablets ------------------------------------------------------------------------------------------------

def _open_settings(do):
    if do is EYES:
        return "Open Settings."
    return "Open Settings. The quickest way is to ask the phone's assistant: open Settings. Or find Settings in the list of all apps and double tap it."


def _build(do, place, name="Build number"):
    first = f"{do['searchbox']}. {do['typeit'].format(words=name.lower(), result=name)}. That brings you to the page {place}." if do["searchbox"] else ""
    return [first + (f" Without search: open {place} yourself. It is near the end of the Settings list." if first else ""),
            f"{do['Find']} {name}. Then {do['seven']}. After some presses you hear that you are a few steps away from being a developer.",
            "If the device asks for your PIN or password, type it and confirm. " +
            ("At the end it shows: You are now a developer." if do is EYES else "At the end you hear: You are now a developer. If you hear No need, you are already a developer, that is fine too.")]


def _options(do, place):
    way = f"Open Settings again. {do['searchbox']}. {do['typeit'].format(words='USB debugging', result='USB debugging')}. This opens Developer options." if do["searchbox"] else ""
    return f"{way} Without search: {place}".strip()


def phone(do, _remote):
    return ([_open_settings(do), *_build(do, "About phone, or About tablet"), _options(do, "Developer options is in Settings, System. On some devices it is the last item of the main Settings list.")],
            [usb_switch(do), CABLE, allow(do, False)], wifi_steps(do, False) + [WIFI_OLD], [])


def samsung(do, _remote):
    return ([_open_settings(do), *_build(do, "About phone, Software information"), _options(do, "Developer options is now the last item of the main Settings list.")],
            [f"First turn Auto Blocker off, because it blocks commands and app installs over USB. In Settings, open Security and privacy. {do['Find']} Auto Blocker and {do['open']}. If the switch is on, turn it off.",
             usb_switch(do), CABLE, allow(do, False)], wifi_steps(do, False), ["You can turn Auto Blocker on again when you are finished."])


def xiaomi(do, _remote):
    return ([_open_settings(do), *_build(do, "About phone", "OS version, or MIUI version"), _options(do, "Developer options is in Settings, Additional settings.")],
            [usb_switch(do), f"A little further, {do['find']} USB debugging (Security settings). {do['on']}. Without it, this PC cannot give permissions or press buttons. Xiaomi asks you to sign in to a Mi account, and sometimes for a SIM card.",
             f"Also {do['find']} Install via USB. {do['on']}. Without it, app installs are refused.",
             "Xiaomi shows warnings with a countdown. The button to continue works only after the countdown, about ten seconds.", CABLE, allow(do, False)], wifi_steps(do, False), [])


def oppo(do, _remote):
    return ([_open_settings(do), *_build(do, "About device, Version", "Build number, or Version number"), _options(do, "Developer options is in Settings, Additional settings, or in System and updates.")],
            [usb_switch(do), f"Near the end of Developer options, {do['find']} Disable permission monitoring. {do['on']}. Without it, this PC cannot give permissions.", CABLE, allow(do, False)], wifi_steps(do, False), [])


def huawei(do, _remote):
    return ([_open_settings(do), *_build(do, "About phone"), _options(do, "Developer options is in Settings, System and updates.")],
            [usb_switch(do), f"If you hear Allow ADB debugging in charge only mode, turn that on too.", CABLE, allow(do, False)], wifi_steps(do, False),
            ["Devices with HarmonyOS NEXT do not run Android, so adb cannot control them."])


def firetablet(do, _remote):
    return ([_open_settings(do), f"{do['Find']} Device Options and {do['open']}. On some tablets open About Fire Tablet inside it.",
             f"{do['Find']} Serial number. Then {do['seven']}.", f"Go back. {do['Find']} Developer Options and {do['open']}."],
            [usb_switch(do), CABLE, allow(do, False)], [WIFI_OLD], [])


# ----- devices with a remote control -----------------------------------------------------------------------------------

def tv(do, remote):
    return (["Press Home on the remote. Then press Up until you hear nothing new, and Right until you hear Settings. Press OK. Some remotes have a button for it, and you can also ask the assistant on the remote: open Settings.",
             f"{do['Find']} System and {do['open']}. Then {do['find']} About and {do['open']}. On older TVs the way is Device Preferences, then About.",
             f"{do['Find']} Android TV OS build, or Build. It is the last or nearly the last item. Then {do['seven']}. After some presses you hear that you are a few steps away from being a developer, and at the end: You are now a developer.",
             f"Press Back once. {do['Find']} Developer options and {do['open']}."],
            [f"In Developer options, {do['find']} USB debugging. {do['on']}, and answer the question with OK.", "Most TVs and boxes cannot be connected with a USB cable. Use Wi-Fi in that case: choose it above.", allow(do, True)],
            wifi_steps(do, remote) + ["Some TVs and boxes have no pairing code, only USB debugging, ADB debugging or Network debugging. Turn that on. Read the IP address in Settings, Network and Internet, your network. "
                                    "In this program type that address with port 5555 in the field Connection address, for example 192.168.1.30:5555, and press Enter.", allow(do, True)],
            ["To turn TalkBack on or off on Android TV and Google TV, hold Back and Down together for three seconds. If nothing happens, the shortcut is turned off: ask the assistant on the remote to turn on TalkBack."])


def firetv(do, remote):
    return (["Press Home on the remote. Press Up until you hear nothing new, then Right until you hear Settings, and press Select. Select is the button in the middle of the ring. These steps call it OK.",
             f"Move Right or Down until you hear My Fire TV, or Device and Software, and {do['open']}. Then {do['find']} About and {do['open']}.",
             f"{do['Find']} the name of your Fire TV. It is the first item. Then {do['seven']}. At the end you hear that you are already a developer, or No need.",
             f"Press Back once. {do['Find']} Developer options and {do['open']}."],
            ["Fire TV has no debugging over a normal USB cable. Choose Wi-Fi above."],
            [f"In Developer options, {do['find']} ADB debugging. {do['on']}.", f"Also open Install unknown apps in the same list. It is needed only for apps that install other apps; installing from this PC works without it.",
             f"Go back to About, {do['find']} Network. The IP address is read after the name of your Wi-Fi network.",
             "In this program, type that address with port 5555 in the field Connection address, for example 192.168.1.40:5555, and press Enter.", allow(do, True)],
            ["To turn VoiceView on or off, hold Back and Menu together for two seconds. They are in the row of three buttons just below the ring: Back is the left one, Home the middle one, Menu the right one.",
             "The newest Fire TV sticks run Vega OS. That is not Android, so adb cannot control them."])


def box(do, remote):
    return (["Open Settings with the remote.", f"{do['Find']} About. It can be inside Device Preferences or System. Then {do['open']}.",
             f"{do['Find']} Build or Build number. Then {do['seven']}.", f"Press Back. {do['Find']} Developer options and {do['open']}."],
            [f"{do['Find']} USB debugging or ADB debugging. {do['on']}.", "Some boxes need a USB A to A cable in one special socket. Wi-Fi is easier.", allow(do, True)],
            [tv(do, remote)[2][-2], *wifi_steps(do, remote)],
            ["Many cheap boxes have no screen reader in them. You can install one from this PC: connect the box, then use the Sideload apps page. "
             "If the box is silent and nobody can help, some boxes have debugging turned on already: try to connect to its address with port 5555.",
             "To start TalkBack, try holding Back and Down together for three seconds."])


# ----- other devices ------------------------------------------------------------------------------------------------------

def watch(do, _remote):
    return (["On the watch, open Settings from the list of apps.", f"{do['Find']} About watch, or System and then About. {do['Open']}. On Samsung watches also open Software information.",
             f"{do['Find']} Build number, or Software version. Then {do['seven']}.", f"Go back to the start of Settings. {do['Find']} Developer options and {do['open']}."],
            ["Most watches have no USB data connection. Choose Wi-Fi above."],
            ["Keep the watch on its charger. It must be on Wi-Fi itself, not only connected to the phone by Bluetooth.", f"In Developer options, {do['find']} ADB debugging. {do['on']}.", *wifi_steps(do, False)[1:]], [])


def car(do, _remote):
    return (["In the car, open Settings, System, About.", f"{do['Find']} Build number. Then {do['seven']}.", "Developer options is now in System."],
            ["Turn on USB debugging. Many car makers block this.", CABLE, allow(do, False)], wifi_steps(do, False),
            ["Android Auto is something else: it is an app on the phone. For Android Auto, connect the phone."])


def headset(do, _remote):
    return (["Create a free developer account with the headset's maker, on its website.", "In the maker's phone app, choose the headset, then Headset settings, Developer mode, and turn it on. The phone app works with the phone's own screen reader.", "Restart the headset."],
            [CABLE, "The question Allow USB debugging appears inside the headset. Headsets have little or no speech, so you may need help from somebody who can see. Choose Always allow from this computer, so that it is needed only once."],
            ["Connect once with a USB cable, then press the button Switch this USB device to Wi-Fi in this program."], [])


def chromebook(_do, _remote):
    only = "A normal Chromebook accepts adb only from its own Linux environment, not from another PC."
    return (["On the Chromebook, open Settings, About ChromeOS, Linux development environment, and turn it on. ChromeVox, the Chromebook's screen reader, is turned on with Ctrl+Alt+Z. Move with Tab and press Enter.",
             "Then open Develop Android apps and turn on ADB debugging. The Chromebook restarts."], [only], [only], [])


def emulator(_do, _remote):
    return (["Start the emulator on this PC. Android Studio's emulators have debugging turned on already."], ["Nothing to connect. The emulator appears in the device list by itself."],
            ["Other emulators have an ADB switch in their settings and show an address there, usually 127.0.0.1:5555. Type it in the field Connection address and press Enter."],
            ["The page Other Android tools for this PC can start an emulator. TalkBack is not part of every emulator image."])


DEVICES = [      # (id, name, steps, how it is used)
    ("phone", "Phone or tablet, most makers", phone, "touch"), ("samsung", "Samsung Galaxy phone or tablet", samsung, "touch"), ("xiaomi", "Xiaomi, Redmi or POCO", xiaomi, "touch"),
    ("oppo", "Oppo, Realme or OnePlus", oppo, "touch"), ("huawei", "Huawei or Honor", huawei, "touch"), ("firetablet", "Amazon Fire tablet", firetablet, "touch"),
    ("tv", "TV or set-top box with Google TV or Android TV", tv, "remote"), ("firetv", "Amazon Fire TV", firetv, "remote"), ("box", "Other TV box, projector or media player", box, "remote"),
    ("watch", "Wear OS watch", watch, "touch"), ("car", "Car with Android Automotive", car, "touch"), ("headset", "Virtual reality headset, for example Meta Quest", headset, "other"),
    ("chromebook", "Chromebook", chromebook, "other"), ("emulator", "Emulator on this PC", emulator, "other"),
]
TROUBLE = [
    "Try another cable and another USB socket.",
    "Unlock the device. Open the notifications, activate the one about USB, and choose File transfer.",
    "No question about USB debugging? In Developer options choose Revoke USB debugging authorizations, confirm, then unplug the cable and plug it in again.",
    either("Windows normally needs no driver. If it does, install the USB driver from the maker of the device. A PC with an ARM processor needs an ARM64 driver; if there is none, use Wi-Fi.",
          "Linux needs no driver. If this program says that Linux does not let you use the device over USB, unplug the device and plug it in again. If that does not help, use Wi-Fi."),
    "Press F5 to look again, and F2 to hear which device is connected.",
]


def names() -> list:
    return [d[1] for d in DEVICES]


def reader_names() -> list:
    return [r[1] for r in READERS]


def _commands(kind, reader):
    """The commands a person needs on the device, before the steps."""
    if reader == "none" or kind == "other":
        return []
    if kind == "remote":
        return ["Move with the arrow buttons of the remote. OK, the button in the middle, activates. Back goes back, Home goes home.", "The screen reader speaks each item as you reach it."]
    note = next(r[2] for r in READERS if r[0] == reader)
    return GESTURES.get(reader, BASIC) + ([note] if note else [])


def instructions(index: int, connection: int, reader: int = 0, pc: str = "") -> str:
    """The whole text for one device, one way to connect and one screen reader. pc is the screen reader on this PC, if known."""
    _id, name, make, kind = DEVICES[index]
    reader_id, reader_name, _note = READERS[reader]
    do = REMOTE if kind == "remote" else EYES if reader_id == "none" or kind == "other" else TOUCH
    if kind == "remote" and reader_id == "none":
        do = {**REMOTE, "find": "go to", "Find": "Go to", "on": "Press OK to turn it on"}
    developer, usb, wifi, notes = make(do, kind == "remote")
    spoken = "" if reader_id == "none" or kind == "other" else f", with {reader_name}"
    lines, number = [f"{name}, {CONNECTIONS[connection]}{spoken}."], 0
    lines += [PC_KEYS.get(pc) or "Read this text with the arrow keys, or let your PC's screen reader read all of it.",
              "Your place in this text is kept: do a step on the device, then come back here and go on."]
    commands = _commands(kind, reader_id)
    if commands:
        lines += ["", "Commands on the device", *commands]
    for title, steps in (("Developer mode", developer), ("USB debugging" if connection == 0 else "Wi-Fi debugging", usb if connection == 0 else wifi)):
        lines += ["", title]
        for step in steps:
            if step:
                number += 1
                lines.append(f"{number}. {step}")
    if notes:
        lines += ["", "Good to know", *notes]
    if connection == 0 and kind != "other":
        lines += ["", "If the device does not appear", *TROUBLE]
    return "\n".join(lines)


# ----- after a factory reset ---------------------------------------------------------------------------------------------

FIRST_SPEECH = {        # how speech starts in the first setup; from Google's and Amazon's help pages
    "touch": ["Then its first setup starts. Nothing speaks yet. Hold both volume buttons for three seconds. When you hear a question or an alert, let go and hold them for three seconds once more. You hear that TalkBack is on.",
              "If you hear nothing, wait five minutes and try again, because the reset may still run. On many devices another way works too: hold two fingers still on the screen, a little apart, until you hear TalkBack.",
              "Go through the setup: swipe right to the next item, double tap to activate."],
    "firetablet": ["Then its first setup starts. Nothing speaks yet. Press the power button three times quickly. You hear that VoiceView is on.",
                   "If you hear nothing, wait five minutes and try again, because the reset may still run.", "Go through the setup: swipe right to the next item, double tap to activate."],
    "tv": ["Then its first setup starts. Nothing speaks yet. On the remote, hold Back and Down together for three seconds. When you hear a question or an alert, let go and hold them for three seconds once more. You hear that TalkBack is on.",
           "If you hear nothing, wait five minutes and try again. The remote may have to be paired first: press any of its buttons, or do what its guide says.", "Go through the setup with the arrow buttons and OK."],
    "firetv": ["Then its first setup starts. Nothing speaks yet. On the remote, hold Back and Menu together for two seconds. You hear that VoiceView is on.",
               "If you hear nothing, wait five minutes and try again. The remote may have to be paired first: hold its Home button for ten seconds.", "Go through the setup with the arrow buttons and Select, the button in the middle of the ring."],
    "other": ["Then its first setup starts. How speech starts there is different on watches, headsets, cars and Chromebooks: the maker's guide says how, or the phone app that belongs to the device."],
}


def after_reset(kind: str = "phone", fire: bool = False) -> str:
    """What to do when the device is erased. kind is from device.kind_of, fire is true for Amazon's devices."""
    way = ("firetv" if fire else "tv") if kind == "tv" else "other" if kind in ("watch", "car", "headset", "chromebook") else "firetablet" if fire else "touch"
    steps = ["Leave the device alone and leave it on power until it has finished. It takes from two to fifteen minutes, and the device restarts by itself. With a USB cable, this program tells you when " + either("Windows", "Linux") + " notices the device again.",
             *FIRST_SPEECH[way],
             "Android can ask for the account that was on the device, or for its PIN from before. That is Android's protection against theft. Type them in; this program cannot skip that question.",
             "To use this program with the device again, turn on debugging again. The Device and setup page has the steps.",
             "Then sideload your screen reader and speech engine, press F8 to set them up, and on the Check-up page press Put settings from a file on this device, to get your saved accessibility settings back."]
    return "\n".join(f"{n}. {step}" for n, step in enumerate(steps, 1))
