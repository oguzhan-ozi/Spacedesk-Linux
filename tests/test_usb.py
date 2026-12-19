import errno
"""Self-checks for usb_aoap without a phone. Run: python3 tests/test_usb.py"""
import os, socket, struct, sys, threading
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import usb_aoap as ua
import spacedesk_host as sd

# usbfs ABI on 64-bit: _IOWR('U', nr, 24-byte struct), _IOR('U', nr, unsigned int)
iowr = lambda nr, size: (3 << 30) | (size << 16) | (ord("U") << 8) | nr
ior = lambda nr, size: (2 << 30) | (size << 16) | (ord("U") << 8) | nr
assert struct.calcsize("<BBHHHI4xQ") == 24 and struct.calcsize("<III4xQ") == 24
assert (ua.USBDEVFS_CONTROL, ua.USBDEVFS_BULK) == (iowr(0, 24), iowr(2, 24))
assert (ua.USBDEVFS_CLAIMINTERFACE, ua.USBDEVFS_RELEASEINTERFACE) == (ior(15, 4), ior(16, 4))

# only phones in MTP/PTP or with ADB are asked to switch; accessory-mode devices are served, not switched
assert ua.is_android_candidate(0x04E8, 0x6860, {"060101", "ff4201"})
assert not ua.is_android_candidate(0x046D, 0xC52B, {"030101", "030102"})          # keyboard/mouse receiver
assert not ua.is_android_candidate(0x18D1, 0x2D00, {"ffff00"})
# Huawei MTP is vendor class ffff00 named "MTP" (observed on an AGS6-W09): devices() reports it as 060101
import tempfile
root = tempfile.mkdtemp(); dev = os.path.join(root, "3-5"); os.makedirs(f"{dev}/3-5:1.0")
for f, v in (("idVendor", "12d1"), ("idProduct", "107e"), ("3-5:1.0/bInterfaceClass", "ff"),
             ("3-5:1.0/bInterfaceSubClass", "ff"), ("3-5:1.0/bInterfaceProtocol", "00"), ("3-5:1.0/interface", "MTP")):
    open(f"{dev}/{f}", "w").write(v + "\n")
old, ua.SYSFS = ua.SYSFS, root
assert ua.devices() == [(dev, 0x12D1, 0x107E, {"ffff00", "060101"})]
ua.SYSFS = old

# EPROTO (device busy with MTP) is retried, other errors are not
calls = []
def flaky():
    calls.append(1)
    if len(calls) < 3: raise OSError(errno.EPROTO, "busy")
    return b"ok"
assert ua._retry(flaky) == b"ok" and len(calls) == 3
try: ua._retry(lambda: (_ for _ in ()).throw(OSError(errno.EPIPE, "stall"))); raise AssertionError
except OSError as e: assert e.errno == errno.EPIPE

for d, vid, pid, ifs in ua.devices():                                              # this machine's devices parse
    assert isinstance(vid, int) and os.path.isdir(d)

# send(): header and payload as separate bulk writes, like Windows; recv() buffers across transfers
writes, reads = [], [b"A" * 100, b"B" * 60]
def fake(fd, code, fmt, ep, length, timeout, data):
    if isinstance(data, bytes):
        writes.append((ep, data)); return len(data), None
    chunk = reads.pop(0)
    return len(chunk), type("B", (), {"raw": chunk + b"\0" * (length - len(chunk))})()
ua._transfer = fake
c = object.__new__(ua.UsbConn)
c.fd, c.ep_in, c.ep_out, c.buf, c.closed, c.lock, c.s = -1, 0x81, 0x01, b"", False, threading.Lock(), c
c.send(b"H" * 128 + b"P" * 1000)
c.send(b"h" * 128)
assert writes == [(0x01, b"H" * 128), (0x01, b"P" * 1000), (0x01, b"h" * 128)], writes
assert c.recv(130) == b"A" * 100 + b"B" * 30 and c.recv(30) == b"B" * 30

# a USB link goes straight to the protocol: no TLS even with a password, frames flow
class PairConn:
    def __init__(self, s): self.sock, self.s = s, self
    def recv(self, n):
        d = b""
        while len(d) < n:
            x = self.sock.recv(n - len(d))
            if not x: raise EOFError
            d += x
        return d
    def send(self, d): self.sock.sendall(d)
    def shutdown(self, how=None): self.sock.shutdown(socket.SHUT_RDWR)
    def close(self): self.sock.close()

a, b = socket.socketpair(); b.settimeout(3)
host = sd.Host(64, 48, log=lambda *x: None, password="1A2B3C4D")
host.running = True
conn = PairConn(a)
threading.Thread(target=host.session, args=(conn, ("USB", "1-2"), conn), daemon=True).start()
b.sendall(sd.header(sd.T_IDENT, sd.IDENT_BODY, 4, 8, 0, 3, 3) + b"\0" * sd.IDENT_BODY)
rd = PairConn(b)
assert struct.unpack_from("<i", rd.recv(sd.HDR))[0] == sd.T_SETTINGS
assert struct.unpack_from("<i", rd.recv(sd.HDR))[0] == sd.T_VIS
host.on_frame(bytes(64 * 48 * 4), 64, 48)
f = rd.recv(sd.HDR)
while struct.unpack_from("<i", f)[0] == sd.T_PING: f = rd.recv(sd.HDR)
assert struct.unpack_from("<i", f)[0] == sd.T_FRAME and rd.recv(struct.unpack_from("<i", f, 4)[0])[:2] == b"\xff\xd8"
assert ("USB", "1-2") in host.clients
host.stop()

# release(): resets only accessories this app switched, then forgets them
resets, real = [], (ua.devices, ua.os.open, ua.fcntl.ioctl, ua.os.close)
ua.devices = lambda: [("/sys/x/3-5", 0x18D1, 0x2D01, set()), ("/sys/x/3-6", 0x18D1, 0x2D00, set()),
                      ("/sys/x/3-7", 0x04E8, 0x6860, {"060101"})]
ua.node = lambda d: d
ua.os.open = lambda p, fl: p
ua.fcntl.ioctl = lambda fd, code, arg: resets.append((fd, code))
ua.os.close = lambda fd: None
ua._ours.update({"3-5", "3-7"})
try:
    ua.release()
finally:
    ua.devices, ua.os.open, ua.fcntl.ioctl, ua.os.close = real
assert resets == [("/sys/x/3-5", ua.USBDEVFS_RESET)] and not ua._ours, resets
assert ua.USBDEVFS_RESET == (ord("U") << 8) | 20
print("ok")
