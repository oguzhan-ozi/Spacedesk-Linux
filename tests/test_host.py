"""Self-checks for spacedesk_host (no Mutter needed). Run: python3 tests/test_host.py"""
import os, socket, struct, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import spacedesk_host as sd

# RFC 6455 section 1.3 sample
assert sd.ws_accept(b"dGhlIHNhbXBsZSBub25jZQ==") == b"s3pPLMBiTxaQ9kYGzzhZRbK+xOo="

r = sd.discovery_reply("box", 28252)
assert len(r) == 0x11C and r[:6] == "box".encode("utf-16le")
assert struct.unpack_from("<H", r, 0x104)[0] == 28252 and struct.unpack_from("<II", r, 0x110) == (4, 8)
assert struct.unpack_from("<I", r, 0x118)[0] == 0x2B                     # no password: 0x10 bit clear
assert struct.unpack_from("<I", sd.discovery_reply("box", 1, encrypted=True), 0x118)[0] == 0x3B
assert sd.psk_key("1A2B3C4D") == bytes.fromhex("1A2B3C4D" + "1A" * 16) and len(sd.psk_key("00000000")) == 20
for bad in ("", "123", "12G4", "abc def0"):
    try: sd.psk_key(bad); raise AssertionError(bad)
    except ValueError: pass

good = sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 1, 2, 3)
assert sd.ident_error(good) is None
assert sd.ident_error(sd.header(sd.T_IDENT, sd.IDENT_BODY, 3, 8, 1, 2)) == "version 3.8"
assert sd.ident_error(sd.header(sd.T_IDENT, 5, 4, 8, 1, 2)) == "size 5"
assert sd.ident_error(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 9, 2)) == "client type 9"
assert len(good) == sd.HDR

# identification display request (offsets from L5CommServiceDesktop ctor 0x1400f02b0)
vh = bytearray(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 0, 3, 3, 2, 70))   # comp 3 JPEG, subsampling 2, quality 70
struct.pack_into("<ii", vh, 0x30, 1, 2341); struct.pack_into("<i", vh, 0x58, 1080)
assert sd.parse_ident(bytes(vh)) == {"size": (2340, 1080), "comp": 3, "subsampling": 2, "quality": 70, "fps": 30}
struct.pack_into("<h", vh, 0x2c, 60); assert sd.parse_ident(bytes(vh))["fps"] == 60       # observed on a tablet
struct.pack_into("<h", vh, 0x2c, 1); assert sd.parse_ident(bytes(vh))["fps"] == 60        # ctor code 1 -> 60
struct.pack_into("<h", vh, 0x2c, 0)

# adaptive quality: late ACKs lower it (rate-limited, floor Q_MIN), quick ACKs raise it back to the request
h_ = sd.Host(64, 48, log=lambda *a: None)
st_ = {"quality": 60, "q_req": 60, "q_at": 0.0}
h_.adapt("x", st_, 0.3); assert st_["quality"] == 50
h_.adapt("x", st_, 0.3); assert st_["quality"] == 50                              # not again within 0.5 s
st_["q_at"] -= 3; h_.adapt("x", st_, 0.01); assert st_["quality"] == 55
st_["q_at"] -= 3; h_.adapt("x", st_, 0.01); st_["q_at"] -= 3; h_.adapt("x", st_, 0.01); assert st_["quality"] == 60
for _ in range(10): st_["q_at"] -= 1; h_.adapt("x", st_, 0.5)
assert st_["quality"] == sd.Q_MIN
vh[0x26] |= 1; struct.pack_into("<h", vh, 0x24, 5)                              # flag: subsampling 2, comp from 0x24
assert sd.parse_ident(bytes(vh))["comp"] == 5 and sd.parse_ident(bytes(vh))["subsampling"] == 2
assert sd.parse_ident(good)["size"] is None                                      # no display listed
struct.pack_into("<i", vh, 0x34, 100000)
assert sd.parse_ident(bytes(vh))["size"] is None                                 # absurd size ignored

