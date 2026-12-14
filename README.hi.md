# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

अपने Android फ़ोन या टैबलेट को Linux के लिए अतिरिक्त डिस्प्ले की तरह इस्तेमाल करें। **Spacedesk Linux** मुफ़्त **spacedesk** Android व्यूअर ऐप के लिए एक नेटिव Python/GTK4 सर्वर है। यह GNOME (Wayland) पर एक असली वर्चुअल डिस्प्ले बनाता है, ताकि आप Wi-Fi या USB केबल से विंडो को अपने फ़ोन या टैबलेट पर खींच सकें।

> यह एक अनौपचारिक प्रोजेक्ट है, datronicsoft से जुड़ा नहीं है और उसके द्वारा समर्थित नहीं है। spacedesk, datronicsoft का ट्रेडमार्क है। प्रोटोकॉल को इंटरऑपरेबिलिटी के उद्देश्य से Windows ड्राइवर से समझा गया है। देखें [`notes/protocol.md`](notes/protocol.md) (प्रोटोकॉल नोट्स)।

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Spacedesk Linux की मुख्य विंडो: सर्वर, वर्चुअल डिस्प्ले सेटिंग्स">
  <img src="docs/screenshot-settings.png" width="300" alt="Spacedesk Linux की मुख्य विंडो: सुरक्षा, USB और ऐप्लिकेशन सेटिंग्स">
</p>

## सुविधाएँ

- Wi-Fi कनेक्शन, असली फ़ोन और टैबलेट से जाँचा गया; व्यूअर कंप्यूटर को अपने-आप ढूँढ लेता है
- USB केबल मोड (Android Open Accessory), असली फ़ोन और टैबलेट से जाँचा गया। Wi-Fi की ज़रूरत नहीं।
- NVIDIA हार्डवेयर एन्कोडर (NVENC) या OpenH264 से H.264 वीडियो, बैकअप के रूप में JPEG
- कम लेटेंसी: हर डिवाइस को उसका अपना रिज़ॉल्यूशन और FPS मिलता है, गुणवत्ता कनेक्शन के हिसाब से बदलती है, और डिकोडर को फ़्रेम जमा न करने को कहा जाता है
- TLS एन्क्रिप्शन के साथ पासवर्ड सुरक्षा, व्यूअर के पासवर्ड प्रॉम्प्ट के साथ संगत
- उलटे इस्तेमाल होने वाले डिवाइस के लिए 180° उलटना
- बैकग्राउंड में चलता है: विंडो बंद करने पर भी सर्वर चालू रहता है, ट्रे आइकन और डेस्कटॉप सूचनाओं के साथ
- लॉगिन पर शुरू होना (बैकग्राउंड में, सर्वर चालू)
- इंटरफ़ेस की 9 भाषाएँ (सिस्टम की भाषा अपनाती हैं, ऐप में चुनी जा सकती हैं)
- पैकेज: `.deb`, `.rpm` और AppImage

## ज़रूरतें

- **Wayland पर GNOME** (Mutter के वर्चुअल डिस्प्ले) और PipeWire
- Python 3, PyGObject, GTK 4 + libadwaita, Pillow
- base, good और PipeWire प्लगइन के साथ GStreamer; H.264 के लिए gst-plugins-bad (और NVIDIA GPU या OpenH264)
- फ़ोन या टैबलेट पर **spacedesk** व्यूअर ऐप ([Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta))

## इंस्टॉलेशन

अपने डिस्ट्रीब्यूशन का पैकेज [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases) पेज से डाउनलोड करें।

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
./Spacedesk-Linux-x86_64.AppImage   # सिस्टम के python3, PyGObject, GTK 4, libadwaita, Pillow और GStreamer का इस्तेमाल करता है
```

**Arch Linux** (AppImage या सोर्स के लिए डिपेंडेंसी)

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**सोर्स से चलाएँ**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## इस्तेमाल

1. ऐप मेनू से **Spacedesk Linux** खोलें (या `spacedesk-linux` चलाएँ) और **सर्वर** स्विच चालू करें।
2. उसी Wi-Fi नेटवर्क पर फ़ोन या टैबलेट में **spacedesk** ऐप खोलें। कंप्यूटर सूची में दिखेगा; उस पर टैप करें।
3. वर्चुअल डिस्प्ले डिवाइस के अपने रिज़ॉल्यूशन पर बनता है। इसे GNOME सेटिंग्स → डिस्प्ले में किसी भी दूसरे डिस्प्ले की तरह व्यवस्थित करें।

`spacedesk-linux --help` बिना विंडो वाले सर्वर के विकल्प दिखाता है, जैसे `--usb`, `--password`, `--flip`।

## USB केबल मोड

1. फ़ोन को USB केबल से जोड़ें और USB मोड में **फ़ाइल ट्रांसफ़र** चुनें।
2. फ़ोन spacedesk खोलने की अनुमति माँगेगा: अनुमति दें। कनेक्शन अपने-आप शुरू होता है।

`.deb` और `.rpm` पैकेज USB एक्सेस अनुमति (udev नियम) आपके लिए इंस्टॉल कर देते हैं। AppImage या सोर्स के साथ, *USB एक्सेस अनुमति* के पास **इंस्टॉल करें** पर एक बार क्लिक करें और केबल निकालकर फिर लगाएँ।

## बैकग्राउंड मोड

*विंडो बंद करने पर बैकग्राउंड में चलता रहे* डिफ़ॉल्ट रूप से चालू है: विंडो बंद करने पर सर्वर और कनेक्शन चलते रहते हैं। विंडो को ऐप मेनू या ट्रे आइकन से फिर खोलें (राइट-क्लिक: दिखाएँ / सर्वर शुरू करें या रोकें / बाहर निकलें)। GNOME पर ट्रे आइकन के लिए “AppIndicator and KStatusNotifierItem Support” एक्सटेंशन चाहिए। `spacedesk-linux --background` बिना विंडो के, सर्वर चालू करके शुरू होता है; *लॉगिन पर अपने-आप शुरू करें* हर लॉगिन पर यही करता है।

## फ़ायरवॉल

व्यूअर कंप्यूटर को UDP से ढूँढता है और TCP से जुड़ता है, दोनों पोर्ट `28252` पर। इसकी अनुमति दें, जैसे `ufw` से (सबनेट अपने हिसाब से बदलें):

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

आप यह ऐप से भी कर सकते हैं: जब ufw पोर्ट को रोकता है, तो **पोर्ट खोलें** बटन दिखता है (यह आपका पासवर्ड माँगता है)।

## घुमाना

किसी डिवाइस को उलटा इस्तेमाल करने के लिए ऐप में **उलटें (180°)** चालू करें और GNOME सेटिंग्स में डिस्प्ले की दिशा *लैंडस्केप* ही रहने दें। GNOME जब ख़ुद वर्चुअल डिस्प्ले को घुमाता है, तो चित्र में पिछले फ़्रेम के टुकड़े रह जाते हैं (यह GNOME की समस्या है)।

## सीमाएँ

- डिवाइस से टच, पेन, माउस और कीबोर्ड इनपुट अभी लागू नहीं है (सिर्फ़ डिस्प्ले)।
- सिर्फ़ Wayland पर GNOME समर्थित है (KDE Plasma या wlroots कंपोज़िटर अभी नहीं)।
- ऑडियो नहीं; iPhone/iPad USB मोड नहीं; सिर्फ़ 180° घुमाव (पोर्ट्रेट नहीं)।
- सिर्फ़ Android डिवाइस पर टेस्ट किया गया।

## लाइसेंस

MIT, `LICENSE` फ़ाइल देखें।

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)
