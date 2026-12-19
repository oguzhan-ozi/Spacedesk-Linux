# spacedesk host protocol 4.8 — what is known

Source: `spacedeskService_main` from MSI 2.2.36 (sha256 0d85ee69…a743f6), static analysis with Ghidra 12.2 only.
Tags: **VERIFIED** = read in decompiled code; **INFERRED** = follows from code but not checked end-to-end; **GUESS** = my choice, no evidence.
No real spacedesk viewer was available, so nothing below is verified on the wire.

## Discovery (UDP) — VERIFIED
- Host listens on UDP 28252 (`0x6e5c`, FUN_14008d010). A datagram whose prefix equals `SPACEDESK-NET-CLIENT` (FUN_14008d010, compared by FUN_1400dfc70) is answered with `sendto` to the sender.
- Reply = 284 bytes (0x11c): `+0x000` UTF-16LE hostname (≤127 chars, NUL-terminated); `+0x100` u32 0; `+0x104` u16 TCP port; `+0x108` u32 OS id (Win7..Win11 → 1..10); `+0x110` u32 protocol major = 4; `+0x114` u32 minor = 8; `+0x118` u32 flags = `(n<<4) | 0x23`, plus `8` on Win10+.
- VERIFIED: `n` is the "TLS/password on" byte: `ConnectorL4NetTcpGet_` (0x14008ca50) sets its out-byte at 0x14008cf69 only when `EncryptionSslEnable` is on; the caller 0x14008b6b0 passes it to 0x14008d010, which shifts it in at 0x14008d14d. **Observed on a real phone: with `n=1` the viewer finds the host and asks for a password.** OS id = Windows-version index + (0x14008dba0() ^ 1). GUESS: OS id 9 for Linux.

## Transport (TCP, same port) — VERIFIED
- First bytes `GET / HTTP` → RFC 6455 WebSocket handshake (GUID `258EAFA5-…`, response `101 Switching Protocols`, `Upgrade: WebSocket`). Anything else → raw packets. (FUN_1400e06f0, FUN_1400e1410)
- INFERRED: after the WS handshake the same packets are carried in binary frames.

## Password protection = TLS-PSK — VERIFIED (static), implemented, untested with a real viewer
- Registry `HKLM\Software\datronicsoft\spacedesk\Service`: `EncryptionSslEnable` (getter 0x140093010), `EncryptionPassword` (read at 0x14008cb01).
- PSK string = narrow(password) + `"1A"*16` (0x1403ffd18, concat at 0x14008cbb8), stored at 0x140489670. `SSL_CTX_set_psk_server_callback(ctx, 0x1400dc800)` at 0x14008cdac, identity hint `"Client_identity"` at 0x14008cdbf.
- Callback 0x1400dc800 ignores the identity and returns `ossl_hexstr2buf_sep(psk string)` (0x1400f99d0, `crypto\o_str.c`). So **key = hex-decode(password + "1A"×16)**; the password must be an even count of hex digits.
- Windows password generator: spacedeskConsole (.NET) `EncryptionPasswordSet_` = 8 × `Random.Next(0,16).ToString("X")` (IL read with dnfile), i.e. 8 uppercase hex digits; `BtnNewPassword` regenerates.
- SSL_CTX (0x1400dc020): options SSL_OP_NO_SSLv3|NO_TLSv1|NO_TLSv1_1 (0x2000000/0x4000000/0x10000000) → TLS 1.2/1.3. Also loads `spacedesk_server.pfx` (PKCS12 password `"1234"`, 0x1403fff08); the .pfx is not in the MSI, so this host offers PSK suites only.
- GUESS: TLS starts at the first byte of the TCP stream (no WebSocket inside TLS).

## Packet header — VERIFIED
Every packet starts with a 128-byte zero-padded header of little-endian int32: `[0]` type, `[1]` bytes of payload following the header, `[2..]` fields. Types (dispatcher FUN_1400ec4b0):
0 IDENTIFICATION, 1 PING, 2 DISPLAY_FRAMEBUFFER, 3 DISPLAY_VISIBILITY, 4 DISPLAY_SETTINGS, 5 unused, 6 EVT_DISPLAY_SETTINGS, 7 FLOW_CONTROL_ACK, 8 ERROR, 9 ROTATION, 10 EVT_INPUT_MOUSE, 11 EVT_INPUT_KEYBOARD, 12 EVT_INPUT_TOUCH, 13 EVT_INPUT_PEN, 14 AUDIO_SPEAKER.

