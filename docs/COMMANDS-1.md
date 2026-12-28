# Every command in the program, part 1

Made by `tools/update_docs.py` from the program's own list. Words in angle brackets are filled in on the page.

## Apps

List, remove, disable and inspect apps. To install files, use the Sideload apps page. The Uninstall apps page is an easier way to remove apps, and it knows bloatware.

- List installed apps: `adb shell pm list packages <which> <path> <installer> <version> <uid> <user> <text>`
- Show everything about an app: `adb shell dumpsys package <package>`
- Show an app's version: `adb shell dumpsys package <package> | grep -E versionName\|versionCode`
- Show where an app's files are: `adb shell pm path <package>`
- Show an app's storage use: `adb shell pm get-package-storage-stats <package>`
- Copy an app's file to this PC: `adb pull <remote> <folder>`
- Uninstall an app: `adb uninstall <keep> <package>`
- Remove a built-in app for the present user: `adb shell pm uninstall <keep> --user <user> <package>`
- Put a removed built-in app back: `adb shell cmd package install-existing <user> <package>`
- Remove updates of a built-in app: `adb shell pm uninstall-system-updates <package>`
- Turn an app off: `adb shell pm disable-user <user> <package>`
- Turn an app on: `adb shell pm enable <user> <package>`
- Turn an app off until it is used: `adb shell pm disable-until-used <user> <package>`
- Put an app's on or off state back to default: `adb shell pm default-state <user> <package>`
- Pause an app (suspend): `adb shell pm suspend <user> <package>`
- Unpause an app: `adb shell pm unsuspend <user> <package>`
- Hide an app: `adb shell pm hide <user> <package>`
- Unhide an app: `adb shell pm unhide <user> <package>`
- Archive an app: `adb shell pm archive <user> <package>`
- Bring back an archived app: `adb shell pm request-unarchive <user> <package>`
- Delete an app's data: `adb shell pm clear <user> <package>`
- Delete only an app's cache: `adb shell if [ "$(getprop ro.build.version.sdk)" -ge 33 ]; then timeout 20 pm clear --cache-only <user> <package>; else echo "Error: clearing only the cache needs Android 13"; exit 1; fi`
- Free space by trimming all caches: `adb shell pm trim-caches <size>`
- Set the default home screen: `adb shell cmd package set-home-activity <user> <package>`
- Forget an app's Open by default choices: `adb shell pm clear-package-preferred-activities <package>`
- Which app opens this: `adb shell cmd package resolve-activity --brief <intent>`
- Which apps can open this: `adb shell cmd package query-activities --brief <intent>`
- Which services answer this: `adb shell cmd package query-services --brief <intent>`
- Which receivers answer this: `adb shell cmd package query-receivers --brief <intent>`
- List device features: `adb shell pm list features`
- Check for one feature: `adb shell pm has-feature <feature>`
- List shared libraries: `adb shell pm list libraries -v`
- Change who installed an app: `adb shell pm set-installer <package> <installer>`
- Show or set where new apps go: `adb shell pm <what>`
- Move an app to other storage: `adb shell pm move-package <package> <volume>`
- Speed up an app by compiling it: `adb shell cmd package compile -m <mode> -f <package>`
- Run Android's own app optimization now: `adb shell cmd package bg-dexopt-job`
- Show developer verification policy: `adb shell pm get-developer-verification-policy`
- Link opening: show an app's verified web addresses: `adb shell pm get-app-links <package>`
- Link opening: verify an app's web addresses again: `adb shell pm verify-app-links --re-verify <package>`
- Set an app's language: `adb shell cmd locale set-app-locales <package> --locales <language>`
- Show an app's language: `adb shell cmd locale get-app-locales <package>`

## Opening, stopping and running apps

Start apps and screens, stop apps, and control what runs in the background.

- Open an app: `adb shell monkey -p <package> -c <kind> 1`
- Open one screen of an app: `adb shell am start <wait> <component>`
- Open a web address: `adb shell am start -a android.intent.action.VIEW -d <url>`
- Open a settings screen: `adb shell am start -a <screen>`
- Open an app's settings page: `adb shell am start -a android.settings.APPLICATION_DETAILS_SETTINGS -d package:<package>`
- Send any intent to start a screen: `adb shell am start <intent>`
- Send a broadcast: `adb shell am broadcast <intent>`
- Start a service: `adb shell am start-service <intent>`
- Start a foreground service: `adb shell am start-foreground-service <intent>`
- Stop a service: `adb shell am stop-service <intent>`
- Force an app to stop: `adb shell am force-stop <package>`
- Stop an app but keep its alarms: `adb shell am stop-app <package>`
- End an app's background work: `adb shell am kill <package>`
- End all background apps: `adb shell am kill-all`
- Which app is on the screen: `adb shell dumpsys activity activities | grep -E ResumedActivity\|mFocusedApp`
- List recent apps and tasks: `adb shell dumpsys activity recents`
- List running services: `adb shell dumpsys activity services <package>`
- Never restrict an app's battery use: `adb shell dumpsys deviceidle whitelist +<package>`
- Remove an app from the unrestricted battery list: `adb shell dumpsys deviceidle whitelist -<package>`
- List apps with unrestricted battery use: `adb shell dumpsys deviceidle whitelist`
- Show an app's background priority: `adb shell am get-standby-bucket <package>`
- Set an app's background priority: `adb shell am set-standby-bucket <package> <bucket>`
- Mark an app as inactive or active: `adb shell am set-inactive <package> <state>`
- Allow or block background running: `adb shell cmd appops set <package> RUN_ANY_IN_BACKGROUND <mode>`
- Freeze an app's process: `adb shell am freeze <process>`
- Unfreeze an app's process: `adb shell am unfreeze <process>`
- List scheduled jobs of an app: `adb shell dumpsys jobscheduler <package>`
- Run a scheduled job now: `adb shell cmd jobscheduler run -f <package> <job>`
- List alarms: `adb shell dumpsys alarm`
- Why did an app stop: `adb shell dumpsys activity exit-info <package>`
- Lock the device to one app: `adb shell am task lock <task>`
- End the lock to one app: `adb shell am task lock stop`

