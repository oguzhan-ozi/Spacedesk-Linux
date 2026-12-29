#!/usr/bin/env python3
"""spacedesk-protocol 4.8 host for Linux/Wayland. Protocol facts: notes/protocol.md (tags: VERIFIED/INFERRED/GUESS).

  spacedesk_host.py [--width 1280 --height 720 --fps 30 --port 28252 --quality 70]
"""
import argparse, base64, collections, hashlib, io, socket, ssl, struct, threading, time

from PIL import Image

PORT = 28252                      # VERIFIED: default 0x6e5c in FUN_14008d010
HDR = 128                         # VERIFIED: every header is a 0x80-byte zero-padded struct
IDENT_BODY = 0x14E                # VERIFIED: IsHeaderValid / PacketIdentificationValidate
DISCOVERY_TOKEN = b"SPACEDESK-NET-CLIENT"
(T_IDENT, T_PING, T_FRAME, T_VIS, T_SETTINGS, _, T_EVT_SETTINGS, T_ACK, T_ERROR, T_ROT,
 T_MOUSE, T_KEY, T_TOUCH, T_PEN, T_AUDIO) = range(15)   # VERIFIED: dispatcher strings
# VERIFIED: L6Codec encoder enum 1=RGB 2=YUV-GPU 3=YUV-CPU 4=JPEG 5=H.264 (dispatch 0x1400c4bf8..0x1400c4e19);
# CreateFrameUpdate maps it to the header id 1->0, 2/3->1, 5->4, else (JPEG)->3 (0x1400f12c8..0x1400f12ea).
COMP_JPEG = 3
COMP_H264 = 4                     # VERIFIED: encoder 5 (H.264) -> header id 4 (0x1400f12e3)
# VERIFIED: L5CommServiceDesktop vtable+0x60 (0x1400f0900) gives FragmentCount 4 for every encoder but H.264, and
# L6Codec::StartEncodeJpegCpu (0x1400c5f40) encodes each fragment as its own JPEG of a horizontal stripe.
FRAGMENTS = 4
# Adaptive quality, GUESS values: an ACK later than ACK_SLOW_S means frames queue on the link -> quality -10
# (at most every 0.5 s, not under Q_MIN); ACKs faster than ACK_FAST_S for 2 s -> +5, up to what the viewer asked for.
# INFERRED: one ACK per frame (observed: 100 four-fragment JPEG frames sent, 98 acked).
ACK_SLOW_S, ACK_FAST_S, Q_MIN = 0.15, 0.06, 20
# Observed: a hardware H.264 decoder can hold back its first pictures until more input arrives. A still screen sends no
# more frames, so the viewer stayed black; after each change the last picture is sent this many times more (tiny P frames).
H264_REPEATS = 20
# Observed: the viewer can miss the first key frame while it sets up its decoder, and then shows only the parts that
# change, on black. So complete pictures are sent again this many seconds after the start, then every KEY_EVERY_S.
KEY_AT_S, KEY_EVERY_S = (0.5, 1.5, 3, 6), 10
PING_IDLE_S = 2                   # GUESS: Windows' idle interval comes from a notification, value not found
WS_GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"        # VERIFIED (RFC 6455)
PSK_PAD = "1A" * 16               # VERIFIED: 0x1403ffd18, appended to the password at 0x14008cbb8
PSK_IDENTITY_HINT = "Client_identity"  # VERIFIED: SSL_CTX_use_psk_identity_hint at 0x14008cdbf


def header(type_, count=0, *ints):
    """128-byte header: int32 type, int32 bytes-following, then int32 fields."""
    return struct.pack(f"<{2 + len(ints)}i", type_, count, *ints).ljust(HDR, b"\0")


