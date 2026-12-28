# Plan: Easy Android Debug Helper

This file turns the owner's rules in `claude.md` (r1 to r8) into work that can be checked. Work follows this file. When a decision changes, change `DECISIONS.md` in the same commit.

## What the app is

A Windows program, written in Python with wxPython, that puts `adb` and related Android command line tools behind labeled, screen-reader-friendly controls. The main window is one multi-page dialog. Ctrl+Tab moves between pages.

## Rules and how each one is met

### r1: audit adb and other useful headless tools

- Source of truth: the help text of the real `adb.exe` and `fastboot.exe` (37.0.3), and Android 17 source code. Not memory.
- Result: `ADB_AUDIT.md`.
- Check: a test compares every command word in adb's help with the catalog and fails when one is missing.

### r2: detect tools and devices, and help when they are missing

- Find platform tools in the app's own folder, PATH, the Android SDK folders and the WinGet folder.
- When missing: offer to install them from Google, with Google's checksum checked.
- Poll for devices. States: ready, waiting for permission, offline, recovery, sideload, bootloader.
- When adb sees nothing, ask Windows whether a phone is plugged in with debugging off, and say so by name.
- When nothing is connected, show steps for developer mode, USB debugging and wireless debugging for each kind of device.
- Nothing may depend on one person's PC: no fixed user paths.

### r3: categories in a multi-page dialog

- One page for each category. Each page has a command list, an explanation, labeled fields, a preview of the exact command and a Run button.
- Find (Ctrl+F) and Go to page (Ctrl+G) keep many pages quick to use.

### r4: every permission, with screen readers first

- Permission data is generated from Android's own manifest, plus the car and health lists.
- Permissions that only the connected device knows are read from it.
- Each permission says plainly whether this PC can grant it.
- A separate Screen reader access page gives a chosen screen reader the access that normally needs root or Shizuku, and can start Shizuku.

### Added by the owner: a new screen reader and speech engine without Android's screens

- After sideloading, notice screen readers and speech engines and offer to set them up. F8 does the same for installed ones.
- Order: remember the present state, speech engine first, then the restricted settings block, permissions and switches, and the service last.
- Check that the service really runs. If not, turn the old screen reader on again and say why.
- Ask the person whether the device speaks. No puts back the screen reader, its volume key shortcut and the speech engine. A failed or stopped setup does the same for the screen reader. Permissions stay with the new app, and the program says so.
- Works the same over USB and Wi-Fi.

### Added by the owner: full access without root or Shizuku

- One button and one key (F7) for the screen reader and the speech engine together. The ones in use are chosen already.
- Give everything that the app asks for and that adb may give: permissions, switches, exceptions from battery saving, Data Saver and freezing, listeners, Do Not Disturb, and Android's hidden functions.
- Say honestly what stays closed. Android's source code decides, not hope.
- Start the screen reader again afterwards and check that it runs.

### Added by the owner: take back all changes

- Before every command that changes something, read how it was and write it to a file on the PC. All jobs go through one place, so no page can forget it. This is also true for commands that are typed.
- Only the first state is kept. What is shown is the difference between the record and the device as it is now.
- Order: the right screen reader speaks and is checked, then all the rest, then the screen reader is started again and checked, then the device is read again. Only what is truly back is forgotten.
- A pulled cable, a refusal or a stop forgets nothing. It can be repeated.
- A way for changes that were never recorded: reset one app.
- A test makes sure that every kind of access the program can give can also be taken back.

### Added by the owner: instructions for screen reader users

- Every step on a device is written in the commands of the chosen screen reader, or in the buttons of the remote control, and says what will be heard.
- Nothing may depend on seeing the screen. A test goes through all devices, connections and screen readers and looks for such words.
- Gestures come from Google's TalkBack help and SandFly's user guide. Where a gesture could not be confirmed, the text says that the screen reader may differ.

### Added by the owner: every permission explained on request

- One explanation in plain English for each permission, kept in `eadh/data/plain.json`. It says what an app can do with it, and what that means for the person, without technical words. A test makes sure that none is missing, doubled or technical.
- Never spoken by itself. Ctrl+E speaks it; the read-only field after the list holds it.
- All permissions are in a list view with columns, the standard Windows control.

### Added by the owner: more help for blind Android users

- **Device screen**: the screen as a list, in screen reader order, with tapping, scrolling, typing and unlocking from the PC. Buttons without a name can be reported to the app's maker.
- **Notifications on the device**: read and copy them on the PC.
- **Check-up**: problems, tips and what is fine, with fixes that can be taken back. Accessibility settings can be saved to a file and put on another device.
- What is on the screen, in the notifications or typed there is private. It uses its own way to the device that writes nothing into the log or the command output. A test looks for it.

