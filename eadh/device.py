"""What kind of device is connected, in plain words."""
import re

from . import errors

KINDS = {"tv": "TV or TV box", "watch": "watch", "car": "car", "headset": "headset", "tablet": "tablet", "chromebook": "Chromebook",
         "emulator": "emulator", "phone": "phone", "device": "device"}
PROPS = {
    "maker": "ro.product.manufacturer", "model": "ro.product.model", "android": "ro.build.version.release", "sdk": "ro.build.version.sdk",
    "patch": "ro.build.version.security_patch", "build": "ro.build.display.id", "abis": "ro.product.cpu.abilist", "abi": "ro.product.cpu.abi",
    "traits": "ro.build.characteristics", "qemu": "ro.kernel.qemu", "fireos": "ro.build.version.fireos", "arc": "ro.boot.container",
    "hardware": "ro.hardware", "language": "persist.sys.locale", "serial": "ro.serialno"}


def read_info(sh) -> dict:
    """One quick question to the device. Returns {} when it does not answer."""
    text = sh("; ".join(f"echo {key}=$(getprop {prop})" for key, prop in PROPS.items()) + "; echo features=$(pm list features | tr '\\n' ' ')").out
    info = dict(re.findall(r"^(\w+)=(.*)$", text, re.M))
    if not info.get("sdk"):
        return {}
    info = {k: v.strip() for k, v in info.items()}
    info["kind"] = kind_of(info)
    return info


def kind_of(info: dict) -> str:
    traits, features = info.get("traits", ""), info.get("features", "")
    if "hardware.type.automotive" in features or "automotive" in traits:
        return "car"
    if "hardware.type.watch" in features or "watch" in traits:
        return "watch"
    if "software.leanback" in features or "hardware.type.television" in features or "amazon.hardware.fire_tv" in features or "tv" in traits.split(","):
        return "tv"
    if "vr.headtracking" in features or "software.xr" in features or "oculus" in features:
        return "headset"
    if "org.chromium.arc" in features:
        return "chromebook"
    if info.get("qemu") == "1" or info.get("hardware") in ("ranchu", "goldfish"):
        return "emulator"
    if "tablet" in traits:
        return "tablet"
    return "phone" if "hardware.telephony" in features else "device"


def short(info: dict) -> str:
    """Pixel 9, phone, Android 17"""
    if not info:
        return ""
    maker, model = info.get("maker", ""), info.get("model", "")
    name = model if model.lower().startswith(maker.lower()) else f"{maker} {model}".strip()
    return f"{name}, {KINDS[info['kind']]}, Android {info.get('android', 'unknown')}"


def about(info: dict) -> str:
    if not info:
        return errors.NO_ANSWER
    lines = [("Device", short(info).split(",")[0]), ("Kind", KINDS[info["kind"]]), ("Android version", info.get("android")), ("SDK number", info.get("sdk")),
             ("Fire OS version", info.get("fireos")), ("Security update", info.get("patch")), ("Build", info.get("build")),
             ("Processor types", info.get("abis") or info.get("abi")), ("Language", info.get("language"))]
    return "\n".join(f"{name}: {value}" for name, value in lines if value)


def advice(info: dict) -> list:
    """Things that this maker or version needs before everything works."""
    out, maker = [], info.get("maker", "").lower()
    if maker in ("xiaomi", "redmi", "poco"):
        out.append("Xiaomi: in Developer options also turn on USB debugging (Security settings) and Install via USB. Without them Android refuses permissions, button presses and app installs from a PC.")
    if maker in ("oppo", "realme", "oneplus"):
        out.append("Oppo, Realme and OnePlus: in Developer options also turn on Disable permission monitoring. Without it Android refuses to grant permissions from a PC.")
    if maker == "samsung":
        out.append("Samsung: if commands are refused, turn Auto Blocker off in Settings, Security and privacy.")
    if info.get("kind") == "tv":
        out.append("This is a TV or TV box. The TV and set-top box page has its remote control buttons.")
    if info.get("kind") == "watch":
        out.append("This is a watch. The Watches, cars and other devices page has its buttons.")
    return out
