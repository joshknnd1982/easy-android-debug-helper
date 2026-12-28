#!/bin/bash
# Makes eraser.apk with nothing but the Android SDK and Java. Usage: helper/build.sh OUTPUT.apk
# The key is made for this one file and thrown away: the app is never updated, it lives for some seconds on a device.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); out=$(realpath -m "$1"); work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
sdk=${ANDROID_HOME:?The Android SDK is needed}
tools=$(ls -d "$sdk"/build-tools/*/ | sort -V | tail -1)
platform=$(ls -d "$sdk"/platforms/android-[0-9]* | sort -V | tail -1)/android.jar
"$tools/aapt2" compile --dir "$here/res" -o "$work/res.zip"
"$tools/aapt2" link -o "$work/app.apk" -I "$platform" --manifest "$here/AndroidManifest.xml" --min-sdk-version 21 --target-sdk-version 33 \
    --version-code 1 --version-name 1.0 "$work/res.zip"
javac -Xlint:-options -source 8 -target 8 -classpath "$platform" -d "$work/classes" $(find "$here/src" -name '*.java')
"$tools/d8" --release --min-api 21 --lib "$platform" --output "$work" $(find "$work/classes" -name '*.class')
(cd "$work" && zip -q -X app.apk classes.dex)
"$tools/zipalign" -f 4 "$work/app.apk" "$work/aligned.apk"
keytool -genkeypair -keystore "$work/key" -storepass throwaway -keypass throwaway -alias eraser -keyalg RSA -keysize 2048 -validity 20000 \
    -dname "CN=Easy Android Debug Helper factory reset" 2>/dev/null
"$tools/apksigner" sign --ks "$work/key" --ks-pass pass:throwaway --min-sdk-version 21 --out "$out" "$work/aligned.apk"
rm -f "$out.idsig"
"$tools/apksigner" verify --min-sdk-version 21 "$out"
ls -l "$out"
