# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Usa tu teléfono o tableta Android como pantalla adicional en Linux. **Spacedesk Linux** es un servidor nativo en Python/GTK4 para la app gratuita **spacedesk** (visor) de Android. Crea un monitor virtual real en GNOME (Wayland), así que puedes arrastrar ventanas a tu teléfono o tableta por Wi-Fi o con un cable USB.

> Proyecto no oficial, sin relación con datronicsoft ni respaldado por ella. spacedesk es una marca de datronicsoft. El protocolo se obtuvo del controlador de Windows con fines de interoperabilidad. Consulta [`notes/protocol.md`](notes/protocol.md) (notas del protocolo).

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Ventana principal de Spacedesk Linux: servidor, ajustes de la pantalla virtual">
  <img src="docs/screenshot-settings.png" width="300" alt="Ventana principal de Spacedesk Linux: seguridad, USB y ajustes de la aplicación">
</p>

## Características

- Conexión Wi-Fi, verificada con un teléfono y una tableta reales; el visor encuentra el equipo solo
- Modo cable USB (Android Open Accessory), verificado con un teléfono y una tableta reales. No hace falta Wi-Fi.
- Vídeo H.264 con el codificador por hardware de NVIDIA (NVENC) u OpenH264, con JPEG como alternativa
- Baja latencia: cada dispositivo recibe su propia resolución y FPS, la calidad se adapta a la conexión y se indica al decodificador que no acumule fotogramas
- Protección con contraseña y cifrado TLS, compatible con la petición de contraseña del visor
- Giro de 180° para dispositivos usados al revés
- Funciona en segundo plano: cerrar la ventana mantiene el servidor encendido, con icono en la bandeja y notificaciones
- Inicio al iniciar sesión (en segundo plano, con el servidor encendido)
- 9 idiomas de interfaz (sigue el idioma del sistema, seleccionable en la app)
- Paquetes: `.deb`, `.rpm` y AppImage

## Requisitos

- **GNOME en Wayland** (monitores virtuales de Mutter) y PipeWire
- Python 3, PyGObject, GTK 4 + libadwaita, Pillow
- GStreamer con los plugins base, good y PipeWire; gst-plugins-bad (y una GPU NVIDIA u OpenH264) para H.264
- La app **spacedesk** (visor) en el teléfono o la tableta ([Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta))

## Instalación

Descarga el paquete de tu distribución desde la página de [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases).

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
./Spacedesk-Linux-x86_64.AppImage   # usa python3, PyGObject, GTK 4, libadwaita, Pillow y GStreamer del sistema
```

**Arch Linux** (dependencias para la AppImage o el código fuente)

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**Ejecutar desde el código fuente**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## Uso

1. Abre **Spacedesk Linux** desde el menú de aplicaciones (o ejecuta `spacedesk-linux`) y activa el interruptor **Servidor**.
2. Abre la app **spacedesk** en el teléfono o la tableta, en la misma red Wi-Fi. El equipo aparece en la lista: tócalo.
3. El monitor virtual se crea con la resolución del dispositivo. Colócalo en Configuración de GNOME → Pantallas como cualquier otro monitor.

`spacedesk-linux --help` muestra las opciones del servidor sin ventana, por ejemplo `--usb`, `--password`, `--flip`.

## Modo cable USB

1. Conecta el teléfono con un cable USB y elige el modo USB **Transferencia de archivos**.
2. El teléfono pide permiso para abrir spacedesk: acéptalo. La conexión empieza sola.

Los paquetes `.deb` y `.rpm` instalan el permiso USB (regla udev) por ti. Con la AppImage o el código fuente, pulsa una vez **Instalar** junto a *Permiso de acceso USB* y vuelve a conectar el cable.

## Modo en segundo plano

*Seguir ejecutándose en segundo plano al cerrar la ventana* está activado por defecto: cerrar la ventana mantiene el servidor y las conexiones. Vuelve a abrir la ventana desde el menú de aplicaciones o el icono de la bandeja (clic derecho: Mostrar / Iniciar o detener servidor / Salir). En GNOME el icono necesita la extensión “AppIndicator and KStatusNotifierItem Support”. `spacedesk-linux --background` arranca sin ventana y con el servidor encendido; *Iniciar automáticamente al iniciar sesión* hace lo mismo en cada inicio de sesión.

## Cortafuegos

El visor encuentra el equipo por UDP y se conecta por TCP, ambos en el puerto `28252`. Permítelo, por ejemplo con `ufw` (ajusta la subred):

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

También puedes hacerlo desde la app: si ufw bloquea el puerto, aparece un botón **Abrir puerto** (pide tu contraseña).

## Rotación

Para usar un dispositivo al revés, activa **Voltear (180°)** en la app y deja la orientación de la pantalla en *Horizontal* en Configuración de GNOME. El giro de un monitor virtual hecho por GNOME deja trozos de fotogramas anteriores en la imagen (un problema de GNOME).

## Limitaciones

- La entrada táctil, de lápiz, ratón y teclado desde el dispositivo aún no está implementada (solo imagen).
- Solo se admite GNOME en Wayland (aún no KDE Plasma ni compositores wlroots).
- Sin audio; sin modo USB para iPhone/iPad; solo giro de 180° (sin vertical).
- Probado solo con dispositivos Android.

## Licencia

MIT, consulta el archivo `LICENSE`.

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)
