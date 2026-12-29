#!/usr/bin/env python3
"""Spacedesk Linux packager: builds .deb, .rpm and an AppDir without dpkg/rpmbuild (adapted from WoMic-Linux, MIT).

Usage:   python3 packaging/build.py [deb] [rpm] [appdir]   (no arguments: all)
Output:  dist/
"""
import gzip, hashlib, io, os, struct, sys, tarfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "src"))
from config import APP_ID, __version__ as VERSION  # noqa: E402
from usb_aoap import UDEV_RULE  # noqa: E402

NAME = "spacedesk-linux"
SUMMARY = "Use Android phones and tablets as extra monitors on GNOME or KDE Plasma (unofficial spacedesk server)"
DESC = ("Creates a virtual monitor on GNOME or KDE Plasma (Wayland) and streams it to the spacedesk Android viewer over Wi-Fi "
        "or a USB cable, with H.264 (NVENC/OpenH264) or JPEG. Runs in the background with a tray icon. "
        "Unofficial, not affiliated with datronicsoft.")
LICENSE = "MIT"
URL = "https://github.com/oguzhan-ozi/Spacedesk-Linux"
MAINT = "Oğuzhan Arslan <oguzhan-ozi@users.noreply.github.com>"
DEB_DEPENDS = ("python3 (>= 3.9), python3-gi, python3-pil, gir1.2-gtk-4.0, gir1.2-adw-1, gir1.2-gstreamer-1.0, "
               "gir1.2-gst-plugins-base-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-pipewire, "
               "gstreamer1.0-plugins-bad, gstreamer1.0-plugins-ugly")
DEB_RECOMMENDS = "intel-media-va-driver"
RPM_REQUIRES = ["python3", "python3-gobject", "python3-pillow", "gtk4", "libadwaita", "gstreamer1-plugins-base",
                "gstreamer1-plugins-good", "pipewire-gstreamer"]
RPM_RECOMMENDS = ["gstreamer1-plugins-bad-free", "gstreamer1-plugin-openh264"]
POSTINST = ("if command -v update-desktop-database >/dev/null; then update-desktop-database -q /usr/share/applications || true; fi\n"
            "if command -v gtk-update-icon-cache >/dev/null; then gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true; fi\n"
            "if command -v udevadm >/dev/null; then udevadm control --reload || true; udevadm trigger --subsystem-match=usb || true; fi\n")
NOW = int(os.environ.get("SOURCE_DATE_EPOCH", time.time()))


# ------------------------------------------------------------ file tree
def tree():
    """[(package path, mode, bytes)]: the layout under /usr."""
    files = []
    for p in sorted((ROOT / "src").glob("*.py")):
        files.append((f"usr/lib/{NAME}/{p.name}", 0o644, p.read_bytes()))
    files += [
        (f"usr/bin/{NAME}", 0o755, (ROOT / "bin" / NAME).read_bytes()),
        (f"usr/share/applications/{APP_ID}.desktop", 0o644, (ROOT / f"data/{APP_ID}.desktop").read_bytes()),
        (f"usr/share/icons/hicolor/scalable/apps/{NAME}.svg", 0o644, (ROOT / f"data/{NAME}.svg").read_bytes()),
        ("usr/lib/udev/rules.d/70-spacedesk-linux.rules", 0o644, UDEV_RULE.encode()),  # USB without the GUI button
        (f"usr/share/doc/{NAME}/LICENSE", 0o644, (ROOT / "LICENSE").read_bytes()),
    ]
    for r in sorted(ROOT.glob("README*.md")):
        files.append((f"usr/share/doc/{NAME}/{r.name}", 0o644, r.read_bytes()))
    return files


def dirs_of(files):
    out = set()
    for path, _, _ in files:
        parts = path.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            out.add("/".join(parts[:i]))
    return sorted(out)


# ------------------------------------------------------------------- .deb
def ar_member(name, data):
    hdr = f"{name:<16}{NOW:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode()
    return hdr + data + (b"\n" if len(data) % 2 else b"")


