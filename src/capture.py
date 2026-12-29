"""Virtual monitor (Mutter ScreenCast RecordVirtual, or KDE through the portal) -> PipeWire -> raw BGRx frames (the host JPEG-encodes them).

Wayland-native: no kernel module, no X11. Needs GNOME or KDE Plasma + PipeWire + GStreamer.
"""
import os, time

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gio, GLib, Gst

from touch import TouchMouse

Gst.init(None)
MUTTER = "org.gnome.Mutter.ScreenCast"


def _call(bus, path, iface, method, args, sig):
    return bus.call_sync(MUTTER, path, iface, method, GLib.Variant(sig, args) if args is not None else None,
                         None, Gio.DBusCallFlags.NONE, -1, None)


class MutterMonitor:
    """Creates a virtual monitor of w x h and calls on_frame(bgrx_bytes, w, h) per captured frame (stride w*4).
    flip: turn the picture 180° here. Use this instead of GNOME's own rotation, which leaves stale pieces of earlier
    frames in a rotated virtual monitor's stream (observed GNOME 51: ~19% of frames with a moving window)."""

    def __init__(self, width, height, fps, on_frame, flip=False):
        self.w, self.h, self.fps, self.on_frame, self.flip = width, height, fps, on_frame, flip
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.pipeline, self.session, self.node, self._last, self._sub = None, None, None, 0.0, None

    def start(self):
        (sess,) = _call(self.bus, "/org/gnome/Mutter/ScreenCast", MUTTER, "CreateSession",
                        ({},), "(a{sv})").unpack()
        self.session = sess
        (stream,) = _call(self.bus, sess, MUTTER + ".Session", "RecordVirtual",
                          ({"cursor-mode": GLib.Variant("u", 1)},), "(a{sv})").unpack()
        node = []
        self.bus.signal_subscribe(MUTTER, MUTTER + ".Stream", "PipeWireStreamAdded", stream, None,
                                  Gio.DBusSignalFlags.NONE, lambda *a: node.append(a[5].unpack()[0]))
        _call(self.bus, sess, MUTTER + ".Session", "Start", None, None)
        ctx = GLib.MainContext.default()
        while not node:  # shortcut: busy-wait on the default context, fine for a daemon start
            ctx.iteration(True)
        self.node = node[0]
        self._connect()
        # observed (GNOME 51): after any monitor reconfiguration (rotating, moving, re-applying the same layout) the
        # pipewiresrc gets no more frames, while a new consumer of the same node does; so reconnect on each change
        self._sub = self.bus.signal_subscribe("org.gnome.Mutter.DisplayConfig", "org.gnome.Mutter.DisplayConfig",
                                              "MonitorsChanged", "/org/gnome/Mutter/DisplayConfig", None,
                                              Gio.DBusSignalFlags.NONE, lambda *a: GLib.timeout_add(300, self._reconnect))

    def _connect(self):
        # observed (GNOME 51): Mutter gives the virtual monitor the refresh rate of the negotiated max-framerate (60 without it)
        self.pipeline = Gst.parse_launch(
            f"pipewiresrc path={self.node} ! video/x-raw,width={self.w},height={self.h},max-framerate={self.fps}/1 "
            f"! videoconvert ! video/x-raw,format=BGRx {'! videoflip method=rotate-180 ' if self.flip else ''}! appsink name=sink emit-signals=true sync=false max-buffers=1 drop=true")
        sink = self.pipeline.get_by_name("sink")
        sink.connect("new-sample", self._sample)
        self.pipeline.set_state(Gst.State.PLAYING)

    def _reconnect(self):
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
            self._connect()
        return False

    def _sample(self, sink):
        # every frame is handed on: Mutter only sends frames on damage, so dropping one here could leave the viewer on
        # a stale picture until the next change. The host paces each viewer to its own FPS and sends the newest frame.
        buf = sink.emit("pull-sample").get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if ok:
            self.on_frame(bytes(info.data), self.w, self.h)
            buf.unmap(info)
        return Gst.FlowReturn.OK

    def stop(self):
        if self._sub is not None:
            self.bus.signal_unsubscribe(self._sub)
            self._sub = None
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None
        if self.session:
            _call(self.bus, self.session, MUTTER + ".Session", "Stop", None, None)
            self.session = None

    def resize(self, width, height):
        """Recreate the monitor at the viewer's resolution, as Windows does. Main-loop only (GLib.idle_add)."""
        if (width, height) != (self.w, self.h):
            self.stop()
            self.w, self.h = width, height
            self.start()


