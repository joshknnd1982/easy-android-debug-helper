"""Every error in plain English, with something to do about it.

The error texts come from the source code of adb, fastboot, Android's own commands, scrcpy and Windows. tell() always gives an
answer: for an error that is not in the list it repeats what the tool said and gives the steps that help most often.

In the table, [Name of a command] becomes the name with its page, so that a person can find it. A test checks that each exists.
"""
import re
import zipfile
from dataclasses import dataclass

from .system import LINUX, either

DO = "What you can do: "

ALLOW = ("Unlock the device. It asks Allow USB debugging. With a screen reader, swipe right to Always allow from this computer and double tap, "
         "then swipe right to Allow and double tap. On a TV, use the arrow buttons and OK.")
RECONNECT = "Unlock the device, unplug the cable and plug it in again, or for Wi-Fi turn Wireless debugging off and on. Then press F5."
AGAIN = "Unlock the device and try once more. If it fails again, restart the device, wait a minute after you unlock it, and try again."
NO_COMMAND = ("If you typed the command yourself, check the spelling. Otherwise this feature came with another Android version, or the maker removed it: "
              "press Ctrl+F to find a similar command, or change it in the device's own Settings app.")
MAKER = ("In Developer options, on Xiaomi, turn on USB debugging (Security settings). On Oppo, Realme and OnePlus, turn on Disable permission monitoring. "
         "Then unplug the device, plug it in again and repeat this.")
OPEN_APP = "Open the app on the device from its list of apps, wait until it has started, then try again."
NAME = "Use the button Choose app, so that the name is right. [List installed apps] has all names."
FREE = "Delete files or apps you do not need. [Free space by trimming all caches] can make room without deleting anything of yours. Then try again."
UNLOCK_BOOT = ("Unlocking the bootloader would allow it, but that deletes everything on the device, and many makers do not permit it. "
               "Without that, use the maker's own update or repair program.")
SDK = "It is part of the Android SDK. Install Android Studio, or Google's command line tools, then start this program again."
JAVA = "Install a newer Java, for example " + either("Microsoft Build of OpenJDK or Eclipse Temurin", "OpenJDK from your system's own programs") + ", then start this program again."
STAGE = "Restart the device and try again. If it goes on, restart the PC too."

