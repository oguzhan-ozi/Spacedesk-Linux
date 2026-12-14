"""Tray icon (StatusNotifierItem + dbusmenu) over Gio, no extra dependency. Adapted from WoMic-Linux (MIT).

GNOME needs the "AppIndicator and KStatusNotifierItem Support" extension; KDE, XFCE, waybar etc. have it built in.
"""
import os
from pathlib import Path

from gi.repository import Gio, GLib

SNI_XML = """<node><interface name="org.kde.StatusNotifierItem">
 <property name="Category" type="s" access="read"/><property name="Id" type="s" access="read"/>
 <property name="Title" type="s" access="read"/><property name="Status" type="s" access="read"/>
 <property name="WindowId" type="u" access="read"/><property name="IconName" type="s" access="read"/>
 <property name="IconPixmap" type="a(iiay)" access="read"/>
 <property name="OverlayIconName" type="s" access="read"/><property name="OverlayIconPixmap" type="a(iiay)" access="read"/>
 <property name="AttentionIconName" type="s" access="read"/><property name="AttentionIconPixmap" type="a(iiay)" access="read"/>
 <property name="AttentionMovieName" type="s" access="read"/>
 <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
 <property name="ItemIsMenu" type="b" access="read"/><property name="Menu" type="o" access="read"/>
 <method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
 <signal name="NewTitle"/><signal name="NewIcon"/><signal name="NewToolTip"/>
 <signal name="NewStatus"><arg type="s"/></signal>
</interface></node>"""

MENU_XML = """<node><interface name="com.canonical.dbusmenu">
 <property name="Version" type="u" access="read"/><property name="TextDirection" type="s" access="read"/>
 <property name="Status" type="s" access="read"/><property name="IconThemePath" type="as" access="read"/>
 <method name="GetLayout"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/>
  <arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/></method>
 <method name="GetGroupProperties"><arg type="ai" direction="in"/><arg type="as" direction="in"/>
  <arg type="a(ia{sv})" direction="out"/></method>
 <method name="GetProperty"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method>
 <method name="Event"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/><arg type="u" direction="in"/></method>
 <method name="EventGroup"><arg type="a(isvu)" direction="in"/><arg type="ai" direction="out"/></method>
 <method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method>
 <method name="AboutToShowGroup"><arg type="ai" direction="in"/><arg type="ai" direction="out"/><arg type="ai" direction="out"/></method>
 <signal name="ItemsPropertiesUpdated"><arg type="a(ia{sv})"/><arg type="a(ias)"/></signal>
 <signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal>
 <signal name="ItemActivationRequested"><arg type="i"/><arg type="u"/></signal>
</interface></node>"""

SNI_PATH, MENU_PATH = "/StatusNotifierItem", "/MenuBar"
WATCHER = "org.kde.StatusNotifierWatcher"


def _find_icon():
    """The SVG icon: next to the sources (src/../data), in an install prefix, or system-wide."""
    here = Path(__file__).resolve().parent
    for p in (here.parent / "data/spacedesk-linux.svg",
              here.parent.parent / "share/icons/hicolor/scalable/apps/spacedesk-linux.svg",  # <prefix>/lib/spacedesk-linux
              Path("/usr/share/icons/hicolor/scalable/apps/spacedesk-linux.svg")):
        if p.exists():
            return p
    return None


def _pixmaps():
    """ARGB32 (a,r,g,b) pixel arrays from the SVG: [(w, h, bytes)]."""
    icon = _find_icon()
    if not icon:
        return []
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        out = []
        for size in (22, 32, 48, 64):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size(str(icon), size, size)
            px, rs, n = pb.get_pixels(), pb.get_rowstride(), pb.get_n_channels()
            w, h = pb.get_width(), pb.get_height()
            buf = bytearray()
            for y in range(h):
                row = px[y * rs:y * rs + w * n]
                for x in range(w):
                    r, g, b = row[x * n:x * n + 3]
                    a = row[x * n + 3] if n == 4 else 255
                    buf += bytes((a, r, g, b))
            out.append((w, h, bytes(buf)))
        return out
    except Exception:
        return []


