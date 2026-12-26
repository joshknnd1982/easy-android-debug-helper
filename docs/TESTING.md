# What was tested, and how

There was no Android device. Everything that needs one was tested with a simulated phone, and by reading Android's source code. Reports from real devices are very welcome.

## Tests that run for every change

GitHub runs these on Windows machines with 64-bit, 32-bit and ARM64 versions of the program. `python tests/run_all.py` runs the first three groups on your own PC, on a hidden desktop.

- **Engine tests.** A simulated phone answers like Android does. It checks speech rescue and its undo, the setup of a new screen reader and speech engine, also when Android blocks it, the app crashes, or the app is no screen reader at all, the volume key shortcut after each of these, all kinds of screen reader access, sideloading of single, split and bundled apps, devices that wait for permission, tool downloads with a wrong checksum, and that the log hides private things.
- **Tests for full access and taking back.** The simulated phone gets full access and more changes, then everything is taken back, and its whole state must be exactly as before. Also: the first state counts after several setups, speech is on before anything is taken away, the old screen reader was removed or does not start, the cable is pulled in the middle, Android refuses, the person stops, the program was closed in between, the phone was erased, and the record file is damaged. Every kind of access that the program can give must be one it can take back.
- **Command tests.** Every command that Google's adb and fastboot name in their own help is in the program. Every command that can delete something asks first.
- **Instruction tests.** For every device, connection and screen reader, the steps are complete, use the right gestures or remote control buttons, and hold no words that need sight.
- **Window tests.** Every control on all pages gets its name through the interface that screen readers use, and it is the same as its label. The real Tab key reaches every control in reading order. Every documented key does what the Help window says.
- **Real key presses.** On GitHub's machines only, because it takes over the keyboard.
- **Document tests.** The keys, pages and commands in the documents are the same as in the program.
- **Build and installer.** The finished program opens all its pages. The installer is run, the program is started with Google's real adb, closed, updated, and uninstalled while it runs. Nothing may stay behind.

## Checked by hand while making version 1.0.0

- Google's real adb: download with checksum, start and stop of its server, device list, help texts.
- Reading real screen reader app files: name, permissions, accessibility services, processor kinds. SandFly and SReader are recognized as screen readers from their files alone.
- Setting names, permission rules, speech engine choice and the rules for accessibility services in the source code of Android 17.
- A run of the window with a simulated phone that changed pages and ran commands without pause, to look for crashes. One crash was found and fixed: a waiting timer of a closed window.

## Checked in Android's source code for version 1.1.0

- Who may read notifications and change Do Not Disturb is asked from the notification service, because Android 12 and later do not write all of it into the settings.
- The hidden functions setting, Data Saver exceptions by app number, the order in which an app switch is reported for the app and for its number, which permissions the shell may give and take, that Android ends an app when a permission is taken away, and that it starts an accessibility service again afterwards.

## Not tested

- Any real phone, tablet, TV, box, watch, car or headset.
- Speech output with JAWS. JAWS was not on the test PC. The connection it uses was tested with another Windows part.
- 32-bit Windows 10 itself. The 32-bit program was tested on 64-bit Windows.
- Windows 10. The test machines have Windows 11 and Windows Server. The program uses nothing that Windows 10 does not have.
