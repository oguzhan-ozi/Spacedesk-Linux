"""Android USB cable mode, like spacedesk's Windows AOAP driver: switch the phone to Android Open Accessory mode,
then run the same spacedesk packets over its two bulk endpoints. Pure usbfs ioctls (Linux only), no libusb.

VERIFIED (static): spacedeskDriverAndroidControl.sys 0x1400040e8 sends ACCESSORY_SEND_STRING 0..5 with STRINGS, then
START; the service accepts USB\\VID_18D1&PID_2D00/2D01. L4CommunicationLinkUsb sends each buffer (header, payload) as its
own bulk write (0x1400ea4f0) and reads a plain byte stream (0x1400ea440): no extra framing, no TLS.
"""
import ctypes, errno, fcntl, glob, os, struct, threading, time

AOAP_VID, AOAP_PIDS = 0x18D1, range(0x2D00, 0x2D06)
STRINGS = ("datronicsoft", "spacedesk", "USB (spacedesk)", "1.0",
           "https://play.google.com/store/apps/details?id=ph.spacedesk.beta", "1234")
GET_PROTOCOL, SEND_STRING, START = 51, 52, 53          # AOAP control requests (Android accessory protocol)
USBDEVFS_CONTROL, USBDEVFS_BULK = 0xC0185500, 0xC0185502  # _IOWR('U', 0/2, 24-byte struct) on 64-bit
USBDEVFS_CLAIMINTERFACE, USBDEVFS_RELEASEINTERFACE = 0x8004550F, 0x80045510
USBDEVFS_RESET = 0x5514                                # _IO('U', 20)
SYSFS = "/sys/bus/usb/devices"
HDR = 128
# accessory mode (2d00-2d05) and ADB-only phones are not covered by systemd's uaccess rules; MTP/PTP (060101) already is
RULE_PATH = "/etc/udev/rules.d/70-spacedesk-aoap.rules"   # installed from the app (AppImage, source)
PACKAGED_RULE = "/usr/lib/udev/rules.d/70-spacedesk-linux.rules"  # shipped by the .deb/.rpm
UDEV_RULE = ('SUBSYSTEM=="usb", ATTR{idVendor}=="18d1", ATTR{idProduct}=="2d0[0-5]", TAG+="uaccess"\n'
             'SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ENV{ID_USB_INTERFACES}=="*:ff4201:*", TAG+="uaccess"\n'
             'SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ENV{ID_MTP_DEVICE}=="1", TAG+="uaccess"\n')


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def _transfer(fd, code, fmt, *head, data):
    """usbfs CONTROL/BULK ioctl with data in a ctypes buffer; returns (bytes moved, buffer)."""
    buf = ctypes.create_string_buffer(data, len(data)) if isinstance(data, bytes) else ctypes.create_string_buffer(data)
    arg = bytearray(struct.pack(fmt, *head, ctypes.addressof(buf)))
    return fcntl.ioctl(fd, code, arg), buf  # releases the GIL while the transfer runs


def control(fd, rtype, req, value, index, data=b"", length=0, timeout=1000):
    n, buf = _transfer(fd, USBDEVFS_CONTROL, "<BBHHHI4xQ", rtype, req, value, index, length or len(data), timeout,
                       data=data or length)
    return buf.raw[:n]


def devices():
    """[(sysfs dir, vid, pid, interface class triples like 'ff4201')] of attached USB devices."""
    out = []
    for d in glob.glob(f"{SYSFS}/*"):
        name = os.path.basename(d)
        if ":" in name or name.startswith("usb") or _read(f"{d}/idVendor") is None:
            continue
        ifs = set()
        for i in glob.glob(f"{d}/{name}:*"):
            ifs.add("".join(_read(f"{i}/bInterface{k}") or "" for k in ("Class", "SubClass", "Protocol")))
            if (_read(f"{i}/interface") or "").strip() in ("MTP", "PTP"):
                ifs.add("060101")  # observed: Huawei announces MTP as vendor class ffff00 named "MTP"
        out.append((d, int(_read(f"{d}/idVendor"), 16), int(_read(f"{d}/idProduct"), 16), ifs))
    return out


def node(d):
    return f"/dev/bus/usb/{int(_read(f'{d}/busnum')):03d}/{int(_read(f'{d}/devnum')):03d}"


def is_android_candidate(vid, pid, ifs):
    """Phones in file transfer (MTP/PTP 060101) or with ADB (ff4201); never keyboards, hubs, webcams."""
    return not (vid == AOAP_VID and pid in AOAP_PIDS) and bool(ifs & {"060101", "ff4201"})


def _retry(f, tries=20):
    """observed (Huawei AGS6): control requests fail with EPROTO while GNOME's MTP service talks to the device;
    a later try goes through."""
    for k in range(tries):
        try:
            return f()
        except OSError as e:
            if e.errno != errno.EPROTO or k == tries - 1:
                raise
            time.sleep(0.05)