def discovery_reply(hostname, port=PORT, encrypted=False):
    """284-byte UDP answer to SPACEDESK-NET-CLIENT. VERIFIED layout; os id INFERRED.
    flags = 0x23 | 8 (Win10+) | encrypted<<4: the 0x10 bit is the "TLS/password on" byte that
    ConnectorL4NetTcpGet_ sets at 0x14008cf69 and 0x14008d14d shifts in. VERIFIED; viewers ask for a password on it."""
    b = bytearray(0x11C)
    name = hostname.encode("utf-16le")[:254]
    b[:len(name)] = name
    struct.pack_into("<H", b, 0x104, port)
    struct.pack_into("<I", b, 0x108, 9)             # os id: 9 = Win11-class value, GUESS for Linux
    struct.pack_into("<II", b, 0x110, 4, 8)         # protocol 4.8
    struct.pack_into("<I", b, 0x118, 0x23 | 8 | (bool(encrypted) << 4))
    return bytes(b)


def ident_error(h):
    """None if the 128-byte identification header is acceptable, else the reason. VERIFIED checks."""
    t, n, major, minor, client, os_ = struct.unpack_from("<6i", h)
    if t != T_IDENT: return f"header type {t}"
    if n != IDENT_BODY: return f"size {n}"
    if major != 4 or minor not in (7, 8): return f"version {major}.{minor}"
    if not 0 <= client < 4: return f"client type {client}"
    if not 0 <= os_ < 5: return f"os type {os_}"
    return None


def parse_ident(h):
    """Display request in the viewer's identification header (byte offsets; L5CommServiceDesktop ctor 0x1400f02b0,
    getters 0x1400f0800/0x1400f0840/0x1400f08a0). VERIFIED reads; meaning of the values INFERRED from the log
    format 'Quality Subsampling EncodingType' (0x1400bc594) and tj3Set(SUBSAMP/QUALITY) at 0x1400ca684..0x1400ca6a9.
      0x18 int compression (0 RGB, 1 YUV, 3 JPEG, 4/5 H.264), 0x1c int subsampling (TJSAMP), 0x20 int quality,
      0x26 bit0: subsampling forced to 2 and compression from the short at 0x24,
      0x2c short FPS (ctor maps 0->30, 1->60; observed 30 on a phone, 60 on a tablet), 0x30 display count, 0x34 widths[], 0x58 heights[] (display 0 used; width rounded down to even)."""
    comp, subsampling, quality = struct.unpack_from("<3i", h, 0x18)
    if h[0x26] & 1:
        subsampling, comp = 2, struct.unpack_from("<h", h, 0x24)[0]
    count, = struct.unpack_from("<i", h, 0x30)
    w, = struct.unpack_from("<i", h, 0x34)
    ht, = struct.unpack_from("<i", h, 0x58)
    size = (w & ~1, ht) if count > 0 and 64 <= w <= 8192 and 64 <= ht <= 8192 else None  # untrusted: sane or ignored
    fps = {0: 30, 1: 60}.get(struct.unpack_from("<h", h, 0x2c)[0], struct.unpack_from("<h", h, 0x2c)[0])
    return {"size": size, "comp": comp, "subsampling": subsampling, "quality": quality,
            "fps": fps if 1 <= fps <= 240 else 30}


MIN_STRIPE = 64  # VERIFIED: 0x1400c7c60 grows a fragment rect shorter than 0x40 px


def dirty_rows(old, new, stride):
    """(top, bottom) rows that changed between two frames, None if nothing did. Windows sends only dirty regions
    (L6FrameDirtyRegions); full-width rows are enough here and cost ~1 ms per frame."""
    rows = len(new) // stride
    if old is None or len(old) != len(new):
        return 0, rows
    if old == new:
        return None
    row = lambda b, y: b[y * stride:(y + 1) * stride]
    top = next(y for y in range(rows) if row(old, y) != row(new, y))
    bottom = next(y for y in range(rows - 1, top - 1, -1) if row(old, y) != row(new, y)) + 1
    return top, bottom


