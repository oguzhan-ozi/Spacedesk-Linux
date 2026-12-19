# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Android telefonunuzu veya tabletinizi Linux için ek ekran olarak kullanın. **Spacedesk Linux**, ücretsiz **spacedesk** Android görüntüleyici uygulaması için yerel bir Python/GTK4 sunucusudur. GNOME'da (Wayland) gerçek bir sanal ekran oluşturur; pencereleri Wi-Fi veya USB kablosu üzerinden telefonunuza ya da tabletinize sürükleyebilirsiniz.

> Resmî olmayan bir projedir; datronicsoft ile bağlantılı değildir ve onun tarafından onaylanmamıştır. spacedesk, datronicsoft'un ticari markasıdır. Protokol, birlikte çalışabilirlik amacıyla Windows sürücüsünden çıkarılmıştır. Bkz. [`notes/protocol.md`](notes/protocol.md) (protokol notları).

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Spacedesk Linux ana penceresi: sunucu, sanal ekran ayarları">
  <img src="docs/screenshot-settings.png" width="300" alt="Spacedesk Linux ana penceresi: güvenlik, USB ve uygulama ayarları">
</p>

## Özellikler

- Wi-Fi bağlantısı (gerçek bir telefon ve tabletle doğrulandı); görüntüleyici bilgisayarı kendisi bulur
- USB kablosu modu (Android Open Accessory), gerçek bir telefon ve tabletle doğrulandı. Wi-Fi gerekmez.
- NVIDIA donanım kodlayıcısı (NVENC) veya OpenH264 ile H.264 görüntü; yedek olarak JPEG
- Düşük gecikme: her cihaz kendi çözünürlüğünü ve FPS'ini alır, kalite bağlantıya göre ayarlanır, çözücüye kare biriktirmemesi söylenir
- TLS şifrelemeli şifre koruması, görüntüleyicinin şifre sorusuyla uyumlu
- Ters tutulan cihazlar için 180° çevirme
- Arka planda çalışır: pencereyi kapatmak sunucuyu kapatmaz; tepsi simgesi ve masaüstü bildirimleri
- Oturum açılışında başlatma (arka planda, sunucu açık)
- 9 arayüz dili (sistem dilini izler, uygulama içinden seçilebilir)
- Paketler: `.deb`, `.rpm` ve AppImage

## Gereksinimler

- **Wayland üzerinde GNOME** (Mutter'ın sanal ekranları) ve PipeWire
- Python 3, PyGObject, GTK 4 + libadwaita, Pillow
- base, good ve PipeWire eklentileriyle GStreamer; H.264 için gst-plugins-bad (ve bir NVIDIA ekran kartı veya OpenH264)
- Telefonda veya tablette **spacedesk** görüntüleyici uygulaması ([Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta))

## Kurulum

Dağıtımınıza uygun paketi [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases) sayfasından indirin.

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
./Spacedesk-Linux-x86_64.AppImage   # sistemdeki python3, PyGObject, GTK 4, libadwaita, Pillow ve GStreamer'ı kullanır
```

**Arch Linux** (AppImage veya kaynak kod için bağımlılıklar)

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**Kaynaktan çalıştırma**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## Kullanım

1. Uygulama menüsünden **Spacedesk Linux**'u açın (veya `spacedesk-linux` komutunu çalıştırın) ve **Sunucu** anahtarını açın.
2. Aynı Wi-Fi ağındaki telefonda veya tablette **spacedesk** uygulamasını açın. Bilgisayar listede görünür; üzerine dokunun.
3. Sanal ekran cihazın kendi çözünürlüğünde oluşturulur. GNOME Ayarlar → Ekranlar'dan diğer ekranlar gibi konumlandırın.

`spacedesk-linux --help`, penceresiz sunucunun seçeneklerini listeler; örneğin `--usb`, `--password`, `--flip`.

## USB kablosu modu

1. Telefonu USB kablosuyla bağlayın ve USB modu olarak **Dosya aktarımı**'nı seçin.
2. Telefon spacedesk'i açmak için izin ister: onaylayın. Bağlantı kendiliğinden başlar.

`.deb` ve `.rpm` paketleri USB iznini (udev kuralı) sizin için kurar. AppImage veya kaynak kodla, *USB erişim izni* satırındaki **Kur** düğmesine bir kez tıklayın ve kabloyu çıkarıp takın.

## Arka plan modu

*Pencere kapanınca arka planda çalışmaya devam et* varsayılan olarak açıktır: pencereyi kapatmak sunucuyu ve bağlantıları durdurmaz. Pencereyi uygulama menüsünden veya tepsi simgesinden yeniden açın (sağ tıklayınca Göster / Sunucuyu başlat ya da durdur / Çıkış). GNOME'da tepsi simgesi için “AppIndicator and KStatusNotifierItem Support” eklentisi gerekir. `spacedesk-linux --background` pencere açmadan, sunucu açık olarak başlar; *Oturum açılışında otomatik başlat* her oturum açılışında aynısını yapar.

## Güvenlik duvarı

Görüntüleyici bilgisayarı UDP ile bulur ve TCP ile bağlanır; ikisi de `28252` portunu kullanır. Örneğin `ufw` ile izin verin (alt ağı kendinize göre düzenleyin):

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

Bunu uygulamadan da yapabilirsiniz: ufw portu engelliyorsa bir **Portu aç** düğmesi görünür (şifrenizi sorar).

## Döndürme

Bir cihazı ters kullanmak için uygulamada **Ters çevir (180°)** seçeneğini açın ve GNOME Ayarlar'da ekranın yönünü *Yatay* bırakın. GNOME'un sanal ekranı kendisinin döndürmesi, görüntüde önceki karelerden parçalar bırakır (GNOME kaynaklı bir sorun).

## Sınırlamalar

- Cihazdan dokunma, kalem, fare ve klavye girişi henüz yok (yalnızca görüntü).
- Yalnızca Wayland üzerinde GNOME desteklenir (henüz KDE Plasma veya wlroots tabanlı ortamlar yok).
- Ses yok; iPhone/iPad USB modu yok; yalnızca 180° döndürme (dikey yok).
- Yalnızca Android cihazlarla test edildi.

## Lisans

MIT, `LICENSE` dosyasına bakın.

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)
