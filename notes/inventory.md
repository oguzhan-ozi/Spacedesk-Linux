# spacedesk 2.2.36 (Win11 x64 host MSI) — envanter

Kaynak: `spacedesk_driver_Win_11_64_v2236.msi` (sha256 64af2ea5…f3f364), WiX 3.14; `cab1.cab` içinde 33 dosya.
Tüm bulgular `strings`/PE seviyesinde, aksi belirtilmedikçe "okundu (strings)" etiketlidir.

## Bileşenler
| Dosya | Rol |
|---|---|
| spacedeskService_main (4.9 MB, PE32+ x64, native C++) | Ana servis: ağ + kodlama + lisans + sürücü yönetimi. OpenSSL 3.1.1 ve libjpeg-turbo statik gömülü. |
| spacedeskServiceTray_main, spacedeskConsole_main | Tray UI / konsol |
| spacedeskDisplayUmode1_0/1_4_dll | IddCx UMDF sanal ekran sürücüsü (Windows'a özgü) |
| spacedeskDriverBus_sys, VideoCapture_sys | Sanal bus / kare yakalama |
| spacedeskDriverHid_dll, KtmInput_sys, AndroidControl_sys | Dokunma/fare/klavye girişi |
| spacedeskDriverAudio_sys | Ses |
| spacedeskDriverAndroidUsb_sys | Android USB (AOAP) bağlantısı |

Linux'a taşınacak olan sadece servisin ağ protokolü (L4/L5/L6) ve davranışıdır; sürücüler karşılıksız (Mutter ScreenCast + PipeWire + RemoteDesktop portalı ile değiştirilecek).

## Katmanlı mimari (RTTI sınıf adlarından)
- **L4 taşıma**: `L4SocketTcpListener`, `L4SocketTcpCommRegular` / `L4SocketTcpCommSSL`, `L4SocketUdp`, `L4ThreadNetDiscovery` (UDP broadcast keşfi: "Broadcast Message Received … reply port"), `L4DeviceUsbAoap`, `L4QosFlow`, `L4UtilBase64Coder`. WebSocket el sıkışması: `L4ProtocolWebSocket` (Sec-WebSocket-Key/Accept, "Upgrade: WebSocket"). Kimlik: `L4SocketTcpCommBase::ReceiveIdentification`, `L4L5IdentificationData`.
- **L5 servis/iletim**: `L5CommServiceDesktop`, `L5CommServiceSpeaker`, `L5ThreadReceiver/Transmitter/Timer`, `L5TransmitBuffer(Queue)`.
- **L6 kare**: `L6FrameDirtyRegions` (dirty-rect birleştirme/hizalama), `L6FrameTarget`, `L5L6BufferDisplay`.
- **Komutlar (SEComSvcListIterator\*)**: DisplayEnumerate, DisplayEnumerateSectionInfo, DisplayFind, DisplayUpdateResolution, DisplayUpdateSection, DisplayUpdateEncoder, DisplayTransmitFrame, DisplayTransmitFragmentReset, DisplayTransmitVisibility, DisplayTransmitError, DisplayFlowControlStart/Wait/Reset, DisplayDisconnect, AudioSpeakerTransmitFrame.
- **Kodlayıcılar**: `SETaskEncodeJpegCpu` (libjpeg-turbo), `SETaskEncodeMftH264` (Media Foundation H.264), `SETaskEncodeYuvCpu/Gpu`, `SETaskEncodeOff`.
- **Giriş cihazları**: SEDeviceInputKeyboard/Mouse/Pen/Touch.
- **Lisans**: `SILicensing` ("Server is branded, Viewer is not licensed", `IsServerExpired`, branding key). **Uyumluluk riski.**

## Hukuki not
MSI EULA (RTF, `!_StringData`) tersine mühendisliği yalnızca Alman UrhG §69d/§69e kapsamında serbest bırakır (§69e = birlikte çalışabilirlik için dekompilasyon). Bu çalışmanın amacı birlikte çalışabilirlik; orijinal binary'ler veya dekompile kod repoya konmaz.