def stripes(top, bottom, height, n=FRAGMENTS):
    """Fragment (top, bottom) rows of a dirty band, like spcdskLibImgUtilRectangleSliceGet (0x1400c7b20): equal
    stripes, the last one takes the rest and grows up a row if its height is odd; then, like 0x1400c7c60, a stripe
    under 64 px grows down (up at the screen edge). shortcut: the 16-px column alignment is skipped (full width)."""
    step = (bottom - top) // n
    rows = [(top + i * step, top + (i + 1) * step) for i in range(n - 1)]
    t = top + (n - 1) * step
    rows.append((t - ((bottom - t) & 1), bottom))
    out = []
    for t, b in rows:
        if b - t < MIN_STRIPE:
            g = MIN_STRIPE - (b - t)
            t, b = (t - g, b) if b + g > height else (t, b + g)
        out.append((max(t, 0), min(b, height)))
    return out


def encode_fragments(frame, w, h, quality, subsampling, band=None, n=FRAGMENTS):
    """BGRx frame -> [(top, bottom, jpeg)] like SETaskEncodeJpegCpu: one JPEG per stripe.
    subsampling is TJSAMP (0 4:4:4, 1 4:2:2, 2 4:2:0, 3 gray); Pillow takes 0..2 the same way.
    shortcut: TJSAMP 4/5 (4:4:0, 4:1:1) fall back to 4:2:0, Pillow cannot write them."""
    img = Image.frombuffer("RGB", (w, h), frame, "raw", "BGRX", w * 4, 1)
    if subsampling == 3:
        img = img.convert("L")
    out = []
    for top, bottom in stripes(*(band or (0, h)), h, n):
        b = io.BytesIO()
        img.crop((0, top, w, bottom)).save(b, "JPEG", quality=quality,
                                           **({} if subsampling == 3 else {"subsampling": subsampling if 0 <= subsampling <= 2 else 2}))
        out.append((top, bottom, b.getvalue()))
    return out


def frame_header(w, h, top, bottom, size, quality, subsampling, n=FRAGMENTS, comp=COMP_JPEG):
    """DISPLAY_FRAMEBUFFER header as CreateFrameUpdate (0x1400f1240) fills it for one JPEG fragment. VERIFIED:
    [2]W [3]H [4]P=W*4 (task+0x1c, 0x1400c71c0) [5]F=0x15 [6..9]rect L,T,R,B [10]comp [11]subsampling [12]quality
    [13]comp (u16) [15]fragment count [16]count!=1 [17]size.
    H.264: one fragment (0x1400f0900), rect always the whole screen and P=W*4 (SETaskEncodeMftH264 0x1400c7520)."""
    return header(T_FRAME, size, w, h, w * 4, 0x15, 0, top, w, bottom, comp, subsampling, quality,
                  comp, 0, n, int(n != 1), size)


def psk_key(password):
    """VERIFIED (PSK callback 0x1400dc800 -> ossl_hexstr2buf_sep): key = hex-decode(password + "1A"*16).
    So the password must be an even number of hex digits; Windows generates 8 (spacedeskConsole
    EncryptionPasswordSet_: 8 x Random.Next(0,16).ToString("X")). Raises ValueError otherwise."""
    if not password or len(password) % 2 or any(c not in "0123456789abcdefABCDEF" for c in password):
        raise ValueError("password must be an even number of hex digits (0-9, A-F)")
    return bytes.fromhex(password + PSK_PAD)


def tls_context(password):
    """TLS-PSK server like L4OpenSSLContext: TLS >= 1.2 (SSL_OP_NO_SSLv3|NO_TLSv1|NO_TLSv1_1 at 0x1400dc057..a7),
    identity ignored by the callback. No certificate: the Windows .pfx is not shipped, so PSK suites only."""
    key = psk_key(password)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.set_ciphers("PSK")
    ctx.set_psk_server_callback(lambda identity: key, PSK_IDENTITY_HINT)
    return ctx


def ws_accept(key):
    return base64.b64encode(hashlib.sha1(key + WS_GUID).digest())