## Handshake — VERIFIED (checks), INFERRED (flow)
1. Viewer sends IDENTIFICATION: `[0]=0`, `[1]=0x14e` (a 334-byte body follows), `[2]=4` protocol major, `[3]∈{7,8}` minor, `[4]<4` client type, `[5]<5` OS type, plus a compression-type check (FUN_1400ed180 `PacketIdentificationValidate`). The body holds device identification strings (C strings at +0x00 and +0x4e). The header carries the wanted display: see "Display request" below.
2. Host replies DISPLAY_SETTINGS (type 4, all other fields 0 — FUN_1400f10c0).
3. Viewer sends EVT_DISPLAY_SETTINGS (type 6) with `[2]` = 1 (start streaming) or 2 (stop) (FUN_1400ee680). VERIFIED: the only field is `[2]`; the receiver starts in state 2 (0x1400ec7ff) and rejects a repeated state. **Observed: a real Android viewer (client type 0, os 3) never sent type 6 after DISPLAY_SETTINGS + VISIBILITY(1)**, and `TransmitFrame::Execute` (0x1400c3580) only checks device id/display config, not this state — so this host streams right after identification.

## Host → viewer
- PING (type 1): `[2]`=0, `[3]`=option (FUN_1400f0d80). Viewer's PING with `[3]==2` counts as keep-alive. INFERRED: host pings when idle; any inbound packet resets the timeout (`L5ThreadTimer … TIMED OUT Disconnecting`).
- DISPLAY_FRAMEBUFFER (type 2, CreateFrameUpdate 0x1400f1240, log "W/H/P/F … PartialUpdateRect L/T/R/B" 0x14044b370) — VERIFIED: `[1]` data size; `[2]` W; `[3]` H; `[4]` P = W*4 (JPEG task +0x1c, 0x1400c71c0); `[5]` F = 0x15; `[6..9]` rect L,T,R,B of this fragment; `[10]` compression id (encoder 1→0, 2/3→1, 5→4, JPEG→3); `[11]` subsampling; `[12]` quality; `[13]` compression (u16); `[15]` fragment count (u16); `[16]` = count≠1; `[17]` data size again.
- **Frames are fragmented — VERIFIED**: FragmentCount = 4 for every encoder but H.264 (L5CommServiceDesktop vtable+0x60 = 0x1400f0900). L6Codec::StartEncodeJpegCpu (0x1400c5f40) cuts the dirty rect into 4 horizontal stripes (spcdskLibImgUtilRectangleSliceGet 0x1400c7b20: height/4 each, last takes the rest and grows up a row if odd; then ≥64 px / 16-px alignment 0x1400c7c60) and encodes **each stripe as its own JPEG** (tj3Compress8, TJPF_BGRX, TJPARAM_QUALITY/SUBSAMP at 0x1400ca684..0x1400ca722). Each fragment is sent as its own type-2 packet (SEThreadTransmitterDisplaySection 0x1400c6810).
- **Display request in the identification header — VERIFIED** (L5CommServiceDesktop ctor 0x1400f02b0; getters vtable 0x14044c038: +0x38 width 0x1400f0800, +0x40 height 0x1400f0840, +0x58 encoder 0x1400f08a0). Byte offsets: 0x18 compression (0 RGB, 1 YUV, 3 JPEG, 4/5 H.264), 0x1c subsampling (TJSAMP), 0x20 quality, 0x26 bit0 → subsampling 2 and compression from the short at 0x24, 0x2c short FPS code (0→30, 1→60), 0x30 display count, 0x34 widths[] (rounded down to even), 0x58 heights[]. Windows creates the monitor at that size and encodes with that quality/subsampling (0x1400bc290).
- **Observed identification values** (2026-12-14): phone `[6]=3 [7]=2 [8]=60`, byte 0x26 = 1 with short 0x24 = 5 (so the effective compression is **5 = H.264**, subsampling 2), short 0x2c = 30, 2340x1080. Tablet: same but quality 100, short 0x2c = 60, 1920x1200. Both viewers display our JPEG anyway. Short 0x2c is therefore the FPS itself (ctor maps only 0→30, 1→60).
- **Latency**: Windows sends only dirty regions (L6FrameDirtyRegions) and sets TCP_NODELAY (L4SocketTcpCommBase::Attach). This host sends the band of changed rows (sliced into 4 stripes, each ≥ 64 rows), sets TCP_NODELAY, and keeps 2 frames in flight (GUESS). A q100 full frame of 1920x1200 is ~800 KB, which limited the tablet to ~6 FPS on Wi-Fi.
- **Black-screen history**: a real Android viewer (2340x1080) ACKed our frames but stayed black while this host sent one 1920x1080 JPEG with `[11]=[12]=0`, `[15]=1`. Now the host resizes the virtual monitor to the viewer's size and sends 4 fragments with the viewer's quality/subsampling. Not yet confirmed on the phone.
- DISPLAY_VISIBILITY (type 3): `[2]` visible flag, `[3]` param (builder 0x1400f0bf0; refused for client type > 2). Windows sends visible=1 at 0x1400be202 when its monitor is up; param comes from a display object (GUESS 0). **Observed: without it the phone shows "connected, display off"** — this host now sends (1, 0) right after DISPLAY_SETTINGS; effect not yet confirmed.
- Idle PING: transmitter wait timeout → PING `[2]`=interval_ms/1000, `[3]`=1 (0x1400ef14f..15c). Interval value not found (GUESS 2 s). Observed: phone dropped the link after ~20 s while this host sent nothing.
- Flow control: viewer ACKs with type 7; host waits when `transmitted − acked` ≥ window (`FlowControlFrameSent` 0x1400f0600, `WaitForAcknowledge` 0x1400f0660, which logs and **goes on after the timeout**). Window from registry `FlowControlTransmitWindowsSize`, default not found (host uses 3 frames). INFERRED: counted per frame, not per fragment.