## Installing, advanced

Every install command adb has. For normal use the Sideload apps page is easier.

- Install one app file: `adb install <replace> <grant> <test> <down> <instant> <low> <abi> <user> <installer> <streaming> <fast> <file>`
- Install one app made of several files: `adb install-multiple <replace> <grant> <test> <down> <partial> <files>`
- Install several apps, all or nothing: `adb install-multi-package <replace> <grant> <test> <down> <files>`
- Install a file that is already on the device: `adb shell pm install -r <grant> <file>`
- List waiting installations: `adb shell pm list staged-sessions`
- Start an install session: `adb shell pm install-create -r`
- Add a file to an install session: `adb shell pm install-write <session> <name> <file>`
- Finish an install session: `adb shell pm install-commit <session>`
- Cancel an install session: `adb shell pm install-abandon <session>`
- Go back to an app's previous version: `adb shell pm rollback-app <package>`
- Turn install checks for adb on or off: `adb shell settings put global verifier_verify_adb_installs <on>`
- Silent update policy: `adb shell pm set-silent-updates-policy <what>`

## App switches (app-ops)

Finer switches than permissions: what each app may do at this moment.

- Show an app's switches: `adb shell appops get <package>`
- Show one switch of an app: `adb shell appops get <package> <op>`
- Set a switch for an app: `adb shell appops set <uid> <package> <op> <mode>`
- Which apps have this switch: `adb shell appops query-op <op> <mode>`
- Put all switches of an app back to normal: `adb shell appops reset <package>`
- Allow restricted settings for an app: `adb shell appops set <package> ACCESS_RESTRICTED_SETTINGS allow`
- Save switch changes now: `adb shell appops write-settings`
- Show permission groups: `adb shell pm list permission-groups`
- Show dangerous permissions of the device: `adb shell pm list permissions -d -g`
- Grant a permission: `adb shell pm grant <package> <permission>`
- Revoke a permission: `adb shell pm revoke <package> <permission>`
- Grant every missing runtime permission: `adb shell pm grant --all-permissions <package>`
- Set permission flags: `adb shell pm set-permission-flags <package> <permission> <flag>`
- Clear permission flags: `adb shell pm clear-permission-flags <package> <permission> <flag>`
- Put all app permissions back to normal: `adb shell pm reset-permissions`
- Keep permissions of an app that is not used: `adb shell appops set <package> AUTO_REVOKE_PERMISSIONS_IF_UNUSED ignore`

## Accessibility settings

Screen reader services, magnification, colors, captions, touch timing and keyboard help.

- List accessibility services on the device: `adb shell cmd package query-services --brief -a android.accessibilityservice.AccessibilityService`
- Show which accessibility services are on: `adb shell settings get secure enabled_accessibility_services`
- Set which accessibility services are on: `adb shell settings put secure enabled_accessibility_services <services>`
- Turn all accessibility services off: `adb shell settings put secure enabled_accessibility_services ''`
- Show the accessibility state: `adb shell dumpsys accessibility`
- Set the volume key shortcut: `adb shell settings put secure accessibility_shortcut_target_service <service>`
- Allow the volume key shortcut on the lock screen: `adb shell settings put secure accessibility_shortcut_on_lock_screen <on>`
- Do an accessibility action: `adb shell cmd accessibility call-system-action <action>`
- Set the text size: `adb shell settings put system font_scale <scale>`
- Set bold text: `adb shell settings put secure font_weight_adjustment <value>`
- Set the size of everything on the screen: `adb shell wm density <density>`
- Put the size of everything back to normal: `adb shell wm density reset`
- High contrast text: `adb shell settings put secure high_text_contrast_enabled <on>`
- Inverted colors: `adb shell settings put secure accessibility_display_inversion_enabled <on>`
- Color correction: `adb shell settings put secure accessibility_display_daltonizer_enabled <on>`
- Choose the kind of color correction: `adb shell settings put secure accessibility_display_daltonizer <kind>`
- Extra dim screen: `adb shell settings put secure reduce_bright_colors_activated <on>`
- Magnification by triple tap: `adb shell settings put secure accessibility_display_magnification_enabled <on>`
- Large mouse pointer: `adb shell settings put secure accessibility_large_pointer_icon <on>`
- Click when the mouse pointer stops: `adb shell settings put secure accessibility_autoclick_enabled <on>`
- Captions: `adb shell settings put secure accessibility_captioning_enabled <on>`
- Set the caption size: `adb shell settings put secure accessibility_captioning_font_scale <scale>`
- Set the touch and hold time: `adb shell settings put secure long_press_timeout <time>`
- Set the time to read messages: `adb shell settings put secure accessibility_non_interactive_ui_timeout_ms <ms>`
- Set the time to take action: `adb shell settings put secure accessibility_interactive_ui_timeout_ms <ms>`
- Mono sound: `adb shell settings put system master_mono <on>`
- Set the sound balance: `adb shell settings put system master_balance <balance>`
- Sticky keys for a keyboard: `adb shell settings put secure accessibility_sticky_keys <on>`
- Slow keys for a keyboard: `adb shell settings put secure accessibility_slow_keys <ms>`
- Bounce keys for a keyboard: `adb shell settings put secure accessibility_bounce_keys <ms>`
- Turn animations off: `adb shell settings put global window_animation_scale 0; settings put global transition_animation_scale 0; settings put global animator_duration_scale 0`
- Turn animations on: `adb shell settings put global window_animation_scale 1; settings put global transition_animation_scale 1; settings put global animator_duration_scale 1`
- Press the power button to end a call: `adb shell settings put secure incall_power_button_behavior <on>`

