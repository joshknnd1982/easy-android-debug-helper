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
sudo sysctl -q kernel.apparmor_restrict_unprivileged_userns=0           # Ubuntu forbids the sandbox of the virtual machine otherwise
mkdir -p "$2" && cd "$2" || exit 1
cvd fetch --default_build="$1" --target_directory="$PWD" 2>&1 | tail -5
ls; df -h . | tail -1
# sudo -u reads the groups again; without that this shell does not belong to kvm yet
if ! sudo -u "$USER" env HOME="$PWD" ./bin/launch_cvd --daemon --report_anonymous_usage_stats=n --cpus=4 --memory_mb=6144 --gpu_mode=guest_swiftshader --enable_sandbox=false > launch.txt 2>&1; then
    tail -15 launch.txt | cut -c1-300
    grep -vE "assemble_cvd|subprocess.cpp:35|feature.cpp" cuttlefish_runtime/launcher.log | tail -70 | cut -c1-400
    exit 1
fi
"$PWD/bin/adb" devices -l