# (what the tools write, what it means, what a person can do). The first one that fits is used, so the special ones come first.
KNOWN = [
    (r"clearing only the cache needs Android 13", "This Android version can only delete all data of an app, not its cache alone. So nothing was deleted.",
     "Use [Free space by trimming all caches]. It clears only caches, on all Android versions."),
    (r"does not have same cert as (?:old|new) installer", "Android refused, because the PC is not signed by the same maker as that store.",
     "Use the page Appear installed from Google Play, with Ctrl+Shift+P. It has a way that works."),
    # ----- a maker's lock, and rights
    (r"GRANT_RUNTIME_PERMISSIONS|REVOKE_RUNTIME_PERMISSIONS|WRITE_SECURE_SETTINGS|INJECT_EVENTS|MANAGE_APP_?OPS_MODES",
     "This phone's maker blocks this until one more switch is on.", MAKER),
    (r"has not requested permission|not a changeable permission type",
     "Android refused because the app itself does not ask for this permission, or the permission is reserved for the system. No PC command can change that.",
     "Update the app, because a newer version may ask for it. For a screen reader, F7 gives every kind of access that the app can take."),
    (r"Unknown permission", "This device's Android version does not know this permission.",
     "Check the spelling. The Permissions page has the names, and its button for the device's own permissions lists what this device knows."),

    # ----- Windows' installer, before Android's words for the same thing
    (r"No package found matching|No applicable installer|Failed when (?:opening|searching) source|0x8a15", either("Windows could not get this program from its store of programs.", "The system could not get this program."), "Check the internet connection and try again. Or download it from the maker's own web page, for scrcpy github.com/Genymobile/scrcpy."),

    # ----- installing and removing
    (r"INSTALL_FAILED_ALREADY_EXISTS", "The app is already installed.", "Nothing more is needed. To install it fresh, uninstall it first."),
    (r"INSTALL_FAILED_INSUFFICIENT_STORAGE|not enough space|Requested internal only, but not enough space", "There is not enough free space on the device.", FREE),
    (r"INSTALL_FAILED_UPDATE_INCOMPATIBLE|INSTALL_FAILED_SHARED_USER_INCOMPATIBLE|signatures do not match",
     "The same app from another maker or source is installed.", "Uninstall the installed one first, which deletes its data. The Sideload apps page can do that for you: after the installation it asks whether to replace the app, and it takes care of speech."),
    (r"INSTALL_FAILED_VERSION_DOWNGRADE", "A newer version is installed.", "Keep the newer one. Or uninstall it first, which deletes its data. The Sideload apps page can do that for you: after the installation it asks whether to replace the app, and it takes care of speech."),
    (r"INSTALL_FAILED_OLDER_SDK", "This app needs a newer Android version than the device has.", "Install a system update if there is one, or get an older version of the app."),
    (r"INSTALL_FAILED_NEWER_SDK", "This app was made for an older Android version only.", "Get a newer version of the app."),
    (r"INSTALL_FAILED_NO_MATCHING_ABIS|INSTALL_FAILED_CPU_ABI_INCOMPATIBLE|MULTI_ARCH_NOT_MATCH", "This app was made for a different kind of processor.",
     "Get the file for this device's processor. The button About this device tells the processor types. An .apks or .xapk file often holds all of them."),
    (r"INSTALL_FAILED_MISSING_SPLIT", "This file is only one part of the app.", "Add all the parts, or use an .apks, .apkm or .xapk file."),
    (r"INSTALL_FAILED_DEPRECATED_SDK_VERSION", "This app is too old for this Android version.", "On the Sideload apps page, turn on the option for very old apps and try again."),
    (r"INSTALL_FAILED_USER_RESTRICTED", "The phone blocked it.",
     "If the phone asks a question, swipe right to Install and double tap; Xiaomi gives only about ten seconds. Then try again. On Xiaomi, turn on Install via USB in Developer options."),
    (r"INSTALL_FAILED_VERIFICATION|Verification failed.*Play Protect", "The phone's safety check, for example Play Protect, blocked this app.",
     "Be sure that the app comes from a maker you trust. If it does, [Turn install checks for adb on or off] can turn the check off for installs from the PC. Turn it on again afterwards."),
    (r"INSTALL_FAILED_ABORTED", "The installation was refused or cancelled on the phone.",
     "Try again, keep the phone unlocked, and answer its question: swipe right to Install or Continue and double tap."),
    (r"INSTALL_FAILED_TEST_ONLY", "This is a test version of an app.", "On the Sideload apps page, turn on the option for test versions and try again."),
    (r"INSTALL_FAILED_CONFLICTING_PROVIDER", "Another installed app uses the same internal name.", "Uninstall that app first. It is often another version of the same app."),
    (r"INSTALL_FAILED_DUPLICATE_PERMISSION", "Another installed app already defines one of this app's permissions.", "Uninstall that app first. It is often another version of the same app."),
    (r"INSTALL_FAILED_MISSING_SHARED_LIBRARY", "The device lacks a system part that this app needs.", "Get a version of the app for this kind of device. Apps that need Google's services do not run on devices without them."),
    (r"INSTALL_FAILED_MISSING_FEATURE", "The device lacks hardware that this app needs.", "Get a version of the app for this kind of device, for example its TV version."),
    (r"INSTALL_PARSE_FAILED_NO_CERTIFICATES", "The app file is not signed, so Android will not install it.", "Download the app again from its maker."),
    (r"INSTALL_PARSE_FAILED_NOT_APK|INSTALL_FAILED_INVALID_APK|Failed to parse APK|filename doesn't end \.apk",
     "The file is not a complete app. It may be damaged or only part of an app.", "Download it again. If the app came in several files, add all of them together."),
    (r"INSTALL_PARSE_FAILED", "Android could not read the app file. It may be damaged or made for another Android version.", "Download it again, or get another version of the app."),
    (r"INSTALL_FAILED_(?:INTERNAL_ERROR|DEXOPT|CONTAINER_ERROR|MEDIA_UNAVAILABLE|SESSION_INVALID|OTHER_STAGED)", "Android could not finish the installation because of a problem inside the device.", "Restart the device and try again. If it goes on, make free space on the device."),
    (r"INSTALL_FAILED|INSTALL_ACTIVATION_FAILED", "Android refused to install the app.", "Restart the device and try again. If it is refused again, get another version of the app."),
    (r"DELETE_FAILED_INTERNAL_ERROR", "Android did not remove this app. It is usually a built-in app, which cannot be deleted for good.",
     "The Uninstall apps page removes built-in apps for you and can put them back. If the device refuses that too, it turns the app off."),
    (r"DELETE_FAILED_DEVICE_POLICY_MANAGER|active (?:device )?admin", "The app is a device administrator, so Android protects it from being removed or turned off.",
     "On the device, open Settings, Security, Device admin apps, and turn this app off there. Or use [Remove an administrator app]. Then try again."),
    (r"DELETE_FAILED_USER_RESTRICTED|DELETE_FAILED_OWNER_BLOCKED|DELETE_FAILED_FOR_CHILD_PROFILE|(?:install|uninstall)ing? .*(?:restricted|disallowed) by",
     "An administrator of this device, for example a company or a parent, does not allow this.", "Ask the person who manages the device. [List device and profile owners] tells which app manages it."),
    (r"DELETE_FAILED_APP_PINNED", "The app is pinned to the screen, so it cannot be removed now.", "Hold Back and Overview together to unpin it, or restart the device, then try again."),
    (r"DELETE_FAILED_USED_SHARED_LIBRARY", "Other apps on the device need this one.", "Uninstall the apps that need it first, or keep it."),
    (r"DELETE_FAILED_ABORTED", "The removal was cancelled.", "Try again and keep the phone unlocked."),
    (r"not installed for|package not found|Unknown package|Package '?[\w.]+'? (?:is unknown|does(?:n't| not) exist|(?:was )?not found)|NameNotFoundException|not found in system|No package found|Package not found",
     "The device has no app with this name, or it is not installed for the present user.", NAME),
    (r"Could not access the Package Manager|Is the system running|Can't find service:? '?(?:package|activity|settings|window)\b", "The device is still starting, so Android cannot take commands yet.", "Wait a minute, unlock the device, and try again."),
    (r"Cannot disable (?:a )?(?:protected|system|miui|core)|protected package|Shell cannot change component state",
     "Android or the phone's maker protects this app from being changed from a PC.", "On the device, open Settings, Apps, choose the app, and find Disable there. Many system apps cannot be turned off, because the phone needs them."),
    (r"No available rollbacks", "Android has kept no earlier version of this app.", "Uninstall the app and install the older version from its file. Uninstalling deletes the app's data."),
    (r"CLEAR_APP_USER_DATA", "This phone's maker does not let a PC delete the data of apps.", MAKER),

    # ----- the connection with the device
    (r"device unauthorized|unauthorized\.|Device is unauthorized|device still authorizing|failed to authenticate to", "The device has not allowed this computer yet.", ALLOW),
    (r"no devices/emulators found|device '.*?' not found|device not found|no devices found|no device with transport id|no such device|Could not find any ADB device|Could not find ADB device",
     "No device is connected, or its connection was lost.", "Plug the device in and unlock it, then press F5. The Device and setup page has the steps for turning on developer mode and debugging."),
    (r"more than one (?:device|emulator)|Multiple \(\d+\) ADB devices", "More than one device is connected, so it is not clear which one is meant.",
     "Press Ctrl+D and choose one in the Device list, or unplug the others. [Disconnect a network device] ends a Wi-Fi connection to the same phone."),
    (r"device offline|Device could not be connected \(state=", "The device is connected but not answering.", RECONNECT),
    (r"adb server version \(\d+\) doesn't match", "Another program on this PC uses a different version of adb, and the two disturb each other.",
     "Close the other program, for example Android Studio, a phone maker's suite or an emulator. Then use [Stop adb's server] and press F5."),
    (r"failed to start daemon|could not start server|cannot connect to daemon|could not read ok from ADB Server|daemon still not running|failed to check server version|Could not start adb server",
     "adb's helper program on this PC did not start.", "Close other programs that use Android devices, for example Android Studio or a phone maker's suite, then press F5. If it goes on, restart the PC, and " + either("allow adb.exe in your virus scanner and firewall.", "allow port 5037 inside this PC in your firewall.")),
    (r"insufficient permissions for device|no permissions|LIBUSB_ERROR", either("Windows has a driver problem with this device.", "Linux does not let you use this device over USB."),
     either("Install the phone maker's USB driver, or Google's USB driver from Windows Update under optional updates. Then plug the device in again. Wi-Fi debugging needs no driver.",
           "Unplug the device, unlock it, and plug it in again while you are logged in at this PC. Linux with systemd 258 or later, such as Sona Linux, then allows it by itself. An older Linux needs its package with the USB rules, the udev rules, for Android devices. Wi-Fi debugging needs no such rule.")),
    (r"protocol fault|Wrong password or connection was dropped|Unable to start pairing client|No pairing code provided",
     "Pairing failed. The code and the pairing address change every time.",
     "On the device, open Pair device with pairing code again, leave it open, and type the new code. The button Find devices on the network fills in the new address."),
    (r"cannot resolve host|No such host is known|\(11001\)|getaddrinfo failed|Name or service not known|unknown host", "There is no computer or device with that name on the network.",
     "Check the address for typing mistakes and use numbers, for example 192.168.1.20:5555. If numbers fail too, check the internet or Wi-Fi connection."),
    (r"network is unreachable|unreachable (?:network|host)|\(100(?:51|65)\)|No route to host", "This PC or the device has no way to reach that address.", "Connect both to the same Wi-Fi network, not a guest network, and turn off a VPN on both. Then try again."),
    (r"cannot connect to|failed to connect to|\(100(?:60|61)\)|Connection refused|Connection timed out|Could not connect to",
     "The device did not answer at that address.",
     "Check that both are on the same Wi-Fi network and that wireless debugging is on. The port number changes, so find it again on the device, or use the button Find devices on the network. A USB cable always works."),
    (r"cannot bind listener|Only one usage of each socket address|\(10048\)|cannot rebind existing socket|Address already in use", "Another program already uses this port number.",
     "Use another port number, for example one higher. [Remove all forwarded ports] frees the ports that adb itself holds."),
    (r"listener '.*' not found", "This port is not forwarded now, so there is nothing to remove.", "[List forwarded ports] tells which ones there are."),
    (r"invalid port|bad port|Invalid port number", "This is not a valid port number.", "Use a number from 1024 to 65535, for example 5555."),
    (r"timeout expired while waiting for device", "The device did not come back in time.", RECONNECT),
    (r"waiting for (?:any )?device", "Fastboot waits for a device in bootloader mode and has found none.",
     "Press Escape to stop. Restart the device with [Restart to the bootloader (fastboot)]. If it is there already, " + either("its USB driver is missing: install the phone maker's driver.", "Linux may not let you use it over USB: unplug it and plug it in again.")),
    (r"took too long and was stopped|timed out after|Remove user \d+ timed out", "The device did not finish this in time.", AGAIN),
    (r"^(?:adb(?:\.exe)?: )?error: closed|connection reset|Connection was closed|read response from server|write failure during connection|no response: |failed to read copy response|connect error for|forcibly closed|\(100(?:53|54)\)",
     "The connection to the device broke while it worked.", RECONNECT + " Try another cable or USB port if it happens often."),
    (r"sideload connection failed|failed to read command|closed$.*sideload|Installation aborted", "The device ended the transfer of the update file.",
     "The file may be made for another model, or be older than the installed system. Get the right full update file for this exact model from its maker, restart to update mode and try again."),
    (r"is not supported by the device|not supported on the target device|not supported on this device|is not supported by this device", "This device's Android version is too old or too different for this command.", NO_COMMAND),

    (r"No available upgrade found|No newer package versions|already installed", "It is already installed, and it is the newest version.", "Nothing more is needed. If this program does not find it, close this program and start it again."),

    # ----- the bootloader
    (r"not allowed in lock|locked state|Device is locked|device is lock|locked device|lock state", "The bootloader is locked, so the device refuses this.", UNLOCK_BOOT),
    (r"(?:unlock|oem unlock|flashing).*(?:is |are )?not allowed|unlock ability|OEM unlock", "The device does not allow unlocking.",
     "Start Android normally, and in Developer options turn on OEM unlocking. Some makers also want a code from their web site or a waiting time, and some never allow it. Unlocking deletes everything on the device."),
    (r"remote: '?(?:unknown command|unsupported command|invalid command|command not (?:supported|allowed|found))", "This device's bootloader does not have this command.",
     "Some commands work only in the other mode: try [Restart to fastbootd] or [Restart to the bootloader again], then repeat this."),
    (r"No such partition|partition (?:table )?doesn't exist|unknown partition|invalid partition|Could not find partition|partition does not exist", "The device has no partition with this name.",
     "[Show all bootloader values] lists the partitions of this device. Some are only found after [Restart to fastbootd]."),
    (r"fastbootd|userspace fastboot|only available in the bootloader", "This works only in the other kind of fastboot mode.", "Use [Restart to fastbootd], or [Restart to the bootloader again] if you are in fastbootd now. Then repeat this."),
    (r"requirements not met|IGNORE, product is|doesn't have required partition", "This package was made for another model, so it was not written.", "Get the package for this exact model from its maker. Never force a package of another model: the device may not start any more."),
    (r"Not enough space to resize|data too large|size too large|Data size too large", "The file is too big for this part of the device.", "Check that the file is for this exact model and this partition."),
    (r"does not support slots|No known slots|Slot .* does not exist", "This device does not have two system slots.", "Leave the slot empty and try again."),
    (r"Status read failed|Write to device failed|no link", "The USB connection broke while fastboot worked.", "Do not turn the device off. Use another cable and a USB port on the PC itself, not a hub, then repeat the same command."),
    (r"battery (?:is )?(?:too )?low|low battery|low power", "The battery is too low for this.", "Charge the device to at least half, then try again."),

    # ----- roots and developer builds
    (r"cannot run as root in production builds", "This only works on special developer builds of Android, not on normal phones.", "Nothing can change that on a normal phone. For screen readers and speech engines, F7 gives full access without root."),
    (r"remount failed|Not running as root|verity|must be root|Need root|requires root|only root|not permitted.*root|\bsu: ", "This needs root rights, which normal phones do not give.",
     "Use another way without root: press Ctrl+F to find a command for the same thing. For screen readers and speech engines, F7 gives full access without root."),
    (r"not debuggable", "This app does not allow this. Only test versions of apps do.", "Ask the app's maker for a test version, called a debug build."),

    # ----- device owners, users, screen lock
    (r"Not allowed to set the device owner|already some accounts|already several users|already provisioned|owner is already set|already has a device owner",
     "Android allows a device owner only on a device without accounts and without other users.", "Remove all accounts in Settings, Passwords and accounts, and all extra users, then try again. Add the accounts again afterwards. Otherwise it works only right after a factory reset."),
    (r"Attempt to remove non-test admin|Unknown admin", "Android does not let a PC remove this administrator app, or the name is wrong.", "On the device, open Settings, Security, Device admin apps, and turn the app off there."),
    (r"user \d+ doesn't exist|Invalid user|No such user|no such user|User \d+ does not exist", "The device has no user with this number.", "[List users] tells the numbers. Leave the field empty for the present user."),
    (r"couldn't create User|Cannot add more|Maximum .*users", "The device cannot have another user.", "[How many users are possible] tells the limit. Delete a user you do not need, or add the user in the device's own Settings app."),
    (r"couldn't remove user|Failed to switch|could not (?:start|unlock) user", "Android refused to change this user.", "The main user cannot be removed. For another user, switch to the main user first, then try again."),
    (r"[Oo]ld password .*(?:didn't|incorrect|not)|provided incorrectly|[Cc]redential .*(?:didn't|not) match|failed to verify", "The present PIN, pattern or password was wrong.", "Type the present one again. After several wrong tries the device makes you wait, first 30 seconds, then longer."),

    # ----- opening apps and services
    (r"No activities found to run|Activity class .* does not exist|unable to resolve|No Activity found|No activity found|Intent does not match any activities|does not match any activities|unable to …?resolve",
     "The device has no app or screen that opens this.", "Check the name or address. A settings screen may be missing on this device: open Settings on the device and find it there. For an app, use the button Choose app."),
    (r"not exported from uid|Permission Denial: (?:starting|bindService|Accessing service|opening provider)|do not have permission to access it", "The app keeps this part to itself, so a PC may not open it.", OPEN_APP),
    (r"app is in background|Background start not allowed|BackgroundServiceStartNotAllowed|ForegroundServiceStartNotAllowed", "Android does not let an app that is not open start this.", OPEN_APP),
    (r"no service started|Service not found|Error stopping service|Not found; no service", "The app has no such service, or it does not run.", "[List running services] tells which services run now. Check the name of the service."),
    (r"Bad component name|must be a ComponentName|Bad activity|Bad service", "This is not the full name of an app's part.", "Write the app name, a slash and the name of the part, for example com.example.app/.MainActivity."),
    (r"PROCESS CRASHED|has crashed|keeps stopping|FATAL EXCEPTION", "The app stopped with an error of its own.", "Restart the device and update the app. If it goes on, tell the app's maker."),

    # ----- files
    (r"No space left on device|There is not enough space on the disk|Errno 28|WinError 112", "There is no free space left.", FREE + " If the file goes to this PC, free space on the PC."),
    (r"Read-only file system", "That part of the device cannot be written to. It belongs to the system.", "Use a folder of your own, for example /sdcard/Download."),
    (r"cannot stat '|failed to stat |cannot load '|could not load '|failed to open zip file|opening '.*' locally|unable to open file|Could not open '", "The file on this PC cannot be opened or does not exist.",
     "Choose the file again with the button Choose file. If it is on OneDrive or a network drive, copy it to a folder on this PC first. Close the program that uses it."),
    (r"cannot create '|backup unable to create|failed to create temporary", "The file cannot be written on this PC.", "Choose another folder, for example Documents, and a name without the signs : * ? \" < > and |."),
    (r"Permission denied|Operation not permitted", "The device does not let adb open or change that file, folder or program.", "The folder /sdcard and everything below it, except Android/data and Android/obb on newer versions, is open. Files of other apps are private: use the app's own export or backup."),
    (r"No such file or directory|remote object .* does not exist|does not exist or is not a regular", "That file or folder does not exist.", "Check the spelling, also of capital letters. [List a folder] tells what is in a folder. The main storage is /sdcard."),
    (r"Directory not empty", "The folder is not empty.", "Use [Delete a folder and everything in it] if you are sure."),
    (r"File exists", "There is already a file or folder with this name.", "Use another name, or delete the old one first."),
    (r"Is a directory", "This is a folder, not a file.", "Add the name of the file, or use the command for folders."),
    (r"Not a directory|is not a directory", "This is a file, not a folder.", "Write a folder that exists, for example /sdcard/Download/."),
    (r"[Aa]rgument list too long|shell command too long|path too long", "The command or the name is too long.", "Do it in smaller parts, or give the file a shorter name."),

    # ----- settings, volumes, screen
    (r"Bad arguments|Invalid namespace|Argument expected|requires an argument|No argument expected|not specified|no \w+ specified|must specify|[Mm]issing argument|expected argument|didn't specify",
     "A value for the command is missing or is one too many.", "Fill in all fields. If you typed the command yourself, Ctrl+E on a command page explains what a command needs."),
    (r"NumberFormatException|should be a number|has to be a number|expected number|must be a positive|Invalid int", "Android expected a number here.", "Use digits only, without a unit, for example 100."),
    (r"bad size|bad density|density must be", "The device does not take this screen size or density.", "Use a size such as 1080x2400 and a density from 120 to 640. [Put the screen size back to normal] undoes a change."),
    (r"Mode .* is not valid|Unknown operation|Unknown op|Bad operation", "This device does not know this switch or this value for it.", "[Show an app's switches] tells the names that this device knows. The values are allow, ignore, deny, foreground and default."),
    (r"null array|Attempt to get length of null", "Android cannot type one of these signs from a PC.", "Use only the letters, digits and signs of an English keyboard. For other signs, use a voice keyboard on the device, or scrcpy on the Other Android tools for this PC page."),
    (r"null root node", "Android shows nothing that can be read now. The screen may be off.", "On the Device screen page, press Wake the screen, then read it again."),
    (r"idle state", "Something on the screen moves all the time, for example a video or an animation, so Android cannot read it.", "Stop it, or press Back or Home, then read the screen again."),
    (r"Could not find provider|Unknown URI|Invalid URI|Unknown authority", "The device has no such store of data.", "Check the name. The app that holds the data may not be installed on this device."),
    (r"no active notification|no snoozed", "That notification is not there any more.", "[List notifications] tells which ones there are now."),
    (r"does not qualify|not qualified|Failed; see logcat", "This app cannot take this role.", "Only an app that is made for the task can be the default, for example a phone app for calls. Choose another app, or set it on the device in Settings, Apps, Default apps."),

    # ----- tools on the PC
    (r"UnsupportedClassVersion|class file version", "The Java on this PC is too old for this tool.", JAVA),
    (r"JAVA_HOME|'java' is not recognized|Unable to locate a Java|no 'java' command", "This tool needs Java, and this PC has none.", JAVA),
    (r"not in the correct format|not a valid Win32|WinError (?:193|216)\b|Exec format error|cannot execute binary|dynamically linked executable", either("This tool was made for another kind of Windows PC, or its file is damaged.", "This tool was made for another kind of PC, or its file is damaged."), "Install the tools again with the button Install or update Android tools on the Device and setup page."),
    (r"Audio disabled|audio capture (?:is )?not supported|before Android 11", "This device cannot send its sound to the PC. That needs Android 11 or later.", "Use a Bluetooth or cable connection for the sound."),
    (r"does not match the client|unrecognized option|unknown option -- ", "The tool on this PC has another version than this command needs.", either("Update it: use [Install scrcpy] again for scrcpy, or Install or update Android tools on the Device and setup page for adb.", "Update it: a newer package of this program brings newer tools. A tool from your system's own programs is updated together with the system.")),
    (r"Server connection failed|Could not (?:open|configure).*codec|Encoding error|MediaCodec", "The device could not send its screen or sound.", "Unlock the device and try again. If it goes on, choose a smaller picture size, because some devices cannot send the full one."),
    (r"[Ii]nstaller hash does not match|does not match Google's checksum", "The downloaded file is not the one that was expected, so it was not installed.", "Try again later. If it goes on, another program or the network changes downloads: try another network."),
    (r"Cannot find AVD|Unknown AVD", "There is no emulator with this name on this PC.", "[List Android emulators on this PC] tells the names."),
    (r"requires hardware acceleration|HAXM|WHPX|[Hh]ypervisor|/dev/kvm", "This PC's processor feature for emulators is off.", either("Turn on Windows Hypervisor Platform in Windows Features, and virtualization in the PC's setup. Then restart the PC.", "Turn on virtualization in the PC's setup, and be sure that your user may use KVM, the file /dev/kvm. Then restart the PC.")),
    (r"Failed to find package|IO exception while downloading|[Ll]icen[sc]es? .*not (?:been )?accepted", "The Android SDK did not install this package.", "Check the name with [List Android SDK packages], check the internet connection, and accept the licenses in a command window with sdkmanager --licenses."),
    (r"unknown subcommand", "The tool on this PC does not know this command.", "Check the spelling of the first word after the tool's name. Without any words, the tool lists what it can do."),
    (r"file is not a database|unable to open database", "This file is not a database that can be read.", "Copy the database from the device again and choose the copy."),
    (r"DOES NOT VERIFY|MANIFEST\.MF", "The signature of this app file is wrong or missing. The file was changed or is damaged.", "Do not install it. Download the app again from its maker."),
    (r"no AndroidManifest|not a zip|Invalid file|failed opening zip", "This file is not an Android app, or it is damaged.", "Choose a file that ends in .apk, or download it again."),

    # ----- general words of Android, last because they are found inside many other errors
    (r"SecurityException|Security exception|Permission Denial|permission denied: calling|Requires? (?:the )?permission|does not have (?:the )?(?:permission|any of)|does not have permission",
     "Android refused: a PC does not have the right to do this on this device. Some commands need a rooted device or a device owner app.",
     "Do it on the device itself in Settings, if it is there. On Xiaomi, Oppo, Realme and OnePlus, one more switch in Developer options often helps: USB debugging (Security settings), or Disable permission monitoring."),
    (r"Can't find service|No shell command implementation|inaccessible or not found|Unknown command|Unknown option|Unknown argument|unknown option|unknown command|Unsupported option|Unsupported argument|No such command|: not found|Invalid command|not implemented",
     "This device's Android version does not have this command.", NO_COMMAND),
    (r"syntax error|unexpected (?:'|\"|EOF|end of)|no closing quote|unmatched", "The device could not understand how the command is written.", "Check quotes and brackets: each one needs its partner. Put text with spaces or the signs & ; ( ) between single quotes."),
    (r"UnsupportedOperationException|[Nn]ot supported", "This device does not support this.", NO_COMMAND),
    (r"DeadSystem|DeadObject|Broken pipe|Failed transaction|Failure calling service|Failed calling service|RemoteException|system server", "The part of Android that does this stopped while it worked.", STAGE),
    (r"OutOfMemory|Out of memory|Cannot allocate memory", "The device has not enough free memory for this.", "Close all apps, or restart the device, then try again."),
    (r"IllegalArgumentException|IllegalStateException|NullPointerException|IndexOutOfBounds|RuntimeException|InvocationTargetException", "Android's own program stopped with an error inside. Most often a value does not fit this device.",
     "Check the values you typed or chose, above all names and numbers. If they are right, this Android version may not support it."),
    (r"^usage:|^Usage:|[Uu]se -h for help|invalid arguments?|Invalid argument", "The command was not written the way this tool wants it.", "Check the values. If you typed the command yourself, run it with the word help to hear how it is written."),
]
KNOWN = [(re.compile(pattern, re.I | re.M), what, do) for pattern, what, do in KNOWN]