## Speech settings

Speech engine, rate and pitch. In an emergency use the Speech rescue page.

- List speech engines: `adb shell cmd package query-services --brief -a android.intent.action.TTS_SERVICE`
- Show the speech engine in use: `adb shell settings get secure tts_default_synth`
- Set the speech engine: `adb shell settings put secure tts_default_synth <package>`
- Go back to Android's own choice of engine: `adb shell settings delete secure tts_default_synth`
- Set the speech rate: `adb shell settings put secure tts_default_rate <rate>`
- Show the speech rate: `adb shell settings get secure tts_default_rate`
- Set the speech pitch: `adb shell settings put secure tts_default_pitch <pitch>`
- Show the speech pitch: `adb shell settings get secure tts_default_pitch`
- Speech language follows the phone: `adb shell settings delete secure tts_default_locale`
- Open the phone's speech settings: `adb shell am start -a com.android.settings.TTS_SETTINGS`
- Open the voice download screen of an engine: `adb shell am start -a android.speech.tts.engine.INSTALL_TTS_DATA -p <package>`
- Restart a speech engine: `adb shell am force-stop <package>`
- Show speech messages in the log: `adb shell logcat -d -s TextToSpeech:V TextToSpeechService:V TTS:V TalkBack:V talkback:V`
- Dictation: show the speech recognizer: `adb shell settings get secure voice_recognition_service`

## Sound and media

Volumes, ringer, media buttons and sound devices.

- Show a volume: `adb shell cmd media_session volume --stream <stream> --get`
- Set a volume: `adb shell cmd media_session volume --stream <stream> --set <level>`
- Set a volume on an older device: `adb shell media volume --stream <stream> --set <level>`
- One step louder or quieter: `adb shell cmd media_session volume --stream <stream> --adj <way>`
- Mute or unmute a volume: `adb shell cmd audio <way> <stream>`
- Set the ringer: `adb shell cmd audio set-ringer-mode <mode>`
- Press a media button: `adb shell cmd media_session dispatch <button>`
- What is playing: `adb shell cmd media_session list-sessions`
- Show all sound information: `adb shell dumpsys audio`
- List connected sound devices: `adb shell cmd audio get-connected-output-devices`
- Which sound device is in use: `adb shell cmd audio get-current-output-device`
- Choose the sound device for media: `adb shell cmd audio set-preferred-output-device <device>`
- Surround sound choice: `adb shell cmd audio set-encoded-surround-mode <mode>`
- Touch sounds: `adb shell settings put system sound_effects_enabled <on>`
- Dial pad tones: `adb shell settings put system dtmf_tone <on>`
- Lock and unlock sounds: `adb shell settings put system lockscreen_sounds_enabled <on>`
- Charging sound: `adb shell settings put secure charging_sounds_enabled <on>`
- Vibrate when ringing: `adb shell settings put system vibrate_when_ringing <on>`
- Vibrate on touch: `adb shell settings put system haptic_feedback_enabled <on>`
- Vibrate now: `adb shell cmd vibrator_manager synced oneshot <ms>`

## Calls, messages and notifications

Calls, SIM cards, text messages, contacts, notifications and Do Not Disturb.

- Call a number: `adb shell am start -a android.intent.action.CALL -d tel:<number>`
- Put a number in the dialer: `adb shell am start -a android.intent.action.DIAL -d tel:<number>`
- Answer a call: `adb shell input keyevent KEYCODE_CALL`
- End a call: `adb shell input keyevent KEYCODE_ENDCALL`
- Write a text message: `adb shell am start -a android.intent.action.SENDTO -d sms:<number> --es sms_body <text>`
- Read text messages: `adb shell content query --uri content://sms/<box> --projection address:date:body --sort <sort>`
- Read the call history: `adb shell content query --uri content://call_log/calls --projection number:date:duration:type`
- Read contacts: `adb shell content query --uri content://com.android.contacts/data/phones --projection display_name:data1`
- Show SIM and network information: `adb shell dumpsys telephony.registry`
- Show the call state: `adb shell dumpsys telecom`
- List call commands of this device: `adb shell cmd phone help`
- Set the default phone app: `adb shell cmd telecom set-default-dialer <package>`
- Set the default messages app: `adb shell cmd role add-role-holder android.app.role.SMS <package>`
- List notifications: `adb shell cmd notification list`
- Show all notifications with details: `adb shell dumpsys notification --noredact`
- Send a test notification: `adb shell cmd notification post -t <title> <tag> <text>`
- Do Not Disturb: `adb shell cmd notification set_dnd <mode>`
- Let an app change Do Not Disturb: `adb shell cmd notification allow_dnd <package>`
- Stop an app from changing Do Not Disturb: `adb shell cmd notification disallow_dnd <package>`
- Let an app read notifications: `adb shell cmd notification allow_listener <component>`
- Stop an app from reading notifications: `adb shell cmd notification disallow_listener <component>`
- Show which apps read notifications: `adb shell settings get secure enabled_notification_listeners`
- Snooze a notification: `adb shell cmd notification snooze --for <ms> <key>`
- Unsnooze a notification: `adb shell cmd notification unsnooze <key>`
- Lock screen notifications: `adb shell settings put secure lock_screen_show_notifications <on>`

