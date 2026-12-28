#!/bin/bash
# Experiment: what works on this Android?
api=$1; o=probe-$api; mkdir -p $o; H=io.github.joshknnd1982.eadh.eraser
s() { echo "\$ $*"; timeout 60 adb shell "$@" 2>&1; echo "[$?]"; }
look() { s "uiautomator dump --compressed /data/local/tmp/v.xml"; adb pull /data/local/tmp/v.xml $o/$1.xml >/dev/null 2>&1; python3 - $o/$1.xml <<'P'
import sys,xml.etree.ElementTree as E
try:
    for n in E.parse(sys.argv[1]).iter("node"):
        if n.get("text") or n.get("content-desc") or n.get("clickable")=="true" or n.get("scrollable")=="true":
            print("   ", n.get("package"), n.get("resource-id"), repr(n.get("text")), repr(n.get("content-desc")), n.get("class"), "en" if n.get("enabled")=="true" else "DISABLED", "click" if n.get("clickable")=="true" else "", "scroll" if n.get("scrollable")=="true" else "", n.get("bounds"))
except Exception as e: print("no view", e)
P
}
{
s "getprop ro.build.version.sdk; getprop ro.build.type; getprop ro.adb.secure; getprop ro.frp.pst; id"
echo "=== erase page, direct"
s "am start -W -a com.android.settings.action.FACTORY_RESET"; sleep 4; look direct
s "input keyevent KEYCODE_HOME"
echo "=== erase page, by name of the part"
s "am start -W -n com.android.settings/.Settings --es ':settings:show_fragment' com.android.settings.MasterClear"; sleep 4; look fragment
s "input keyevent KEYCODE_HOME"
echo "=== not exported"
s "am start -W -n com.android.settings/.SubSettings --es ':settings:show_fragment' com.android.settings.MainClear"; sleep 3
echo "=== system page"
s 'am start -W -n "com.android.settings/.Settings\$SystemDashboardActivity"'; sleep 4; look system
s "input keyevent KEYCODE_HOME"
s "am start -W -a android.settings.MASTER_CLEAR_CONFIRM"
s "am start -W -a android.settings.PRIVACY_SETTINGS"
s "am start -W -a android.settings.BACKUP_AND_RESET_SETTINGS"
echo "=== words"
for w in reset_dashboard_title main_clear_title main_clear_button_text main_clear_final_button_text master_clear_title master_clear_button_text header_category_system; do s "cmd overlay lookup com.android.settings com.android.settings:string/$w"; done
echo "=== lock tools"
s "locksettings verify"; s "locksettings set-pin 1234"; s "locksettings verify --old 9999"; s "locksettings verify --old 1234"
s "cmd testharness enable"
s "am start -W -a com.android.settings.action.FACTORY_RESET"; sleep 3
s "locksettings clear --old 1234"
s "dumpsys account | grep -c 'type=com.google}'"
echo "=== helper"
adb install -r eraser.apk 2>&1
s "am broadcast -n $H/.Erase --es do erase"
s "dpm set-active-admin --user 0 $H/.Admin"
s "am broadcast -n $H/.Erase --es do leave"
s "dpm set-active-admin --user 0 $H/.Admin"
echo "=== erase"
s "settings put global eadh_marker 1; echo marker > /sdcard/marker.txt; ls /sdcard; settings get secure android_id"
adb logcat -c
date
s "am broadcast -n $H/.Erase --es do erase"
date
for i in $(seq 1 60); do echo "$(date +%T) $(adb devices | sed -n 2p)"; adb devices | grep -q device$ || break; sleep 1; done
} > $o/log.txt 2>&1
timeout 5 adb logcat -d > $o/logcat.txt 2>&1
{
for i in $(seq 1 90); do echo "$(date +%T) $(adb devices | sed -n 2p) $(timeout 5 adb shell getprop sys.boot_completed 2>&1)"; [ "$(timeout 5 adb shell getprop sys.boot_completed 2>/dev/null)" = 1 ] && break; sleep 5; done
sleep 5
s "settings get global eadh_marker; ls /sdcard; settings get secure android_id; pm list packages eadh; settings get global device_provisioned"
} >> $o/log.txt 2>&1
exit 0
