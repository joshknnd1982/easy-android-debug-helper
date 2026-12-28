"""Small settings file. A damaged file is kept as a copy and replaced by defaults."""
import json
import os

from . import log, paths

DEFAULTS = {
    "speak": True,              # say results through the screen reader
    "focus_output": False,      # move to the output box when a command ends
    "tools_folder": "",         # platform tools folder chosen by the user
    "asked_install": False,
    "from_play": True,          # apps from files appear installed from Google Play; screen readers, speech engines and BounceBack always do
    "device_type": 0,
    "connection": 0,
    "device_reader": 0,         # the screen reader on the device, for the setup steps
    "undo_speech": {},          # serial -> settings before the last speech rescue or setup
    "good_speech": {},          # serial -> engine and screen reader remembered by Prepare
    "history": [],              # commands typed on the Any command page
}


class Settings(dict):
    def __init__(self):
        super().__init__({k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in DEFAULTS.items()})
        self.path = paths.data_dir() / "settings.json"
        try:
            loaded = json.loads(self.path.read_text("utf-8"))
            for key, default in DEFAULTS.items():
                if key in loaded and isinstance(loaded[key], type(default)):
                    self[key] = loaded[key]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError):
            log.error("settings file is damaged; a copy is kept")
            try:
                os.replace(self.path, self.path.with_suffix(".damaged.json"))
            except OSError:
                pass

    def save(self) -> None:
        temp = self.path.with_suffix(".tmp")
        try:
            temp.write_text(json.dumps(self, indent=1), "utf-8")
            os.replace(temp, self.path)
        except OSError:
            log.error("settings could not be saved")