# Exit numbers that say something when no text does.
CODES = {
    124: ("The device did not finish the command in time, so it was stopped.", "Try again. To clear a cache, use [Free space by trimming all caches], because some devices do not let a PC clear the cache of one app."),
    126: ("The device does not allow this program to run.", NO_COMMAND),
    127: ("This device's Android version does not have this command.", NO_COMMAND),
    137: ("Android ended the command, often because memory was short.", "Close all apps, or restart the device, then try again."),
    139: ("The program on the device stopped with an error of its own.", NO_COMMAND),
    255: ("The connection to the device broke, or the device refused the command.", RECONNECT),
    3221225477: ("The tool on this PC stopped with an error of its own.", "Install the tools again with the button Install or update Android tools on the Device and setup page."),
    3221225781: ("A file that this tool needs is missing on this PC.", "Install the tools again with the button Install or update Android tools on the Device and setup page."),
    3221225794: (either("Windows could not start the tool.", "Linux could not start the tool."), "Restart the PC. If it goes on, " + either("allow the tool in your virus scanner.", "install the tool again.")),
}
CODES[-1073741819], CODES[-1073741515], CODES[-1073741502] = CODES[3221225477], CODES[3221225781], CODES[3221225794]

# Errors of Windows itself, by their number. ERRNO below leads to them from the numbers of Linux.
WINDOWS = {
    2: ("The file or program does not exist.", "Choose it again with the button Choose file. If it is one of Android's tools, install the tools again on the Device and setup page."),
    3: ("The folder does not exist.", "Choose another folder. If it is on a USB stick or a network drive, connect that first."),
    5: (either("Windows did not allow it.", "Linux did not allow it."), "Choose a folder of your own, for example Documents." + either(" If it goes on, allow this program in your virus scanner, also under Controlled folder access.", "")),
    19: ("The disk is protected against writing.", "Choose a folder on another disk."),
    32: ("Another program uses this file.", "Close the program that has the file open, then try again."),
    39: ("The disk is full.", "Free space on this PC or choose another disk."),
    112: ("The disk is full.", "Free space on this PC or choose another disk."),
    123: (either("The name has signs that Windows does not allow.", "The name has signs that this disk does not allow."), "Use a name without the signs : * ? \" < > and |."),
    193: (either("This program does not run on this kind of Windows PC.", "This program does not run on this kind of PC."), "Install the tools again with the button Install or update Android tools on the Device and setup page."),
    206: ("The name of the file or folder is too long.", "Use a shorter name, or a folder closer to the top of the disk."),
    216: (either("This program does not run on this kind of Windows PC.", "This program does not run on this kind of PC."), "Install the tools again with the button Install or update Android tools on the Device and setup page."),
    225: ("Your virus scanner blocked the file.", "Be sure that the file is safe, then allow it in the virus scanner."),
    1260: ("A rule of this PC's administrator blocks this program.", "Ask the person who manages this PC."),
}
ERRNO = {8: 193, 16: 32, 26: 32, 28: 112, 30: 19, 36: 206, 122: 112} if LINUX else {28: 112}         # wrong kind of program, in use, disk full, write protected, name too long