assert sd.stripes(0, 1080, 1080) == [(0, 270), (270, 540), (540, 810), (810, 1080)]
assert sd.stripes(0, 1081, 1081)[-1] == (809, 1081)                              # odd last stripe grows upward
assert sd.stripes(500, 510, 1080) == [(500, 564), (502, 566), (504, 568), (506, 570)]  # short stripes grow to 64
assert sd.stripes(1070, 1080, 1080)[0] == (1008, 1072)                           # at the bottom edge they grow up
a, b = bytes(4 * 10 * 8), bytearray(4 * 10 * 8); b[3 * 40 + 1] = 1; b[5 * 40] = 1
assert sd.dirty_rows(None, a, 40) == (0, 8) and sd.dirty_rows(a, a, 40) is None and sd.dirty_rows(a, bytes(b), 40) == (3, 6)
import io
from PIL import Image
for sub in (0, 1, 2, 3):
    fr = sd.encode_fragments(bytes(range(256)) * (64 * 48 * 4 // 256), 64, 48, 70, sub)
    assert [(t, b) for t, b, _ in fr] == sd.stripes(0, 48, 48)
    for t, b, j in fr:
        im = Image.open(io.BytesIO(j)); assert im.size == (64, b - t) and im.mode == ("L" if sub == 3 else "RGB")


def recv(s, n):
    d = b""
    while len(d) < n:
        c = s.recv(n - len(d)); assert c; d += c
    return d


def free_port():
    s = socket.socket(); s.bind(("", 0)); p = s.getsockname()[1]; s.close(); return p


def run(ws):
    port = free_port()
    host = sd.Host(64, 48, log=lambda *a: None)
    host.start(port)
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.settimeout(2)
    u.sendto(sd.DISCOVERY_TOKEN, ("127.0.0.1", port))
    reply = u.recvfrom(1024)[0]
    assert len(reply) == 0x11C and struct.unpack_from("<H", reply, 0x104)[0] == port

    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(3)
    if ws:
        s.sendall(b"GET / HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n")
        resp = b""
        while b"\r\n\r\n" not in resp: resp += s.recv(1)
        assert b"101" in resp and b"s3pPLMBiTxaQ9kYGzzhZRbK+xOo=" in resp

        def send(d):
            m = os.urandom(4); n = len(d)
            hdr = bytes([0x82, 0x80 | n]) if n < 126 else bytes([0x82, 0x80 | 126]) + struct.pack(">H", n)
            s.sendall(hdr + m + bytes(c ^ m[i % 4] for i, c in enumerate(d)))

        def get(n):  # server frames are unmasked, one frame per send
            h = recv(s, 2); ln = h[1] & 0x7F
            ln = struct.unpack(">H", recv(s, 2))[0] if ln == 126 else ln
            ln = struct.unpack(">Q", recv(s, 8))[0] if ln == 127 else ln
            d = recv(s, ln); assert len(d) >= n; return d
    else:
        send = s.sendall
        get = lambda n: recv(s, n)

    send(good + b"\0" * sd.IDENT_BODY)
    settings = get(sd.HDR)
    assert struct.unpack_from("<i", settings)[0] == sd.T_SETTINGS
    assert struct.unpack_from("<4i", get(sd.HDR)) == (sd.T_VIS, 0, 1, 0)   # display on
    # a viewer packet with payload must not desync the stream
    send(sd.header(sd.T_TOUCH, 8, 1) + b"\0" * 8)
    host.on_frame(bytes(64 * 48 * 4), 64, 48)
    send(sd.header(sd.T_EVT_SETTINGS, 0, 1))           # start streaming
    for top, bottom in sd.stripes(0, 48, 48):          # one packet per JPEG fragment
        f = get(sd.HDR)
        if not ws: f += get(struct.unpack_from("<i", f, 4)[0])
        v = struct.unpack_from("<18i", f)
        assert v[:6] == (sd.T_FRAME, len(f) - sd.HDR, 64, 48, 256, 0x15) and v[6:10] == (0, top, 64, bottom), v
        assert v[10] == 3 and v[11:13] == (0, 70) and v[13] == 3 and v[15:18] == (4, 1, len(f) - sd.HDR), v
        assert f[sd.HDR:sd.HDR + 2] == b"\xff\xd8"
    s.close()
    # bad version is dropped
    s2 = socket.create_connection(("127.0.0.1", port)); s2.settimeout(3)
    s2.sendall(sd.header(sd.T_IDENT, sd.IDENT_BODY, 2, 0, 0, 0) + b"\0" * sd.IDENT_BODY)
    try:
        assert s2.recv(1) == b""
    except ConnectionResetError:
        pass  # server closed with unread bytes pending
    # stop() drops live viewers and frees the port
    s3 = socket.create_connection(("127.0.0.1", port)); s3.settimeout(3)
    s3.sendall(good + b"\0" * sd.IDENT_BODY); recv(s3, 2 * sd.HDR)  # settings + visibility
    deadline = time.time() + 2
    while not host.clients and time.time() < deadline: time.sleep(0.05)
    assert len(host.clients) == 1
    host.stop()
    while s3.recv(65536): pass  # frames may still be in flight; stop() must end with EOF, not a timeout
    time.sleep(0.7)
    sd.Host(1, 1).start(port)  # rebind must succeed after stop


def run_tls(password, client_password, tls_version):
    import ssl
    port = free_port()
    logs = []
    host = sd.Host(64, 48, log=logs.append, password=password)
    host.start(port)
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.settimeout(2)
    u.sendto(sd.DISCOVERY_TOKEN, ("127.0.0.1", port))
    assert struct.unpack_from("<I", u.recvfrom(1024)[0], 0x118)[0] & 0x10
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    ctx.minimum_version = ctx.maximum_version = tls_version
    ctx.set_ciphers("PSK")
    ctx.set_psk_client_callback(lambda hint: ("Client_identity", sd.psk_key(client_password)))
    raw = socket.create_connection(("127.0.0.1", port)); raw.settimeout(3)
    try:
        s = ctx.wrap_socket(raw)
        s.sendall(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 1, 2) + b"\0" * sd.IDENT_BODY)
        assert struct.unpack_from("<i", recv(s, sd.HDR))[0] == sd.T_SETTINGS
        assert struct.unpack_from("<i", recv(s, sd.HDR))[0] == sd.T_VIS
        host.on_frame(bytes(64 * 48 * 4), 64, 48)
        s.sendall(sd.header(sd.T_EVT_SETTINGS, 0, 1))
        f = recv(s, sd.HDR)
        assert struct.unpack_from("<i", f)[0] == sd.T_FRAME and recv(s, struct.unpack_from("<i", f, 4)[0])[:2] == b"\xff\xd8"
        ok = True
    except (ssl.SSLError, ConnectionError, AssertionError):
        ok = False
    # a plaintext viewer is refused while a password is set
    p = socket.create_connection(("127.0.0.1", port)); p.settimeout(3)
    p.sendall(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 1, 2) + b"\0" * sd.IDENT_BODY)
    try: assert p.recv(1) == b""
    except ConnectionResetError: pass
    host.stop()
    return ok, logs