class Frame:
    """A picture that stays in GStreamer memory: the H.264 encoder takes the buffer itself, only JPEG needs bytes."""

    def __init__(self, buffer, info=""):
        self.buffer, self.info, self._bytes = buffer, info, None

    def bytes(self):
        if self._bytes is None:
            ok, m = self.buffer.map(Gst.MapFlags.READ)
            if ok:
                self._bytes = bytes(m.data)
                self.buffer.unmap(m)
        return self._bytes or b""


class PortalMonitor:
    """Same interface as MutterMonitor, for KDE Plasma (Wayland), through the desktop's own screen-share portal: KDE
    asks the user for permission each time the server starts. The virtual monitor is created once, at the size KDE
    picks, and the picture is scaled to each viewer, so a viewer's own resolution never triggers a second question."""
    BUS, PATH = "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop"
    CAST, REMOTE = "org.freedesktop.portal.ScreenCast", "org.freedesktop.portal.RemoteDesktop"

    def __init__(self, width, height, fps, on_frame, flip=False, touch=False):
        """touch: also ask KDE for permission to move the mouse; self.touch is then a TouchMouse, or None if this
        Plasma cannot (needs 6.5: a virtual monitor and input in one session)."""
        self.want_touch, self.touch = touch, None
        self.w, self.h, self.fps, self.on_frame, self.flip = width, height, fps, on_frame, flip
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.pipeline = self.session = self.node = self._watch = self._last = None
        self._info = ""
        self._n, self._cancelled = 0, False

    def _request(self, method, sig, *args, iface=CAST, **opts):
        """Portal call, then wait for its Response signal (the main loop keeps running while the user decides)."""
        self._n += 1
        token, answer = f"spacedesk{os.getpid()}_{id(self)}_{self._n}", []
        path = f"{self.PATH}/request/{self.bus.get_unique_name()[1:].replace('.', '_')}/{token}"
        sub = self.bus.signal_subscribe(self.BUS, "org.freedesktop.portal.Request", "Response", path, None,
                                        Gio.DBusSignalFlags.NONE, lambda *a: answer.append(a[5].unpack()))
        try:
            opts["handle_token"] = GLib.Variant("s", token)
            self.bus.call_sync(self.BUS, self.PATH, iface, method, GLib.Variant(sig, (*args, opts)), None,
                               Gio.DBusCallFlags.NONE, -1, None)
            while not answer and not self._cancelled:
                GLib.MainContext.default().iteration(True)
        finally:
            self.bus.signal_unsubscribe(sub)
        if self._cancelled or answer[0][0] == 1:
            raise ValueError("screen sharing was not allowed")
        if answer[0][0] != 0:
            raise ValueError("the desktop could not share the virtual monitor")
        return answer[0][1]

    def start(self):
        self._cancelled = False
        types = self.bus.call_sync(self.BUS, self.PATH, "org.freedesktop.DBus.Properties", "Get",
                                   GLib.Variant("(ss)", (self.CAST, "AvailableSourceTypes")), None,
                                   Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
        # Plasma 6.6+ offers type 4 (virtual). Older ones only announce 1|2, but list "New Virtual Output" among the
        # monitors, so ask for a monitor there and let the user pick it.
        types = 4 if types & 4 else 1
        remote = self.want_touch and types == 4
        owner = self.REMOTE if remote else self.CAST
        try:
            self.session = self._request("CreateSession", "(a{sv})", iface=owner, session_handle_token=GLib.Variant(
                "s", f"spacedesk{os.getpid()}_{id(self)}"))["session_handle"]
            if remote:
                self._request("SelectDevices", "(oa{sv})", self.session, iface=owner, types=GLib.Variant("u", 2))  # pointer
            self._request("SelectSources", "(oa{sv})", self.session, types=GLib.Variant("u", types),
                          multiple=GLib.Variant("b", False), cursor_mode=GLib.Variant("u", 2))  # 2 embedded
            answer = self._request("Start", "(osa{sv})", self.session, "", iface=owner)
            self.node, props = answer["streams"][0]
            if remote and answer.get("devices", 0) & 2:
                self.touch = TouchMouse(self, *props.get("size", (1920, 1080)), self.flip)
        except (ValueError, KeyError, IndexError, GLib.Error):
            self.stop()
            raise
        self._connect()

    def _connect(self):
        ret, fds = self.bus.call_with_unix_fd_list_sync(
            self.BUS, self.PATH, self.CAST, "OpenPipeWireRemote", GLib.Variant("(oa{sv})", (self.session, {})), None,
            Gio.DBusCallFlags.NONE, -1, None, None)
        self.fd = fds.get(ret.unpack()[0])
        # Two branches: KWin's frames as they come (on damage only, at its own size), then the scaler. The last frame is
        # kept in between: a still screen sends no more, and a viewer with another size needs that picture again.
        self.pipeline = Gst.parse_launch(
            f"pipewiresrc fd={self.fd} path={self.node} ! video/x-raw ! videoconvert ! video/x-raw,format=BGRx "
            f"! appsink name=raw emit-signals=true sync=false async=false max-buffers=1 drop=true "
            f"appsrc name=in is-live=true do-timestamp=true format=time max-buffers=1 leaky-type=downstream "
            f"! videoscale add-borders=true n-threads=4 "
            f"! capsfilter name=size caps={self._caps()} "
            f"{'! videoflip method=rotate-180 ' if self.flip else ''}"
            f"! appsink name=sink emit-signals=true sync=false async=false max-buffers=1 drop=true")
        self._scaler = self.pipeline.get_by_name("in")
        self.pipeline.get_by_name("raw").connect("new-sample", self._raw)
        self.pipeline.get_by_name("sink").connect("new-sample", self._sample)
        self.pipeline.set_state(Gst.State.PLAYING)
        self._watch = GLib.timeout_add(1000, self._check)

    def _notify(self, method, sig, *args):
        session = self.session
        if session:  # no reply wanted: input must not wait for a round trip
            self.bus.call(self.BUS, self.PATH, self.REMOTE, method, GLib.Variant(f"(oa{{sv}}{sig})", (session, {}, *args)),
                          None, Gio.DBusCallFlags.NONE, -1, None, None)

    def move(self, x, y):
        self._notify("NotifyPointerMotionAbsolute", "udd", self.node, x, y)

    def button(self, code, pressed):
        self._notify("NotifyPointerButton", "iu", code, int(pressed))

    def scroll(self, dx, dy):
        """The content follows the fingers. KDE turns the vertical direction around, the horizontal one not."""
        self._notify("NotifyPointerAxis", "dd", -dx, dy)

    def _disconnect(self):
        if self._watch:
            GLib.source_remove(self._watch)
            self._watch = None
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None
            os.close(self.fd)

    def _check(self):
        """A layout change can break the stream: connect again. Fails, and stops trying, once sharing was ended."""
        if not self.pipeline.get_bus().pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS):
            return True
        self._watch = None
        self._disconnect()
        try:
            self._connect()
        except GLib.Error:
            pass
        return False

    def _caps(self):
        return f"video/x-raw,format=BGRx,width={self.w},height={self.h},pixel-aspect-ratio=1/1"

    def _raw(self, sink):
        sample = sink.emit("pull-sample")
        # a copy, so KWin gets its buffer back; no timestamps, the scaler branch sets its own
        src, t0 = sample.get_buffer(), time.monotonic()
        buf = src.copy_deep()
        kind = src.peek_memory(0).allocator
        self._info = f"{kind.mem_type if kind else '?'} copy {(time.monotonic() - t0) * 1000:.0f} ms"
        buf.pts = buf.dts = buf.duration = Gst.CLOCK_TIME_NONE
        self._last = Gst.Sample.new(buf, sample.get_caps(), None, None)
        self._scaler.emit("push-sample", self._last)
        return Gst.FlowReturn.OK

    def _sample(self, sink):
        sample = sink.emit("pull-sample")
        size = sample.get_caps().get_structure(0)  # the frame's own size: it may predate a resize
        self.on_frame(Frame(sample.get_buffer(), self._info), size.get_value("width"), size.get_value("height"))
        return Gst.FlowReturn.OK

    def resize(self, width, height):
        """Only the scaler changes; the monitor and its stream stay, so KDE does not ask again."""
        if (width, height) != (self.w, self.h):
            self.w, self.h = width, height
            if self.pipeline:
                self.pipeline.get_by_name("size").set_property("caps", Gst.Caps.from_string(self._caps()))
                if self._last:
                    self._scaler.emit("push-sample", self._last)

    def stop(self):
        self._cancelled = True
        if self.touch:
            self.touch.reset()
            self.touch = None
        self._disconnect()
        if self.session:
            session, self.session = self.session, None
            try:
                self.bus.call_sync(self.BUS, session, "org.freedesktop.portal.Session", "Close", None, None,
                                   Gio.DBusCallFlags.NONE, 3000, None)
            except GLib.Error:
                pass  # already closed from the KDE panel


