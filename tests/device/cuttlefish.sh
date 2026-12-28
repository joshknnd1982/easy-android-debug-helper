#!/bin/bash
# Google's virtual phone Cuttlefish has a recovery system and a misc partition, so a factory reset really happens there.
# Usage: cuttlefish.sh BUILD FOLDER, for example aosp-android-latest-release/aosp_cf_x86_64_only_phone-userdebug
set -x
sudo curl -fsSL https://us-apt.pkg.dev/doc/repo-signing-key.gpg -o /etc/apt/trusted.gpg.d/artifact-registry.asc
sudo chmod a+r /etc/apt/trusted.gpg.d/artifact-registry.asc
echo "deb https://us-apt.pkg.dev/projects/android-cuttlefish-artifacts android-cuttlefish main" | sudo tee /etc/apt/sources.list.d/artifact-registry.list
sudo apt-get -q update && sudo apt-get -q -y install cuttlefish-base cuttlefish-user
sudo usermod -aG kvm,cvdnetwork,render "$USER"
sudo chmod 0666 /dev/kvm /dev/vhost-vsock /dev/vhost-net
mkdir -p "$2" && cd "$2" || exit 1
cvd fetch --default_build="$1" --target_directory="$PWD" 2>&1 | tail -5
ls; df -h . | tail -1
# sudo -u reads the groups again; without that this shell does not belong to kvm yet
if ! sudo -u "$USER" env HOME="$PWD" ./bin/launch_cvd --daemon --report_anonymous_usage_stats=n --cpus=4 --memory_mb=6144 --gpu_mode=guest_swiftshader > launch.txt 2>&1; then
    tail -15 launch.txt | cut -c1-300
    for log in $(find -L . -name launcher.log -o -name kernel.log -path '*cvd-1*' | head -4); do echo "== $log"; grep -iE "crosvm|error|fail| E " "$log" | cut -c1-300 | head -40; tail -5 "$log" | cut -c1-300; done
    exit 1
fi
"$PWD/bin/adb" devices -l