TOOLS = {"adb": "adb", "fastboot": "Fastboot", "scrcpy": "scrcpy", "winget": either("Windows' program installer", "The program installer"), "shell": "The device"}
WAITING = re.compile(r"waiting for (?:any )?device", re.I)
ERROR_LINE = re.compile(r"error|fail|exception|cannot|can't|could ?n[o']t|unable|invalid|unknown|denied|refused|not ", re.I)
REPORT = "If it goes on, the button Save problem report at the bottom of the window makes a file for the maker of this program."
NO_ANSWER = ("The device did not answer. " + DO + RECONNECT)


@dataclass(frozen=True)
class Problem:
    what: str               # in plain English
    do: str                 # what a person can do about it
    known: bool = True

    def __str__(self):
        return f"{self.what} {DO}{self.do}"


def _named(text: str) -> str:
    """[Name of a command] -> the name and where it is."""
    if "[" not in text:
        return text
    from . import catalog
    pages = {c.title: p.title for p in catalog.PAGES for c in p.commands}
    return re.sub(r"\[([^\]]+)\]", lambda m: f"the command {m.group(1)}, on the page {pages[m.group(1)]}," if m.group(1) in pages else m.group(1), text)


def _tidy(text: str) -> str:
    text = re.sub(r",(?=[.:,;)])", "", _named(text))                             # a comma of a name before another sign
    return re.sub(r"(^|[.:] )(the command )", lambda m: m.group(1) + "The command ", text)