def VirtualMonitor(*args, touch=False, **kw):
    """The monitor class for the running desktop."""
    kde = "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    return PortalMonitor(*args, touch=touch, **kw) if kde else MutterMonitor(*args, **kw)


def h264_encoder_name():
    """The first encoder that really works here: it must hand back every frame at once, or the picture would lag.
    x264 is about twice as fast as OpenH264. SPACEDESK_ENCODER=vah264enc tries Intel/AMD hardware (VA-API) instead."""
    names = ("nvh264enc", "x264enc", "vah264enc", "vah264lpenc", "openh264enc")
    forced = os.environ.get("SPACEDESK_ENCODER")
    for name in ([forced] if forced in names else []) + list(names):
        if not Gst.ElementFactory.find(name):
            continue
        enc = None
        try:
            enc = H264Encoder(name, 1280, 720, 30, 60)
            if all(enc.encode(bytes([40 * i]) * (1280 * 720 * 4)) for i in range(4)):
                return name
        except (GLib.Error, TypeError, AttributeError):
            pass
        finally:
            if enc:
                enc.close()
    return None


class H264Encoder:
    """BGRx frames in, one Annex-B access unit out per frame (SPS/PPS before every IDR), like Windows' Media
    Foundation encoder: Main profile, no B-frames, 1 reference, low latency, quality-driven (0x1400d3960, 0x1400d35d0,
    SLIMftTransformBase::PropertiesSet). One per viewer: each stream must start with an IDR."""

    def __init__(self, name, width, height, fps, quality):
        self.name, self.pixels_per_s = name, width * height * fps
        enc = (f"nvh264enc name=enc preset=p1 tune=ultra-low-latency zerolatency=true bframes=0 gop-size={fps * 10} "
               f"rc-mode=constqp repeat-sequence-header=true ! video/x-h264,profile=main"
               if name == "nvh264enc" else
               f"x264enc name=enc tune=zerolatency speed-preset=ultrafast bframes=0 ref=1 key-int-max={fps * 10} "
               # observed: the Android viewer shows only the first slice of a picture, so one thread = one slice
               f"threads=1 sliced-threads=false aud=false vbv-buf-capacity=200 ! video/x-h264,profile=constrained-baseline"
               if name == "x264enc" else
               f"{name} name=enc rate-control=cqp b-frames=0 ref-frames=1 target-usage=7 "
               f"key-int-max={min(fps * 10, 1024)} ! video/x-h264,profile=main"
               if name.startswith("vah264") else
               # shortcut: OpenH264 has no Main profile; constrained baseline decodes everywhere Main does
               f"openh264enc name=enc usage-type=screen complexity=low gop-size={fps * 10} rate-control=bitrate")
        self.pipeline = Gst.parse_launch(
            f"appsrc name=src is-live=true do-timestamp=true format=time "
            f"caps=video/x-raw,format=BGRx,width={width},height={height},framerate={fps}/1 "
            f"! videoconvert n-threads=4 ! {enc} ! h264parse config-interval=-1 "
            f"! video/x-h264,stream-format=byte-stream,alignment=au ! appsink name=sink sync=false")
        self.src, self.sink = self.pipeline.get_by_name("src"), self.pipeline.get_by_name("sink")
        self.enc = self.pipeline.get_by_name("enc")
        self.set_quality(quality)
        self.pipeline.set_state(Gst.State.PLAYING)

    def set_quality(self, quality):
        """Also while playing (adaptive quality). GUESS: 0..100 -> constant QP 40..15 for NVENC (Windows hands the
        value to CODECAPI_AVEncCommonQuality); OpenH264 gets a bitrate of 0.12 bit/pixel at quality 60."""
        quality = max(10, min(quality, 100))
        if self.name == "nvh264enc":
            qp = round(40 - quality / 4)
            self.enc.set_property("qp-const-i", qp)
            self.enc.set_property("qp-const-p", qp)
        elif self.name.startswith("vah264"):
            qp = round(40 - quality / 4)
            self.enc.set_property("qpi", qp)
            self.enc.set_property("qpp", qp)
        elif self.name == "x264enc":
            self.enc.set_property("bitrate", max(500, int(self.pixels_per_s * 0.12 * quality / 60 / 1000)))  # kbit/s
        else:
            self.enc.set_property("bitrate", int(self.pixels_per_s * 0.12 * quality / 60))

    def encode(self, frame):
        """Encoded access unit for this frame (SPS fixed for low decoder latency), or None if the encoder gave
        nothing within a second."""
        if isinstance(frame, Frame):
            buf = frame.buffer.copy()  # shares the pixels
            buf.pts = buf.dts = buf.duration = Gst.CLOCK_TIME_NONE
        else:
            buf = Gst.Buffer.new_wrapped(frame)
        self.src.emit("push-buffer", buf)
        sample = self.sink.emit("try-pull-sample", Gst.SECOND)
        if not sample:
            return None
        buf = sample.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        data = bytes(info.data) if ok else None
        if ok:
            buf.unmap(info)
        return fix_sps_in_au(plain_au(data)) if data else data

    def force_key(self):
        """The next frame is a complete picture (IDR with SPS/PPS)."""
        self.sink.send_event(Gst.Event.new_custom(Gst.EventType.CUSTOM_UPSTREAM, Gst.Structure.new_from_string(
            "GstForceKeyUnit, all-headers=(boolean)true, count=(uint)0")))

    def close(self):
        self.pipeline.set_state(Gst.State.NULL)


