# app name: easy android debug helper
using python, wxpython, where all controls are properly labeled and accessible in the tab order... We will vibe code an easy-to-use gui for the android "adb" command. All possible adb commands must be exposed in a multi-page dialog, navigable by ctrl+tab.

# rules

r1. research and audit adb and all possible adb commands, and any other useful android platform headless cli commands that can be run on windows.
r2. detect whether any kind of android device is connected, if not, tell the user how to turn on developer mode, usb debugging, and wifi debugging too. detect whether android platform tools plus adb are installed, if so, continue, if not, offer to install it for the user. the user means anyone on any pc, not just the author of this file and author of GitHub.com/joshknnd1982 ... 
r3. categorize commands in multi-page dialogs.
r4. there must be a category for every possible android permission, with a focus on permissions that let screen readers access parts of android, normally only available through rooting the android phone or by using shizuku android app.
r5. create an accessible way through this gui wrapper, for a user to select one app or apk file, multiple apps or apk files, or a folder full of apk files, and sideload all of them at once.
r6. create a command that will switch the user back to the default android tts system voice, in case user should lose speech on his phone. So if user somehow switches to a non-working tts engine, the user can plug his phone into his pc, and by using this app plus a cli command performed by this gui app, quickly get some kind of tts speech back on his phone, so user's preferred android screen reader works again as quickly and easily as possible.
r7. This app should let the user work with any kind of android device that supports usb and wireless debugging and developer mode, phones, tvs, tv set top boxes, tablets, and so on along with all of their respective commands.
r8. use markdown files to help you develop this app, using a plan so you stick to the app specs I want.
