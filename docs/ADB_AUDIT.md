# Audit of adb and the other command line tools

Made by `tools/update_docs.py`. The left side comes from the help text of the real programs (platform tools 37.0.3, kept in `tests/data`), the right side is the place in this program. A test fails when a command is missing.

## adb

- `devices`: Connections and adb server: List connected devices
- `help`: Connections and adb server: Show adb's own help
- `version`: Connections and adb server: Show adb's version
- `connect`: Connections and adb server: Connect to a device over the network
- `disconnect`: Connections and adb server: Disconnect a network device; Connections and adb server: Wait until a device is in a state
- `pair`: Connections and adb server: Pair with a device using a pairing code
- `forward`: Connections and adb server: Forward a PC port to the device; Connections and adb server: List forwarded ports
- `reverse`: Connections and adb server: Forward a device port to the PC; Connections and adb server: List ports forwarded from the device
- `mdns`: Connections and adb server: Find devices on the network; Connections and adb server: Check whether finding devices works
- `push`: Files and storage: Copy files to the device; Files and storage: Copy a folder to the device
- `pull`: Apps: Copy an app's file to this PC; Screen and pictures: Take a screenshot and save it on this PC
- `sync`: Files and storage: Copy a system build to the device
- `shell`: all pages, and Any command
- `emu`: Connections and adb server: Send a command to an emulator
- `install`: Installing, advanced: Install one app file; Installing, advanced: Install one app made of several files
- `install-multiple`: Installing, advanced: Install one app made of several files
- `install-multi-package`: Installing, advanced: Install several apps, all or nothing
- `uninstall`: Apps: Uninstall an app
- `bugreport`: Information and problem finding: Save a full bug report
- `jdwp`: Developer and testing: List apps that can be debugged
- `logcat`: Speech settings: Show speech messages in the log; Information and problem finding: Show the log
- `disable-verity`: Developer and testing: Turn verity off
- `enable-verity`: Developer and testing: Turn verity on
- `keygen`: Connections and adb server: Create a new adb key file
- `wait-for`: Connections and adb server: Wait until a device is in a state
- `get-state`: Connections and adb server: Show the device's state
- `get-serialno`: Connections and adb server: Show the device's serial number
- `get-devpath`: Connections and adb server: Show the device's USB path
- `remount`: Developer and testing: Make system partitions writable
- `reboot`: Restart, recovery and system updates: Restart the device; Restart, recovery and system updates: Restart to recovery mode
- `sideload`: Restart, recovery and system updates: Restart to update mode; Restart, recovery and system updates: Restart to update mode, then restart by itself
- `root`: Developer and testing: Restart adb with root rights
- `unroot`: Developer and testing: Restart adb without root rights
- `usb`: Connections and adb server: Switch the device back to USB debugging; Connections and adb server: Wait until a device is in a state
- `tcpip`: Connections and adb server: Switch a USB device to network debugging
- `start-server`: Connections and adb server: Start adb's server
- `kill-server`: Connections and adb server: Stop adb's server
- `reconnect`: Connections and adb server: Reconnect the device
- `attach`: Connections and adb server: Attach a detached USB device again
- `detach`: Connections and adb server: Detach a USB device from adb

`adb shell` has its own switches (`-e`, `-n`, `-T`, `-t`, `-x`). They only matter in a command window; the Any command page opens one.

## fastboot

- `update`: Fastboot (bootloader): Install a full image package
- `flashall`: Fastboot (bootloader): Flash everything from a build folder
- `flash`: Fastboot (bootloader): Write an image to a partition
- `devices`: Fastboot (bootloader): List devices in the bootloader
- `getvar`: Fastboot (bootloader): Show all bootloader values; Fastboot (bootloader): Show one bootloader value
- `reboot`: Fastboot (bootloader): Restart the device normally; Fastboot (bootloader): Restart to the bootloader again
- `flashing`: Fastboot (bootloader): Can the bootloader be unlocked; Fastboot (bootloader): Unlock the bootloader
- `erase`: Fastboot (bootloader): Erase a partition
- `format`: Fastboot (bootloader): Format a partition
- `set_active`: Fastboot (bootloader): Choose the active slot
- `oem`: Fastboot (bootloader): Maker's own command
- `gsi`: Fastboot (bootloader): Test system (GSI): state or removal
- `wipe-super`: Fastboot (bootloader): Empty the super partition
- `create-logical-partition`: Fastboot (bootloader): Create a logical partition
- `delete-logical-partition`: Fastboot (bootloader): Delete a logical partition
- `resize-logical-partition`: Fastboot (bootloader): Resize a logical partition
- `snapshot-update`: Fastboot (bootloader): Finish or cancel a waiting update
- `fetch`: Fastboot (bootloader): Copy a partition to this PC
- `boot`: Fastboot (bootloader): Start an image without installing it
- `stage`: Fastboot (bootloader): Send a file to the bootloader's stage
- `get_staged`: Fastboot (bootloader): Get a file from the bootloader's stage

## Programs on the device

Checked in the source code of Android 17 (branch `android17-qpr2-release`). Used on the pages: `am`, `appops`, `bmgr`, `case`, `cat`, `cmd`, `content`, `cp`, `date`, `device_config`, `df`, `dmesg`, `dpm`, `du`, `dumpsys`, `find`, `getevent`, `getprop`, `if`, `ime`, `input`, `ip`, `locksettings`, `logcat`, `ls`, `media`, `mkdir`, `monkey`, `mv`, `perfetto`, `ping`, `pm`, `ps`, `reboot`, `rm`, `run-as`, `screencap`, `screenrecord`, `settings`, `sha256sum`, `sm`, `svc`, `top`, `uiautomator`, `uptime`, `wm`.

Services used through `cmd`: `accessibility`, `alarm`, `appops`, `audio`, `battery`, `car_service`, `connectivity`, `device_state`, `deviceidle`, `display`, `dreams`, `hdmi_control`, `jobscheduler`, `locale`, `media_session`, `netpolicy`, `notification`, `overlay`, `package`, `phone`, `power`, `role`, `statusbar`, `telecom`, `testharness`, `uimode`, `vibrator_manager`, `wifi`.

Services used through `dumpsys`: `accessibility`, `activity`, `alarm`, `appops`, `audio`, `backup`, `battery`, `batterystats`, `bluetooth_manager`, `car_service`, `companiondevice`, `connectivity`, `deviceidle`, `diskstats`, `display`, `gfxinfo`, `hdmi_control`, `jobscheduler`, `media.camera`, `meminfo`, `netstats`, `notification`, `package`, `power`, `sensorservice`, `telecom`, `telephony.registry`, `thermalservice`, `tv_input`, `usagestats`, `usb`, `vrmanager`.

Every phone has more services than any list can hold, and each maker adds its own. The Any command page therefore asks the connected device itself for its services, programs, settings and properties, and shows their help.

## Other programs for the PC without a window

Used on the pages: `aapt2`, `apksigner`, `avdmanager`, `emulator`, `etc1tool`, `hprof-conv`, `mke2fs`, `scrcpy`, `sdkmanager`, `sqlite3`, `winget`, `zipalign`. `make_f2fs` and `mke2fs` are started by fastboot itself when it formats a partition.

Left out on purpose:

- `gradle`, `lint`, `d8`, `r8`, `aidl` and the NDK tools: they build apps and do nothing with a device.
- `perfetto` for Windows and `systrace`: the device's own `perfetto` is on the Developer and testing page.
- `apkanalyzer` and `bundletool`: they need Java and are for people who publish apps. The Sideload apps page opens .apks files without them.