### r5: sideload one, many or a folder

- One list. Add files, add a folder, add subfolders. Install everything with one button.
- Read each APK to group split files. Accept .apk, .apks, .apkm and .xapk.
- One failure never stops the rest. Every failure gets a plain reason.

### r6: speech rescue

- One key (F9) from anywhere, and a command line switch.
- Choose a working built-in engine, turn it back on if disabled, set it as default, raise the volume if it is low, restart the screen reader, and check the result.
- Everything can be undone.
- A Prepare button makes sure the phone will still trust this PC on the day speech is lost.

- Normal speech (F3) for speech that is there but cannot be understood. Fix speech and sound problems (Ctrl+Shift+F) for caches, sound settings and the speech engine itself.

### Added by the owner for version 1.2.0

- Every error of adb and all other tools in plain English, with a workaround: `eadh/errors.py`.
- Uninstall apps and bloatware, but not important system apps and drivers: `eadh/removal.py`, `eadh/ui/removal_page.py`, `eadh/data/bloat.json`.
- After installing several screen readers and speech engines, ask which two to use together: `set_up` and `ask_setup` in `eadh/ui/main.py`.
- Put speech rate, pitch and volume back to normal: `normal_speech` in `eadh/rescue.py`.
- Clear caches and repair speech and sound settings: `eadh/repair.py`.

### Added by the owner for version 1.3.0: what a web installer can do, for every sideloaded app

The owner showed a web page that installs one screen reader from the browser, https://sandfly.dev/install. Its page and its script were studied. What it does over adb, and where this program has it:

- **Appear installed from Google Play.** The page installs with Google Play named as the source, and installs an app that is already there once more from its own files on the device. Here: `eadh/origin.py`, for every app. Screen readers and speech engines always get this, whichever command of the program installs them, and also with F7 and F8. A check box on the Sideload apps page is for all other apps. A page of its own is for apps that are on the device already.
- **Remove a newer installed version first**, and turn on again what was on. Here: `eadh/swap.py`, for every app, also when the installed one is signed with another key. It is asked after the installation, by name. The old app is copied first, and comes back when the new one does not go in.
- **Permissions that a PC can give.** Already here, for every screen reader (F7, F8).
- **Turn on the screen reader and turn off others.** Already here (F8).
- **The volume key shortcut**: leave it, the screen reader, or the app Shortcut Menu. Here: a choice in the F8 window. Android's question at the first use is answered beforehand.
- **Turn off USB debugging and Developer options when finished.** Here: `eadh/finish.py`, Ctrl+Shift+D.
- **Download the newest version.** Here: `eadh/downloads.py`, for the screen reader SandFly, Shortcut Menu and the speech engine eSpeak NG, from their makers.
- Check: tests for each with the simulated phone, also with a pulled cable, a refusal, a device without Google Play and an app that does not go in.
- Everything that can be taken back is in the record of changes. What cannot is said before it happens.

### Added by the owner for version 1.4.0: factory reset from the PC

- As automated and hands-off as possible: one button, one question, then the PC does everything. `eadh/reset.py`, `eadh/ui/reset_page.py`.
- Three ways that work without root: a helper app that is a device administrator (`helper`), the erase page in the device's own settings operated by the program, and Android's test mode as a choice.
- Before: say which device, that nothing can be brought back, the Google account and the battery; save the accessibility settings.
- After: how to start speech in the first setup, for each kind of device, and a message when Windows notices the device again or when it came back without being erased.
- A device that is not here: a button for Google Find Hub.
- Check: tests with the simulated phone for each way and each refusal, and a real erase of Google's virtual phone with the program's own code (`tests/device`).

### r7: any kind of device

- Detect phone, tablet, TV, set-top box, watch, car, headset and emulator.
- Pages for TV and set-top box, and for watch, car and other devices.
- Setup steps for each kind.

### r8: markdown plan

- This file, `ADB_AUDIT.md`, `DECISIONS.md`, `TESTING.md`.

## Accessibility rules for every control

1. Every control that takes focus has a text label created directly before it.
2. Tab order equals reading order.
3. No custom-drawn controls. No check list boxes, because their state is not reliably exposed.
4. Results are spoken through the screen reader as well as written in the output box.
5. Focus never moves by itself, except on a page change or when a field needs an answer.
6. Risky commands ask first, and No is the default answer.
7. No meaning is carried by color alone.

## Order of work

1. Data generator, then engine, then catalog, then pages.
2. Tests for the engine with a simulated device.
3. Accessibility check of every page through the same Windows interfaces that screen readers use.
4. Build, installer, install and uninstall check.
5. Public repository and the 1.0.0 release.

## Known limit

There was no Android device to test with. `TESTING.md` says exactly what was simulated.
