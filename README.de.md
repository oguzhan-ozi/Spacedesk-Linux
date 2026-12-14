# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Verwenden Sie Ihr Android-Telefon oder -Tablet als zusätzlichen Bildschirm unter Linux. **Spacedesk Linux** ist ein nativer Python/GTK4-Server für die kostenlose Android-App **spacedesk** (Viewer). Er erstellt einen echten virtuellen Bildschirm unter GNOME (Wayland), sodass Sie Fenster per WLAN oder USB-Kabel auf Ihr Telefon oder Tablet ziehen können.

> Inoffizielles Projekt, nicht mit datronicsoft verbunden und nicht von datronicsoft unterstützt. spacedesk ist eine Marke von datronicsoft. Das Protokoll wurde zum Zweck der Interoperabilität aus dem Windows-Treiber abgeleitet. Siehe [`notes/protocol.md`](notes/protocol.md) (Protokollnotizen).

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Hauptfenster von Spacedesk Linux: Server, Einstellungen des virtuellen Bildschirms">
  <img src="docs/screenshot-settings.png" width="300" alt="Hauptfenster von Spacedesk Linux: Sicherheit, USB und Anwendungseinstellungen">
</p>

## Funktionen

- WLAN-Verbindung, mit einem echten Telefon und Tablet geprüft; der Viewer findet den Computer selbst
- USB-Kabelmodus (Android Open Accessory), mit einem echten Telefon und Tablet geprüft. Kein WLAN nötig.
- H.264-Video mit dem NVIDIA-Hardware-Encoder (NVENC) oder OpenH264, JPEG als Rückfall
- Geringe Latenz: Jedes Gerät erhält seine eigene Auflösung und FPS, die Qualität passt sich der Verbindung an und der Decoder wird angewiesen, keine Bilder zu puffern
- Passwortschutz mit TLS-Verschlüsselung, kompatibel mit der Passwortabfrage des Viewers
- 180°-Drehung für Geräte, die kopfüber verwendet werden
- Läuft im Hintergrund: Das Schließen des Fensters lässt den Server laufen, mit Tray-Symbol und Benachrichtigungen
- Start bei der Anmeldung (im Hintergrund, Server an)
- 9 Oberflächensprachen (folgt der Systemsprache, in der App auswählbar)
- Pakete: `.deb`, `.rpm` und AppImage

## Voraussetzungen

- **GNOME unter Wayland** (virtuelle Bildschirme von Mutter) und PipeWire
- Python 3, PyGObject, GTK 4 + libadwaita, Pillow
- GStreamer mit den Plugins base, good und PipeWire; gst-plugins-bad (und eine NVIDIA-GPU oder OpenH264) für H.264
- Die App **spacedesk** (Viewer) auf dem Telefon oder Tablet ([Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta))

## Installation

Laden Sie das Paket für Ihre Distribution von der Seite [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases) herunter.

**Debian / Ubuntu / Mint**

```bash
sudo apt install ./spacedesk-linux_1.0.0_all.deb
```

**Fedora / openSUSE / RHEL**

```bash
sudo dnf install ./spacedesk-linux-1.0.0-1.noarch.rpm
```

**AppImage**

```bash
chmod +x Spacedesk-Linux-x86_64.AppImage
./Spacedesk-Linux-x86_64.AppImage   # verwendet python3, PyGObject, GTK 4, libadwaita, Pillow und GStreamer des Systems
```

**Arch Linux** (Abhängigkeiten für das AppImage oder den Quellcode)

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**Aus dem Quellcode starten**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## Verwendung

1. Öffnen Sie **Spacedesk Linux** über das Anwendungsmenü (oder führen Sie `spacedesk-linux` aus) und schalten Sie den Schalter **Server** ein.
2. Öffnen Sie die App **spacedesk** auf dem Telefon oder Tablet im selben WLAN. Der Computer erscheint in der Liste; tippen Sie darauf.
3. Der virtuelle Bildschirm wird in der Auflösung des Geräts erstellt. Ordnen Sie ihn in den GNOME-Einstellungen → Bildschirme wie jeden anderen Bildschirm an.

`spacedesk-linux --help` zeigt die Optionen des Servers ohne Fenster, zum Beispiel `--usb`, `--password`, `--flip`.

## USB-Kabelmodus

1. Verbinden Sie das Telefon per USB-Kabel und wählen Sie den USB-Modus **Dateiübertragung**.
2. Das Telefon fragt, ob spacedesk geöffnet werden darf: Erlauben Sie es. Die Verbindung startet von selbst.

Die Pakete `.deb` und `.rpm` installieren das USB-Zugriffsrecht (udev-Regel) für Sie. Beim AppImage oder Quellcode klicken Sie einmal auf **Installieren** neben *USB-Zugriffsrecht* und stecken das Kabel neu ein.

## Hintergrundmodus

*Beim Schließen des Fensters im Hintergrund weiterlaufen* ist standardmäßig an: Das Schließen des Fensters lässt Server und Verbindungen laufen. Öffnen Sie das Fenster über das Anwendungsmenü oder das Tray-Symbol (Rechtsklick: Anzeigen / Server starten oder stoppen / Beenden). Unter GNOME braucht das Tray-Symbol die Erweiterung „AppIndicator and KStatusNotifierItem Support“. `spacedesk-linux --background` startet ohne Fenster mit eingeschaltetem Server; *Bei der Anmeldung automatisch starten* tut das bei jeder Anmeldung.

## Firewall

Der Viewer findet den Computer per UDP und verbindet sich per TCP, beides auf Port `28252`. Erlauben Sie ihn, zum Beispiel mit `ufw` (Subnetz anpassen):

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

Das geht auch in der App: Wenn ufw den Port blockiert, erscheint eine Schaltfläche **Port öffnen** (sie fragt nach Ihrem Passwort).

## Drehung

Um ein Gerät kopfüber zu verwenden, schalten Sie in der App **Umdrehen (180°)** ein und lassen die Ausrichtung des Bildschirms in den GNOME-Einstellungen auf *Querformat*. GNOMEs eigene Drehung eines virtuellen Bildschirms hinterlässt Teile früherer Bilder (ein GNOME-Problem).

## Einschränkungen

- Touch-, Stift-, Maus- und Tastatureingaben vom Gerät sind noch nicht umgesetzt (nur Bild).
- Nur GNOME unter Wayland wird unterstützt (noch kein KDE Plasma und keine wlroots-Compositoren).
- Kein Ton; kein USB-Modus für iPhone/iPad; nur 180°-Drehung (kein Hochformat).
- Nur mit Android-Geräten getestet.

## Lizenz

MIT, siehe Datei `LICENSE`.

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)