def find(text: str):
    """The first known problem in the text, or None. The lines with an error count before all the rest."""
    lines = text.splitlines()
    best = "\n".join(s for i, s in enumerate(lines) if len(s) < 2000 and (ERROR_LINE.search(s) or i >= len(lines) - 3))[-6000:]
    for part in (best, text[:4000]):
        for pattern, what, do in KNOWN:
            if part and pattern.search(part):
                return Problem(_tidy(what), _tidy(do))
    return None


def said(text: str) -> str:
    """The one line that tells most, without the names of programs in front of it."""
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    lines = [s for s in lines if not re.match(r"at [\w.$]+\(|\.\.\. \d+ more|\* daemon|Performing |Exception occurred while executing", s)] or lines
    line = next((s for s in lines if re.search(r"error|fail|exception|denied|cannot|unable", s, re.I)), lines[-1] if lines else "")
    line = re.sub(r"^(?:(?:adb(?:\.exe)?|fastboot(?:\.exe)?|cmd|error|failure|failed|/system/bin/sh)\s*:\s*|\*+\s*|(?:[a-z]\w*\.)+[A-Z]\w*(?:Exception|Error)\s*:?\s*)+", "", line, flags=re.I).strip()
    return line[:250].rstrip(" .:")


def problem(out: str = "", code: int = None, tool: str = "shell", quote: bool = True) -> Problem:
    """What went wrong and what to do. quote=False: do not repeat what the tool said, because it can hold something personal."""
    known = find(out or "")
    if known:
        return known
    line = said(out or "")
    who = TOOLS.get(tool, tool)
    again = AGAIN if tool in TOOLS and tool != "winget" else "Check what you typed or chose, and try once more."      # the other tools work on this PC alone
    if line and quote:
        return Problem(f"{who} said: {line}. This program does not know this error.", f"{again} {REPORT}", False)
    if code in CODES:
        return Problem(_tidy(CODES[code][0]), _tidy(CODES[code][1]), False)
    number = f", only the error number {code}" if code not in (None, 0) else ""
    return Problem(f"{who} refused it and gave no reason{number}.", f"{again} {REPORT}", False)


