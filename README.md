# Easy Android Debug Helper

By Josh Kennedy. Free and open source, MIT License.

Easy Android Debug Helper is a Windows program that makes `adb`, the Android Debug Bridge, easy to use without typing commands. It was made for blind people first: every control has a name, everything works from the keyboard, and results are spoken by the screen reader you already use on your PC. NVDA, JAWS and Narrator all work.

It does thirteen things that are hard to do any other way:

1. **It gives your phone's screen reader and speech engine full access, without root and without Shizuku.** One button, or F7, turns on every permission and switch that Android accepts from a PC, for any Android screen reader and speech engine.
2. **It sets up a new screen reader and speech engine for you.** Install the files from your PC, answer one question, and the new screen reader is on, with all its access. You do not have to go through Android's accessibility and permission screens.
3. **It brings speech back when a phone goes silent.** If you chose a speech engine that does not work, connect the phone and press F9. If it speaks but you cannot understand it, F3 puts speech rate, pitch and volume back to normal. If sound stutters or comes from one side only, Ctrl+Shift+F clears caches and repairs the sound settings.
4. **It takes back what it changed.** The program remembers how your device was. Ctrl+Shift+Z puts it all back, so you can start over.
5. **It installs one app, many apps, or a whole folder of apps at once.**
6. **It explains every Android permission in plain English, when you ask.** All 1569 are in one list. Press Ctrl+E to hear what the selected one does.
7. **It lets you use the device from your PC when it does not speak or its touch screen is broken.** The Device screen page reads what is on the screen into a list. Enter taps the selected item. You can also type, scroll and unlock the device. Another page reads the notifications.
8. **It checks whether speech, sound and the screen reader are in order**, puts right what is not, and takes your accessibility settings to a new phone.
9. **It explains every error in plain English and says what you can do.** That goes for adb, fastboot, commands on the device, and Windows itself.
10. **It uninstalls apps, also bloatware that came with the device**, and keeps you from removing what the device or your speech needs. Built-in apps can be put back.
11. **It lets you choose which screen reader and speech engine to use together** when you installed several.
12. **It makes apps from files appear installed from Google Play**, for banking apps and others that ask which store an app came from. Screen readers and speech engines get this by themselves.
13. **It erases a device from your PC**, so that it is like new. You press one button and answer one question; you do not have to touch the device.

It also puts more than 500 adb, shell and fastboot commands on pages, by subject. It works with phones, tablets, TVs, TV set-top boxes, watches, cars, headsets and emulators.