class Conn:
    """Byte stream over TCP, optionally wrapped in RFC 6455 binary frames (INFERRED payload mapping)."""

    def __init__(self, sock, ws=False):
        self.s, self.ws, self.buf = sock, ws, b""

    def _raw(self, n):
        d = b""
        while len(d) < n:
            c = self.s.recv(n - len(d))
            if not c: raise EOFError
            d += c
        return d

    def recv(self, n):
        while len(self.buf) < n:
            self.buf += self._ws_frame() if self.ws else self._raw(n - len(self.buf))
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def _ws_frame(self):
        b0, b1 = self._raw(2)
        n = b1 & 0x7F
        n = struct.unpack(">H", self._raw(2))[0] if n == 126 else struct.unpack(">Q", self._raw(8))[0] if n == 127 else n
        mask = self._raw(4) if b1 & 0x80 else None
        d = self._raw(n)
        if b0 & 0xF == 8: raise EOFError
        return bytes(c ^ mask[i % 4] for i, c in enumerate(d)) if mask else d

    def send(self, data):
        if self.ws:
            n = len(data)
            h = bytes([0x82, n]) if n < 126 else bytes([0x82, 126]) + struct.pack(">H", n) if n < 65536 else bytes([0x82, 127]) + struct.pack(">Q", n)
            data = h + data
        self.s.sendall(data)


def accept(sock, tls=None):
    """Sniff 'GET / HTTP' (VERIFIED) -> WebSocket handshake, else raw. Returns Conn.
    With tls: the stream must start with a TLS record (0x16); plaintext viewers are refused.
    GUESS: TLS wraps the raw TCP stream from the first byte. shortcut: no WebSocket inside TLS."""
    if tls:
        if sock.recv(1, socket.MSG_PEEK) != b"\x16":
            raise EOFError("plaintext viewer, but a password is set")
        return Conn(tls.wrap_socket(sock, server_side=True))
    sniff = sock.recv(14, socket.MSG_PEEK)
    if sniff[:6] != b"GET / " or sniff[6:10] != b"HTTP":
        return Conn(sock)
    req = b""
    while b"\r\n\r\n" not in req:
        req += sock.recv(1024)
    key = next(l.split(b":", 1)[1].strip() for l in req.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key:"))
    sock.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: WebSocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + ws_accept(key) + b"\r\n\r\n")
    return Conn(sock, ws=True)


