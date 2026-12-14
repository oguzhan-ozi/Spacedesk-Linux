"""Desktop integration: the right name and icon in the dock/taskbar (adapted from WoMic-Linux, MIT).

GNOME/KDE map a window to a .desktop file named after the application id. The .deb/.rpm install one in
/usr/share/applications. Run from source or as an AppImage there is none, so one is installed in ~/.local/share.
To remove it: ~/.local/share/applications/io.github.spacedesklinux.desktop and
~/.local/share/icons/hicolor/scalable/apps/spacedesk-linux.svg.
"""
import os
import shutil
import subprocess
from pathlib import Path

from config import APP_ID, ICON, NAME
from tray import _find_icon


def _system_installed():
    dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    return any((Path(d) / "applications" / f"{APP_ID}.desktop").exists() for d in dirs if d)


def launch_command():
    """Command that starts this copy: the AppImage, the installed launcher, or bin/spacedesk-linux in the source tree."""
    appimage = os.environ.get("APPIMAGE")
    if appimage and Path(appimage).exists():
        return f'"{appimage}"'
    launcher = Path(__file__).resolve().parent.parent / "bin" / "spacedesk-linux"
    if launcher.exists():
        return f'"{launcher}"'
    return shutil.which("spacedesk-linux") or "spacedesk-linux"


def _refresh_icon_cache(hicolor):
    tool = shutil.which("gtk-update-icon-cache")
    if tool and (hicolor / "icon-theme.cache").exists():
        try:
            subprocess.run([tool, "-q", "-t", "-f", str(hicolor)], timeout=20, check=False)
        except (OSError, subprocess.SubprocessError):
            pass


def ensure_desktop_entry():
    """Installs a user-level .desktop file and icon when the system has none. True if something changed."""
    if _system_installed():
        return False
    icon = _find_icon()
    data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    changed, icon_ref = False, ICON
    if icon:
        dst = data / "icons/hicolor/scalable/apps" / f"{ICON}.svg"
        if not dst.exists() or dst.read_bytes() != Path(icon).read_bytes():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(icon, dst)
            changed = True
            _refresh_icon_cache(data / "icons/hicolor")
        icon_ref = str(dst)  # full path: found even when a stale icon-theme.cache hides the theme copy
    entry = (f"[Desktop Entry]\nType=Application\nName={NAME}\n"
             "Comment=Use Android phones and tablets as extra monitors over Wi-Fi or USB\n"
             f"Exec={launch_command()}\nIcon={icon_ref}\nTerminal=false\nCategories=Utility;\n"
             f"StartupNotify=true\nStartupWMClass={APP_ID}\n")
    f = data / "applications" / f"{APP_ID}.desktop"
    if not f.exists() or f.read_text() != entry:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(entry)
        changed = True
    return changed