class _Bits:
    def __init__(self, data):
        self.d, self.p = data, 0

    def u(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | (self.d[self.p >> 3] >> (7 - (self.p & 7)) & 1)
            self.p += 1
        return v

    def ue(self):
        z = 0
        while self.u(1) == 0:
            z += 1
        return (1 << z) - 1 + self.u(z)

    def se(self):
        v = self.ue()
        return (v + 1) // 2 if v & 1 else -(v // 2)


def _unescape(nal):
    return nal.replace(b"\0\0\3", b"\0\0")  # shortcut: misses 00 00 03 00 00 03 overlaps, never in a short SPS


def _escape(rbsp):
    out, zeros = bytearray(), 0
    for b in rbsp:
        if zeros >= 2 and b <= 3:
            out.append(3); zeros = 0
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
    return bytes(out)


def fix_sps(nal):
    """SPS NAL (header byte included, escaped) with VUI bitstream_restriction: max_num_reorder_frames 0 and
    max_dec_frame_buffering = max_num_ref_frames, so a decoder shows each frame at once instead of filling its DPB
    first (Moonlight's SPS fixup for Android decoders does the same). Unchanged if it already has one or uses
    features this parser skips (scaling matrices, HRD)."""
    rb = _unescape(nal)
    b = _Bits(rb)
    b.u(8)
    profile = b.u(8); b.u(16); b.ue()
    if profile in (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135):
        if b.ue() == 3: b.u(1)
        b.ue(); b.ue(); b.u(1)
        if b.u(1): return nal                               # seq_scaling_matrix_present
    b.ue()
    poc = b.ue()
    if poc == 0: b.ue()
    elif poc == 1:
        b.u(1); b.se(); b.se()
        for _ in range(b.ue()): b.se()
    refs = b.ue(); b.u(1); b.ue(); b.ue()
    if not b.u(1): b.u(1)                                   # frame_mbs_only, else mb_adaptive
    b.u(1)
    if b.u(1): b.ue(); b.ue(); b.ue(); b.ue()               # cropping
    vui_at = b.p
    if b.u(1):
        if b.u(1) and b.u(8) == 255: b.u(32)                # aspect ratio
        if b.u(1): b.u(1)                                   # overscan
        if b.u(1):
            b.u(4)
            if b.u(1): b.u(24)                              # video signal / colour description
        if b.u(1): b.ue(); b.ue()                           # chroma location
        if b.u(1): b.u(65)                                  # timing info
        if b.u(1) or b.u(1): return nal                     # NAL/VCL HRD
        b.u(1)                                              # pic_struct_present
        if b.u(1): return nal                               # already has bitstream_restriction
        prefix = b.p - 1
        bits = [rb[i >> 3] >> (7 - (i & 7)) & 1 for i in range(prefix)]
    else:
        bits = [rb[i >> 3] >> (7 - (i & 7)) & 1 for i in range(vui_at)] + [1] + [0] * 8
    tail = [1, 1]                                           # bitstream_restriction_flag, mv over pic boundaries
    for v in (2, 1, 16, 16, 0, max(refs, 1)):               # bytes/pic, bits/mb, mv lengths, reorder 0, dec buffering
        n = (v + 1).bit_length()
        tail += [0] * (n - 1) + [int(c) for c in bin(v + 1)[2:]]
    bits += tail + [1]                                      # rbsp stop bit
    bits += [0] * (-len(bits) % 8)
    return _escape(bytes(int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)))


