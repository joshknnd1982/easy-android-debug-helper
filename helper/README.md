# The helper app for the factory reset

adb itself may not erase an Android device. An app that is a device administrator may. This tiny app is that and nothing more. The page Factory reset puts it on the device, makes it an administrator, and tells it to erase the device. It disappears with everything else.

- It asks for no permissions, has no screen, and never uses the internet.
- It listens only to a PC that is connected with adb and allowed on the device. Its receiver asks for the right MANAGE_DEVICE_ADMINS, which other apps cannot get.
- It knows two requests: `erase`, with or without the memory card, and `leave`, which gives the administrator's right back so that the app can be uninstalled.
- It never touches Android's protection against theft: after the reset Android can ask for the former Google account or PIN.

## How it is made

`helper/build.sh OUTPUT.apk` needs Linux, Java and the Android SDK. The GitHub workflow "Make the helper app" runs it when something in this folder changes, and keeps the file as an artifact named eraser. Put that file into `eadh/assets/helper/eraser.apk`. The signing key is made for one build and thrown away, because the app is never updated.

`tests/test_reset.py` checks that the file is there and has the right name. The GitHub workflow "Factory reset on a virtual phone" is started by hand: it erases Google's virtual phones with the program's own code.