## Viewer → host input — VERIFIED field positions, meaning INFERRED, not implemented
(FUN_1400ee680, all int32 after the 8 byte start) mouse: `[2..6]` five ints; keyboard: `[2],[3],[4]` with `[4]&4`, bit16 flags; touch: `[2..8]` + contact array from `[9]`, `[8]+1` contacts; pen: `[2..9]`; rotation: `[2]`.

## Licensing — NOT ANALYZED
`SILicensing` / `OnEvtVerificationLicensingInfo` ("Server is branded, Viewer is not licensed") exist on the Windows server. Whether viewers refuse an unbranded/unlicensed host is unknown until tested with a real viewer.

## H.264 — VERIFIED (static), implemented, untested with a viewer
- Ident compression 4 or 5 selects encoder 5 = Media Foundation H.264 (0x1400f08a0); header compression id 4 (0x1400f12e3); FragmentCount 1 (0x1400f0900).
- SETaskEncodeMftH264 (Execute 0x1400c7490, result 0x1400c7520): the whole frame, rect (0,0,W,H), P = W*4.
- Encoder (0x1400d3960, 0x1400d35d0, PropertiesSet): Main profile (MF_MT_MPEG2_PROFILE 0x4d), progressive, rate control "Quality" with CODECAPI_AVEncCommonQuality = viewer quality, QualityVsSpeed = quality/2, CommonLowLatency, CommonRealTime, B-frames 0, MaxNumRefFrame 1, GOP = registry `H264GopSize`; `H264KeyFrameForce` and a per-task refresh flag force key frames.
- This host: GStreamer nvh264enc (fallback openh264enc), Annex-B access units with SPS/PPS before every IDR (h264parse config-interval=-1), one encoder per viewer, a new encoder (so a new IDR) on viewer ERROR or stream start. GUESS: quality → constant QP 40..15. INFERRED: the payload is the Media Foundation sample bytes, i.e. Annex-B.

## Monitor reconfiguration (GNOME 51), OBSERVED
After any monitor reconfiguration, for example rotating the virtual monitor 180°, the existing pipewiresrc gets no more frames. This happens even when the same layout is re-applied. A fresh consumer of the same node gets frames, and they come rotated. capture.py therefore reconnects 300 ms after each DisplayConfig MonitorsChanged signal, keeping the session and the monitor so the rotation stays.