def tar_xz(entries):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:xz", format=tarfile.GNU_FORMAT) as t:
        for name, mode, data, isdir in entries:
            ti = tarfile.TarInfo(name)
            ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = NOW, 0, 0, "root", "root"
            if isdir:
                ti.type, ti.mode = tarfile.DIRTYPE, 0o755
                t.addfile(ti)
            else:
                ti.size, ti.mode = len(data), mode
                t.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def build_deb():
    files = tree()
    installed = sum(len(d) for _, _, d in files) // 1024 + 1
    control = f"""Package: {NAME}
Version: {VERSION}
Section: video
Priority: optional
Architecture: all
Depends: {DEB_DEPENDS}
Recommends: {DEB_RECOMMENDS}
Installed-Size: {installed}
Maintainer: {MAINT}
Homepage: {URL}
Description: {SUMMARY}
 {DESC}
""".encode()
    md5s = "".join(f"{hashlib.md5(d).hexdigest()}  {p}\n" for p, _, d in files).encode()
    post = ("#!/bin/sh\nset -e\n" + POSTINST + "exit 0\n").encode()
    ctrl = tar_xz([("./", 0, b"", True), ("./control", 0o644, control, False),
                   ("./md5sums", 0o644, md5s, False), ("./postinst", 0o755, post, False)])
    ent = [("./", 0, b"", True)] + [(f"./{d}/", 0, b"", True) for d in dirs_of(files)]
    ent += [(f"./{p}", m, d, False) for p, m, d in files]
    data = tar_xz(ent)
    DIST.mkdir(exist_ok=True)
    out = DIST / f"{NAME}_{VERSION}_all.deb"
    out.write_bytes(b"!<arch>\n" + ar_member("debian-binary", b"2.0\n")
                    + ar_member("control.tar.xz", ctrl) + ar_member("data.tar.xz", data))
    return out


# ------------------------------------------------------------------- .rpm
BIN, STR, I18N, ARR, I32, I16 = 7, 6, 9, 8, 4, 3


def cpio_newc(entries):
    """entries: [(name, mode, data)] -> newc cpio (uncompressed)"""
    out = b""
    for ino, (name, mode, data) in enumerate(entries, 1):
        nb = name.encode() + b"\0"
        out += (b"070701" + b"".join(f"{v:08x}".encode() for v in (
            ino, mode, 0, 0, 1, NOW, len(data), 0, 0, 0, 0, len(nb), 0)))
        out += nb + b"\0" * ((4 - (110 + len(nb)) % 4) % 4)
        out += data + b"\0" * ((4 - len(data) % 4) % 4)
    tr = b"TRAILER!!!\0"
    out += b"070701" + b"".join(f"{v:08x}".encode() for v in (0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(tr), 0))
    out += tr + b"\0" * ((4 - (110 + len(tr)) % 4) % 4)
    return out


def header(tags, region):
    """tags: [(tag, type, value)]; region: 63 (62 for the signature). RPM header structure."""
    store = b""
    ents = []
    for tag, typ, val in sorted(tags):
        if typ in (I32, I16):
            fmt = ">I" if typ == I32 else ">H"
            align = 4 if typ == I32 else 2
            store += b"\0" * ((align - len(store) % align) % align)
            off, cnt = len(store), len(val)
            store += b"".join(struct.pack(fmt, v) for v in val)
        elif typ == BIN:
            off, cnt = len(store), len(val)
            store += val
        elif typ in (STR, I18N):
            off, cnt = len(store), 1
            store += val.encode() + b"\0"
        else:  # ARR
            off, cnt = len(store), len(val)
            store += b"".join(v.encode() + b"\0" for v in val)
        ents.append((tag, typ if typ != I18N else 9, off, cnt))
    # region trailer: a 16-byte entry at the end
    trailer_off = len(store)
    store += struct.pack(">IIiI", region, BIN, -(len(ents) + 1) * 16, 16)
    ents.insert(0, (region, BIN, trailer_off, 16))
    body = b"".join(struct.pack(">IIiI", t, ty, o, c) for t, ty, o, c in ents)
    return b"\x8e\xad\xe8\x01\0\0\0\0" + struct.pack(">II", len(ents), len(store)) + body + store