## Screen and pictures

Screenshots, recordings, brightness, size, rotation and dark mode.

- Take a screenshot and save it on this PC: `adb shell screencap -p /sdcard/eadh_screenshot.png`, then `adb pull /sdcard/eadh_screenshot.png <save>`, then `adb shell rm /sdcard/eadh_screenshot.png`
- Record the screen and save it on this PC: `adb shell screenrecord --time-limit <seconds> <size> <rate> /sdcard/eadh_recording.mp4`, then `adb pull /sdcard/eadh_recording.mp4 <save>`, then `adb shell rm /sdcard/eadh_recording.mp4`
- Wake the screen: `adb shell input keyevent KEYCODE_WAKEUP`
- Turn the screen off: `adb shell input keyevent KEYCODE_SLEEP`
- Ask to unlock: `adb shell wm dismiss-keyguard`
- Show the screen size and density: `adb shell wm size; wm density`
- Set the screen size: `adb shell wm size <size>`
- Put the screen size back to normal: `adb shell wm size reset`
- Set the brightness: `adb shell settings put system screen_brightness <level>`
- Automatic brightness: `adb shell settings put system screen_brightness_mode <on>`
- Set how long the screen stays on: `adb shell settings put system screen_off_timeout <ms>`
- Keep the screen on while charging: `adb shell svc power stayon <when>`
- Turn the screen with the device (auto-rotate): `adb shell settings put system accelerometer_rotation <on>`
- Set the screen direction: `adb shell wm user-rotation lock <way>`
- Dark mode: `adb shell cmd uimode night <mode>`
- Car mode: `adb shell cmd uimode car <mode>`
- Always-on display: `adb shell settings put secure doze_always_on <on>`
- Start the screen saver: `adb shell cmd dreams start-dreaming`
- Stop the screen saver: `adb shell cmd dreams stop-dreaming`
- List displays: `adb shell cmd display get-displays`
- Show display details: `adb shell dumpsys display`
- Set the preferred resolution and refresh rate: `adb shell cmd display set-user-preferred-display-mode <w> <h> <rate>`
- Forget the preferred resolution: `adb shell cmd display clear-user-preferred-display-mode`
- Show touches: `adb shell settings put system show_touches <on>`
- Show the touch position: `adb shell settings put system pointer_location <on>`
- Hide or show the status bar for setup: `adb shell cmd statusbar disable-for-setup <on>`
- Navigation: buttons or gestures: `adb shell cmd overlay enable-exclusive --category <mode>`

## Buttons, touch and typing

Press buttons, type text and touch the screen from this PC.

- Press a button: `adb shell input keyevent <long> <key>`
- Press several buttons together: `adb shell input keycombination <keys>`
- Type text: `adb shell input text <text>`
- Tap the screen: `adb shell input tap <x> <y>`
- Swipe: `adb shell input swipe <x1> <y1> <x2> <y2> <ms>`
- Touch and hold: `adb shell input swipe <x> <y> <x> <y> <ms>`
- Drag and drop: `adb shell input draganddrop <x1> <y1> <x2> <y2> <ms>`
- Turn the wheel of a mouse or watch: `adb shell input <source> scroll <axis>`
- Open the notifications: `adb shell cmd statusbar expand-notifications`
- Open quick settings: `adb shell cmd statusbar expand-settings`
- Close notifications and quick settings: `adb shell cmd statusbar collapse`
- Press a quick settings tile: `adb shell cmd statusbar click-tile <tile>`
- Add a quick settings tile: `adb shell cmd statusbar add-tile <tile>`
- Remove a quick settings tile: `adb shell cmd statusbar remove-tile <tile>`
- List keyboards: `adb shell ime list -s <all>`
- Allow a keyboard: `adb shell ime enable <ime>`
- Switch to a keyboard: `adb shell ime set <ime>`
- Stop allowing a keyboard: `adb shell ime disable <ime>`
- Put keyboards back to normal: `adb shell ime reset`
- Show the screen keyboard while a real keyboard is connected: `adb shell settings put secure show_ime_with_hard_keyboard <on>`
- Read what is on the screen: `adb shell uiautomator dump /dev/tty`
- Watch buttons and touches: `adb shell getevent -l`

## Files and storage

Copy files between this PC and the device, and work with files on the device.