def tell(out: str = "", code: int = None, tool: str = "shell", quote: bool = True) -> str:
    """Always a full answer: what the error means and what can be done about it."""
    return str(problem(out, code, tool, quote))


def of(result, tool: str = "", quote: bool = True) -> str:
    """The same for the Result of a command."""
    return tell(result.out, result.code, tool or tool_of(result.argv), quote)


def tool_of(argv: list) -> str:
    """Who gave the answer: the device itself, or the program on this PC."""
    if not argv:
        return "shell"
    name = re.sub(r"\.(exe|bat|cmd)$", "", re.split(r"[\\/]", str(argv[0]))[-1].lower())
    if name == "cmd" and len(argv) > 3:
        return tool_of([argv[3]])
    return "shell" if name == "adb" and "shell" in argv[1:4] else name


def what(text: str) -> str:
    """Only the first half, for a list in which the same advice would come again and again."""
    return text.split(" " + DO)[0]


def advice(text: str) -> str:
    return DO + text.split(DO, 1)[1] if DO in text else ""


def main_reason(texts) -> str:
    """Of several refusals, the reason that comes most often, for the words at the end of a longer job."""
    found = [m.group(1) for m in (re.search(r"(?:not changed|not granted|refused|not allowed|failed)[.:] (.+)", t, re.S) for t in texts) if m]
    return max(found, key=lambda t: (DO in t, found.count(t)), default="")