def idle_ping():
    port = free_port()
    host = sd.Host(64, 48, log=lambda *a: None)
    host.start(port)
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(sd.PING_IDLE_S + 3)
    s.sendall(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 3, 2) + b"\0" * sd.IDENT_BODY)  # client type 3: no visibility
    assert struct.unpack_from("<i", recv(s, sd.HDR))[0] == sd.T_SETTINGS
    assert struct.unpack_from("<4i", recv(s, sd.HDR)) == (sd.T_PING, 0, sd.PING_IDLE_S, 1)
    host.stop()


def viewer_resolution():
    """A viewer that asks for 128x96 gets the monitor resized and only frames of that size."""
    port = free_port()
    asked = []
    host = sd.Host(64, 48, log=lambda *a: None, on_resolution=lambda w, h: asked.append((w, h)))
    host.start(port)
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(3)
    vh = bytearray(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 0, 3, 3, 1, 55))
    struct.pack_into("<ii", vh, 0x30, 1, 129); struct.pack_into("<i", vh, 0x58, 96)
    s.sendall(bytes(vh) + b"\0" * sd.IDENT_BODY)
    recv(s, 2 * sd.HDR)
    assert asked == [(128, 96)] and (host.w, host.h) == (128, 96)
    host.on_frame(bytes(64 * 48 * 4), 64, 48)          # stale size: dropped
    time.sleep(0.3)
    host.on_frame(bytes(128 * 96 * 4), 128, 96)
    f = recv(s, sd.HDR)
    while struct.unpack_from("<i", f)[0] == sd.T_PING: f = recv(s, sd.HDR)
    v = struct.unpack_from("<13i", f)
    assert v[0] == sd.T_FRAME and v[2:4] == (128, 96) and v[11:13] == (1, 55), v
    host.stop()


