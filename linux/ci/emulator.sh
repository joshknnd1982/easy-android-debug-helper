#!/usr/bin/env bash
# emulator.sh ADB FOLDER: starts Google's Android emulator without a window on a
# GitHub machine, waits until Android is up, and makes a small app to install.
# The adb of the package is used, so nothing else talks to the emulator.
set -eu
adb=$1; folder=$2
sdk=${ANDROID_HOME:?The Android SDK is needed}
image="system-images;android-34;google_apis;x86_64"
mkdir -p "$folder/app" "$folder/avd"
export ANDROID_AVD_HOME="$folder/avd"        # both of Google's programs look for the device here
ls -l /dev/kvm
sudo chmod 666 /dev/kvm

# the app: a manifest, a name, and a permission that can be given and taken away
cat > "$folder/app/AndroidManifest.xml" <<'XML'
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="org.example.eadhtest">
    <uses-permission android:name="android.permission.READ_CONTACTS" />
    <application android:label="Small Test App" android:hasCode="false" />
</manifest>
XML
tools=$(ls -d "$sdk"/build-tools/*/ | sort -V | tail -1)
platform=$(ls -d "$sdk"/platforms/android-[0-9]* | sort -V | tail -1)/android.jar
"$tools/aapt2" link -o "$folder/app/one.apk" -I "$platform" --manifest "$folder/app/AndroidManifest.xml" --min-sdk-version 24 --target-sdk-version 34 --version-code 1 --version-name 1.0
"$tools/zipalign" -f 4 "$folder/app/one.apk" "$folder/app/two.apk"
keytool -genkeypair -keystore "$folder/app/key" -storepass throwaway -keypass throwaway -alias test -keyalg RSA -keysize 2048 -validity 100 -dname "CN=test" 2> /dev/null
"$tools/apksigner" sign --ks "$folder/app/key" --ks-pass pass:throwaway --out "$folder/small test app.apk" "$folder/app/two.apk"

# the licenses of the SDK are part of GitHub's machines; a question would end this here
"$sdk/cmdline-tools/latest/bin/sdkmanager" emulator "$image" < /dev/null > "$folder/sdk.txt" 2>&1 || { tail -30 "$folder/sdk.txt"; exit 1; }
echo no | "$sdk/cmdline-tools/latest/bin/avdmanager" create avd -n test -k "$image" -d pixel_6 > "$folder/avd.txt" 2>&1 || { cat "$folder/avd.txt"; exit 1; }
"$adb" start-server
nohup "$sdk/emulator/emulator" -avd test -port 5554 -no-window -no-audio -no-boot-anim -no-snapshot -no-metrics -gpu swiftshader_indirect > "$folder/emulator.txt" 2>&1 &
for i in $(seq 120); do
  [ "$("$adb" -s emulator-5554 shell getprop sys.boot_completed 2> /dev/null | tr -d '\r')" = 1 ] && break
  sleep 3
done
"$adb" devices -l
[ "$("$adb" -s emulator-5554 shell getprop sys.boot_completed | tr -d '\r')" = 1 ] || { tail -40 "$folder/emulator.txt"; exit 1; }
"$adb" -s emulator-5554 shell getprop ro.build.fingerprint
"$adb" -s emulator-5554 shell pm list packages | grep -iE "talkback|tts" || true
sleep 20
"$adb" kill-server