- Copy files to the device: `adb push <sync> <files> <remote>`
- Copy a folder to the device: `adb push <sync> <folder> <remote>`
- Copy a file or folder to this PC: `adb pull <keep> <remote> <folder>`
- Test copying to the device without writing: `adb push -n <files> <remote>`
- Copy a system build to the device: `adb sync <list> <part>`
- List a folder: `adb shell ls -la <remote>`
- List a folder and everything below it: `adb shell ls -laR <remote>`
- Find files by name: `adb shell find <remote> -iname <name>`
- Show a text file: `adb shell cat <remote>`
- Make a folder: `adb shell mkdir -p <remote>`
- Copy on the device: `adb shell cp -r <remote> <target>`
- Move or rename on the device: `adb shell mv <remote> <target>`
- Delete a file: `adb shell rm <remote>`
- Delete a folder and everything in it: `adb shell rm -r <remote>`
- Show free space: `adb shell df -h <remote>`
- Show how big a folder is: `adb shell du -sh <remote>`
- Checksum of a file: `adb shell sha256sum <remote>`
- Show storage details: `adb shell dumpsys diskstats`
- List storage devices: `adb shell sm list-volumes all`
- Connect an SD card or USB stick: `adb shell sm mount <volume>`
- Eject an SD card or USB stick: `adb shell sm unmount <volume>`
- Tell the media library about a new file: `adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file://<remote>`
- List music, pictures or videos in the media library: `adb shell content query --uri content://media/external/<kind>/media --projection _display_name:_data`

## Wi-Fi, Bluetooth and networks

Turn connections on and off, join networks and test them.

- Turn Wi-Fi on or off: `adb shell svc wifi <on>`
- Show the Wi-Fi state: `adb shell cmd wifi status`
- Search for Wi-Fi networks: `adb shell cmd wifi start-scan; sleep 4; cmd wifi list-scan-results`
- Join a Wi-Fi network: `adb shell cmd wifi connect-network <ssid> <kind> <password>`
- List saved Wi-Fi networks: `adb shell cmd wifi list-networks`
- Forget a Wi-Fi network: `adb shell cmd wifi forget-network <id>`
- Turn mobile data on or off: `adb shell svc data <on>`
- Data while roaming: `adb shell settings put global data_roaming <on>`
- Turn Bluetooth on or off: `adb shell svc bluetooth <on>`
- Show Bluetooth details: `adb shell dumpsys bluetooth_manager`
- Turn NFC on or off: `adb shell svc nfc <on>`
- Airplane mode: `adb shell cmd connectivity airplane-mode <on>`
- Show the IP addresses: `adb shell ip addr show`
- Show the Wi-Fi address: `adb shell ip route`
- Test the internet connection: `adb shell ping -c <count> <host>`
- Show network connections: `adb shell dumpsys connectivity`
- Show data use: `adb shell dumpsys netstats`
- Set private DNS: `adb shell settings put global private_dns_mode <mode>`
- Set the private DNS provider: `adb shell settings put global private_dns_specifier <host>`
- Data saver: `adb shell cmd netpolicy set restrict-background <on>`
- Let an app use data while data saver is on: `adb shell cmd netpolicy add restrict-background-whitelist <uid>`
- Set a proxy: `adb shell settings put global http_proxy <proxy>`
- Turn off the VPN lock of an app: `adb shell settings put secure always_on_vpn_lockdown 0`
- Start a Wi-Fi hotspot: `adb shell cmd wifi start-softap <ssid> wpa2 <password>`
- Stop the Wi-Fi hotspot: `adb shell cmd wifi stop-softap`
- What a USB cable does: `adb shell svc usb setFunctions <mode>`

## Battery and power

Battery state, battery saver, sleep and test values.

- Show the battery state: `adb shell dumpsys battery`
- Battery saver: `adb shell cmd power set-mode <on>`
- Adaptive battery saver: `adb shell cmd power set-adaptive-power-saver-enabled <on>`
- Show battery use by app: `adb shell dumpsys batterystats --charged`
- Start new battery statistics: `adb shell dumpsys batterystats --reset`
- Show what keeps the device awake: `adb shell dumpsys power`
- Show the deep sleep state: `adb shell cmd deviceidle get deep`
- Put the device in deep sleep for a test: `adb shell cmd deviceidle force-idle`
- End deep sleep: `adb shell cmd deviceidle unforce`
- Turn deep sleep off or on: `adb shell cmd deviceidle <on>`
- Pretend another battery level: `adb shell dumpsys battery set level <level>`
- Pretend the charger is unplugged: `adb shell dumpsys battery unplug`
- Put the real battery values back: `adb shell dumpsys battery reset`
- Pause charging: `adb shell cmd battery suspend_input`
- Show temperatures: `adb shell dumpsys thermalservice`
- Allow or stop sleep by lying face down: `adb shell cmd power set-face-down-detector <on>`

## System settings, time and language

Read and change any setting Android stores.

- List settings: `adb shell settings list <user> <space>`
- Read a setting: `adb shell settings get <user> <space> <name>`
- Change a setting: `adb shell settings put <user> <space> <name> <value>`
- Delete a setting: `adb shell settings delete <user> <space> <name>`
- Undo settings changed by an app: `adb shell settings reset <space> <package>`
- Set the device's language: `adb shell cmd locale set-device-locale <language>`
- Show the device's language: `adb shell getprop persist.sys.locale; getprop ro.product.locale`
- Show date and time: `adb shell date`
- Automatic date and time: `adb shell settings put global auto_time <on>`
- Automatic time zone: `adb shell settings put global auto_time_zone <on>`
- Set the time zone: `adb shell cmd alarm set-timezone <zone>`
- 24 hour clock: `adb shell settings put system time_12_24 <h>`
- Set the device name: `adb shell settings put global device_name <name>`
- List hidden feature flags: `adb shell device_config list <space>`
- Read a feature flag: `adb shell device_config get <space> <name>`
- Change a feature flag: `adb shell device_config put <space> <name> <value>`
- Delete a feature flag: `adb shell device_config delete <space> <name>`
- Allow apps to use hidden system functions: `adb shell settings put global hidden_api_policy <on>`

