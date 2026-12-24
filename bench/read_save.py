"""Read the benchmark results that the DSP-X games leave in their save files.

    python bench/read_save.py FILE.srm [more files] [--all]      --all: every stored run, not only the newest
"""
import struct, sys
from pathlib import Path

CMDS = {3: "SINCOS", 4: "ATAN2", 5: "DISTANCE", 6: "RECIPROCAL", 10: "DOT"}
MODES = ["safe, a byte at a time", "whole words", "whole words, no waiting", "the same, fast banks", "DMA"]


def runs(d):
    for at in range(0, 0x2000, 0x800):
        r = d[at:at + 0x800]
        if r[:8] != b"DSPXREC1":
            continue
        name = r[8:16].decode("ascii", "replace").strip()
        build, run, stage, used, done, total = struct.unpack("<6H", r[16:28])
        body = r[32:32 + min(used, 0x7E0)]
        entries, i = [], 0
        while i + 4 <= len(body):
            n = body[i + 2] | body[i + 3] << 8
            entries.append((body[i:i + 2].decode("latin1"), body[i + 4:i + 4 + n]))
            i += 4 + n
        yield dict(name=name, build=build, run=run, stage=stage, done=done == 0x600D, good=sum(body) & 0xFFFF == total, entries=entries)


def show(r):
    out = [f"{r['name']}  run {r['run']}, build {r['build']}: " + ("finished, checksum good" if r["done"] and r["good"] else
           "finished, CHECKSUM BAD" if r["done"] else f"STOPPED in step {r['stage']}")]
    lines_s = 15734.27
    for tag, d in r["entries"]:
        w = struct.unpack(f"<{len(d) // 2}H", d[:len(d) // 2 * 2])
        s = struct.unpack(f"<{len(d) // 2}h", d[:len(d) // 2 * 2])
        if tag == "SY":
            pal = d[2] >> 4 & 1
            lines_s = 15601.9 if pal else 15734.27
            out.append(f"  console: {'PAL' if pal else 'NTSC'}, CPU version {d[0] & 15}, PPU1 {d[1] & 15}, PPU2 {d[2] & 15}; header map ${d[4]:02X} type ${d[5]:02X} ROM ${d[6]:02X} RAM ${d[7]:02X}")
        elif tag == "PL":
            out.append("  status byte at $30:C000 %02X, $B0:C000 %02X, $60:4000 %02X, $E0:4000 %02X" % tuple(d))
        elif tag == "ID":
            if not any(w):
                out.append("  chip program: not found")
                continue
            out.append(f"  chip answers {w[0]:04X} {w[1]:04X}" + (f"; {w[5]} times in {1000 * w[4] / lines_s:.1f} ms, {w[2]} wrong, {w[3]} timeouts" if len(w) >= 6 else "  NOT OUR PROGRAM"))
        elif tag == "MT":
            out.append(f"  chip memory: {'good' if not w[12] else 'BAD ' + d.hex()}")
        elif tag == "CL":
            out.append(f"  chip speed: {3999960 * lines_s / max(w[0], 1) / 1e6:.3f} million steps a second ({w[0]} lines{'' if w[1] == 0x600D else ', WRONG ANSWER'})")
        elif tag == "VT":
            for i in range(0, len(w), 4):
                out.append(f"  {CMDS.get(w[i], hex(w[i])):10} {1e6 * w[i + 1] / lines_s / 1024:6.1f} microseconds each; wrong so far {w[i + 2]}")
        elif tag == "VB":
            out.append(f"  FIRST WRONG ANSWER: command {w[0]:02X}, table address {w[1]:04X}, {w[2]} left, got {w[3]:04X}, expected {w[4]:04X}")
        elif tag == "PM":
            for i in range(10):
                t, e = w[2 * i:2 * i + 2]
                speed = f"{32 * lines_s / t:6.0f} KB/s" if t and not e else ("words lost" if e == 1 else "words lost, chip needs a restart" if e == 2 else "not run")
                out.append(f"  {'write' if i < 5 else 'read '} {MODES[i % 5]:26} {speed}")
        elif tag == "SR":
            where = ["$%02X:%04X" % (0x70 + i // 2, 0x8000 * (i & 1)) for i in range(16) if w[0] >> i & 1]
            out.append(f"  save RAM: {w[1]} KB good, in 32 KB pieces at {', '.join(where) or 'none'}")
        elif tag == "SK":
            out.append(f"  long run: {w[0] * 320} commands, {w[1]} wrong, {w[2]} timeouts")
        elif tag == "TO":
            out.append(f"  chip timeouts in all: {w[0]}")
        elif tag == "RS":       # one measured scene, 8 words
            how = {0: "chip", 1: "CPU only"}.get(w[0] >> 8, f"mode {w[0] >> 8}")
            hz = 50.007 if lines_s < 15700 else 60.0985
            fps = w[1] * hz / w[2] if w[2] else 0
            out.append(f"  scene {w[0] & 255:2} {how:9} {fps:5.1f} fps, slowest second {w[3] / 10:.1f}, longest frame {1000 * w[4] / lines_s:.0f} ms, "
                       f"{w[5]} chip calls a frame, SNES waits {100 * w[6] * w[1] / max(1, w[2] * (312 if hz < 55 else 262)):.1f}% of the time" + (f", SNES load {w[7]}%" if r["name"] == "WOLF" else f", extra {w[7]}" if w[7] else ""))
        elif tag == "CK":       # picture check
            out.append(f"  picture check: {'SAME as in the emulator' if w[0] == w[1] else f'DIFFERENT, expected {w[0]:04X}, got {w[1]:04X}'}")
        elif tag == "PC":       # Wolfenstein: pictures compared one by one
            out.append(f"  picture check: {w[1]} of {w[0]} frames the same as in the emulator" + ("" if w[1] == w[0] else "  WRONG ANSWERS FROM THE CHIP"))
        elif tag == "CP" and r["name"].startswith("DOOM"):
            out.append(f"  picture check, {'faster port' if w[2] == 2 else 'normal port'}: {w[1]} of {w[0]} the same as on the PC" + ("" if w[1] == w[0] else "  WRONG"))
        elif tag == "CP":       # Another World: only there when something differs
            out.append(f"  PICTURES DIFFER in scene {w[0] & 255} mode {w[0] >> 8}, first at frame {8 * w[1]}; found " + " ".join(f"{v:04X}" for v in w[2:]))
        elif tag == "AW":
            out.append(f"      the SNES had to wait {w[1]} times a frame; scanlines a frame: {w[2]} upload, {w[3]} copy and clear, {w[4]} waiting to show it")
        elif tag == "ST":
            out.append(f"  THE CHIP STOPPED in step {w[0]}, frame {w[1]}")
        elif tag == "LO":
            out.append(f"  THE CHIP STOPPED in step {w[0]}, place {w[1]}; " + ("it never answered again" if w[2] == 0xFFFF else f"it answered again after {w[2]} attempts"))
        elif tag == "DR":
            out.append(f"  place {w[0]}: {w[1]} scanlines a frame, chip not ready {100 * w[2] / max(w[1], 1):.1f}%, asked {w[3]} times, {w[4]} pieces")
        elif tag == "SM":
            out.append(f"  rough samples: {w[0]}, in a wait loop {', '.join(map(str, w[1:]))}")
        elif tag == "CC":
            out.append(f"  FIRST WRONG PICTURE: mode {w[0] >> 8}, place {w[0] & 255}, column sums {d[2:].hex()}")
        elif tag == "PH":
            if "--all" in sys.argv:
                out.append("  picture numbers: " + " ".join(f"{v:04X}" for v in w))
        elif tag == "FS":       # frames in each second
            out.append("  frames in each second: " + " ".join(map(str, d.rstrip(b"\0"))))
        elif tag == "WX":       # Wolfenstein only
            if not w[0] and w[5] != 0xFFFF: out.append(f"  SNES waits for the chip {w[5] / 10:.1f}% and {w[6] / 10:.1f}% of the time")
            if w[0]:
                out.append(f"  one ATAN2 call: {1e6 * w[0] / lines_s / 256:.0f} microseconds; chip busy {w[3] / 10:.1f}% and {w[4] / 10:.1f}%, SNES waits {w[5] / 10:.1f}% and {w[6] / 10:.1f}% (demo 1, 2)")
            out.append(f"  work RAM in use {w[1]} KB, deepest stack {w[2]} bytes")
        elif tag == "W2":       # Wolfenstein V2
            out.append("  chip port: " + {0: "not used", 2: "careful", 3: "quick"}.get(w[0] & 255, "?") + ", view test: " + {0: "not run", 1: "passed", 2: "quick port not to be used"}.get(w[1], "?") +
                       (f", the test crashed {w[2]} times" if 0 < w[2] < 1000 and w[1] else "") + (", CPU revision 1: no DMA columns" if w[3] else ""))
        elif tag == "TX":
            out.append("  " + d.decode("latin1").rstrip("\0 "))
        else:
            out.append(f"  {tag}: " + " ".join(f"{v:04X}" for v in w))
    return "\n".join(out)


if __name__ == "__main__":
    files = [a for a in sys.argv[1:] if a != "--all"]
    for f in files or sys.exit(__doc__):
        got = sorted(runs(Path(f).read_bytes()), key=lambda r: r["run"])
        print(f"== {Path(f).name}")
        if not got:
            print("  no DSP-X results in this file")
        for r in got if "--all" in sys.argv else got[-1:]:
            print(show(r))
