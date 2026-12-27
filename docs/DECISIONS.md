# Decisions and their reasons

1. **adb is started as a program, not reimplemented.** Google's own adb is the reference, and its updates bring new features. The device list comes from the adb server directly, because that needs no new process every few seconds.
2. **Platform tools are downloaded, not included.** Google's terms do not allow passing them on. The download is compared with Google's checksum.
3. **One page for each subject, all in one notebook control.** Ctrl+Tab is the key the owner asked for. Find and Go to page make many pages quick.
4. **Standard Windows controls only.** Screen readers know them. Check list boxes are left out, because their state is not always reported.
5. **The program speaks through the screen reader that is running.** NVDA by its controller client, JAWS by its own interface, Narrator by a Windows notification. A second voice would talk over the first.
6. **Universal by asking the device.** The program finds screen readers by their accessibility service and speech engines by their speech service. A list of names is only used to show a nicer name. New screen readers work without an update.
7. **A screen reader gets only what its manifest asks for.** Android refuses other permissions, and asking for them would only make error messages.
8. **A speech engine gets less than a screen reader.** It gets its own permissions and is kept from sleeping, but it is not allowed to capture the screen or see calls.
9. **One screen reader at a time.** Turning one on turns the other off. Two at once speak over each other and fight over gestures.
10. **Setting up a new screen reader ends with a check that it runs.** Android can accept the setting and refuse the service. Then the old one comes back, because a silent phone is the worst result.
11. **An app counts as a screen reader when it says so.** Its file must ask for explore by touch before it is suggested, and once it runs Android must report spoken feedback or explore by touch. So a password manager can never replace a screen reader. Names are only a third hint.
12. **Only the person can say whether a phone speaks.** The program asks, and No puts back the screen reader, its volume key shortcut and the speech engine. The new app keeps its permissions: they do no harm to speech, and the person may want to try again.
13. **Speech rescue has its own key and its own Start menu entry.** Somebody whose phone is silent should not have to look for anything.
14. **Three builds in one installer: x64, x86 and ARM64.** wxPython 4.3.2 is the last version with files for 32-bit Windows, so it is the pinned version for all three.
15. **The installer needs no administrator rights** and removes the whole program folder and the downloaded Android tools when it is uninstalled. Settings stay unless you choose to delete them.
16. **Risky commands ask first, with No as the default.** This is also true for commands typed on the Any command page.
17. **Instructions follow the chosen screen reader.** Gestures come from the maker's own guide. Where that was not possible, the steps use what all of them share, and say so.
18. **Full access means what adb may give, not more.** Shizuku without root has the same rights as adb, so a PC can give an app the permissions and switches that Shizuku would. It cannot stand in for Shizuku itself: a feature that was written for Shizuku still needs it. The program says so.
19. **With full access a speech engine gets all it asks for, but no screen capture and no one-time codes.** It does not need them to speak, so there is no reason for the risk.
20. **Hidden functions are a check box, on by default in the full access window.** It is one setting for all apps on the device, so the person must hear about it. It is taken back like everything else.
21. **The record of changes lies on the PC, by the device's serial number.** So it is the same over USB and Wi-Fi. A short mark made from Android's own number tells when a phone was erased. That number itself is not stored.
22. **Taking back puts speech first.** Android ends an app that loses a permission. So the screen reader that shall speak is on and checked before anything is taken away, and it is started again at the end. If it does not start, nothing else is touched.
23. **Some things stay when they carry the speech.** The switches that let a sideloaded screen reader be on, and a speech volume that was 0 before. The program says which ones.
24. **Taking back never cuts the connection.** Over Wi-Fi, wireless debugging stays on, because otherwise nobody could ask whether the device still speaks, or start the rescue. With a cable it goes back as the last thing.
25. **Installed apps are only removed when the person checks the box.** Removing an app deletes its data.
26. **Explanations of permissions wait until they are asked for.** Going through a long list must stay fast. So moving speaks only the name and what the PC can do; Ctrl+E or one Tab gives the rest.
27. **The explanations are written for this program, one for each permission.** Android's own texts are for programmers, and many permissions have none. For permissions that only the system uses, the explanation rests on Android's own text and name.
28. **The screen is read with Android's own uiautomator.** Nothing has to be installed on the device. The price: Android pauses the screen reader while it reads. The page says so before it happens. The short form is used, because it leaves out the same decoration that a screen reader leaves out.
29. **A tap goes to a place where no other button is.** Many list rows have a switch inside. The middle of the row can belong to the switch.
30. **A password is never shown, even when Android gives it.** The list only says that the field is filled in.
31. **The PIN is typed once and forgotten.** The field is emptied at once, and nothing is tried twice, because a device locks for longer after several wrong ones. The program does not claim that the device is unlocked; it reads the screen again.
32. **The check-up divides problems and tips.** Fix all does only the problems. A tip can be against what somebody likes, for example ending calls with the power button.
33. **A settings file may only hold known settings.** Everything else in it is ignored, and the present screen reader stays on when the one in the file is not on the device.
34. **Every error has a workaround, also an unknown one.** All texts for errors are in `eadh/errors.py`, so no page can show a bare error. When an error is not known, the program repeats the tool's own words and says that it does not know them. It never guesses a cause.
35. **What is important is decided twice.** First by name: parts of Android, drivers, and unknown apps by the maker of the device are protected. Then by asking the device what is in use: speech, keyboard, home screen, phone app, web view, device owner. This is asked again right before anything is removed.
36. **Bloatware is what the program knows, not what it guesses.** `eadh/data/bloat.json` was written for this program and compared with a public list, so that nothing is in it that the public list calls risky. An unknown app is never called bloatware.
37. **Built-in apps are removed for the person, never from the system.** So they can always come back. When a device refuses, the app is turned off instead.
38. **Normal speech means Android's own values.** The settings for rate, pitch and language are deleted instead of set to 100, because without them Android uses its own. The volume goes to 60 percent, because a full volume can be as hard to understand as a low one.
39. **The settings inside a screen reader are reset only after two questions.** A PC cannot read or change them one by one. Resetting deletes gestures and labels that somebody made with much work.
40. **Caches are cleared for all apps together.** Android's source code shows that a PC may not clear the cache of one app: up to Android 12 the command deletes all data, and later it can wait forever. `pm trim-caches` deletes only what Android itself may delete when space is short.
41. **The program does not send anybody to the recovery menu.** That menu does not speak, and one wrong choice in it erases the device. A restart is offered instead.
42. **With several new screen readers or engines the person chooses.** The program chooses a new one in each list at first, but it never starts without the answer.
43. **An app is installed over itself to change its source.** Android's source code shows that `pm set-installer` from a PC is refused, because a PC is not signed like Google Play. So the device installs the app again from its own files, in one command. This also works for apps made of several files.
44. **Screen readers and speech engines always name Google Play.** The owner asked for this, so there is no switch for it. For other apps there is a check box. An app that names a real store, for example F-Droid, keeps it with F7 and F8, because that store could not update it any more.
45. **The device is asked afterwards.** Newer Android versions drop the name of a store that is not on the device, without an error. So the program reads the source again and tells what is true. If a device refuses the option, the app is installed without it, because the app is more important.
46. **The limits are told.** Android also notes who started an installation, and that stays the PC. The program says so, and promises no banking app.
47. **Replacing an app is one command on the device, with a copy of the old app.** Between removing and installing, a device can be without its screen reader. A pulled cable must not leave it there.
48. **Turning debugging off is a step of its own.** It ends the only way in which this program can bring speech back. So it is never done as part of something else, and the question names F9.
49. **The program downloads apps only from their makers' own releases**, and only the ones on a short list in `eadh/downloads.py`. It compares each file with GitHub's checksum. Without a checksum it says so.