## Users, roles and administration

More than one user, work profiles, default apps and device owners.

- List users: `adb shell pm list users`
- Show the present user: `adb shell am get-current-user`
- Create a user: `adb shell pm create-user <name>`
- Create a guest user: `adb shell pm create-user --guest <name>`
- Create a work profile: `adb shell pm create-user --profileOf <user> --managed <name>`
- Rename a user: `adb shell pm rename-user <user> <name>`
- Switch to a user: `adb shell am switch-user <user>`
- Start a user in the background: `adb shell am start-user <user>`
- Stop a user: `adb shell am stop-user <user>`
- Delete a user: `adb shell pm remove-user <user>`
- How many users are possible: `adb shell pm get-max-users`
- Show restrictions of a user: `adb shell pm get-user-restriction --user <user> --all`
- Set a restriction for a user: `adb shell pm set-user-restriction --user <user> <name> <on>`
- Show which app has a role: `adb shell cmd role get-role-holders <role>`
- Give an app a role: `adb shell cmd role add-role-holder <role> <package>`
- Take a role away from an app: `adb shell cmd role remove-role-holder <role> <package>`
- List device and profile owners: `adb shell dpm list-owners`
- Make an app a device administrator: `adb shell dpm set-active-admin <component>`
- Make an app the device owner: `adb shell dpm set-device-owner <component>`
- Make an app the profile owner: `adb shell dpm set-profile-owner --user <user> <component>`
- Remove an administrator app: `adb shell dpm remove-active-admin <component>`
- Set a PIN: `adb shell locksettings set-pin <old> <pin>`
- Remove the screen lock: `adb shell locksettings clear --old <old>`
- Check a PIN: `adb shell locksettings verify --old <old>`

## Information and problem finding

What the device is, what it is doing, logs and full bug reports.

- Show all device properties: `adb shell getprop`
- Show one device property: `adb shell getprop <name>`
- Show model and Android version: `adb shell getprop ro.product.manufacturer; getprop ro.product.model; getprop ro.build.version.release; getprop ro.build.version.sdk; getprop ro.build.version.security_patch`
- Show processor information: `adb shell cat /proc/cpuinfo`
- Show memory: `adb shell cat /proc/meminfo`
- Show memory use of all apps: `adb shell dumpsys meminfo <package>`
- Show processor use now: `adb shell top -b -n 1 -m <count>`
- Watch processor use: `adb shell top -b -d 5 -m 10`
- List running programs: `adb shell ps -A`
- Show the log: `adb shell logcat -d -v time -t <lines> <filter>`
- Watch the log: `adb shell logcat -v time <filter>`
- Show the log of one app: `adb shell logcat -d -v time --pid=$(pidof -s <package>)`
- Show crashes: `adb shell logcat -d -v time -b crash`
- Empty the log: `adb shell logcat -c`
- Set the log size: `adb shell logcat -G <size>`
- Save a full bug report: `adb bugreport <save>`
- List system services: `adb shell dumpsys -l`
- Show the state of a system service: `adb shell dumpsys <service>`
- List services that take commands: `adb shell cmd -l`
- List sensors: `adb shell dumpsys sensorservice`
- List cameras: `adb shell dumpsys media.camera`
- Show USB state: `adb shell dumpsys usb`
- Show users of the microphone and camera: `adb shell dumpsys appops --op RECORD_AUDIO`
- Show when each app was last used: `adb shell dumpsys usagestats`
- Show system messages of the kernel: `adb shell dmesg`
- Show whether the device is protected: `adb shell getprop ro.boot.verifiedbootstate; getprop ro.boot.flash.locked; getenforce`
- Show developer options state: `adb shell settings get global development_settings_enabled; settings get global adb_enabled; settings get global adb_wifi_enabled`

## TV and set-top box

Remote control buttons, inputs, HDMI control and TV settings. For Android TV, Google TV, Fire TV and TV boxes.

- Press a remote control button: `adb shell input keyevent <long> <key>`
- Hold Back and Down together: `adb shell input keycombination -t 3500 KEYCODE_BACK KEYCODE_DPAD_DOWN`
- Switch to an HDMI input: `adb shell input keyevent <key>`
- List TV inputs and channels sources: `adb shell dumpsys tv_input`
- Turn the TV on and switch to this box: `adb shell cmd hdmi_control onetouchplay`
- HDMI-CEC on or off: `adb shell cmd hdmi_control cec_setting set hdmi_cec_enabled <on>`
- Read an HDMI-CEC setting: `adb shell cmd hdmi_control cec_setting get <name>`
- Play TV sound through the sound system: `adb shell cmd hdmi_control setsystemaudiomode <on>`
- ARC on or off: `adb shell cmd hdmi_control setarc <on>`
- Show HDMI devices and messages: `adb shell dumpsys hdmi_control`
- Open the TV's settings: `adb shell am start -a android.settings.SETTINGS`
- Open the TV's accessibility settings: `adb shell am start -a android.settings.ACCESSIBILITY_SETTINGS`
- List apps made for TV: `adb shell cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LEANBACK_LAUNCHER`
- Open a TV app: `adb shell monkey -p <package> -c android.intent.category.LEANBACK_LAUNCHER 1`
- Search on the TV: `adb shell am start -a android.search.action.GLOBAL_SEARCH --es query <text>`
- Match the picture to the film's frame rate: `adb shell cmd display set-match-content-frame-rate-pref <mode>`
- Install from unknown sources, older TVs: `adb shell settings put secure install_non_market_apps <on>`
- Set the sleep time: `adb shell settings put secure sleep_timeout <ms>`
- Fire TV: open developer options: `adb shell am start -n com.amazon.tv.settings.v2/.tv.applications.DeveloperOptionsActivity`