## GNOME rotation leaves stale regions, OBSERVED (GNOME 51)
Test setup: a 40 px bar moving on black, so only a small region is damaged each frame. With the virtual monitor's transform set to 180 in GNOME, ~19% of captured frames contain stale copies of the bar; with transform normal, 0%. This is Mutter's damage handling for transformed virtual views, not ours. Workaround: keep GNOME at normal and use the host's 180° flip (GUI "Ters çevir", CLI `--flip`, videoflip in capture.py). The pixels are identical to GNOME's 180 rotation. 90/270 are not offered.

## Decoder latency
NVENC SPS: Main, level 5.0, POC type 2, max_num_ref_frames 3, VUI without bitstream_restriction. capture.fix_sps adds the restriction with max_num_reorder_frames 0 and max_dec_frame_buffering = refs, like Moonlight's Android SPS fixup. ffmpeg decodes the result pixel-identically. Its effect on the tablet and phone is not measured.

## Per-viewer FPS and adaptive quality (this host)
- Ident short 0x2c = FPS (ctor 0x1400f02b0: 0→30, 1→60, otherwise the value). Each viewer gets min(its FPS, capture FPS), always the newest frame; a viewer asking 60 (the Android app's highest setting) gets the capture FPS, so 90/120 Hz tablets can get more.
- The virtual monitor's refresh rate follows the PipeWire caps' max-framerate (observed GNOME 51: 60 Hz without it, 90 Hz with 90/1).
- GUESS, not from Windows: ACK delay > 150 ms → quality −10 (every ≥0.5 s, floor 20); ACK < 60 ms for 2 s → +5 up to the viewer's request. H.264 changes QP live, JPEG uses the new quality on the next frame.

## Android USB cable (AOAP)
OBSERVED working on 2026-12-14 with a Huawei AGS6-W09 tablet: switch → 18d1:2d00 → ident (asks H.264 1920x1200) → frames ACKed. Gotchas found:
- Huawei MTP is interface class ffff00 named "MTP" (not 060101), so candidates are also matched by interface name.
- Control requests fail with EPROTO while gvfsd-mtp talks to the device; retrying each step passes.
- Without a host opening the accessory, the tablet leaves accessory mode after ~2 s and comes back as MTP.
- The first accessory session sent an ident with display count 0 (rejected); the app retried within a second and the second ident was fine.
 — VERIFIED (static), implemented in src/usb_aoap.py, untested with a phone
- spacedeskDriverAndroidControl.sys 0x1400040e8: GET_PROTOCOL, then ACCESSORY_SEND_STRING index 0..5 = `datronicsoft`, `spacedesk`, `USB (spacedesk)`, `1.0`, `https://play.google.com/store/apps/details?id=ph.spacedesk.beta`, `1234`, then START (0x140003db8). The service then accepts `USB\VID_18D1&PID_2D00/2D01`.
- L4CommunicationLinkUsb: the same spacedesk packets over the accessory's bulk endpoints, as a plain byte stream (ReceiveSynchronous 0x1400ea440 reads until N bytes). Each buffer (header, then payload) is its own bulk write (SendSynchronous 0x1400ea4f0 → PipeBulkWrite 0x1400e97d0). No TLS and no discovery on USB; the host waits for the viewer's identification.
- Windows says "Conflicting Product … using ADB Interface (try: switch to file/photo transfer)": the phone should be in file-transfer (MTP) mode. On Linux systemd already grants the desktop user MTP devices (uaccess, 060101); the accessory-mode device needs `/etc/udev/rules.d/70-spacedesk-aoap.rules` (GUI "Kur" button).
- Observed (Galaxy Tab, 2026-12-19): Android stays in accessory mode after the server stops, and the spacedesk app opens on a black screen. A USBDEVFS_RESET puts it back in MTP mode (18d1:2d01 → 04e8:6860), so stopping the server resets the accessories it switched (usb_aoap.release).

## Not covered
Audio, iOS USB (usbmuxd), certificate-based TLS, multi-monitor, input injection, encoder switching (`DisplayUpdateEncoder`), `FLOW_CONTROL` window tuning, rotation.