class Host:
    def __init__(self, width, height, quality=70, window=2, log=print, password=None, on_resolution=None, h264=None,
                 fps=60):
        """on_resolution(w, h) is called (from a socket thread) when a viewer asks for another monitor size.
        window: frames in flight before waiting for ACKs. GUESS: 2 (Windows reads FlowControlTransmitWindowsSize from
        the registry, default not found); fewer frames queued on a slow Wi-Fi means less delay.
        h264(w, h, fps, quality) -> encoder with encode(bgrx) -> Annex-B access unit, set_quality(q) and close();
        None = JPEG only. fps: capture rate, the most any viewer gets."""
        self.w, self.h, self.quality, self.window, self.log = width, height, quality, window, log
        self.on_resolution = on_resolution
        self.h264, self.fps = h264, fps
        self.tls = tls_context(password) if password else None
        self.frame, self.seq = None, 0
        self.cond = threading.Condition()
        self.clients = {}   # addr -> session state, read by the GUI
        self.running = False
        self.touch = lambda: None  # -> touch.TouchMouse while touch input is on

    def on_frame(self, data, w, h):
        """Raw BGRx frame (stride w*4) from the virtual monitor."""
        with self.cond:
            self.frame, self.seq = (data, w, h), self.seq + 1
            self.cond.notify_all()

    def start(self, port):
        """Bind UDP discovery + TCP on port (raises OSError if taken), then serve in daemon threads."""
        self.running = True
        u, t = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket()
        try:
            for s in (u, t):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.settimeout(0.5)  # lets the loops notice stop()
                s.bind(("", port))
            t.listen(5)
        except OSError:
            u.close(); t.close()
            raise
        threading.Thread(target=self.serve_discovery, args=(u, port), daemon=True).start()
        threading.Thread(target=self.serve_tcp, args=(t,), daemon=True).start()

    def stop(self):
        self.running = False
        for st in list(self.clients.values()):
            try: st["sock"].shutdown(socket.SHUT_RDWR)
            except OSError: pass

    def serve_discovery(self, u, port):
        reply = discovery_reply(socket.gethostname(), port, encrypted=self.tls is not None)
        seen = None
        with u:
            while self.running:
                try: d, addr = u.recvfrom(1024)
                except TimeoutError: continue
                if d.startswith(DISCOVERY_TOKEN):
                    u.sendto(reply, addr)
                    if addr != seen:  # a viewer asks many times a second while its list is open
                        self.log(f"{addr}: discovery, replied")
                    seen = addr
                else:  # real viewers are untested: show what they send
                    self.log(f"{addr}: unknown UDP ({len(d)} B): {d[:48]!r}")

    def serve_tcp(self, srv):
        with srv:
            while self.running:
                try: s, addr = srv.accept()
                except TimeoutError: continue
                threading.Thread(target=self.session, args=(s, addr), daemon=True).start()

    def session(self, sock, addr, conn=None):
        """One viewer. conn: an already open link (USB accessory, usb_aoap.UsbConn; no TLS there, like Windows)."""
        try:
            if conn:
                c = conn
            else:
                # VERIFIED: L4SocketTcpCommBase::Attach sets TCP_NODELAY; without it Nagle holds each fragment's tail
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                c = accept(sock, self.tls)
                sock = c.s  # TLS replaces the socket object
            h = c.recv(HDR)
            if (err := ident_error(h)):
                self.log(f"{addr}: rejected ident: {err}")
                return
            body = c.recv(IDENT_BODY)  # VERIFIED: C strings at +0x00 and +0x4e (0x1400ed703, 0x1400ed728)
            want = parse_ident(h)
            ints = struct.unpack_from("<32i", h)
            self.log(f"{addr}: ident header {dict((i, v) for i, v in enumerate(ints) if v)}, "
                     f"body {body[:0x4e].split(b'\0')[0]!r} {body[0x4e:].split(b'\0')[0]!r}")
            self.log(f"{addr}: viewer wants {want}")
            # VERIFIED: compression 4 and 5 both select the H.264 encoder (0x1400f08a0)
            use_h264 = want["comp"] in (4, 5) and self.h264 is not None
            if want["comp"] != COMP_JPEG and not use_h264:
                self.log(f"{addr}: compression {want['comp']} not available here, sending JPEG")
            size = want["size"] or (self.w, self.h)
            if size != (self.w, self.h):
                self.w, self.h = size  # shortcut: one virtual monitor, the last viewer's size wins
                if self.on_resolution:
                    self.on_resolution(*size)
            c.send(header(T_SETTINGS))
            major, minor, client, os_ = struct.unpack_from("<4i", h, 8)
            if client <= 2:  # VERIFIED: CreateVisibility (0x1400f0c20) refuses client type > 2
                # VERIFIED: [0]=3, [2]=visible, [3]=param (0x1400f0c7d); Windows sends visible=1 at 0x1400be202
                # once its monitor is up. GUESS: param 0 (Windows reads it from a display object).
                c.send(header(T_VIS, 0, 1, 0))
            self.log(f"{addr}: identified, protocol {major}.{minor}, client type {client}, os {os_}")
            # Observed: a real Android viewer never sends EVT_DISPLAY_SETTINGS(1), and Windows' TransmitFrame::Execute
            # (0x1400c3580) does not check the stream state, so stream from the start; type 6 still pauses/resumes.
            # the Android app's FPS setting stops at 60 even on 90/120 Hz tablets: 60 means "as fast as you can"
            q = want["quality"] if 1 <= want["quality"] <= 100 else self.quality
            st = self.clients[addr] = {"stream": True, "acked": 0, "sent": 0, "sock": sock, "size": size,
                                       "quality": q, "q_req": q, "q_at": time.monotonic(), "inflight": collections.deque(),
                                       "fps": self.fps if want["fps"] >= 60 else min(want["fps"], self.fps), "next_at": 0.0,
                                       "subsampling": want["subsampling"], "h264": use_h264, "idr": False}
            self.log(f"{addr}: streaming {'H.264' if use_h264 else 'JPEG'} at {st['fps']} FPS")
            threading.Thread(target=self.sender, args=(c, st), daemon=True).start()
            while True:
                h = c.recv(HDR)
                t, n = struct.unpack_from("<2i", h)
                if n > 0:
                    c.recv(n)  # payload (touch contacts, ...): consume to keep the stream in sync
                if t == T_PING and not st.get("pinged"):
                    st["pinged"] = True
                    self.log(f"{addr}: <- first ping, fields {list(struct.unpack_from('<4i', h, 8))}")
                if t not in (T_ACK, T_PING, T_TOUCH):  # shortcut: diagnostic log of viewer packets, drop when protocol is settled
                    self.log(f"{addr}: <- type {t} len {n} fields {list(struct.unpack_from('<8i', h, 8))}")
                if t == T_EVT_SETTINGS:
                    st["stream"] = struct.unpack_from("<i", h, 8)[0] == 1   # VERIFIED: 1 start / 2 stop
                    st["idr"], st["prev"] = True, None  # INFERRED: a (re)started stream needs a full/key frame
                elif t == T_ERROR:
                    st["idr"], st["prev"] = True, None  # observed: a viewer sent ERROR, then restarted the stream
                elif t == T_ACK:
                    with self.cond:
                        st["acked"] += 1
                        if st["inflight"]:
                            self.adapt(addr, st, time.monotonic() - st["inflight"].popleft())
                        self.cond.notify_all()
                    if st["acked"] == 1:
                        self.log(f"{addr}: viewer acknowledged the first frame")
                elif t == T_TOUCH:
                    # VERIFIED (viewer log): x, y, picture width, height, then int16 action and int16 finger
                    x, y, rx, ry, action, finger = struct.unpack_from("<4i2h", h, 8)
                    if (mouse := self.touch()):
                        mouse.event(action, finger, x, y, rx, ry)
                    elif not st.get("touched"):
                        st["touched"] = True
                        self.log(f"{addr}: touch ignored, touch input is off")
                elif t in (T_MOUSE, T_KEY, T_PEN, T_ROT, T_PING):
                    pass  # shortcut: input injection not implemented, see notes/protocol.md
                else:
                    self.log(f"{addr}: unknown header type {t}")
        except ssl.SSLError as e:
            self.log(f"{addr}: TLS handshake failed (wrong password?): {e.reason}")
        except EOFError as e:
            if e.args: self.log(f"{addr}: {e.args[0]}")
        except OSError:
            pass
        finally:
            st = self.clients.pop(addr, None)
            if st:
                st["stream"] = None
                if (mouse := self.touch()):
                    mouse.reset()
                self.log(f"{addr}: disconnected")
            sock.close()

    @staticmethod
    def key_due(st):
        """Is it time for another complete picture? (H.264 only; a still screen gets just the first few.)"""
        return bool(st["h264"] and st.get("keys") and time.monotonic() >= st["keys"][0])

    def stats(self, st, info):
        """One log line per 5 s of streaming, to see which step is slow."""
        now = time.monotonic()
        t, sent, seq, enc_s = st.setdefault("mark", (now, st["sent"], self.seq, 0))
        if now - t >= 5:
            n = max(st["sent"] - sent, 1)
            self.log(f"{n / (now - t):.0f} FPS sent, {(self.seq - seq) / (now - t):.0f} captured, "
                     f"encode {(st.get('enc_s', 0) - enc_s) / n * 1000:.0f} ms, ACK {st.get('ack_s', 0) * 1000:.0f} ms"
                     + (f", {info}" if info else ""))
            st["mark"] = (now, st["sent"], self.seq, st.get("enc_s", 0))

    def adapt(self, addr, st, delay):
        """Quality follows the link: lower when ACKs come late (frames queuing), back up when they are quick."""
        now, q = time.monotonic(), st["quality"]
        st["ack_s"] = delay
        if delay > ACK_SLOW_S and q > Q_MIN and now - st["q_at"] > 0.5:
            st["quality"] = max(Q_MIN, q - 10)
        elif delay < ACK_FAST_S and q < st["q_req"] and now - st["q_at"] > 2:
            st["quality"] = min(st["q_req"], q + 5)
        else:
            return
        st["q_at"] = now
        self.log(f"{addr}: quality {q} -> {st['quality']} (ACK after {delay * 1000:.0f} ms)")

    def sender(self, c, st):
        last, sent_at = 0, time.monotonic()
        try:
            while st["stream"] is not None:
                if time.monotonic() - sent_at >= PING_IDLE_S:
                    # VERIFIED: idle -> PING [2]=interval_ms/1000, [3]=1 (0x1400ef14f..0x1400ef15c, builder 0x1400f0d80)
                    c.send(header(T_PING, 0, PING_IDLE_S, 1))
                    sent_at = time.monotonic()
                with self.cond:
                    # a frame from a monitor of another size (before/while resizing) is never sent
                    ready = lambda: (self.frame and (self.seq != last or st["idr"] or st.get("repeat") or self.key_due(st)) and self.frame[1:] == st["size"])
                    if not self.cond.wait_for(lambda: st["stream"] is None or (st["stream"] and ready() and st["sent"] - st["acked"] < self.window), timeout=1):
                        if st["sent"] - st["acked"] >= self.window:
                            st["acked"] = st["sent"]  # like WaitForAcknowledge (0x1400f0660): on timeout, go on
                            st["inflight"].clear()
                        continue
                    if st["stream"] is None: return
                # this viewer's own FPS: wait out the interval, then take the newest frame (never a stale one)
                if (wait := st["next_at"] - time.monotonic()) > 0:
                    time.sleep(wait)
                with self.cond:
                    if self.frame[1:] != st["size"]: continue
                    (frame, w, h), last = self.frame, self.seq
                st["next_at"] = time.monotonic() + 1 / st["fps"]
                in_gst = hasattr(frame, "bytes")  # capture.Frame: only sent on changes, so no pixel comparison for H.264
                if in_gst and not st["h264"]:
                    frame = frame.bytes()
                band = ((None if frame is st.get("prev") else (0, h)) if in_gst and st["h264"]
                        else dirty_rows(st.get("prev"), frame, w * 4))
                key = self.key_due(st)
                if not key and st["h264"] and band is not None and not st.get("keys"):
                    key = time.monotonic() >= st.get("key_last", 0) + KEY_EVERY_S
                if key and st.get("enc") and not st["idr"]:
                    st["enc"].force_key()
                    st["keys"], st["key_last"] = st.get("keys", [])[1:], time.monotonic()
                    st["repeat"] = H264_REPEATS
                elif band is not None:
                    st["repeat"] = H264_REPEATS if st["h264"] else 0
                elif st.get("repeat"):
                    st["repeat"] -= 1
                else:
                    continue  # nothing changed since this viewer's last frame
                st["prev"] = frame
                if st["h264"]:
                    enc = st.get("enc")
                    if enc is None or st["idr"] or st.get("enc_size") != (w, h):
                        if enc: enc.close()
                        try:
                            enc = st["enc"] = self.h264(w, h, st["fps"], st["quality"])  # new stream: SPS/PPS/IDR first
                            st["enc_q"] = st["quality"]
                        except Exception as e:  # GStreamer/GPU failure: keep the viewer alive with JPEG
                            self.log(f"H.264 encoder failed ({e}); falling back to JPEG")
                            st["h264"], st["enc"], st["prev"] = False, None, None
                            continue
                        st["enc_size"], st["idr"] = (w, h), False
                        st["keys"] = [time.monotonic() + s for s in KEY_AT_S]
                    if st["enc_q"] != st["quality"]:
                        enc.set_quality(st["quality"])
                        st["enc_q"] = st["quality"]
                    t0 = time.monotonic()
                    au = enc.encode(frame)
                    st["enc_s"] = st.get("enc_s", 0) + time.monotonic() - t0
                    if not au:
                        self.log("H.264 encoder returned nothing; restarting it")
                        st["idr"] = True
                        continue
                    frags = [(0, h, au)]
                    c.send(frame_header(w, h, 0, h, len(au), st["quality"], st["subsampling"], 1, COMP_H264) + au)
                else:
                    st["idr"] = False
                    frags = encode_fragments(frame, w, h, st["quality"], st["subsampling"], band)
                    for t, b, j in frags:  # one packet (and one WebSocket message) per fragment, like Windows
                        c.send(frame_header(w, h, t, b, len(j), st["quality"], st["subsampling"]) + j)
                # INFERRED: one FlowControlFrameSent (0x1400f0600) per frame; a viewer that ACKs each fragment only
                # makes acked run ahead, which never blocks
                with self.cond:
                    st["sent"] += 1
                    st["inflight"].append(time.monotonic())
                self.stats(st, getattr(frame, "info", ""))
                if st["sent"] in (1, 10, 100, 1000):
                    self.log(f"frames sent {st['sent']}, acked {st['acked']} ({w}x{h}, "
                             f"{'H.264' if st['h264'] else f'{FRAGMENTS} JPEG fragments'}, "
                             f"{sum(len(j) for _, _, j in frags)} B, q{st['quality']} s{st['subsampling']})")
                sent_at = time.monotonic()
        except OSError:
            pass
        finally:
            if st.get("enc"):
                st["enc"].close()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--width", type=int, default=1280); a.add_argument("--height", type=int, default=720)
    a.add_argument("--fps", type=int, default=30); a.add_argument("--port", type=int, default=PORT)
    a.add_argument("--quality", type=int, default=70, help="JPEG quality when the viewer does not ask for one")
    a.add_argument("--password", help="enable TLS-PSK; even number of hex digits, e.g. 8 like Windows")
    a.add_argument("--usb", action="store_true", help="also serve Android phones on a USB cable (AOAP)")
    a.add_argument("--no-h264", action="store_true", help="always send JPEG, even to viewers that ask for H.264")
    a.add_argument("--flip", action="store_true", help="turn the picture 180° (use instead of GNOME's rotation)")
    a.add_argument("--touch", action="store_true", help="let viewers control the mouse by touch (KDE Plasma 6.5+)")
    o = a.parse_args()
    from gi.repository import GLib
    from capture import H264Encoder, VirtualMonitor, h264_encoder_name
    enc = None if o.no_h264 else h264_encoder_name()
    print(f"H.264 encoder: {enc or 'none, JPEG only'}")
    vm = None
    host = Host(o.width, o.height, o.quality, password=o.password,
                on_resolution=lambda w, h: GLib.idle_add(vm.resize, w, h),
                h264=enc and (lambda w, h, fps, q: H264Encoder(enc, w, h, fps, q)), fps=o.fps)
    host.start(o.port)
    if o.usb:
        import usb_aoap
        threading.Thread(target=usb_aoap.watch, args=(host, print), daemon=True).start()
    vm = VirtualMonitor(o.width, o.height, o.fps, host.on_frame, o.flip, touch=o.touch)
    vm.start()
    host.touch = lambda: getattr(vm, "touch", None)
    print(f"spacedesk host on :{o.port}, virtual monitor {o.width}x{o.height}")
    try:
        GLib.MainLoop().run()
    finally:
        vm.stop()
        host.stop()
        if o.usb:
            usb_aoap.release()


if __name__ == "__main__":
    main()