## Watches, cars and other devices

Commands for Wear OS watches, Android Automotive, headsets and Chromebooks.

- Watch: press a button: `adb shell input keyevent <key>`
- Watch: turn the crown: `adb shell input rotaryencoder scroll --axis SCROLL,<steps>`
- Watch: show the connected phone: `adb shell dumpsys companiondevice`
- Watch: open settings: `adb shell am start -a android.settings.SETTINGS`
- Watch: keep the screen on while charging: `adb shell svc power stayon true`
- Car: list car commands: `adb shell cmd car_service help`
- Car: show the car's state: `adb shell dumpsys car_service`
- Car: day or night mode: `adb shell cmd car_service day-night-mode <mode>`
- Headset: show tracking state: `adb shell dumpsys vrmanager`
- Tablet or foldable: show the fold state: `adb shell cmd device_state print-states`
- Tablet or foldable: set the fold state: `adb shell cmd device_state state <state>`
- Tablet: does it support split screen: `adb shell am supports-split-screen-multi-window`
- Any device: what kind is it: `adb shell getprop ro.build.characteristics; pm list features | grep -E 'leanback|television|watch|automotive|touchscreen|telephony|xr'`

## Backup and restore

Save app data to this PC and control Android's own backup.

- Back up apps to this PC: `adb backup -f <save> <apk> <shared> <all> <system> <package>`
- Restore a backup from this PC: `adb restore <file>`
- Is Android's backup on: `adb shell bmgr enabled`
- Turn Android's backup on or off: `adb shell bmgr enable <on>`
- Back up now: `adb shell bmgr backupnow <package>`
- List backup services: `adb shell bmgr list transports`
- List saved backups: `adb shell bmgr list sets`
- Restore one app from Android's backup: `adb shell bmgr restore <package>`
- Show backup details: `adb shell dumpsys backup`

## Restart, recovery and system updates

Restart the device in different ways and install official update files.

- Restart the device: `adb reboot`
- Turn the device off: `adb shell reboot -p`
- Restart only the user interface: `adb shell am restart`
- Restart to recovery mode: `adb reboot recovery`
- Restart to the bootloader (fastboot): `adb reboot bootloader`
- Restart to fastbootd: `adb reboot fastboot`
- Restart to update mode: `adb reboot sideload`
- Restart to update mode, then restart by itself: `adb reboot sideload-auto-reboot`
- Install a full system update file: `adb sideload <file>`
- Open the device's own factory reset screen: `adb shell case $(getprop ro.build.version.sdk) in 31|32|33|34) am start -a com.android.settings.action.FACTORY_RESET;; 24|25) am start -a android.settings.PRIVACY_SETTINGS;; *) am start -n 'com.android.settings/.Settings$SystemDashboardActivity';; esac`
- Show how long the device has been on: `adb shell uptime`
- Show why the device last started: `adb shell getprop sys.boot.reason`

## Connections and adb server

Wired and wireless connections, port forwarding and adb's own server.

- List connected devices: `adb devices <long>`
- Connect to a device over the network: `adb connect <address>`
- Pair with a device using a pairing code: `adb pair <address> <code>`
- Disconnect a network device: `adb disconnect <address>`
- Switch a USB device to network debugging: `adb tcpip <port>`
- Switch the device back to USB debugging: `adb usb`
- Find devices on the network: `adb mdns services`
- Check whether finding devices works: `adb mdns check`
- Show the device's state: `adb get-state`
- Show the device's serial number: `adb get-serialno`
- Show the device's USB path: `adb get-devpath`
- Wait until a device is in a state: `adb wait-for-<transport>-<state>`
- Reconnect the device: `adb reconnect <side>`
- Detach a USB device from adb: `adb detach`
- Attach a detached USB device again: `adb attach`
- Start adb's server: `adb start-server`
- Stop adb's server: `adb kill-server`
- Show adb's version: `adb version`
- Show adb's own help: `adb help`
- Create a new adb key file: `adb keygen <file>`
- Forward a PC port to the device: `adb forward <norebind> <local> <remote>`
- List forwarded ports: `adb forward --list`
- Remove one forwarded port: `adb forward --remove <local>`
- Remove all forwarded ports: `adb forward --remove-all`
- Forward a device port to the PC: `adb reverse <norebind> <remote> <local>`
- List ports forwarded from the device: `adb reverse --list`
- Remove one port forwarded from the device: `adb reverse --remove <remote>`
- Remove all ports forwarded from the device: `adb reverse --remove-all`
- Allow this PC for ever, no 7 day limit: `adb shell settings put global adb_allowed_connection_time 0`
- Put the normal 7 day limit back: `adb shell settings delete global adb_allowed_connection_time`
- Turn wireless debugging on or off: `adb shell settings put global adb_wifi_enabled <on>`
- Send a command to an emulator: `adb emu <command>`

