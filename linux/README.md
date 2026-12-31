# Easy Android Debug Helper on Linux

The program runs on Linux with every page, command and key of the Windows version. It is made for Sona Linux, the NixOS desktop for blind people, and its screen readers Linda and Orca. Other Linux desktops on 64-bit Intel and AMD PCs should work too, but they are not tested.

This page tells only what is different on Linux. The [read me](../README.md) tells the rest.

## Install it

With Nix, in a folder with this repository's files:

    nix-build -E 'with import <nixpkgs> { }; callPackage ./package.nix { }'
    ./result/bin/easy-android-debug-helper

The package gives the menu two entries: Easy Android Debug Helper, and Android speech rescue, which brings speech back as soon as a phone is connected. The commands are `easy-android-debug-helper` and `easy-android-debug-helper --rescue-speech`.

## The Android tools come with it

There is nothing to download at the first start. The package brings adb, fastboot, mke2fs, sqlite3, etc1tool, hprof-conv, and scrcpy, which shows and controls a device in a window. They are built from the public source code of Android and scrcpy, not taken from Google's download.

- In Options, the field for the tools folder and the button for Google's download are where they are on Windows. The download from Google may not start on NixOS. Everywhere else it can be used.
- New versions of the tools come with a new version of the package.
- Android Studio's own tools, for example apksigner or the emulator, are found when Android Studio is on your PC, as on Windows. The package does not bring them.
- One of Google's tools is missing, make_f2fs. Fastboot needs it only to format a storage partition of the kind F2FS from the PC.

## The cable

No driver and no setting is needed. On Sona Linux, whoever is logged in may use a phone's adb and fastboot connection. The system part that allows this is systemd 258 or later. On an older Linux, adb may say "no permissions". The program then tells you what to do.

## With Linda or Orca

Leave your screen reader running. The program has no voice of its own: Linda or Orca speaks its messages, in your voice and at your rate. A new message stops the one before it, as on Windows.

Two things sound different with Orca. When you come to a list with columns by Tab, Orca says the first column of the selected row; the arrow keys read the whole row. In a message window Orca says the title and the button first, then the text.

Without a running screen reader the messages go out as notifications of the desktop's accessibility system, for others that listen there.

## Your files

- `~/.local/share/EasyAndroidDebugHelper`: settings, the record of changes, and the log. In Options, a button opens this folder.
- Your Documents folder: what you save, and your accessibility settings before a factory reset.

The first folder moves with `XDG_DATA_HOME`. `EADH_DATA_DIR` names another folder for it.

## How it is tested

GitHub Actions ([nix.yml](../.github/workflows/nix.yml)) builds the package without the internet and runs the project's tests on Linux. Then the installed program is used by keyboard on a desktop without a screen. Every page is opened, and the name and kind of each control are read as a screen reader reads them. The documented keys are pressed, also while Linda and Orca run, and what they say is written down. One more test connects a real Android 14 in Google's emulator: it reads the screen and taps in it, installs an app, gives a permission, takes it back, opens a shell, and uninstalls the app. The parts are in `linux/ci`.

It was not tested with a real phone on a cable, and nothing was erased on Linux.
