#!/bin/sh
# Builds dist/Spacedesk-Linux-x86_64.AppImage. Needs appimagetool (https://github.com/AppImage/appimagetool);
# point APPIMAGETOOL at it if it is not on PATH.
# The AppImage uses the system's python3 + PyGObject + GTK 4 + libadwaita + Pillow + GStreamer (it does not carry them):
# they must match the system's PipeWire and Mutter anyway.
set -e
cd "$(dirname "$0")/.."
python3 packaging/build.py appdir
TOOL="${APPIMAGETOOL:-$(command -v appimagetool || true)}"
[ -n "$TOOL" ] || { echo "appimagetool not found: dist/AppDir is ready, package it by hand." >&2; exit 1; }
# env var, not --appimage-extract-and-run: an unpacked appimagetool (e.g. the AUR one) refuses that flag
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$TOOL" --no-appstream dist/AppDir dist/Spacedesk-Linux-x86_64.AppImage