class Tray:
    """labels() -> dict(show, toggle, quit, tooltip); on_show/on_toggle/on_quit: callbacks."""

    def __init__(self, labels, on_show, on_toggle, on_quit):
        self.labels, self.on_show, self.on_toggle, self.on_quit = labels, on_show, on_toggle, on_quit
        self.conn = None
        self.rev = 1
        self.registered = False
        self.pix = _pixmaps()
        self.name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"

    def start(self):
        try:
            self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            sni = Gio.DBusNodeInfo.new_for_xml(SNI_XML).interfaces[0]
            menu = Gio.DBusNodeInfo.new_for_xml(MENU_XML).interfaces[0]
            self.conn.register_object(SNI_PATH, sni, self._sni_call, self._sni_get, None)
            self.conn.register_object(MENU_PATH, menu, self._menu_call, self._menu_get, None)
            Gio.bus_own_name_on_connection(self.conn, self.name, Gio.BusNameOwnerFlags.NONE, None, None)
            # register again whenever the watcher (GNOME extension / panel) appears or restarts
            Gio.bus_watch_name_on_connection(self.conn, WATCHER, Gio.BusNameWatcherFlags.NONE,
                                             lambda *_: self._register(), lambda *_: None)
        except Exception as e:  # no tray: the app still works
            print("tray:", e)
            self.conn = None

    def _register(self):
        self.conn.call(WATCHER, "/StatusNotifierWatcher", WATCHER, "RegisterStatusNotifierItem",
                       GLib.Variant("(s)", (self.name,)), None, Gio.DBusCallFlags.NONE, -1, None,
                       self._registered)

    def _registered(self, conn, res):
        try:
            conn.call_finish(res)
            self.registered = True
        except Exception as e:
            print("tray register:", e)

    def stop(self):
        if self.conn:
            try:
                self.conn.close_sync(None)
            except Exception:
                pass
            self.conn = None

    def refresh(self):
        """Labels or state changed: refresh the menu and the tooltip."""
        if not self.conn:
            return
        self.rev += 1
        self.conn.emit_signal(None, MENU_PATH, "com.canonical.dbusmenu", "LayoutUpdated",
                              GLib.Variant("(ui)", (self.rev, 0)))
        self.conn.emit_signal(None, SNI_PATH, "org.kde.StatusNotifierItem", "NewToolTip", None)

    # --- StatusNotifierItem
    def _pixmap_variant(self):
        return GLib.Variant("a(iiay)", [(w, h, b) for w, h, b in self.pix])

    def _sni_get(self, conn, sender, path, iface, prop):
        L = self.labels()
        v = GLib.Variant
        table = {
            "Category": v("s", "ApplicationStatus"), "Id": v("s", "spacedesk-linux"),
            "Title": v("s", "Spacedesk Linux"), "Status": v("s", "Active"), "WindowId": v("u", 0),
            "IconName": v("s", ""), "IconPixmap": self._pixmap_variant(),
            "OverlayIconName": v("s", ""), "OverlayIconPixmap": v("a(iiay)", []),
            "AttentionIconName": v("s", ""), "AttentionIconPixmap": v("a(iiay)", []),
            "AttentionMovieName": v("s", ""),
            "ToolTip": v("(sa(iiay)ss)", ("", [], "Spacedesk Linux", L["tooltip"])),
            "ItemIsMenu": v("b", False), "Menu": v("o", MENU_PATH),
        }
        return table.get(prop)

    def _sni_call(self, conn, sender, path, iface, method, params, inv):
        if method in ("Activate", "SecondaryActivate"):
            GLib.idle_add(self.on_show)
        inv.return_value(None)

    # --- dbusmenu
    def _items(self):
        L = self.labels()
        s = lambda x: GLib.Variant("s", x)
        return [(1, {"label": s(L["show"])}), (2, {"label": s(L["toggle"])}),
                (3, {"type": s("separator")}), (4, {"label": s(L["quit"])})]

    def _menu_get(self, conn, sender, path, iface, prop):
        return {"Version": GLib.Variant("u", 3), "TextDirection": GLib.Variant("s", "ltr"),
                "Status": GLib.Variant("s", "normal"),
                "IconThemePath": GLib.Variant("as", [])}.get(prop)

    def _menu_call(self, conn, sender, path, iface, method, params, inv):
        V = GLib.Variant
        acts = {1: self.on_show, 2: self.on_toggle, 4: self.on_quit}
        if method == "GetLayout":
            kids = [V("(ia{sv}av)", (i, p, [])) for i, p in self._items()]
            root = (0, {"children-display": V("s", "submenu")}, kids)
            inv.return_value(V("(u(ia{sv}av))", (self.rev, root)))
        elif method == "GetGroupProperties":
            ids = params.unpack()[0]
            inv.return_value(V("(a(ia{sv}))", ([(i, p) for i, p in self._items()
                                               if not ids or i in ids],)))
        elif method == "GetProperty":
            i, name = params.unpack()
            props = dict(self._items()).get(i, {})
            inv.return_value(V("(v)", (props.get(name, V("s", "")),)))
        elif method == "Event":
            i, ev = params.unpack()[:2]
            if ev == "clicked" and i in acts:
                GLib.idle_add(acts[i])
            inv.return_value(None)
        elif method == "EventGroup":
            for i, ev, _d, _t in params.unpack()[0]:
                if ev == "clicked" and i in acts:
                    GLib.idle_add(acts[i])
            inv.return_value(V("(ai)", ([],)))
        elif method == "AboutToShow":
            inv.return_value(V("(b)", (False,)))
        elif method == "AboutToShowGroup":
            inv.return_value(V("(aiai)", ([], [])))
        else:
            inv.return_error_literal(Gio.dbus_error_quark(), 0, "unknown method")
