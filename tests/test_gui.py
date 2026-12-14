"""Self-checks for the GUI's firewall/address helpers. Run: python3 tests/test_gui.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import spacedesk_gui as g

d = tempfile.mkdtemp()
conf, rules = os.path.join(d, "ufw.conf"), os.path.join(d, "user.rules")
open(conf, "w").write("ENABLED=yes\n")
open(rules, "w").write("-A ufw-user-input -p udp --dport 8125 -s 192.168.1.0/24 -j ACCEPT\n"
                       "-A ufw-user-input -p tcp --dport 282520 -j ACCEPT\n")
if g.shutil.which("ufw"):
    assert g.ufw_port_open(28252, rules, conf) is False      # 282520 must not match 28252
    open(rules, "a").write("-A ufw-user-input -p tcp --dport 28252 -s 192.168.1.0/24 -j ACCEPT\n")
    assert g.ufw_port_open(28252, rules, conf) is True
    open(conf, "w").write("ENABLED=no\n")
    assert g.ufw_port_open(28252, rules, conf) is None
assert g.lan_subnet("127.0.0.1") == "127.0.0.0/8"
assert g.lan_subnet("203.0.113.9") is None
print("ok")