def h264_session():
    """A viewer asking for H.264 (flag 0x26, compression 5) gets one full-screen access unit per frame, id 4;
    ERROR restarts the encoder and resends without waiting for a new frame."""
    made = []
    class Enc:
        def __init__(self, w, h, fps, q): made.append((w, h, fps, q)); self.n = 0
        def set_quality(self, q): made.append(("q", q))
        def encode(self, frame): self.n += 1; return b"\0\0\0\1" + bytes([0x65 if self.n == 1 else 0x41]) + b"au"
        def close(self): pass
    port = free_port()
    host = sd.Host(64, 48, log=lambda *a: None, h264=Enc)
    host.start(port)
    s = socket.create_connection(("127.0.0.1", port)); s.settimeout(3)
    vh = bytearray(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 0, 3, 3, 2, 60))
    vh[0x26] = 1; struct.pack_into("<h", vh, 0x24, 5)
    s.sendall(bytes(vh) + b"\0" * sd.IDENT_BODY)
    recv(s, 2 * sd.HDR)
    def frame():
        f = recv(s, sd.HDR)
        while struct.unpack_from("<i", f)[0] == sd.T_PING: f = recv(s, sd.HDR)
        return struct.unpack_from("<18i", f), recv(s, struct.unpack_from("<i", f, 4)[0])
    host.on_frame(bytes(64 * 48 * 4), 64, 48)
    v, au = frame(); t_first = time.monotonic()
    assert v[0] == sd.T_FRAME and v[2:10] == (64, 48, 256, 0x15, 0, 0, 64, 48) and v[10] == 4 and v[13] == 4, v
    assert v[11:13] == (2, 60) and v[15:17] == (1, 0) and au == b"\0\0\0\1\x65au", (v, au)
    host.on_frame(bytes(64 * 48 * 4), 64, 48)          # unchanged screen: nothing to encode
    b = bytearray(64 * 48 * 4); b[0] = 1
    host.on_frame(bytes(b), 64, 48)
    v, au = frame()
    assert au[4] == 0x41 and len(made) == 1, (au, made)
    assert time.monotonic() - t_first > 0.025                                     # viewer asked 30 FPS: >= 33 ms apart
    s.sendall(sd.header(sd.T_ERROR))                    # viewer trouble: new encoder, IDR, same picture again
    v, au = frame()
    assert au[4] == 0x65 and made == [(64, 48, 30, 60), (64, 48, 30, 60)], (au, made)
    host.stop()


def viewer_fps():
    """The Android app's top FPS setting (60) gets the host's capture FPS; a lower request is kept."""
    port = free_port()
    host = sd.Host(64, 48, log=lambda *a: None, fps=90)
    host.start(port)
    for asked, got in ((60, 90), (30, 30)):
        vh = bytearray(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 0, 3, 3, 2, 60))
        struct.pack_into("<h", vh, 0x2c, asked)
        s = socket.create_connection(("127.0.0.1", port)); s.settimeout(3)
        s.sendall(bytes(vh) + b"\0" * sd.IDENT_BODY)
        recv(s, 2 * sd.HDR)
        deadline = time.time() + 3
        while s.getsockname() not in host.clients and time.time() < deadline: time.sleep(0.02)
        st = host.clients[s.getsockname()]
        assert st["fps"] == got, (asked, st["fps"])
        s.close()
    host.stop()


run(False)
viewer_fps()
run(True)
h264_session()
viewer_resolution()
idle_ping()
import ssl
for v in (ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3):
    ok, logs = run_tls("1A2B3C4D", "1A2B3C4D", v)
    assert ok, (v, logs)
    ok, logs = run_tls("1A2B3C4D", "FFFFFFFF", v)
    assert not ok and any("TLS handshake failed" in l for l in logs), (v, logs)
print("ok")