class Once:
    """Leaves out advice that was given a moment ago, so that a list of refusals stays short to listen to."""

    def __init__(self):
        self.given = set()

    def __call__(self, text: str) -> str:
        tip = advice(text)
        if tip in self.given:
            return what(text)
        if tip:
            self.given.add(tip)
        return text


def on_lines(text: str) -> str:
    """The advice on a line of its own, for reading line by line."""
    return text.replace(" " + DO, "\n" + DO)


def of_exception(e: BaseException) -> str:
    """An error inside this program or from the system."""
    number = getattr(e, "winerror", None)
    if number in WINDOWS:
        return str(Problem(*WINDOWS[number]))
    if isinstance(e, FileNotFoundError):
        return str(Problem(*WINDOWS[2]))
    if isinstance(e, PermissionError):
        return str(Problem(*WINDOWS[5]))
    if isinstance(e, zipfile.BadZipFile):
        return str(Problem("The file is damaged or not complete.", "Download it again."))
    text = str(getattr(e, "reason", "") or e)
    status = getattr(e, "code", None)                                           # an answer of a web server
    if isinstance(e, OSError):
        if isinstance(status, int) and status >= 400:
            return str(Problem(f"The web server refused the download with the number {status}.", "Try again later. If it goes on, the address may have changed: get the newest version of this program."))
        if getattr(e, "errno", None) in ERRNO:
            return str(Problem(*WINDOWS[ERRNO[e.errno]]))
        if re.search(r"CERTIFICATE|SSL", text):
            return str(Problem("The secure connection to the web server failed.", "Check that the date and time of this PC are right. A company network or a virus scanner can also disturb it: try another network."))
        if isinstance(e, TimeoutError) or re.search(r"getaddrinfo|timed out|100(?:51|54|60|61|65)|1100[1-4]|unreachable|refused|reset|name resolution|not known|no route", text, re.I):
            return str(Problem("This PC could not reach the web server.", "Check the internet connection, turn off a VPN, and try again."))
    line = said(text) or type(e).__name__
    return str(Problem(f"This program itself had a problem: {line}.", "Try once more. " + REPORT, False))


def not_installed(tool: str) -> str:
    """A tool on the PC is missing."""
    if tool in ("adb", "fastboot", "etc1tool", "hprof-conv", "sqlite3", "mke2fs", "make_f2fs"):         # all come with Google's platform tools
        return str(Problem(f"{tool} is not installed on this PC.", "Press the button Install or update Android tools on the Device and setup page."))
    if tool == "scrcpy":
        return str(Problem("scrcpy is not installed on this PC.", either(_tidy("[Install scrcpy] installs it."), "Install scrcpy from your system's own programs, then start this program again.")))
    if tool == "winget":
        return str(Problem(either("Windows' program installer, winget, is not on this PC.", "This program installer is only for Windows."), either("Install App Installer from the Microsoft Store.", "Install the program from your system's own programs.") + " Or download the program from its maker's own web page."))
    return str(Problem(f"{tool} is not installed on this PC.", SDK))


def waiting(text: str) -> str:
    """Words for a tool that waits for ever, so that nobody has to guess why nothing happens."""
    return str(find("waiting for device")) if WAITING.search(text) else ""
