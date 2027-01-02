# What was tested, and how

There was no Android device. Everything that needs one was tested with a simulated phone, and by reading Android's source code. Reports from real devices are very welcome.

## Tests that run for every change

GitHub runs these on Windows machines with 64-bit, 32-bit and ARM64 versions of the program. `python tests/run_all.py` runs the first three groups on your own PC, on a hidden desktop.

- **Engine tests.** A simulated phone answers like Android does. It checks speech rescue and its undo, the setup of a new screen reader and speech engine, also when Android blocks it, the app crashes, or the app is no screen reader at all, the volume key shortcut after each of these, all kinds of screen reader access, sideloading of single, split and bundled apps, devices that wait for permission, tool downloads with a wrong checksum, and that the log hides private things.
- **Tests for full access and taking back.** The simulated phone gets full access and more changes, then everything is taken back, and its whole state must be exactly as before. Also: the first state counts after several setups, speech is on before anything is taken away, the old screen reader was removed or does not start, the cable is pulled in the middle, Android refuses, the person stops, the program was closed in between, the phone was erased, and the record file is damaged. Every kind of access that the program can give must be one it can take back.
- **Tests for the device pages.** A sample screen must come out in the order, with the names and states that a screen reader would give; a tap must miss other buttons; passwords, PINs, texts and notifications must not reach the log or the command output. The check-up must change nothing while it looks, every fix must work, and each must be one that can be taken back, or say so. A strange settings file must do no harm.
- **Tests for errors.** Real error texts, taken from the source code of adb, fastboot, Android and scrcpy, must each give a plain sentence and a workaround, without technical words and without words that need sight. On GitHub's machines the same is done with errors that Google's real adb and fastboot make there.
- **Tests for uninstalling.** The simulated phone has bloatware, unknown apps, drivers and apps in use. Each must come to its right place, protected apps must stay even when the list on the PC is out of date, removed apps must come back, and speech must stay on. No app on the list of known apps may be an essential part.
- **Tests for normal speech and the repair.** Wrong values must become normal and come back with undo, the screen reader keeps its access after its settings were reset, a device that refuses gives a reason, and the command for one app's cache must ask for the Android version first.
- **Tests for the source of an app.** The commands that the device runs are run in a real shell with a pretended package manager: with apps of several files, on older Android versions, with refusals at each step, and with a new app that does not go in. Nothing may be removed when it would not work, and the old app and its speech must come back. With the simulated phone: every way to install, a device without Google Play, a device that forgets the source, the record of changes, and a screen reader that does not start after it was replaced.
- **Tests for the factory reset.** The simulated phone is erased in each of the three ways. Also: a manager forbids it, the order is taken but nothing happens, the erase page has other words, another language, a button that works only at the end of the text, a PIN on the way, a wrong PIN, or belongs to another app; Escape before and after the order; the device leaves while the question is open and another one is connected; a device that comes back with everything still on it. In each case the program must say what is true, and only the named device may be touched.
- **Tests for downloads.** A damaged file, a wrong checksum, a lost connection and a missing file must be told and leave nothing behind.
- **Permission explanations.** Every permission has one, no two are the same, and none has technical words.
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

- What uiautomator writes, its error texts, and that it pauses accessibility services while it reads; the form of the notification list; the names and values of the settings that the check-up reads.
- The 1569 explanations: those of all permissions that a PC can grant were read a second time, one by one. Of those that only the system uses, a sample was read again. Android describes some of these so briefly that the explanation cannot say more than the name does.

## Checked in Android's source code for version 1.2.0

- The error texts of the package manager, the activity manager, the settings command, adb, fastboot and scrcpy.
- How built-in apps are removed for one person and put back, and how an app's visible name can be asked for without installing anything.
- That `pm clear --cache-only` deletes all data up to Android 12, because the word is ignored there, and that later versions may never answer a PC. That `pm trim-caches` deletes caches, expired instant apps and left-over files of unfinished installations, and no personal data.
- The list of known built-in apps was compared with a public list. It was not tried on the devices that have these apps.

## Checked in Android's source code for version 1.3.0

- That a PC may name the source of an app only while it installs, and that Android 14 and later leave the name out without an error when that store is not on the device.
- That Android 15 and later also keep what kind of source an app has, that Android 14 and older refuse the option for it, and that who started the installation is noted apart.
- That Android 14 and later refuse to put an older version over a newer one, also when a PC asks for it.
- That the volume key shortcut asks a question at its first use, and which setting answers it.
- That adb ends as soon as neither USB debugging nor wireless debugging is on. So the one that carries the connection is turned off last.
- This was read in the source code of Android 8, 11, 14, 15 and the public code of March 2025. The newest code of Android 17 could not be read for this version.
- The four downloads were found on GitHub, with their checksums.

