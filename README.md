# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Use your Android phone or tablet as an extra monitor for Linux. **Spacedesk Linux** is a native Python/GTK4 server for the free **spacedesk** Android viewer app. It creates a real virtual monitor on GNOME (Wayland), so you can drag windows onto your phone or tablet over Wi-Fi or a USB cable.

> Unofficial project, not affiliated with or endorsed by datronicsoft. spacedesk is a trademark of datronicsoft. The protocol was derived from the Windows driver for interoperability purposes. See [`notes/protocol.md`](notes/protocol.md) (protocol notes).

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Spacedesk Linux main window: server, virtual display settings">
  <img src="docs/screenshot-settings.png" width="300" alt="Spacedesk Linux main window: security, USB and application settings">
</p>

## Features

- Wi-Fi connection, verified with a real phone and tablet; the viewer finds the computer automatically
- USB cable mode (Android Open Accessory), verified with a real phone and tablet. No Wi-Fi needed.
- H.264 video using the NVIDIA hardware encoder (NVENC) or OpenH264, with JPEG as a fallback
- Low latency: each device gets its own resolution and FPS, quality adapts to the connection, and the decoder is told not to buffer frames
- Password protection with TLS encryption, compatible with the viewer's password prompt
- 180° flip for devices used upside down
- Runs in the background: closing the window keeps the server on, with a tray icon and desktop notifications
- Start at login (in the background, server on)
- 9 interface languages (follows the system language, selectable in the app)
- Packages: `.deb`, `.rpm` and AppImage

## Requirements

- **GNOME on Wayland** (Mutter's virtual monitors) or **KDE Plasma on Wayland** (through xdg-desktop-portal-kde), and PipeWire
- Python 3, PyGObject, GTK 4 + libadwaita, Pillow
- GStreamer with the base, good and PipeWire plugins; gst-plugins-bad (and an NVIDIA GPU or OpenH264) for H.264
- The **spacedesk** viewer app on the phone or tablet ([Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta))

## Installation

Download the package for your distribution from the [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases) page.

**Debian / Ubuntu / Mint**

```bash
sudo apt install ./spacedesk-linux_1.1.0_all.deb
```

**Fedora / openSUSE / RHEL**

```bash
sudo dnf install ./spacedesk-linux-1.1.0-1.noarch.rpm
```

**AppImage**

```bash
chmod +x Spacedesk-Linux-x86_64.AppImage
./Spacedesk-Linux-x86_64.AppImage   # uses python3, PyGObject, GTK 4, libadwaita, Pillow and GStreamer from the system
```

**Arch Linux** (dependencies for the AppImage or the source)

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**Run from source**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## Usage

1. Open **Spacedesk Linux** from the application menu (or run `spacedesk-linux`) and turn the **Server** switch on.
2. Open the **spacedesk** app on the phone or tablet on the same Wi-Fi network. The computer appears in its list; tap it.
3. The virtual monitor is created at the device's own resolution. Arrange it in GNOME Settings → Displays like any other monitor.

`spacedesk-linux --help` lists the options of the headless server (no window), for example `--usb`, `--password`, `--flip`.

## USB cable mode

1. Connect the phone with a USB cable and choose the **File transfer** USB mode.
2. The phone asks to open spacedesk: allow it. The connection starts automatically.

The `.deb` and `.rpm` packages install the USB permission (udev rule) for you. With the AppImage or the source, click **Install** next to *USB access permission* once and re-plug the cable.

## Background mode

*Keep running in the background* is on by default: closing the window keeps the server and the connections running. Reopen the window from the application menu or the tray icon (right-click it for Show / Start or stop server / Quit). On GNOME the tray icon needs the “AppIndicator and KStatusNotifierItem Support” extension. `spacedesk-linux --background` starts without a window with the server on; *Start automatically at login* does the same at every login.

## Firewall

The viewer finds the computer over UDP and connects over TCP, both on port `28252`. Allow it, for example with `ufw` (adjust the subnet):

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

You can also do this from the app: when ufw blocks the port, an **Open port** button appears (it asks for your password).

## Rotation

To use a device upside down, turn on **Flip (180°)** in the app and leave the display's orientation at *Landscape* in GNOME Settings. GNOME's own rotation of a virtual monitor leaves pieces of earlier frames in the picture (a GNOME issue).

## Limitations

- Touch input works on KDE Plasma 6.5+ only (off by default, as mouse: tap, drag, hold, two-finger scroll). Pen, mouse and keyboard input from the device are not implemented yet.
- KDE Plasma (Wayland): KDE asks for permission each time the server starts (before Plasma 6.6, pick "New Virtual Output"). The monitor is 1920x1080 and scaled to the device. wlroots compositors are not supported yet.
- No audio; no iPhone/iPad USB mode; only 180° rotation (no portrait).
- Tested with Android devices only.

## License

MIT, see the `LICENSE` file.

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)
