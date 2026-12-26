# Changelog

What is new in each version, newest first.

## 1.1.0, 2026-12-26

- **New: full access with one button, without root and without Shizuku.** F7, Ctrl+Shift+A, or the first button on the Screen reader access page. Your screen reader and your speech engine get every permission and switch that they ask for and that Android accepts from a PC. The ones in use are already chosen. How to test: connect the phone, press F7, and press Give full access now. You hear how many kinds of access each of them has. Then open the Screen reader access page: the items say on.
- **New: take back all changes and start over.** The program now writes down how your device was before it changes something. Ctrl+Shift+Z puts everything back: permissions, app switches, settings, volumes, the speech engine and the screen reader. Speech comes first, and you choose whether the speech from before or the present one stays. How to test: press F7 and give full access. Then press Ctrl+Shift+Z, listen to the list, and press Take back now. The device still speaks, and the Take back changes page says No changes by this program.
- **New page: Take back changes.** It lists every change that is still there. You can take back one of them, or all. How to test: press Ctrl+6. Choose a change and press Enter. The program asks, and after Yes the change is gone from the list.
- **New: reset one app.** For access that version 1.0.1 or older gave, because it was not written down. How to test: on the Take back changes page press Reset one app and choose your screen reader. You hear how many rights were taken away. It still speaks.
- **New: two more kinds of access.** Use the internet while Data Saver is on, and open its own windows at any time, on Android 14 and later. How to test: on the Screen reader access page both are in the list, with on or off.
- **Better: Turn on everything gives more.** Rights that Android keeps as a switch, not as a permission, are now turned on for every such right the app asks for. Shizuku is no longer mentioned when it is not installed. How to test: press Turn on everything on the Screen reader access page and read the command output with F6.
- **Fixed: Control Do Not Disturb always said off on Android 12 and later.** The access was given, but these versions do not write it where the program looked. Now it asks Android's notification service. How to test: on the Screen reader access page choose an app that asks for this access and turn it on. The item says on.

## 1.0.1, 2026-12-26

- **Fixed: the volume keys start your old screen reader again.** When you set up a new screen reader and the setup failed, was stopped, or you answered that the device does not speak, holding both volume keys still started the new one. Now the shortcut goes back together with the screen reader. How to test: press F8, set up another screen reader, and answer No to the question whether the device speaks. Then hold both volume keys on the device: your old screen reader goes off or on.
- **Clearer: what No puts back.** The question and the read me now say that the new app keeps the permissions it was given, and how to take them away. How to test: press F8, set up a screen reader, and listen to the question at the end.

## 1.0.0, 2026-12-26

The first release.

- **A multi-page window for adb.** 30 pages, more than 500 commands, all with labeled controls. How to test: start the program and press Ctrl+Tab. You hear the first control of each page.
- **Setup help for screen reader users.** The program finds or installs Google's Android tools, sees connected devices, and has the steps for developer mode, USB debugging and Wi-Fi debugging for 14 kinds of devices. The steps use the gestures of TalkBack, SandFly, SReader and others, or the buttons of a TV remote, and say what you will hear. How to test: start it without a device and read Steps to turn on debugging on the first page. Choose another device or screen reader: the steps change.
- **Wi-Fi connections.** Pair, connect, find devices on the network, and switch a USB device to Wi-Fi. How to test: on the Device and setup page, type the address and code from the device's Wireless debugging screen and press Pair, then Connect.
- **A new screen reader and speech engine in one go.** After sideloading, the program offers to turn them on with all their access, over USB or Wi-Fi. It checks that the screen reader runs, and puts the old one back if it does not. How to test: sideload a screen reader and a speech engine, and press Set up now. For apps that are already installed press F8.
- **Screen reader access.** One button gives any Android screen reader all the access Android accepts from a PC, such as DUMP, WRITE_SECURE_SETTINGS and MANAGE_ONGOING_CALLS. How to test: on that page choose your screen reader and press Turn on everything. Then read the list: the items say on.
- **Speech rescue.** F9 sets a working speech engine and restarts the screen reader. How to test: with a connected phone press F9. The phone goes to its home screen and shows a notification called Speech test. Undo the last rescue puts everything back.
- **Prepare for a rescue.** The phone keeps trusting your PC. How to test: press Prepare for a rescue on the Speech rescue page. The program says that the phone will keep trusting this computer.
- **Sideload apps.** One file, many files or a folder, with .apk, .apks, .apkm and .xapk files. How to test: press Add a folder, choose a folder with apps, and press Install all. You hear each app and a sum at the end.
- **Permissions.** All 1569 permissions of Android 17, by category. How to test: on the Permissions page choose an app. You hear how many permissions it asks for and how many it has.
- **Any command.** Paste any adb command. How to test: type `adb devices` and press Ctrl+R.
- **Find.** How to test: press Ctrl+F and type screenshot.
- **Every kind of Windows 10 and 11 PC.** Builds for 64-bit, 32-bit and ARM64, in one installer. How to test: install it. Save problem report writes the kind of processor in the first line of the log.
- **Log and problem report.** How to test: press Save problem report. The program says where the file is.
