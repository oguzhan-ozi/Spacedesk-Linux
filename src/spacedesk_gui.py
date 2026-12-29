#!/usr/bin/env python3
"""Spacedesk Linux: GTK4/libadwaita front end for spacedesk_host. ON/OFF switch, display settings, viewer list,
log, tray icon and background mode. Mirrors the Windows tray/console (spacedeskServiceTray: "OFF / ON (idle) /
ON (connected)", Connections; spacedeskConsole: FPS, Quality)."""
import ipaddress, json, os, secrets, shutil, socket, subprocess, sys, threading, time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, GObject, Gtk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spacedesk_host import PORT, Host
import config, integration, usb_aoap
from i18n import LANGS, set_language, t
from tray import Tray

RESOLUTIONS = ["1280x720", "1920x1080", "2560x1440", "1024x768", "2048x1536", "2560x1600", "1280x800"]
FPS = ["15", "30", "60", "90", "120", "144"]
LOG_FILE = os.path.join(GLib.get_user_cache_dir(), "spacedesk-linux.log")


def lan_ip():
    """IP of the interface that holds the default route; connect() on UDP sends no packet."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
        try:
            u.connect(("192.0.2.1", 9))  # TEST-NET-1, never reached
            return u.getsockname()[0]
        except OSError:
            return None


def lan_subnet(ip):
    """CIDR of the interface that owns ip (e.g. 192.168.1.0/24), from `ip -j`."""
    out = subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, text=True).stdout
    for iface in json.loads(out or "[]"):
        for a in iface.get("addr_info", []):
            if a.get("local") == ip:
                return str(ipaddress.ip_interface(f"{ip}/{a['prefixlen']}").network)
    return None


def ufw_port_open(port, rules="/etc/ufw/user.rules", conf="/etc/ufw/ufw.conf"):
    """True/False if ufw is active and allows port; None if ufw is absent or disabled (nothing blocks).
    ufw keeps these files world-readable, so no root is needed to check."""
    try:
        if not shutil.which("ufw") or "ENABLED=yes" not in open(conf).read():
            return None
        return any(f"--dport {port} " in l and "ACCEPT" in l for l in open(rules))
    except OSError:
        return None


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=config.NAME, default_width=520, default_height=760)
        self.app, self.host, self.vm = app, None, None

        page = Adw.PreferencesPage()
        server = Adw.PreferencesGroup(title=t("server"), description=t("host_name", n=socket.gethostname()))
        self.switch = Adw.SwitchRow(title=t("server"), subtitle=t("off"))
        self.switch.connect("notify::active", self.on_toggle)
        server.add(self.switch)
        self.addr = Adw.ActionRow(title=t("address"), subtitle_selectable=True, css_classes=["property"])
        server.add(self.addr)
        self.fw = Adw.ActionRow(title=t("firewall"))
        self.fw_btn = Gtk.Button(label=t("open_port"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
        self.fw_btn.connect("clicked", self.open_firewall)
        self.fw.add_suffix(self.fw_btn)
        server.add(self.fw)
        page.add(server)

        self.settings = Adw.PreferencesGroup(title=t("display"), description=t("display_desc"))
        self.res = Adw.ComboRow(title=t("resolution"), model=Gtk.StringList.new(RESOLUTIONS))
        self.fps = Adw.ComboRow(title=t("max_fps"), subtitle=t("max_fps_sub"), model=Gtk.StringList.new(FPS), selected=2)
        self.quality = Adw.SpinRow.new_with_range(10, 100, 5)
        self.quality.set_title(t("jpeg_quality"))
        self.quality.set_value(80)
        self.port = Adw.SpinRow.new_with_range(1024, 65535, 1)
        self.port.set_title(t("port"))
        self.port.set_value(PORT)
        self.h264_on = Adw.SwitchRow(title="H.264", subtitle=t("h264_sub"), active=True)
        self.flip = Adw.SwitchRow(title=t("flip"), subtitle=t("flip_sub"))
        self.touch = Adw.SwitchRow(title=t("touch"), subtitle=t("touch_sub"), active=app.cfg["touch"])
        self.touch.connect("notify::active", lambda *_: app.set_option("touch", self.touch.get_active()))
        for r in (self.res, self.fps, self.quality, self.h264_on, self.flip, self.touch, self.port):
            self.settings.add(r)
        page.add(self.settings)

        # Windows: spacedeskConsole "Password Protection and Encryption" + "New password" (8 hex digits)
        self.security = Adw.PreferencesGroup(title=t("security"), description=t("security_desc"))
        self.pw_on = Adw.SwitchRow(title=t("pw_on"))
        self.pw = Adw.EntryRow(title=t("password"), text=self.new_password())
        self.pw_on.bind_property("active", self.pw, "sensitive", GObject.BindingFlags.SYNC_CREATE)
        new_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text=t("new_pw"),
                             valign=Gtk.Align.CENTER, css_classes=["flat"])
        new_btn.connect("clicked", lambda *_: self.pw.set_text(self.new_password()))
        self.pw.add_suffix(new_btn)
        self.security.add(self.pw_on)
        self.security.add(self.pw)
        page.add(self.security)

        # Windows: spacedeskConsole "USB cable (Android)" (registry AndroidUsbCableEnabled)
        self.usb = Adw.PreferencesGroup(title=t("usb"), description=t("usb_desc"))
        self.usb_on = Adw.SwitchRow(title=t("usb_on"), active=True)
        self.usb.add(self.usb_on)
        self.rule = Adw.ActionRow(title=t("rule"))
        self.rule_btn = Gtk.Button(label=t("install"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
        self.rule_btn.connect("clicked", self.install_rule)
        self.rule.add_suffix(self.rule_btn)
        self.usb.add(self.rule)
        page.add(self.usb)

        appg = Adw.PreferencesGroup(title=t("app"))
        codes = ["auto"] + list(LANGS)
        self.lang = Adw.ComboRow(title=t("language"), model=Gtk.StringList.new([t("auto_lang")] + list(LANGS.values())),
                                 selected=codes.index(app.cfg["language"]) if app.cfg["language"] in codes else 0)
        self.lang.connect("notify::selected", lambda *_: app.set_language(codes[self.lang.get_selected()]))
        self.bg = Adw.SwitchRow(title=t("run_bg"), active=app.cfg["run_in_background"])
        self.bg.connect("notify::active", lambda *_: app.set_option("run_in_background", self.bg.get_active()))
        self.auto = Adw.SwitchRow(title=t("autostart"), subtitle=t("autostart_sub"), active=config.autostart_enabled())
        self.auto.connect("notify::active", lambda *_: config.set_autostart(self.auto.get_active(),
                                                                           integration.launch_command()))
        for r in (self.lang, self.bg, self.auto):
            appg.add(r)
        page.add(appg)

        conns = Adw.PreferencesGroup(title=t("connections"))
        self.conn_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.conn_list.set_placeholder(Gtk.Label(label=t("no_viewers"), margin_top=12, margin_bottom=12,
                                                 css_classes=["dim-label"]))
        conns.add(self.conn_list)
        page.add(conns)

        logs = Adw.PreferencesGroup(title=t("log"))
        self.log_buf = Gtk.TextBuffer()
        view = Gtk.TextView(buffer=self.log_buf, editable=False, cursor_visible=False, monospace=True,
                            wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=6, bottom_margin=6, left_margin=6)
        logs.add(Gtk.ScrolledWindow(child=view, min_content_height=160, css_classes=["card"]))
        page.add(logs)

        tv = Adw.ToolbarView(content=page)
        bar = Adw.HeaderBar()
        about = Gtk.Button(icon_name="help-about-symbolic", tooltip_text=t("about"))
        about.connect("clicked", lambda *_: self.show_about())
        bar.pack_end(about)
        tv.add_top_bar(bar)
        self.toasts = Adw.ToastOverlay(child=tv)
        self.set_content(self.toasts)
        self.connect("close-request", self.on_close)
        self._shown = None
        self.refresh()
        self._timer = GLib.timeout_add_seconds(1, self.refresh)

    def show_about(self):
        info = dict(application_name=config.NAME, application_icon=config.ICON, version=config.__version__,
                    developer_name=config.AUTHOR, developers=[f"{config.AUTHOR} {config.AUTHOR_URL}"],
                    website=config.AUTHOR_URL, issue_url=config.REPO_URL + "/issues", comments=t("about_desc"),
                    copyright=f"© 2026 {config.AUTHOR}", license_type=Gtk.License.MIT_X11)
        if hasattr(Adw, "AboutDialog"):   # libadwaita >= 1.5
            Adw.AboutDialog(**info).present(self)
        else:
            Adw.AboutWindow(transient_for=self, **info).present()

    def on_close(self, *_):
        if self.app.cfg["run_in_background"] and not self.app.quitting:
            self.set_visible(False)  # the window (and the server it owns) lives on; the tray or app menu shows it
            self.app.notify_background()
            return True
        self.stop()
        GLib.source_remove(self._timer)
        return False

    def log(self, msg):
        """Thread-safe: Host calls this from its socket threads. Also kept in ~/.cache/spacedesk-linux.log."""
        line = time.strftime("%H:%M:%S ") + msg + "\n"
        with open(LOG_FILE, "a") as f:
            f.write(line)
        GLib.idle_add(lambda: self.log_buf.insert(self.log_buf.get_end_iter(), line))

    def on_toggle(self, *_):
        if self.switch.get_active():
            if not self.start():
                self.switch.set_active(False)
        else:
            self.stop()
        for w in (self.settings, self.usb_on, self.security):
            w.set_sensitive(not self.switch.get_active())
        self.refresh()
        self.app.server_changed()

    def start(self):
        w, h = map(int, RESOLUTIONS[self.res.get_selected()].split("x"))
        fps, port = int(FPS[self.fps.get_selected()]), int(self.port.get_value())
        password = self.pw.get_text().strip().upper() if self.pw_on.get_active() else None
        self.log(f"{config.NAME} {config.__version__}")
        try:
            enc = h264 = None
            if self.h264_on.get_active():
                try:
                    from capture import H264Encoder, h264_encoder_name  # imported late: GStreamer init is slow
                    enc = h264_encoder_name()
                except ImportError:
                    pass  # the monitor start below reports the missing GStreamer
                h264 = enc and (lambda w, h, f, q: H264Encoder(enc, w, h, f, q))
                self.log(t("l_encoder", e=enc or t("l_no_encoder")))
            self.host = Host(w, h, int(self.quality.get_value()), log=self.log, password=password,
                             on_resolution=lambda w, h: GLib.idle_add(self.resize, w, h), h264=h264, fps=fps)
        except ValueError:
            return self.fail(t("e_password"))
        try:
            self.host.start(port)
        except OSError as e:
            return self.fail(t("e_port", p=port, e=e.strerror))
        try:
            from capture import VirtualMonitor  # imported late: GStreamer init is slow and may be missing
            self.vm = VirtualMonitor(w, h, fps, self.host.on_frame, self.flip.get_active(),
                                     touch=self.touch.get_active())
            self.vm.start()
            vm = self.vm
            self.host.touch = lambda: getattr(vm, "touch", None)
            if self.touch.get_active():
                self.log(t("l_touch_on") if self.host.touch() else t("l_touch_no"))
        except (ImportError, ValueError, GLib.Error) as e:
            return self.fail(t("e_monitor", e=e))
        if self.usb_on.get_active():
            threading.Thread(target=usb_aoap.watch, args=(self.host, self.log), daemon=True).start()
        self.log(t("l_started", p=port, w=w, h=h, f=fps, s=t("l_pw", p=password) if password else t("l_nopw")))
        return True

    def resize(self, w, h):
        """A viewer asked for its own resolution: Windows creates the monitor at that size, so do we."""
        if not self.vm:
            return
        try:
            self.vm.resize(w, h)
            self.log(t("l_resized", w=w, h=h))
        except (ValueError, GLib.Error) as e:
            self.log(t("e_resize", e=getattr(e, "message", e)))

    @staticmethod
    def new_password():
        return secrets.token_hex(4).upper()  # 8 hex digits, same shape as Windows' generator

    def toast(self, msg):
        self.log(msg)
        self.toasts.add_toast(Adw.Toast(title=msg, timeout=6))

    def fail(self, msg):
        self.toast(msg)
        self.stop()
        return False

    def open_firewall(self, btn):
        port, net = int(self.port.get_value()), lan_subnet(lan_ip())
        if not net:
            return self.toast(t("e_no_lan"))
        # only the LAN subnet, not the internet; pkexec shows the system password dialog
        argv = ["pkexec", "ufw", "allow", "from", net, "to", "any", "port", str(port), "comment", "spacedesk"]
        self.log(t("l_running", c=" ".join(argv)))
        btn.set_sensitive(False)
        proc = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
        proc.communicate_utf8_async(None, None, self._firewall_done, (btn, port, net))

    def install_rule(self, btn):
        """udev rule so the user (not only root) may talk to the phone in accessory mode; pkexec asks the password."""
        sh = (f"printf '%s' '{usb_aoap.UDEV_RULE}' > {usb_aoap.RULE_PATH} && udevadm control --reload && "
              "udevadm trigger --subsystem-match=usb")
        btn.set_sensitive(False)
        proc = Gio.Subprocess.new(["pkexec", "sh", "-c", sh], Gio.SubprocessFlags.STDERR_MERGE | Gio.SubprocessFlags.STDOUT_PIPE)

        def done(p, res):
            p.communicate_utf8_finish(res)
            self.toast(t("t_rule_ok") if p.get_exit_status() == 0 else t("t_rule_fail"))
            btn.set_sensitive(True)
            self.refresh()
        proc.communicate_utf8_async(None, None, done)

    def _firewall_done(self, proc, res, data):
        btn, port, net = data
        _, out, _ = proc.communicate_utf8_finish(res)
        if out and out.strip():
            self.log(out.strip())
        code = proc.get_exit_status()
        self.toast(t("t_fw_ok", p=port, n=net) if code == 0 else
                   t("t_fw_denied") if code in (126, 127) else t("t_fw_err", c=code))
        btn.set_sensitive(True)
        self.refresh()

    def stop(self):
        if self.vm:
            try:
                self.vm.stop()
            except GLib.Error as e:  # Mutter session already gone
                self.log(t("l_monitor_stop", e=e.message))
        if self.host:
            self.host.stop()
            usb_aoap.release()  # here too, not only in the watcher: on quit its daemon thread may never get there
            self.log(t("l_stopped"))
        self.host = self.vm = None

    def refresh(self):
        ip = lan_ip()
        port = int(self.port.get_value())
        self.addr.set_subtitle(f"{ip}:{port}" if ip else t("no_network"))
        fw = ufw_port_open(port)
        self.fw.set_subtitle(t("fw_none") if fw is None else t("fw_open", p=port) if fw else t("fw_blocked", p=port))
        self.fw_btn.set_visible(fw is False)
        has_rule = os.path.exists(usb_aoap.RULE_PATH) or os.path.exists(usb_aoap.PACKAGED_RULE)
        self.rule.set_subtitle(t("rule_ok") if has_rule else t("rule_missing"))
        self.rule_btn.set_visible(not has_rule)
        clients = dict(self.host.clients) if self.host else {}
        self.switch.set_subtitle(t("off") if not self.host else t("on_conn") if clients else t("on_idle"))
        rows = sorted((f"{a[0]}:{a[1]}", t("streaming") if st["stream"] else t("connected")) for a, st in clients.items())
        if rows != self._shown:  # rebuild only on change, so the list does not flicker
            self._shown = rows
            self.conn_list.remove_all()
            for addr, state in rows:
                self.conn_list.append(Adw.ActionRow(title=addr, subtitle=state))
        return True


class App(Adw.Application):
    """One instance (a second launch shows the window). The window is hidden, not destroyed, in background mode,
    so the server it owns keeps running; the tray menu shows it, toggles the server or quits."""

    def __init__(self, background):
        super().__init__(application_id=config.APP_ID)
        self.cfg, self.background, self.win, self.tray = config.load(), background, None, None
        self.quitting, self.told, self.pending_lang = False, False, False
        set_language(self.cfg["language"])
        self.connect("activate", self.on_activate)

    def on_activate(self, *_):
        if self.win:
            return self.win.present()
        self.win = Window(self)
        self.tray = Tray(lambda: {"show": t("show"), "toggle": t("stop_server") if self.win.host else t("start_server"),
                                  "quit": t("quit"), "tooltip": t("on_conn") if self.win.host and self.win.host.clients
                                  else t("on_idle") if self.win.host else t("off")},
                         self.show_window, lambda: self.win.switch.set_active(not self.win.switch.get_active()),
                         self.quit_all)
        self.tray.start()
        if self.background:  # login autostart: no window, server on
            self.hold()      # no visible window yet: keep running
            self.win.switch.set_active(True)
        else:
            self.win.present()

    def show_window(self):
        self.win.present()

    def quit_all(self):
        self.quitting = True
        self.win.stop()
        if self.tray:
            self.tray.stop()
        self.quit()

    def notify_background(self):
        if self.told:
            return
        self.told = True
        n = Gio.Notification.new(t("bg_title"))
        n.set_body(t("bg_body"))
        self.send_notification("background", n)

    def server_changed(self):
        if self.tray:
            self.tray.refresh()
        if self.pending_lang and not self.win.host:
            self.pending_lang = False
            self.rebuild()

    def set_option(self, key, value):
        self.cfg[key] = value
        config.save(self.cfg)

    def set_language(self, code):
        self.set_option("language", code)
        set_language(code)
        if self.win.host:  # the window owns the running server: rebuild it once the server is off
            self.pending_lang = True
            self.win.toast(t("lang_restart"))
        else:
            GLib.idle_add(self.rebuild)

    def rebuild(self):
        """New window in the new language; the server is off, so nothing is lost."""
        old, self.win = self.win, Window(self)
        self.win.present()
        GLib.source_remove(old._timer)
        old.destroy()
        self.tray.refresh()


def main():
    open(LOG_FILE, "w").close()  # one session per file
    GLib.set_application_name(config.NAME)
    Gtk.Window.set_default_icon_name(config.ICON)
    try:
        integration.ensure_desktop_entry()  # dock name and icon when run from source or as an AppImage
    except OSError:
        pass
    return App("--background" in sys.argv[1:]).run(sys.argv[:1])


if __name__ == "__main__":
    sys.exit(main())
