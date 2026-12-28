"""The one list of keyboard commands. The help window, the README and the program itself are all made from it."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Key:
    id: str
    keys: tuple             # every way to press it, written as people read it
    text: str
    where: str = "anywhere"


KEYS = [
    Key("next_page", ("Ctrl+Tab", "Ctrl+Page Down"), "Go to the next page"),
    Key("previous_page", ("Ctrl+Shift+Tab", "Ctrl+Page Up"), "Go to the previous page"),
    Key("page_number", ("Ctrl+1 to Ctrl+9, and Ctrl+0 for the tenth",), "Go straight to one of the first ten pages"),
    Key("go_to_page", ("Ctrl+G",), "Choose a page from a list"),
    Key("find", ("Ctrl+F",), "Find any command by words"),
    Key("run", ("Ctrl+R", "Enter in the command list or in a field"), "Run the selected command"),
    Key("explain", ("Ctrl+E",), "Explain the selected permission or command in plain words"),
    Key("stop", ("Escape",), "Stop the command that is running"),
    Key("rescue", ("F9", "Ctrl+Shift+S"), "Speech rescue: bring speech back on the phone at once"),
    Key("normal", ("F3", "Ctrl+Shift+V"), "Normal speech: put speech rate, pitch and volume back to normal"),
    Key("repair", ("Ctrl+Shift+F",), "Fix speech and sound problems: clear caches, normal sound settings, fresh speech engine"),
    Key("setup", ("F8", "Ctrl+Shift+N"), "Set up a new screen reader or speech engine on the device"),
    Key("full", ("F7", "Ctrl+Shift+A"), "Full access for the screen reader and speech engine, without root or Shizuku"),
    Key("take_back", ("Ctrl+Shift+Z",), "Take back all changes that this program made on the device"),
    Key("from_play", ("Ctrl+Shift+P",), "Go to the page Appear installed from Google Play"),
    Key("finish", ("Ctrl+Shift+D",), "When you are finished: turn USB debugging and Developer options off on the device"),
    Key("reset", ("Ctrl+Shift+E",), "Go to the page Factory reset, which erases everything on the device"),
    Key("output", ("F6", "Ctrl+O"), "Go to the command output, and back again"),
    Key("status", ("F2", "Ctrl+I"), "Say which device is connected and what is running"),
    Key("devices", ("Ctrl+D",), "Go to the device list"),
    Key("refresh", ("F5", "Ctrl+Shift+R"), "Look for devices again and read this page again"),
    Key("save_output", ("Ctrl+S",), "Save the command output as a file"),
    Key("clear_output", ("Ctrl+L",), "Empty the command output"),
    Key("remove", ("Delete", "Backspace"), "Take the selected app off the list", "in the list on the Sideload apps page"),
    Key("mark", ("Space",), "Mark the selected app, or take the mark away", "in the lists on the pages Uninstall apps and Appear installed from Google Play"),
    Key("help", ("F1", "Ctrl+H"), "Show help with these keys"),
    Key("close", ("Alt+F4", "Ctrl+Q"), "Close the program"),
]


def as_text() -> str:
    return "\n".join(f"{', or '.join(k.keys)}: {k.text}{'' if k.where == 'anywhere' else ', ' + k.where}." for k in KEYS)


def as_markdown() -> str:
    return "\n".join(f"- **{'** or **'.join(k.keys)}**: {k.text}{'' if k.where == 'anywhere' else ', ' + k.where}." for k in KEYS)