def build_rpm():
    files = tree()
    dirs = dirs_of(files)
    entries = [(f"./{d}", 0o40755, b"") for d in dirs] + [(f"./{p}", 0o100000 | m, d) for p, m, d in files]
    payload = gzip.compress(cpio_newc(entries), 9, mtime=0)

    # file metadata: directories + files (sorted by path, rpm layout)
    allf = sorted([("/" + d, 0o40755, b"") for d in dirs] + [("/" + p, 0o100000 | m, dd) for p, m, dd in files])
    dirnames, dirindex, base = [], [], []
    for path, _, _ in allf:
        d, b = path.rsplit("/", 1)
        d += "/"
        if d not in dirnames:
            dirnames.append(d)
        dirindex.append(dirnames.index(d))
        base.append(b)
    isdir = lambda m: m & 0o170000 == 0o40000
    n = len(allf)
    reqs = [(n, 0) for n in RPM_REQUIRES] + [("/bin/sh", 0x100 | 0x400),        # RPMSENSE_INTERP | SCRIPT_POST
            ("rpmlib(CompressedFileNames)", 0x1000000 | 0x2 | 0x8),
            ("rpmlib(PayloadFilesHavePrefix)", 0x1000000 | 0x2 | 0x8)]
    reqver = [""] * (len(RPM_REQUIRES) + 1) + ["3.0.4-1", "4.0-1"]
    main_tags = [
        (100, ARR, ["C"]),
        (1000, STR, NAME), (1001, STR, VERSION), (1002, STR, "1"),
        (1004, I18N, SUMMARY), (1005, I18N, DESC), (1006, I32, [NOW]), (1007, STR, "localhost"),
        (1009, I32, [sum(len(d) for _, _, d in files)]), (1014, STR, LICENSE), (1016, I18N, "Applications/System"),
        (1020, STR, URL), (1021, STR, "linux"), (1022, STR, "noarch"),
        (1028, I32, [len(d) for _, _, d in allf]),
        (1030, I16, [m for _, m, _ in allf]),
        (1033, I16, [0] * n),
        (1034, I32, [NOW] * n),
        (1035, ARR, ["" if isdir(m) else hashlib.sha256(d).hexdigest() for _, m, d in allf]),
        (1036, ARR, [""] * n),
        (1037, I32, [0] * n),
        (1039, ARR, ["root"] * n), (1040, ARR, ["root"] * n),
        (1048, I32, [f for _, f in reqs]), (1049, ARR, [r for r, _ in reqs]), (1050, ARR, reqver),
        (1095, I32, [1] * n), (1096, I32, list(range(1, n + 1))), (1097, ARR, [""] * n),
        (1116, I32, dirindex), (1117, ARR, base), (1118, ARR, dirnames),
        (1124, STR, "cpio"), (1125, STR, "gzip"), (1126, STR, "9"),
        (5011, I32, [8]),                                    # FILEDIGESTALGO = SHA256
        (1024, STR, POSTINST), (1086, ARR, ["/bin/sh"]),    # POSTIN script + interpreter (s[] tag)
        (5046, ARR, RPM_RECOMMENDS), (5047, ARR, [""] * len(RPM_RECOMMENDS)), (5048, I32, [0] * len(RPM_RECOMMENDS)),
    ]
    main_tags.append((1064, STR, "4.18.0"))
    main_hdr = header(main_tags, 63)
    sig_tags = [
        (273, STR, hashlib.sha256(main_hdr).hexdigest()),   # SHA256 of the header
        (1000, I32, [len(main_hdr) + len(payload)]),
        (1004, BIN, hashlib.md5(main_hdr + payload).digest()),
        (1007, I32, [sum(len(d) for _, _, d in files)]),
    ]
    sig = header(sig_tags, 62)
    sig += b"\0" * ((8 - len(sig) % 8) % 8)
    lead = b"\xed\xab\xee\xdb" + bytes([3, 0]) + struct.pack(">hh", 0, 1)
    lead += f"{NAME}-{VERSION}-1".encode().ljust(66, b"\0") + struct.pack(">hh", 1, 5) + b"\0" * 16
    DIST.mkdir(exist_ok=True)
    out = DIST / f"{NAME}-{VERSION}-1.noarch.rpm"
    out.write_bytes(lead + sig + main_hdr + payload)
    return out


# ----------------------------------------------------------------- AppDir
def build_appdir():
    import shutil
    app = DIST / "AppDir"
    if app.exists():
        shutil.rmtree(app)
    for path, mode, data in tree():
        t = app / path
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_bytes(data)
        t.chmod(mode)
    (app / f"{APP_ID}.desktop").write_bytes((ROOT / f"data/{APP_ID}.desktop").read_bytes())
    (app / f"{NAME}.svg").write_bytes((ROOT / f"data/{NAME}.svg").read_bytes())
    (app / ".DirIcon").symlink_to(f"{NAME}.svg")
    run = app / "AppRun"
    # uses the system python3 + PyGObject + GStreamer: they must match the host's PipeWire/Mutter anyway
    run.write_text('#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\n'
                   f'exec "$HERE/usr/bin/{NAME}" "$@"\n')
    run.chmod(0o755)
    return app


if __name__ == "__main__":
    want = sys.argv[1:] or ["deb", "rpm", "appdir"]
    for w, fn in (("deb", build_deb), ("rpm", build_rpm), ("appdir", build_appdir)):
        if w in want:
            print(fn())