## Checked for version 1.4.0

- In Android's source code, from Android 7 to the newest public one: that adb itself has no right to erase a device, that it may make an app a device administrator, which errors Android hides from that app, who may open the erase page, and what the test mode keeps and changes.
- On Google's emulators with Android 7, 8, 9, 11, 13, 14, 15 and 16, on GitHub's machines: the helper app installs, becomes administrator, refuses before that, and can be removed again. Emulators have no recovery system, so none of them could finish a factory reset.
- **A real factory reset of Google's virtual phones**, which have a recovery system, with the program's own code, on GitHub's machines (`tests/device`, started by hand). Android 14 and Android 17: the helper app erased the phone without a tap, in less than a minute. Android 17: the erase page, operated by the program from the page System to the last button, and the test mode. Each time a file, a setting and the helper app were gone afterwards, and the phone had a new number.
- On the virtual phone with Android 14 the last button of the erase page does nothing, and the test mode is refused, because that phone lacks a storage area. The program said that nothing was erased, which was true.
- These trials found a mistake: the program took Android's message "Factory data reset, restarting" for a lock screen and said that nothing was erased. It is corrected, and has a test.
- The program on Windows was not connected to these virtual phones. They ran on Linux machines, with the same code for the reset, but without the window.
- How speech is started in the first setup comes from Google's and Amazon's help pages. It was not tried.

## Checked for version 1.4.1

- The log, with a made-up PIN and made-up text: `tests/test_engine.py` has the commands that set, remove and check a PIN, password or pattern, those that type text, and Android's answers to them. What is not private stays in the log.
- The built program, started with a log of an earlier version that had a PIN and a typed word in it: both were gone from the file afterwards, and the rest was still there.
- Escape and Cancel at the two questions whether the device speaks: nothing changes on the simulated phone.

## Checked on Linux for version 1.4.0

GitHub's Linux machines do this for every change on the branch `sona-linux` (`.github/workflows/nix.yml`).

- The Nix package is built without the internet, with the same versions of all parts as Sona Linux.
- The engine tests, document tests and window tests run on Linux too, with the same simulated phone.
- The installed program runs on a desktop without a screen. Every page is opened, the name and kind of each control are read from outside through the interface for screen readers, and must be the same as on Windows. The Tab key and the documented keys are pressed for real.
- The same with Linda running, and with Orca running. What they say is written down and compared with what is on the page. All documented keys reach the program beside them.
- A real Android 14 in Google's emulator: the program finds it, tells what it is, runs commands, explains an error, reads the screen and taps in it, installs an app so that it appears installed from Google Play, gives it a permission, takes that back, opens a shell and a scrcpy window, and uninstalls the app.
- These trials found mistakes that were corrected: a long text could end the program, Enter did nothing in some lists, a list told a screen reader the old state of a permission after it was given, and Orca did not read the text of message windows.

## Not tested

- A factory reset of a real device. In particular: whether makers such as Samsung, Xiaomi or Amazon let the helper app erase the device, what their own erase pages look like, and Android's test mode on a real phone.

- Whether a certain banking app is satisfied. No bank app was tried.
- Installing an app over itself, replacing an app and turning debugging off on a real device. The shell in the test is the one of Git for Windows, not the one of Android. The commands use only what both have.

- Which built-in apps a real device lets go, and what its maker calls them. Unknown apps of the maker are protected for that reason.
- Whether resetting a speech engine leaves it silent until its voice is downloaded again. The program warns of that.
- Tapping, scrolling, typing and unlocking from the Device screen page on a real device. In particular: that a tap from the PC works at once while a screen reader with explore by touch is on. This is how Android's source is understood, but nobody has tried it here.

- Any real phone, tablet, TV, box, watch, car or headset. That counts for Linux too, with a cable or without.
- The factory reset from the program on Linux.
- Speech output with JAWS. JAWS was not on the test PC. The connection it uses was tested with another Windows part.
- 32-bit Windows 10 itself. The 32-bit program was tested on 64-bit Windows.
- Windows 10. The test machines have Windows 11 and Windows Server. The program uses nothing that Windows 10 does not have.