def switch_to_accessory(path):
    """AOAP handshake. False if the device does not speak AOAP; OSError (EACCES) without udev access."""
    fd = os.open(path, os.O_RDWR)
    try:
        try:
            ver = _retry(lambda: control(fd, 0xC0, GET_PROTOCOL, 0, 0, length=2))
        except OSError as e:
            if e.errno in (errno.EPIPE, errno.ETIMEDOUT, errno.EPROTO):  # stalled: not an AOAP device
                return False
            raise
        if len(ver) < 2 or struct.unpack("<H", ver)[0] < 1:
            return False
        for i, s in enumerate(STRINGS):
            _retry(lambda: control(fd, 0x40, SEND_STRING, 0, i, s.encode() + b"\0"))
        _retry(lambda: control(fd, 0x40, START, 0, 0))
        return True
    finally:
        os.close(fd)


class UsbConn:
    """Conn-like byte stream over the accessory's bulk endpoints; also stands in for the socket (shutdown/close)."""

    def __init__(self, path, iface_dir):
        eps = {_read(f"{e}/direction"): int(_read(f"{e}/bEndpointAddress"), 16)
               for e in glob.glob(f"{iface_dir}/ep_*") if _read(f"{e}/type") == "Bulk"}
        if "in" not in eps or "out" not in eps:
            raise OSError(errno.ENODEV, "accessory interface without bulk endpoints")
        self.ep_in, self.ep_out = eps["in"], eps["out"]
        self.fd = os.open(path, os.O_RDWR)
        self.iface = int(_read(f"{iface_dir}/bInterfaceNumber"), 16)
        fcntl.ioctl(self.fd, USBDEVFS_CLAIMINTERFACE, struct.pack("<I", self.iface))
        self.buf, self.closed, self.lock, self.s = b"", False, threading.Lock(), self

    def recv(self, n):
        while len(self.buf) < n:
            if self.closed:
                raise EOFError
            try:
                got, b = _transfer(self.fd, USBDEVFS_BULK, "<III4xQ", self.ep_in, 16384, 500, data=16384)
            except OSError as e:
                if e.errno == errno.ETIMEDOUT:
                    continue  # lets shutdown() be noticed
                raise EOFError("USB cable unplugged") if e.errno in (errno.ENODEV, errno.ESHUTDOWN, errno.EPROTO) else e
            self.buf += b.raw[:got]
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def send(self, data):
        # VERIFIED shape: Windows writes header and payload as separate bulk transfers (0x1400ea4f0).
        # shortcut: no zero-length packet after a payload that is a multiple of 512 bytes, Windows sends none either
        with self.lock:
            for part in (data[:HDR], data[HDR:]):
                if part:
                    _transfer(self.fd, USBDEVFS_BULK, "<III4xQ", self.ep_out, len(part), 5000, data=bytes(part))

    def shutdown(self, how=None):
        self.closed = True

    def close(self):
        self.closed = True
        try:
            fcntl.ioctl(self.fd, USBDEVFS_RELEASEINTERFACE, struct.pack("<I", self.iface))
        except OSError:
            pass
        os.close(self.fd)


_ours = set()  # sysfs names of devices this app put in accessory mode


def release():
    """Reset our accessories so the tablets leave accessory mode. Android keeps it until the cable is pulled, and
    meanwhile the spacedesk app opens on a black screen. observed (Galaxy Tab): after a reset it is back in MTP mode."""
    for d, vid, pid, _ in devices():
        name = os.path.basename(d)
        if name in _ours and vid == AOAP_VID and pid in AOAP_PIDS:
            try:
                fd = os.open(node(d), os.O_RDWR)
                try:
                    fcntl.ioctl(fd, USBDEVFS_RESET, 0)
                finally:
                    os.close(fd)
            except OSError:
                pass  # ENODEV: the reset itself re-enumerated it; anything else: nothing more we can do
    _ours.clear()


def watch(host, log, period=1.0):
    """While host.running: switch new Android phones to accessory mode and serve each accessory as a viewer."""
    tried, active, warned = set(), set(), False
    while host.running:
        for d, vid, pid, ifs in devices():
            name, key = os.path.basename(d), (d, _read(f"{d}/devnum"))
            if key in tried:
                continue  # once per plug-in: a phone that refused, or a device that failed, is not retried
            try:
                if vid == AOAP_VID and pid in AOAP_PIDS:
                    if name in active:
                        continue
                    _ours.add(name)  # also one switched by an earlier run of the server
                    conn = UsbConn(node(d), f"{d}/{name}:1.0")  # interface 0 is the accessory (2d01 adds ADB as 1)
                    active.add(name)
                    log(f"USB {name}: accessory mode, waiting for the spacedesk app")

                    def run(conn=conn, name=name):
                        try:
                            host.session(conn, ("USB", name), conn=conn)
                        finally:
                            active.discard(name)
                    threading.Thread(target=run, daemon=True).start()
                elif is_android_candidate(vid, pid, ifs):
                    tried.add(key)
                    if switch_to_accessory(node(d)):
                        _ours.add(name)  # the accessory comes back on the same port, so under the same name
                        log(f"USB {name}: switched {vid:04x}:{pid:04x} to accessory mode")
            except PermissionError:
                tried.add(key)
                if not warned:
                    log(f"USB: no access to {node(d)}. Install the udev rule (GUI: USB > Kur) and re-plug the cable")
                    warned = True
            except OSError as e:
                tried.add(key)
                log(f"USB {name}: {e}")
        time.sleep(period)
    release()  # also covers a switch that raced with the stop