## Developer and testing

For people who write or test apps.

- Restart adb with root rights: `adb root`
- Restart adb without root rights: `adb unroot`
- Make system partitions writable: `adb remount <restart>`
- Turn verity off: `adb disable-verity`
- Turn verity on: `adb enable-verity`
- List apps that can be debugged: `adb jdwp`
- Run a command as an app: `adb shell run-as <package> <command>`
- Run tests: `adb shell am instrument -w <component>`
- List test packages: `adb shell pm list instrumentation`
- Random test of an app (monkey): `adb shell monkey -p <package> -v --throttle <ms> <count>`
- Set the app to debug: `adb shell am set-debug-app <wait> <package>`
- Clear the app to debug: `adb shell am clear-debug-app`
- Make an app crash: `adb shell am crash <package>`
- Save an app's memory: `adb shell am dumpheap <process> <remote>`
- Send a low memory signal: `adb shell am send-trim-memory <process> <level>`
- Watch for crashes and hangs: `adb shell am monitor`
- Record a system trace: `adb shell perfetto -o /data/misc/perfetto-traces/eadh -t <seconds>s sched freq idle am wm gfx view`
- Show drawing speed of an app: `adb shell dumpsys gfxinfo <package>`
- Turn an app compatibility change on or off: `adb shell am compat <on> <change> <package>`
- Demo mode of the status bar: `adb shell settings put global sysui_demo_allowed <on>`
- Read data of a content provider: `adb shell content query --uri <uri>`
- Do not keep screens of apps: `adb shell settings put global always_finish_activities <on>`
- Stay awake while charging: `adb shell settings put global stay_on_while_plugged_in <value>`
- List built-in programs: `adb shell ls /system/bin`
- Test harness mode: `adb shell cmd testharness enable`
- Convert a memory file: `hprof-conv <file> <save>`
- Convert a picture to ETC1: `etc1tool <file> --encode -o <save>`
- Read a database file: `sqlite3 <file> <command>`
- Show the file system maker's version: `mke2fs -V`

## Fastboot (bootloader)

For a device in bootloader or fastbootd mode. Most of these commands can erase or break a device.

- List devices in the bootloader: `fastboot devices <long>`
- Restart the device normally: `fastboot reboot`
- Restart to the bootloader again: `fastboot reboot bootloader`
- Restart to recovery: `fastboot reboot recovery`
- Restart to fastbootd: `fastboot reboot fastboot`
- Show all bootloader values: `fastboot getvar all`
- Show one bootloader value: `fastboot getvar <name>`
- Can the bootloader be unlocked: `fastboot flashing get_unlock_ability`
- Unlock the bootloader: `fastboot flashing unlock`
- Lock the bootloader: `fastboot flashing lock`
- Unlock critical partitions: `fastboot flashing unlock_critical`
- Lock critical partitions: `fastboot flashing lock_critical`
- Write an image to a partition: `fastboot flash <slot> <verity> <part> <file>`
- Install a full image package: `fastboot <wipe> update <file>`
- Flash everything from a build folder: `fastboot <wipe> flashall`
- Start an image without installing it: `fastboot boot <file>`
- Erase a partition: `fastboot erase <part>`
- Format a partition: `fastboot format <part>`
- Erase all user data: `fastboot -w`
- Choose the active slot: `fastboot set_active <slot>`
- Copy a partition to this PC: `fastboot fetch <part> <save>`
- Maker's own command: `fastboot oem <command>`
- Test system (GSI): state or removal: `fastboot gsi <what>`
- Finish or cancel a waiting update: `fastboot snapshot-update <what>`
- Create a logical partition: `fastboot create-logical-partition <part> <size>`
- Delete a logical partition: `fastboot delete-logical-partition <part>`
- Resize a logical partition: `fastboot resize-logical-partition <part> <size>`
- Empty the super partition: `fastboot wipe-super <file>`
- Send a file to the bootloader's stage: `fastboot stage <file>`
- Get a file from the bootloader's stage: `fastboot get_staged <save>`
- Show fastboot's help: `fastboot help`
- Show fastboot's version: `fastboot --version`

## Other Android tools for this PC

Extra programs. Each works when it is installed. scrcpy is the most useful: it plays the phone's sound, speech too, on this PC.

- Hear the phone on this PC: `scrcpy --no-video --no-window <both>`
- Mirror and control the phone: `scrcpy <size> <off> <awake>`
- Use this PC's keyboard as the phone's keyboard: `scrcpy --no-video --no-audio --keyboard=uhid --mouse=disabled`
- Record screen and sound to a file: `scrcpy --no-window --time-limit=<seconds> --record=<save>`
- Show scrcpy's version: `scrcpy --version`
- Install scrcpy: `winget install --exact --id Genymobile.scrcpy --accept-source-agreements --accept-package-agreements`
- Show what an app file is: `aapt2 dump badging <file>`
- Show permissions in an app file: `aapt2 dump permissions <file>`
- Check the signature of an app file: `apksigner verify --verbose --print-certs <file>`
- Check the alignment of an app file: `zipalign -c -v 4 <file>`
- List Android emulators on this PC: `emulator -list-avds`
- Start an Android emulator: `emulator -avd <name>`
- List Android SDK packages: `sdkmanager --list`
- Install an Android SDK package: `sdkmanager <package>`
- List possible emulator devices: `avdmanager list device -c`