def fix_sps_in_au(au):
    """Annex-B access unit with every SPS passed through fix_sps, re-joined with 4-byte start codes (SPS only comes
    with IDR frames, so P frames return untouched after one scan)."""
    starts = _starts(au)
    if not any(au[j + 3] & 0x1F == 7 for j in starts):
        return au
    out = bytearray()
    for k, j in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(au)
        while k + 1 < len(starts) and au[end - 1] == 0:
            end -= 1  # leading zero of the next 4-byte start code (a NAL never ends in 00)
        nal = au[j + 3:end]
        out += b"\0\0\0\1" + (fix_sps(nal) if nal[0] & 0x1F == 7 else nal)
    return bytes(out)


def plain_au(au):
    """Only what the viewer needs: SPS, PPS and the picture. Encoders differ in extras (AUD, SEI)."""
    starts = _starts(au)
    if all(au[j + 3] & 0x1F in (1, 5, 7, 8) for j in starts):
        return au
    ends = starts[1:] + [len(au)]
    return b"".join(b"\0\0\0\1" + au[j + 3:e].rstrip(b"\0") for j, e in zip(starts, ends)
                    if au[j + 3] & 0x1F in (1, 5, 7, 8))


def _starts(au):
    """Offsets of every 00 00 01 start code in an Annex-B buffer."""
    out, i = [], au.find(b"\0\0\1")
    while i >= 0:
        out.append(i)
        i = au.find(b"\0\0\1", i + 3)
    return out
