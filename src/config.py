"""User settings in ~/.config/spacedesk-linux/config.json, autostart entry, app identity."""
import json, os
from pathlib import Path

__version__ = "1.1.0"
APP_ID = "io.github.spacedesklinux"   # also the .desktop file name, so docks show the right name and icon
ICON = "spacedesk-linux"
NAME = "Spacedesk Linux"
AUTHOR = "Oğuzhan Arslan"
AUTHOR_URL = "https://github.com/oguzhan-ozi"
REPO_URL = "https://github.com/oguzhan-ozi/Spacedesk-Linux"

_CONF = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
FILE = _CONF / "spacedesk-linux" / "config.json"
AUTOSTART = _CONF / "autostart" / f"{APP_ID}.desktop"

DEFAULTS = {"language": "auto", "run_in_background": True, "touch": False}


def load():
    try:
        data = json.loads(FILE.read_text())
    except (OSError, ValueError):
        data = {}
    return {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}


def save(cfg):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(cfg, indent=2))


def set_autostart(enabled, command):
    """Start at login in the background with the server on."""
    if enabled:
        AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
        AUTOSTART.write_text(f"[Desktop Entry]\nType=Application\nName={NAME}\nExec={command} --background\n"
                             f"Icon={ICON}\nX-GNOME-Autostart-enabled=true\n")
    else:
        AUTOSTART.unlink(missing_ok=True)


def autostart_enabled():
    return AUTOSTART.exists()
