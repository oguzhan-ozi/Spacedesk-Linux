"""SPS low-latency fixup: adds bitstream_restriction (reorder 0, DPB = ref frames), keeps everything else."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import capture as cap

def fields(nal):
    """(max_num_ref_frames, bitstream_restriction tail values) of a Main-profile SPS like NVENC writes."""
    b = cap._Bits(cap._unescape(nal)); b.u(32); b.ue(); b.ue(); b.ue()
    refs = b.ue(); b.u(1); b.ue(); b.ue(); b.u(2)                  # gaps, size, frame_mbs_only, direct_8x8
    if b.u(1): [b.ue() for _ in range(4)]
    assert b.u(1)                                                    # VUI
    if b.u(1) and b.u(8) == 255: b.u(32)
    if b.u(1): b.u(1)
    if b.u(1):
        b.u(4)
        if b.u(1): b.u(24)
    if b.u(1): b.ue(); b.ue()
    if b.u(1): b.u(65)
    assert b.u(3) == 0                                               # no HRD, no pic_struct
    if not b.u(1): return refs, None
    b.u(1); tail = [b.ue() for _ in range(6)]
    assert b.u(1) == 1                                               # rbsp stop bit right after
    return refs, tail

nvenc = bytes.fromhex("674d40329590024c089e797016a020202800001f400007530420")  # NVENC 2340x1080 Main, no restriction
assert fields(nvenc) == (3, None)
fixed = cap.fix_sps(nvenc)
assert fields(fixed) == (3, [2, 1, 16, 16, 0, 3]), fields(fixed)
assert fixed[:12] == nvenc[:12] and cap.fix_sps(fixed) == fixed      # prefix kept; idempotent

au = b"\0\0\0\1\x09\x10" + b"\0\0\0\1" + nvenc + b"\0\0\0\1\x68\xee\x3c\x80" + b"\0\0\1\x65\x88\x84"
out = cap.fix_sps_in_au(au)
assert out == b"\0\0\0\1\x09\x10\0\0\0\1" + fixed + b"\0\0\0\1\x68\xee\x3c\x80\0\0\0\1\x65\x88\x84", out
p = b"\0\0\0\1\x41\x9a\x00\x00\x03\x01"
assert cap.fix_sps_in_au(p) is p                                     # P frames pass through untouched
assert cap._escape(b"\0\0\1\0\0\0") == b"\0\0\3\1\0\0\3\0" and cap._unescape(b"\0\0\3\1") == b"\0\0\1"
print("ok")