- [Download the newest version](https://github.com/joshknnd1982/easy-android-debug-helper/releases/latest)
- [What is new: the changelog](CHANGELOG.md)
- [All releases](https://github.com/joshknnd1982/easy-android-debug-helper/releases)
- [Report a problem or ask for something](https://github.com/joshknnd1982/easy-android-debug-helper/issues)

## Please read: how it was tested

The author has no Android device to test with. The program was tested with a simulated phone, with Google's real adb program, and by checking its commands in Android's own source code. The factory reset was also tried on Google's virtual phones with Android 14 and Android 17. The program has not yet been tried on a real phone, TV or watch by its author. If something does not work on your device, please open an issue. The Save problem report button writes a file that helps to find the cause.

## Which PCs it works on

Windows 10 and Windows 11, on every kind of processor:

- 64-bit Intel and AMD
- 32-bit Intel and AMD (Windows 10)
- ARM64, for example Snapdragon PCs

The installer holds a build for each kind and picks the right one. Nothing else is needed: Python is inside.

Two limits. Windows in S mode only runs programs from the Microsoft Store, so S mode must be turned off first. And a phone on a USB cable sometimes needs a driver from its maker; for ARM PCs some makers have none, so use Wi-Fi there.

## Install

1. Download the file that ends in `setup.exe` from the [newest release](https://github.com/joshknnd1982/easy-android-debug-helper/releases/latest).
2. Open it. Windows may say that it protected your PC, because the program is new and not signed with a paid certificate. Choose More info, then Run anyway. You can compare the file with the checksum in the release first.
3. Follow the steps. No administrator rights are needed.
4. The Start menu gets two entries: Easy Android Debug Helper, and Android speech rescue, which brings speech back as soon as a phone is connected.

There are also portable zip files, one for each kind of processor. Unpack one anywhere and start `EasyAndroidDebugHelper.exe`.

To remove the program, use Installed apps in Windows Settings. The whole program folder and the downloaded Android tools are deleted. It asks whether your settings should be deleted too; No is the default answer.

## Linux

The program also runs on Linux, with all its pages, commands and keys, and speaks through Linda or Orca. It is made for Sona Linux, and comes as a Nix package that holds adb, fastboot and scrcpy. [The page about Linux](linux/README.md) tells how to install it and what is different there. The rest of this read me names the Windows ways.

## First start

1. The program looks for Google's Android platform tools, which hold adb. If they are not on your PC, it offers to download them from Google and install them for you. The download is checked against Google's own checksum.
2. It looks for a connected device. If there is none, the **Device and setup** page has the steps for turning on developer mode, USB debugging and Wi-Fi debugging. The steps are written for people who use a screen reader; see the next part. Choose what kind of device you have: there are separate steps for most phones, Samsung, Xiaomi, Oppo, Realme, OnePlus, Huawei, Google TV and Android TV, Fire TV, other TV boxes, watches, cars, headsets, Chromebooks and emulators.
3. If Windows sees your phone but USB debugging is off, the program says so, with the phone's name.
4. The device asks: Allow USB debugging? Unlock it and wait until you hear the question. Swipe right to Always allow from this computer and double tap, then swipe right to Allow and double tap. On a TV, use the arrow buttons and OK.

After that the Status field says which device is ready. You can connect several devices and choose one in the Device list.

### Steps in the commands of your screen reader

On the Device and setup page you choose three things: the kind of device, USB or Wi-Fi, and which screen reader the device uses. The steps then say exactly what to do and what you will hear.

- For **TalkBack** and **SandFly**, the steps start with the gestures you need: next item, activate, scroll, back, home, moving by headings and searching the screen.
- For **SReader**, **Jieshuo**, **VoiceView** and others, the steps use the gestures they have in common: swipe right and double tap. They say where a screen reader may differ.
- For TVs and boxes, the steps use the buttons of the remote control, and say how to turn TalkBack or VoiceView on with the remote.
- If somebody who can see helps you, choose that. The steps then use ordinary taps.
- For your PC, the text begins with the key that makes NVDA, JAWS or Narrator read all of it.

No step depends on seeing where something is on the screen.

### Wi-Fi

The same page pairs with a device by its six digit code, connects to an address, finds devices on your network, and can switch a device from the USB cable to Wi-Fi with one button. This is the usual way for TVs, TV boxes and watches.

## Set up a new screen reader and speech engine

By hand, a screen reader that did not come from a store means many steps: allow restricted settings, find it in the accessibility settings, turn it on, confirm a warning, allow permission after permission, and choose the speech engine somewhere else. This program does it in one go, over USB or Wi-Fi:

1. On the Sideload apps page, add the files of the screen reader and the speech engine, and press Install all.
2. The program notices what they are and asks which screen reader and which speech engine to use together. You can install several of each at once: the window says how many are new, and has one list for screen readers and one for speech engines. A new one is already chosen in each. Press Set up now. The others stay on the device, and F8 brings the question back at any time.
3. It lifts the restricted settings block, gives the screen reader all the access it asks for, turns it on, turns the old one off, and makes the new speech engine the default.
   Both appear installed from Google Play from then on, when they name no store. See [Appear installed from Google Play](#appear-installed-from-google-play).
4. It checks that the new screen reader is really running. If Android did not start it, the old one is turned on again, its volume key shortcut is put back, and you hear the reason.
5. It also checks that the app really is a screen reader. A password manager or automation app has an accessibility service too, but it never replaces your screen reader.
6. It asks whether the device speaks. If you say No, your old screen reader, its volume key shortcut and your old speech engine come back. Then the program offers to open the new engine's app, because some engines need a voice to be downloaded first, and asks whether you want to choose another combination.

The new app stays installed and keeps the permissions it was given, also after No or a failed setup. That does not change how your device speaks. To take them away, press Ctrl+Shift+Z, see [Take back all changes](#take-back-all-changes-and-start-over), or remove the app on the Apps page.

In the same window you choose what holding both volume keys starts: the new screen reader, the same as now, or the app Shortcut Menu if it is on the device. Android normally asks a question at the first use of this shortcut, which a silent device cannot read to you. The program answers it beforehand.

For apps that are already on the device, press **F8** on any page.

Some limits are Android's own. A PC cannot finish an app's first start questions, for example a gesture choice or a tutorial; the program opens the app so you can answer them, now with speech. And on Android 17, **Advanced Protection** blocks accessibility apps that their maker did not mark as an accessibility tool. The program tells you when that is the reason.

## Full access without root or Shizuku

Press **F7** on any page, or the first button on the Screen reader access page. The phone does not have to be rooted, and nothing extra has to be installed on it.

1. Listen to what will happen. The screen reader and the speech engine that your device uses now are already chosen. You can choose others.
2. Press Give full access now.
3. Each of the two gets every permission it asks for that Android accepts from a PC, and the switches behind them: reading notifications, calls and messages, text that Android hides, floating windows, changing settings, working in the background without being put to sleep, using the internet while Data Saver is on, and more. The speech engine does not get access to the screen or to your one-time codes, because speaking does not need them.
4. If you leave the check box on, all apps on the device may also use Android's hidden functions. Some screen readers and tools need them for advanced features.
5. The screen reader is started again, because many apps look at their access only when they start. The program checks that it runs.

The access stays after a restart of the device. An app that is removed and installed again needs it again.

What this cannot do, honestly:

- Android keeps a few rights for apps that the phone's maker signed, for example pressing buttons inside other apps without the accessibility service, or recording the sound of all apps. adb cannot give them, and Shizuku cannot either. Only root could.
- If the maker of an app wrote a feature only for Shizuku, that feature still needs Shizuku. The Screen reader access page can start it from the PC.
- An app can only use what it was made for. The program gives the access; it does not add new features to a screen reader.

## Take back all changes and start over

Before the program changes something on your device, it writes down on your PC how it was. Press **Ctrl+Shift+Z** on any page to put everything back.

1. You hear a list of what will be put back.
2. If another screen reader or speech engine was on before, you choose what should speak afterwards: the speech from before, or what speaks now.
3. If the program installed apps, a check box asks whether they should be removed too. It is off.
4. Press Take back now. The screen reader that shall speak is started and checked first. If it does not start, the present one stays on and nothing else is touched.
5. Then permissions, app switches, exceptions from battery saving and Data Saver, access to notifications and Do Not Disturb, settings, volumes and the screen size go back to how they were. Apps that were turned off are turned on again.
6. At the end the program asks whether the device still speaks. No starts the speech rescue.

The **Take back changes** page shows the list at any time, also over Wi-Fi, and can take back a single change.

While the device is connected over Wi-Fi, wireless debugging stays on, because the connection would end. Connect it with a cable and press Ctrl+Shift+Z again to take that back too.

What cannot be taken back: files and app data that were changed or deleted, restarts, updates of apps that were already there, switches such as Wi-Fi on or off, and what you or an app changed on the device itself.

**Changes made with version 1.0.1 or older were not written down.** For those, use **Reset one app** on the same page. It takes away every right that a PC can take away from that app. The app stays installed, keeps its data, and asks again for what it needs.

The record is on the PC that made the change. If you use two PCs, take back on each of them. A phone that was erased starts with an empty record.

## Screen reader access

This page asks the device which apps are accessibility services, puts screen readers first, and shows what each one may do. Because it asks the device, it works with every Android screen reader, also with new ones. Names it knows already: <!-- readers: start -->
AudioRealm Reader, Backtalk, Backtalk (Aaron), Dianming, Ferda Screen Reader, Jieshuo (Commentary), Karsa, Nvdroid, Prudence, Ramtalk, SandFly, SReader, TalkBack, TalkBack (open source build), TalkBack (Samsung), Voice Assistant (Samsung), VoiceUnder
<!-- readers: end -->

**Turn on everything** gives the chosen app all of the access below that the app asks for, and then every other permission it asks for that a PC may grant. **Turn on everything for all screen readers** does this for each one on the device. You can also turn single items on and off.

When you turn on one screen reader, the program turns off another one that is running, so that two do not speak at once. Other accessibility services stay on.

For example, for SandFly this includes the same thing as these two commands, and more:

```
adb shell pm grant io.github.aaron_gh.sandfly android.permission.DUMP
adb shell appops set io.github.aaron_gh.sandfly MANAGE_ONGOING_CALLS allow
```

What it can turn on:

<!-- access: start -->
- **Turn the screen reader itself on**. Adds the app's accessibility service to the list of services that are on. This works without touching the screen.
- **Start it with the volume keys**. Holding both volume keys turns this screen reader on or off, also on the lock screen. On a TV remote it is usually Back and Down together.
- **Allow restricted settings**. Android 13 and later can block an app that was not installed from a store from becoming an accessibility service. This removes the block. Android's name: ACCESS_RESTRICTED_SETTINGS switch.
- **Change secure settings**. The most useful one. The screen reader can turn itself on again, switch the speech engine and change accessibility settings by itself. Android's name: WRITE_SECURE_SETTINGS.
- **Read system state**. Lets the screen reader ask Android for details that normal apps cannot see, such as the window or activity on the screen. Android's name: DUMP.
- **See and control phone calls**. The screen reader can know about calls in progress and answer, hang up or mute them. Android's name: MANAGE_ONGOING_CALLS switch.
- **Use Shizuku**. Shizuku lends an app some of the rights that adb has. The Shizuku app must be installed and running; the Start Shizuku button does that. Android's name: Shizuku permission.
- **Read the system log**. Some screen readers use the log to notice events that Android does not announce. Android's name: READ_LOGS.
- **See which app is in use**. Helps the screen reader know which app is in front, for settings that differ from app to app. Android's name: PACKAGE_USAGE_STATS, GET_USAGE_STATS switch.
- **Show windows on top of other apps**. Needed for on-screen menus, virtual screens and speech history windows. Android's name: SYSTEM_ALERT_WINDOW, SYSTEM_ALERT_WINDOW switch.
- **Draw accessibility overlays**. Lets the service draw its focus rectangle and its own touch areas. Android's name: CREATE_ACCESSIBILITY_OVERLAY switch.
- **Read the screen as a picture without asking**. Text recognition and picture description work without the Start recording question each time. Android's name: PROJECT_MEDIA switch.
- **Read notifications**. Turns on notification access, so messages can be read, kept in a history and dismissed.
- **Read notifications that hold one-time codes**. Android 15 and later hide login codes from notification readers. This shows them to the screen reader. Android's name: RECEIVE_SENSITIVE_NOTIFICATIONS switch.
- **Control Do Not Disturb**. The screen reader can read and change Do Not Disturb.
- **Show its own notifications**. Needed on Android 13 and later, also for its permanent notification. Android's name: POST_NOTIFICATIONS, POST_NOTIFICATION switch.
- **Never sleep to save battery**. Stops Android from pausing the screen reader. This is a common cause of a screen reader that goes silent.
- **Always allowed to run in the background**. Stops background limits for the app. Android's name: RUN_ANY_IN_BACKGROUND switch, RUN_IN_BACKGROUND switch, START_FOREGROUND switch.
- **Exempt from power, sleep and freezing limits**. Extra protection on Android 14 and later. Some phones refuse it; that does no harm. Android's name: SYSTEM_EXEMPT_FROM_POWER_RESTRICTIONS switch, SYSTEM_EXEMPT_FROM_HIBERNATION switch, SYSTEM_EXEMPT_FROM_SUSPENSION switch.
- **Use the internet while Data Saver is on**. Picture descriptions, translation and voice downloads also work in the background when Data Saver limits other apps.
- **Open its own windows at any time**. Android 14 and later stop apps from opening a window when they are not on the screen. A screen reader is almost never on the screen. Some phones refuse this; that does no harm. Android's name: SYSTEM_EXEMPT_FROM_ACTIVITY_BG_START_RESTRICTION switch.
- **Keep permissions even if the app is not opened**. Android takes permissions away from apps that look unused. A screen reader is rarely opened, so this protects it. Android's name: AUTO_REVOKE_PERMISSIONS_IF_UNUSED switch.
- **Use long presses of the volume keys**. The screen reader can receive a long press of a volume key, also when the screen is off. Android's name: SET_VOLUME_KEY_LONG_PRESS_LISTENER.
- **Use headset and media buttons**. The screen reader can receive headset and media buttons before music apps do. Android's name: SET_MEDIA_KEY_LISTENER.
- **Change the accessibility volume**. Speech volume can be changed apart from music volume. Android's name: AUDIO_ACCESSIBILITY_VOLUME switch.
- **Lower other sounds and use media buttons**. Needed to make music quieter while speech plays. Android's name: TAKE_AUDIO_FOCUS switch, TAKE_MEDIA_BUTTONS switch, PLAY_AUDIO switch.
- **Control sound from the background**. Newer Android versions limit sound control by apps that are not on the screen. Android's name: CONTROL_AUDIO switch, CONTROL_AUDIO_PARTIAL switch.
- **Read and write the clipboard**. For copying the last spoken phrase and reading what was copied. Android's name: READ_CLIPBOARD switch, WRITE_CLIPBOARD switch.
- **Change system settings**. Brightness, sounds, screen timeout and similar settings. Android's name: WRITE_SETTINGS switch.
- **Change settings of the Settings app**. Android 16 and later. Android's name: WRITE_SYSTEM_PREFERENCES switch.
- **Talk to braille displays and other USB or Bluetooth input devices**. Newest Android versions only. Direct access to HID braille displays. Android's name: ACCESS_HID switch.
- **Connect to Bluetooth devices**. Needed for braille displays and keyboards on Android 12 and later. Android's name: BLUETOOTH_CONNECT, BLUETOOTH_CONNECT switch.
- **Find Bluetooth devices**. Needed to find a new braille display on Android 12 and later. Android's name: BLUETOOTH_SCAN, BLUETOOTH_SCAN switch.
- **Precise location**. Older Android versions need it to find Bluetooth braille displays. Also used for Where am I commands. Android's name: ACCESS_FINE_LOCATION.
- **Approximate location**. Used by some screen readers to find Bluetooth devices. Android's name: ACCESS_COARSE_LOCATION.
- **Know when a call comes in**. Lets speech stop or change during calls, and lets the caller be announced. Android's name: READ_PHONE_STATE.
- **Answer and end calls**. For the gesture that answers or ends a call. Android's name: ANSWER_PHONE_CALLS.
- **Start phone calls**. For call commands inside the screen reader. Android's name: CALL_PHONE.
- **Read this phone's own numbers**. Tells SIM cards apart. Android's name: READ_PHONE_NUMBERS.
- **Read the call history**. Caller number for announcements on Android 9 and later. Android's name: READ_CALL_LOG.
- **Read contacts**. Speaks the caller's name in place of the number. Android's name: READ_CONTACTS.
- **Read text messages**. For screen readers that can read messages aloud. Android's name: READ_SMS.
- **Notice new text messages**. For announcing a new message. Android's name: RECEIVE_SMS.
- **Read the calendar**. For screen readers that speak the next appointment. Android's name: READ_CALENDAR.
- **Use the microphone**. For voice commands and dictation. Android's name: RECORD_AUDIO.
- **Use the camera**. For light detection and describing pictures. Android's name: CAMERA.
- **Find nearby Wi-Fi devices**. For features that work over a local connection. Android's name: NEARBY_WIFI_DEVICES.
- **Use the local network**. Newest Android versions ask for this before an app can reach a computer in the home. Android's name: ACCESS_LOCAL_NETWORK.
- **Read sound files**. For your own sound themes on Android 13 and later. Android's name: READ_MEDIA_AUDIO.
- **Read pictures**. For describing saved pictures on Android 13 and later. Android's name: READ_MEDIA_IMAGES.
- **Read shared files**. Sound themes, labels and backups on Android 12 and earlier. Android's name: READ_EXTERNAL_STORAGE.
- **Write shared files**. Backups on Android 10 and earlier. Android's name: WRITE_EXTERNAL_STORAGE.
- **Read and write all shared files**. For backups, scripts, sound themes and labels in your own folders on Android 11 and later. Android's name: MANAGE_EXTERNAL_STORAGE switch.
- **Turn the screen on**. The screen can wake for a call or alarm so it can be read. Android's name: TURN_SCREEN_ON switch.
- **Show full-screen alerts**. Calls and alarms over the lock screen. Android's name: USE_FULL_SCREEN_INTENT switch.
- **Use exact alarms**. Spoken clock and timers at the right minute. Android's name: SCHEDULE_EXACT_ALARM switch.
- **Install its own updates and add-ons**. For screen readers that update themselves or install add-ons. Android's name: REQUEST_INSTALL_PACKAGES switch.
- **Choose where sound plays**. Speaker, headset or Bluetooth. Android's name: MEDIA_ROUTING_CONTROL switch.
- **Work with the phone's other users**. Helps with work profiles and second users. Android's name: INTERACT_ACROSS_USERS.
- **Change language and screen configuration**. For language switching by the screen reader. Android's name: CHANGE_CONFIGURATION.
- **Turn animations off**. Fewer animations make focus faster. Android's name: SET_ANIMATION_SCALE.
- **Control screen brightness fully**. For a dark screen or screen curtain. Android's name: CONFIGURE_DISPLAY_BRIGHTNESS.
- **Read detailed battery information**. For speaking battery health and use. Android's name: BATTERY_STATS.
- **Allowed to be an accessibility service**. The basic switches behind every accessibility service. They are normally on. Android's name: BIND_ACCESSIBILITY_SERVICE switch, ACCESS_ACCESSIBILITY switch.
<!-- access: end -->

The page can also start Shizuku from the PC, and allow an app to use it.

Some rights stay closed to adb and to Shizuku: Android gives them only to apps signed by the phone's maker. The page names them. On some phones one more switch is needed first. Xiaomi: USB debugging (Security settings). Oppo, Realme and OnePlus: Disable permission monitoring. The program says so when it meets such a phone.

## Speech rescue

Press **F9** on any page, or start Android speech rescue from the Start menu. The program then:

1. reads which speech engine was set, and remembers it so that you can undo everything;
2. chooses a working engine: Google's, then another built-in one, then any other;
3. turns the engine on if it was turned off, or puts it back if it was removed;
4. sets it as the default engine, and repairs an impossible speech rate or pitch;
5. raises the accessibility and media volume if they are too low;
6. restarts the engine and the screen reader, or starts one if none is on;
7. wakes the screen and sends a test notification, so the phone says something.

Still silent? **Try the next engine** goes through all engines. You can also choose one from a list.

**Do this today: press Prepare for a rescue.** A silent phone cannot read you the question Allow USB debugging, so the phone must already trust your PC. Android forgets a PC after 7 days without a connection. Prepare removes that limit and remembers your present engine and screen reader.

If the phone never trusted your PC, ask the phone's assistant by voice to turn on TalkBack, or connect a keyboard to the phone and unlock it. Press Tab to move through Always allow from this computer, Cancel and Allow, Space to check the box, and Enter to choose Allow.

### Speech that you cannot understand

Press **F3** when the device speaks much too fast, too slow, too high, too low, too quiet or too loud. Speech rate and pitch go back to Android's own 100 percent, the speech language follows the phone, and the volume goes to the middle. The speech engine and the screen reader stay as they are.

Then the program asks whether you can understand the device. If you answer No, the cause is inside the screen reader, which has a speed, pitch, volume and voice of its own. A PC cannot change these one by one. So the program offers to reset the screen reader to how it was when it was new. This deletes your own gestures and labels in it, so it asks first. The screen reader keeps its access and is turned on again.

Undo the last rescue brings the former rate, pitch and volume back.

### Fix speech and sound problems

Press **Ctrl+Shift+F** when speech stops, stutters, crackles or comes from one side only. You choose what to do:

- **Speech settings back to normal**, the same as F3.
- **Sound settings back to normal**: the balance between left and right, Do Not Disturb when it is set to total silence or alarms only, and surround sound that is always on, which some TV speakers cannot play.
- **Clear the caches of all apps.** This deletes no personal data. You hear how much space is free again.
- **Reset the speech engine.** This deletes its settings and downloaded voices. It is off at first, and the program asks again before it does it.

At the end the program starts the speech engine and the screen reader again, asks whether speech and sound work, and offers to restart the device. Only a restart clears the memory of Android itself.

One thing a PC cannot do without root: wipe the system's cache partition. Only the recovery menu of the device can, and that menu does not speak. Many newer devices do not have this partition.

## Sideload apps

Add one file, several files, or a folder with all folders inside it, and press Install all.

- It accepts .apk files, and the bundles .apks, .apkm and .xapk.
- Files that are parts of the same app are found and installed together. For bundles, the parts for your device's processor are chosen.
- One failure never stops the rest. Each failure gets a reason in plain words, for example that a newer version is already installed.
- If a screen reader or speech engine is among them, the program offers to set it up afterwards. If there are several, you choose which two to use together.
- Options: give all permissions, allow older versions, allow test versions, allow very old apps, and make all apps appear installed from Google Play.

**Download a screen reader or speech engine** gets the newest file from its maker's own releases on GitHub and puts it in the list: the screen reader SandFly, its development build for testers, the app Shortcut Menu, and the speech engine eSpeak NG. For a watch it takes the file for watches. The download is compared with GitHub's checksum. For eSpeak NG GitHub gives none, so only its size is checked, and you hear that.

**When a newer version is on the device, or the same app from another maker**, Android refuses to install over it. After the installation the program names these apps and asks whether to replace them. Replacing deletes the data and settings of the old app, so No is the default answer. If the app can save its settings to a file, do that first. If you say Yes:

1. The device makes a copy of the old app, removes it, and installs the new one. This happens in one step on the device, so a pulled cable does not stop it halfway.
2. The new app gets the permissions and access that the old one had.
3. If it was the screen reader or speech engine in use, it is turned on again. The device is silent for up to a minute. If it does not start, another screen reader is turned on.
4. If the new app does not go in, the old one comes back, without its data.

Apps that came with the device are not replaced this way.

## Appear installed from Google Play

Some apps, above all banking apps, ask Android where other apps came from. They may refuse to run beside a screen reader or speech engine that came from a file. This program can make any app appear installed from Google Play.

- **Screen readers and speech engines always get this** when you install them with this program, on the Sideload apps page or with one of adb's own install commands. F7 and F8 also do it for the ones that are on the device already, unless they came from another store.
- **BounceBack always gets it too**, in the same ways. It is an app that switches from one screen reader to another.
- **All other apps** get it too, as long as the check box on the Sideload apps page is on.
- **Apps that are on the device already**: press **Ctrl+Shift+P**. The page lists the apps that you installed, and where each one appears to come from. Press Enter on one, or mark several with Space and press the button. Another button does it for all screen readers and speech engines at once.

Android does not let a PC change this for an installed app. So the app is installed once more over itself, from its own files on the device. Its data, settings and permissions stay. The program then asks Android whether it worked, and tells you if not.

Good to know:

- When an app updates itself, or another program updates it, that program becomes its source. Then do it again.
- Ctrl+Shift+Z puts the former source back. So does the button As it was before.
- A device without Google Play, such as a Fire TV, cannot do this. The app is installed all the same.
- **It does not satisfy every app.** Android also notes that a PC started the installation, and an app that asks for that can see it. Some apps refuse all screen readers that did not come with the device. And some banking apps refuse to run while USB debugging is on.

**When you are finished**, press **Ctrl+Shift+D** to turn off USB debugging, wireless debugging and Developer options on the device. Be sure first that speech on the device works well: afterwards the program cannot reach the device, also not with F9, until you turn debugging on again on the device. What you set up stays.

## Uninstall apps and bloatware

The page Uninstall apps lists the apps on the device with their names, and says in a sentence what each one is. Under **Show** you choose which ones to go through:

- **Bloatware**: apps that came with the device and that most people do not need. The program knows more than 300 built-in apps by name.
- **Extras**: built-in apps that some people use, for example maps or a browser.
- **Built-in apps of other companies** that this program does not know.
- **Apps that you installed.**
- **Removed or turned off apps**, to put them back.
- **Important system apps**, which are protected. You hear the reason for each.

Space marks an app, and **Mark all bloatware** marks all of that list, so that you only take the mark away from what you want to keep. Then press Uninstall. Before anything happens you hear which apps are meant, and No is the default answer.

**Built-in apps can come back.** They are removed for you, not from the system part of the device. Put back on the same page brings them back, and so does Ctrl+Shift+Z. Their data is deleted. This saves battery and mobile data and makes the list of apps shorter, but it gives back little storage space. When a device does not let an app be removed, it is turned off instead. An app that you installed yourself is deleted with its data; to get it back, install it again.

**Protected** are parts of Android, drivers, apps by the maker of the device that this program does not know, and what is in use now: the screen reader, the speech engine, the keyboard, the home screen, the phone app, and the app that shows web pages inside other apps. The program checks this again on the device right before it removes something. The single commands on the Apps page refuse protected apps too. The Any command page is for people who know what they do: it asks first, but does not refuse.

## Factory reset

This erases a phone, tablet, TV or other Android device from your PC, over USB or Wi-Fi: all apps, accounts, messages, contacts, pictures, music and settings. **It cannot be undone, and nobody can bring the data back from the device.** What is saved in your Google account or elsewhere on the internet stays there. Your pictures and files are not saved by this program, so copy them to your PC first; the page Files and storage can do that.

1. Press **Ctrl+Shift+E**. This only opens the page. Nothing is erased yet.
2. Press **Factory reset now**. You hear which device is meant, whether a Google account is on it, and when its battery is low.
3. Answer Yes. No is the default answer. The PC does the rest.

The program first saves your accessibility settings to a file in your Documents folder. Then it puts a tiny helper app on the device, which Android allows to erase it. If that does not work, the program opens the erase page in the device's own settings, reads it and presses its buttons. Only then may it ask you for the PIN of the device. If a device accepts neither, you hear that nothing was erased, and what you can do. An employer or school that manages the device can forbid a factory reset; the program does not get around that.

**Afterwards the device is silent** until its screen reader is started in the first setup. The page has the steps for your kind of device in the field After the reset. On most phones: hold both volume buttons for three seconds.

- **Remove your Google account first if you give the device away**, in its settings, usually under Passwords and accounts. Otherwise Android asks the next owner for your account. If you keep the device, have your e-mail address and password ready. This program cannot skip that question.
- **Ready for this PC** is another choice on the page, for Android 10 and later. It uses Android's test mode: the device is erased too, but skips its first setup and stays connected with a cable, so that you can set up speech from the PC at once. It is not for everyday use: the device has no screen lock and gets no system updates by itself until it is erased again.
- **A device that is not here**, for example a lost one, cannot be reached with adb. The page has a button for Google Find Hub, where you sign in and erase it over the internet.
- **A memory card** is erased only when you check the box, or with Ready for this PC.

## Permissions

Every permission in Android 17, 1569 in all, with cars and health data included, in categories. Screen reader essentials come first. They are in a list with two columns: the name, and whether this PC can grant it, whether Android gives it automatically, or whether it is reserved for the system. Type the first letters of a name to go to it.

**What does it do?** Every permission has an explanation in plain English, written for this program. You only hear it when you want it:

- Press **Ctrl+E** in the list. The explanation is spoken and you stay where you are.
- Or press Tab once. You are then in the field What this permission does, and can read it with the arrow keys. Android's own name and technical text come after the explanation.

The search field looks in the explanations too. For example, braille finds the Bluetooth permission that a braille display needs. Ctrl+E also explains commands and access on the other pages.

Choose an app to see which permissions it asks for and which it has. Grant or revoke one, or grant a whole list. **Which apps have this** shows every app on your device that has the selected permission, for example all apps that may use the microphone. The program can also read the extra permissions that only your device has.

### Example: automatic switching in BounceBack

[BounceBack](https://github.com/kayatli/BounceBack) switches from one screen reader to another. In its manual mode it needs no permission. For its automatic mode it needs one that only a PC can give: Write secure settings, in Android's words WRITE_SECURE_SETTINGS. It is a powerful permission, so give it only to a BounceBack from its maker.

1. Install BounceBack, for example on the Sideload apps page, and connect the device.
2. Press **Ctrl+4** for the Permissions page. Press Tab to the button Choose app, and press Space.
3. Choose BounceBack in the list and press Enter. You are then in the list of the permissions that it asks for.
4. Go to Write secure settings with the arrow keys and press **Enter**. You hear that it is granted.
5. On the device, open BounceBack, go to the button Check permissions, and activate it.

The button Revoke on the same page takes the permission away again. BounceBack is then in manual mode. Ctrl+Shift+Z takes it away too, together with all other changes.

## Device screen

This page is for a device that does not speak, has a broken touch screen, or has a button that your screen reader cannot name. Press Read the screen. Everything on the screen comes into a list on your PC, in the order in which a screen reader would read it: the name first, then what it is, for example button, switch or edit box, and whether it is on or off.

- **Enter** taps the selected item. There are also buttons for a long press, scrolling, Back and Home, and a list with other keys, for example Recent apps, Open the notifications, and the arrows and OK of a remote control. After each step the screen is read again.
- **Type** writes text into the selected edit box. Android lets a PC type only the letters, digits and signs of an English keyboard.
- **Unlock** wakes the device and types your PIN or password once. The program does not keep it. A pattern cannot be typed.
- Under Show you can choose only what can be tapped, only text, only edit boxes, or only **buttons without a name**.
- **Save a report for the app's maker** writes a text file with the buttons that have no name on this screen, so that the maker of the app can repair them. Nothing else from your screen is in that file.

While the screen is read, Android itself pauses the screen reader on the device for a few seconds and then starts it again. If it does not come back, press F9.

## Notifications on the device

Reads the notifications of the device into a list, the newest first, with the app and the time. Enter copies the text, for example a login code, so that you can paste it on your PC.

## Check-up

Press Check the device. The program looks at the speech engine, the screen reader, the volume key shortcut, volumes and sound balance, Do Not Disturb, the battery saver, how long messages stay on the screen, when the screen locks, animations, and more. Problems come first in the list, then tips, then what is fine. A field after the list explains the selected line and says what the fix does.

Enter fixes the selected line, after a question. **Fix all problems** leaves the tips alone, because they are a matter of taste. Ctrl+Shift+Z takes the fixes back; for the two where that is not possible, the text says so.

**A new phone?** Save the accessibility settings of the old phone to a file, connect the new phone, and put the settings from the file on it: speech engine, speed and pitch, which accessibility services are on, the volume key shortcut, text size and similar settings. Install the same screen reader and speech engine on the new phone first. What a screen reader stores itself, such as its gestures and labels, is not in the file.

## When something goes wrong

Tools like adb answer with short technical errors, for example `INSTALL_FAILED_UPDATE_INCOMPATIBLE`. This program tells you in plain English what happened, and then begins a sentence with **What you can do**. For this example you hear that the same app from another maker or source is installed, and that you can uninstall that one first.

- It knows more than 100 kinds of errors: of adb and fastboot, of commands on the device, of installing apps, of connections over cable and Wi-Fi, of scrcpy, and of Windows.
- If the workaround is another command, you hear its name and its page.
- When a command waits for a device, you hear that at once.
- When many things fail together, you hear the main reason. The command output has the reason for each one.
- If the program does not know an error, it repeats the tool's own words, says so, and tells you how to report it. Then the next version can explain it.

## All pages

Besides Device and setup, Speech rescue, Screen reader access, Permissions, Sideload apps, Take back changes, Device screen, Notifications on the device, Check-up, Uninstall apps, Appear installed from Google Play and Factory reset, there is one page for each subject:

<!-- pages: start -->
- **Apps**, 42 commands. List, remove, disable and inspect apps. To install files, use the Sideload apps page. The Uninstall apps page is an easier way to remove apps, and it knows bloatware.
- **Opening, stopping and running apps**, 32 commands. Start apps and screens, stop apps, and control what runs in the background.
- **Installing, advanced**, 12 commands. Every install command adb has. For normal use the Sideload apps page is easier.
- **App switches (app-ops)**, 16 commands. Finer switches than permissions: what each app may do at this moment.
- **Accessibility settings**, 33 commands. Screen reader services, magnification, colors, captions, touch timing and keyboard help.
- **Speech settings**, 14 commands. Speech engine, rate and pitch. In an emergency use the Speech rescue page.
- **Sound and media**, 20 commands. Volumes, ringer, media buttons and sound devices.
- **Calls, messages and notifications**, 25 commands. Calls, SIM cards, text messages, contacts, notifications and Do Not Disturb.
- **Screen and pictures**, 27 commands. Screenshots, recordings, brightness, size, rotation and dark mode.
- **Buttons, touch and typing**, 22 commands. Press buttons, type text and touch the screen from this PC.
- **Files and storage**, 23 commands. Copy files between this PC and the device, and work with files on the device.
- **Wi-Fi, Bluetooth and networks**, 26 commands. Turn connections on and off, join networks and test them.
- **Battery and power**, 16 commands. Battery state, battery saver, sleep and test values.
- **System settings, time and language**, 18 commands. Read and change any setting Android stores.
- **Users, roles and administration**, 24 commands. More than one user, work profiles, default apps and device owners.
- **Information and problem finding**, 27 commands. What the device is, what it is doing, logs and full bug reports.
- **TV and set-top box**, 19 commands. Remote control buttons, inputs, HDMI control and TV settings. For Android TV, Google TV, Fire TV and TV boxes.
- **Watches, cars and other devices**, 13 commands. Commands for Wear OS watches, Android Automotive, headsets and Chromebooks.
- **Backup and restore**, 9 commands. Save app data to this PC and control Android's own backup.
- **Restart, recovery and system updates**, 12 commands. Restart the device in different ways and install official update files.
- **Connections and adb server**, 32 commands. Wired and wireless connections, port forwarding and adb's own server.
- **Developer and testing**, 29 commands. For people who write or test apps.
- **Fastboot (bootloader)**, 32 commands. For a device in bootloader or fastbootd mode. Most of these commands can erase or break a device.
- **Other Android tools for this PC**, 15 commands. Extra programs. Each works when it is installed. scrcpy is the most useful: it plays the phone's sound, speech too, on this PC.
<!-- pages: end -->

Each of these pages has a list of commands, an explanation, labeled fields, the exact command that will run, and a Run button. Commands that can delete or break something ask first, and No is the default answer. All commands are in [the list of commands](docs/COMMANDS-1.md).

The last page, **Any command**, takes any adb, shell or fastboot command, also several lines copied from a web page. It can ask your device which services, programs, settings and properties it has, show their help, and open a normal shell window.

Useful to know: with the free program scrcpy, which the page Other Android tools for this PC can install, you can hear your phone's sound and its screen reader on your PC, and use the PC's keyboard as a keyboard for the phone.

## Keys

The Help window (F1) has the same list.

<!-- keys: start -->
- **Ctrl+Tab** or **Ctrl+Page Down**: Go to the next page.
- **Ctrl+Shift+Tab** or **Ctrl+Page Up**: Go to the previous page.
- **Ctrl+1 to Ctrl+9, and Ctrl+0 for the tenth**: Go straight to one of the first ten pages.
- **Ctrl+G**: Choose a page from a list.
- **Ctrl+F**: Find any command by words.
- **Ctrl+R** or **Enter in the command list or in a field**: Run the selected command.
- **Ctrl+E**: Explain the selected permission or command in plain words.
- **Escape**: Stop the command that is running.
- **F9** or **Ctrl+Shift+S**: Speech rescue: bring speech back on the phone at once.
- **F3** or **Ctrl+Shift+V**: Normal speech: put speech rate, pitch and volume back to normal.
- **Ctrl+Shift+F**: Fix speech and sound problems: clear caches, normal sound settings, fresh speech engine.
- **F8** or **Ctrl+Shift+N**: Set up a new screen reader or speech engine on the device.
- **F7** or **Ctrl+Shift+A**: Full access for the screen reader and speech engine, without root or Shizuku.
- **Ctrl+Shift+Z**: Take back all changes that this program made on the device.
- **Ctrl+Shift+P**: Go to the page Appear installed from Google Play.
- **Ctrl+Shift+D**: When you are finished: turn USB debugging and Developer options off on the device.
- **Ctrl+Shift+E**: Go to the page Factory reset, which erases everything on the device.
- **F6** or **Ctrl+O**: Go to the command output, and back again.
- **F2** or **Ctrl+I**: Say which device is connected and what is running.
- **Ctrl+D**: Go to the device list.
- **F5** or **Ctrl+Shift+R**: Look for devices again and read this page again.
- **Ctrl+S**: Save the command output as a file.
- **Ctrl+L**: Empty the command output.
- **Delete** or **Backspace**: Take the selected app off the list, in the list on the Sideload apps page.
- **Space**: Mark the selected app, or take the mark away, in the lists on the pages Uninstall apps and Appear installed from Google Play.
- **F1** or **Ctrl+H**: Show help with these keys.
- **Alt+F4** or **Ctrl+Q**: Close the program.
<!-- keys: end -->

Tab and Shift+Tab move between the controls. Every F key also has a second way for laptops without F keys.

## Speech and output

Results go to the Command output box and are spoken briefly: short results in full, long ones as a number of lines. Press F6 to go to the output and F6 again to go back. In Options you can turn speaking off, or have the program go to the output when a command ends.

The program has no voice of its own. It speaks through NVDA, JAWS, or the Windows notification that Narrator reads.

## Privacy

The program sends nothing about you or your device to anyone. It uses the internet only to download Google's tools when you say yes, to download an app from GitHub when you choose one, and for the things you ask adb to do. Settings, the record of changes and a log for finding problems are kept in `%LOCALAPPDATA%\EasyAndroidDebugHelper`. The log leaves out Wi-Fi passwords, pairing codes, the PIN or password of the device, text that you type on it, e-mail addresses and your Windows user name. What the Device screen and Notifications pages read, and what you type there, is never written into the log, the command output or a problem report. The log stays on your PC unless you send it yourself.

## Safety

adb is powerful. Give permissions only to apps you trust: a screen reader with everything turned on can read messages, contacts and calls. Ctrl+Shift+Z takes that access away again. Turn off USB debugging on the device if you do not need it. The Fastboot page is for people who know what a bootloader is; most of its commands can erase or break a device. The Factory reset page erases everything; it asks first, names the device, and No is the default answer.

## Help to make it better

Issues and pull requests are welcome. Reports from real devices help most: say which device, which Android version, which command, and what happened.

To run it from the source you need Python 3.14 or newer on Windows:

```powershell
python -m pip install -r requirements-dev.txt
```

```powershell
python -m eadh
```

To run all tests:

```powershell
python tests/run_all.py
```

The window tests run on a hidden desktop and do not disturb your screen reader. [docs/PLAN.md](docs/PLAN.md) has the plan, [docs/ADB_AUDIT.md](docs/ADB_AUDIT.md) the audit of all adb commands, [docs/DECISIONS.md](docs/DECISIONS.md) the reasons, and [docs/TESTING.md](docs/TESTING.md) what was tested and how.

## License and thanks

MIT License, Copyright (c) 2026 Josh Kennedy. See [LICENSE](LICENSE). Parts from others are in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt): NV Access's controller client, permission texts from the Android Open Source Project, wxPython and Python. Android is a trademark of Google LLC. This program is not made or endorsed by Google.
