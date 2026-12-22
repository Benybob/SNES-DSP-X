"""Build Another World with DSP-X from your own copy of Out of This World (SNES, USA).

    python make_another_world.py "your rom.sfc"            the game
    python make_another_world.py "your rom.sfc" --bench    the benchmark

Both write to build/dspx: the ROM for the card, its chip program DSPXAW.BIN, and a ROM for
Mesen. That needs the rest of this repository and Python 3.11.

For the version of the game that uses the shared DSP-5 program, name the output. Python 3
alone is enough for that:

    python make_another_world.py "your rom.sfc" "DSP5 Another World.sfc"
    python make_another_world.py "your rom.sfc" "for Mesen.sfc" --mesen ../../build/dsp5.bin

No game data is stored here: the two .bps files hold only new code and tables.
"""
import hashlib, os, sys, zlib

BASE_SHA1 = "fa8382794b19f8b36753f33091ad3e8b3bda7018"   # 1,048,576 bytes, no copier header
DSP5_SHA1 = "d301b1ae694ba8348841e4f9c54c6e73dbab9d57"
GAME_SHA1 = "d103d060cf1b456d88ce8cdefa2c94caab2404f7"
BENCH_SHA1 = "686dbc89f6fdc89f88f8bad3d66ab735128149f4"
CHIP_SHA1 = "9c646d54b73837516a89a204fc2bfaeabdf3f4ac"   # DSPXAW.BIN, the program both were tested with
HERE = os.path.dirname(os.path.abspath(__file__))

def sha1(d): return hashlib.sha1(d).hexdigest()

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

def patched(name, rom, want):
    out = bps(open(os.path.join(HERE, name), "rb").read(), rom)
    if sha1(out) != want: raise SystemExit("the result is wrong; nothing was written")
    return out

def game(rom):
    """The DSP-5 version, moved over to its own chip program."""
    sys.path.insert(0, os.path.dirname(HERE))
    import to_dspx
    to_dspx.convert(patched("another-world-dsp5.bps", rom, DSP5_SHA1), os.path.join(HERE, "aw.toml"), (0x56CC2, 0x56CCF))
    out = to_dspx.ROOT / "build" / "dspx"
    if sha1((out / "DSPXAW.BIN").read_bytes()) != CHIP_SHA1:
        print("note: this chip program is not the one the game was tested with")
    elif sha1((out / "DSPXAW.sfc").read_bytes()) != GAME_SHA1:
        raise SystemExit("the game is not the one that was tested; do not use it")

def bench(rom):
    """The benchmark. It asks for exactly the chip program the game was tested with."""
    d = patched("another-world-benchmark.bps", rom, BENCH_SHA1)
    sys.path.insert(0, os.path.dirname(HERE))
    import to_dspx
    from pathlib import Path
    import dspx
    out = to_dspx.ROOT / "build" / "dspx"
    p = dspx.load_project(Path(HERE) / "aw.toml")
    if sha1(p.image) != CHIP_SHA1:
        raise SystemExit("the kit now makes another chip program than the benchmark expects; nothing was written")
    dspx.build(Path(HERE) / "aw.toml", out)
    name = "DSPX Another World Benchmark"
    (out / f"{name}.sfc").write_bytes(d)
    (out / f"{name} (Mesen).sfc").write_bytes(d + p.image)
    print("wrote", ", ".join(("DSPXAW.BIN", f"{name}.sfc", f"{name} (Mesen).sfc")), "to", out)

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) not in (1, 2, 4) or len(a) == 4 and a[2] != "--mesen": raise SystemExit(__doc__)
    d = open(a[0], "rb").read()
    if len(d) % 1024 == 512: d = d[512:]          # copier header
    if sha1(d) != BASE_SHA1: raise SystemExit("this is not the expected ROM (SHA-1 differs)")
    if len(a) == 1: game(d)
    elif a[1] == "--bench": bench(d)
    else:
        out = patched("another-world-dsp5.bps", d, DSP5_SHA1)
        if len(a) == 4:
            chip = open(a[3], "rb").read()
            if len(chip) != 8192: raise SystemExit("dsp5.bin must be 8192 bytes; run build.py first")
            out += chip
        open(a[1], "wb").write(out); print("wrote", a[1], len(out), "bytes")
