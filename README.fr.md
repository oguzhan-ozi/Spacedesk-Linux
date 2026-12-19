# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Utilisez votre téléphone ou votre tablette Android comme écran supplémentaire sous Linux. **Spacedesk Linux** est un serveur natif Python/GTK4 pour l'application Android gratuite **spacedesk** (viewer). Il crée un véritable écran virtuel sous GNOME (Wayland) : vous pouvez faire glisser des fenêtres vers votre téléphone ou votre tablette en Wi-Fi ou par câble USB.

> Projet non officiel, sans lien avec datronicsoft et non approuvé par datronicsoft. spacedesk est une marque de datronicsoft. Le protocole a été déduit du pilote Windows à des fins d'interopérabilité. Voir [`notes/protocol.md`](notes/protocol.md) (notes sur le protocole).

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Fenêtre principale de Spacedesk Linux : serveur, réglages de l'écran virtuel">
  <img src="docs/screenshot-settings.png" width="300" alt="Fenêtre principale de Spacedesk Linux : sécurité, USB et réglages de l'application">
</p>

## Fonctionnalités

- Connexion Wi-Fi, vérifiée avec un vrai téléphone et une vraie tablette ; le viewer trouve l'ordinateur tout seul
- Mode câble USB (Android Open Accessory), vérifié avec un vrai téléphone et une vraie tablette. Aucun Wi-Fi nécessaire.
- Vidéo H.264 avec l'encodeur matériel NVIDIA (NVENC) ou OpenH264, JPEG en secours
- Faible latence : chaque appareil reçoit sa propre résolution et ses propres FPS, la qualité s'adapte à la connexion et le décodeur est invité à ne pas mettre d'images en tampon
- Protection par mot de passe avec chiffrement TLS, compatible avec la demande de mot de passe du viewer
- Retournement à 180° pour les appareils utilisés à l'envers
- Fonctionne en arrière-plan : fermer la fenêtre laisse le serveur actif, avec une icône dans la barre d'état et des notifications
- Démarrage à l'ouverture de session (en arrière-plan, serveur actif)
- 9 langues d'interface (suit la langue du système, modifiable dans l'application)
- Paquets : `.deb`, `.rpm` et AppImage

## Prérequis

- **GNOME sous Wayland** (écrans virtuels de Mutter) et PipeWire
- Python 3, PyGObject, GTK 4 + libadwaita, Pillow
- GStreamer avec les plugins base, good et PipeWire ; gst-plugins-bad (et un GPU NVIDIA ou OpenH264) pour le H.264
- L'application **spacedesk** (viewer) sur le téléphone ou la tablette ([Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta))

## Installation

Téléchargez le paquet adapté à votre distribution depuis la page [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases).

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
./Spacedesk-Linux-x86_64.AppImage   # utilise python3, PyGObject, GTK 4, libadwaita, Pillow et GStreamer du système
```

**Arch Linux** (dépendances pour l'AppImage ou les sources)

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**Lancer depuis les sources**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## Utilisation

1. Ouvrez **Spacedesk Linux** depuis le menu des applications (ou lancez `spacedesk-linux`) et activez l'interrupteur **Serveur**.
2. Ouvrez l'application **spacedesk** sur le téléphone ou la tablette, sur le même réseau Wi-Fi. L'ordinateur apparaît dans la liste : touchez-le.
3. L'écran virtuel est créé à la résolution de l'appareil. Placez-le dans Paramètres GNOME → Écrans comme n'importe quel autre écran.

`spacedesk-linux --help` affiche les options du serveur sans fenêtre, par exemple `--usb`, `--password`, `--flip`.

## Mode câble USB

1. Branchez le téléphone avec un câble USB et choisissez le mode USB **Transfert de fichiers**.
2. Le téléphone demande l'autorisation d'ouvrir spacedesk : acceptez. La connexion démarre automatiquement.

Les paquets `.deb` et `.rpm` installent l'autorisation USB (règle udev) pour vous. Avec l'AppImage ou les sources, cliquez une fois sur **Installer** à côté de *Autorisation d'accès USB*, puis débranchez et rebranchez le câble.

## Mode arrière-plan

*Continuer en arrière-plan à la fermeture de la fenêtre* est activé par défaut : fermer la fenêtre laisse le serveur et les connexions actifs. Rouvrez la fenêtre depuis le menu des applications ou l'icône de la barre d'état (clic droit : Afficher / Démarrer ou arrêter le serveur / Quitter). Sous GNOME, l'icône nécessite l'extension « AppIndicator and KStatusNotifierItem Support ». `spacedesk-linux --background` démarre sans fenêtre avec le serveur actif ; *Démarrer automatiquement à l'ouverture de session* fait de même à chaque connexion.

## Pare-feu

Le viewer trouve l'ordinateur en UDP et se connecte en TCP, tous deux sur le port `28252`. Autorisez-le, par exemple avec `ufw` (adaptez le sous-réseau) :

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

Vous pouvez aussi le faire depuis l'application : si ufw bloque le port, un bouton **Ouvrir le port** apparaît (il demande votre mot de passe).

## Rotation

Pour utiliser un appareil à l'envers, activez **Retourner (180°)** dans l'application et laissez l'orientation de l'écran sur *Paysage* dans les Paramètres GNOME. La rotation d'un écran virtuel par GNOME laisse des morceaux d'images précédentes à l'écran (un problème de GNOME).

## Limites

- Le toucher, le stylet, la souris et le clavier de l'appareil ne sont pas encore pris en charge (affichage uniquement).
- Seul GNOME sous Wayland est pris en charge (pas encore KDE Plasma ni les compositeurs wlroots).
- Pas de son ; pas de mode USB pour iPhone/iPad ; rotation à 180° uniquement (pas de portrait).
- Testé uniquement avec des appareils Android.

## Licence

MIT, voir le fichier `LICENSE`.

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)
