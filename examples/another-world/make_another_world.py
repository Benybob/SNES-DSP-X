"""Build Another World from your own copy of Out of This World (SNES, USA).

    python make_another_world.py "your rom.sfc"

writes the game with its own DSP-X program to build/dspx. That needs the rest of this
repository and Python 3.11. For the version that uses the shared DSP-5 program:

    python make_another_world.py "your rom.sfc" "DSP5 Another World.sfc"
    python make_another_world.py "your rom.sfc" "for Mesen.sfc" --mesen ../../build/dsp5.bin

No game data is stored here: another-world-dsp5.bps holds only new code and tables. Python 3 alone is enough.
"""
import hashlib, os, sys, zlib

BASE_SHA1 = "fa8382794b19f8b36753f33091ad3e8b3bda7018"   # 1,048,576 bytes, no copier header
OUT_SHA1 = "d301b1ae694ba8348841e4f9c54c6e73dbab9d57"

def bps(P, S):
    if zlib.crc32(P[:-4]) != int.from_bytes(P[-4:], "little"): raise SystemExit("the patch file is damaged")
    q = 4; o = bytearray(); so = to = 0
    def num():
        nonlocal q
        v = 0; s = 1
        while True:
            x = P[q]; q += 1; v += (x & 0x7F)*s
            if x & 0x80: return v
            s <<= 7; v += s
    num(); num(); m = num(); q += m
    while q < len(P)-12:
        v = num(); n = (v >> 2)+1; c = v & 3
        if c == 0: o += S[len(o):len(o)+n]
        elif c == 1: o += P[q:q+n]; q += n
        else:
            r = num(); r = -(r >> 1) if r & 1 else r >> 1
            if c == 2: so += r; o += S[so:so+n]; so += n
            else:
                to += r
                for _ in range(n): o.append(o[to]); to += 1
    return bytes(o)

if __name__ == "__main__":
    if len(sys.argv) not in (2, 3, 5) or len(sys.argv) == 5 and sys.argv[3] != "--mesen": raise SystemExit(__doc__)
    d = open(sys.argv[1], "rb").read()
    if len(d) % 1024 == 512: d = d[512:]          # copier header
    if hashlib.sha1(d).hexdigest() != BASE_SHA1: raise SystemExit("this is not the expected ROM (SHA-1 differs)")
    here = os.path.dirname(os.path.abspath(__file__))
    out = bps(open(os.path.join(here, "another-world-dsp5.bps"), "rb").read(), d)
    if hashlib.sha1(out).hexdigest() != OUT_SHA1: raise SystemExit("the result is wrong; nothing was written")
    if len(sys.argv) == 2:
        sys.path.insert(0, os.path.dirname(here))
        from to_dspx import convert
        convert(out, os.path.join(here, "aw.toml"), (0x56cc2, 0x56ccf)); raise SystemExit
    if len(sys.argv) == 5:
        chip = open(sys.argv[4], "rb").read()
        if len(chip) != 8192: raise SystemExit("dsp5.bin must be 8192 bytes; run build.py first")
        out += chip
    open(sys.argv[2], "wb").write(out); print("wrote", sys.argv[2], len(out), "bytes")
