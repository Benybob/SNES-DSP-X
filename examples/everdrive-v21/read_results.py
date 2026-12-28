"""Read the save file written by the Super EverDrive v2.1 test.

    python read_results.py FILE.srm [--all]
"""
import struct
import sys
from pathlib import Path

PORTS = ["30:C000", "B0:C000", "60:4000", "E0:4000", "00:7000", "80:7000"]
FIELDS = [
    "cpu", "ppu1", "ppu2", "pal",
    "prev_good", "prev_bad", "prev_run",
    "rom_slow", "rom_fast", "sram", "wram",
    "t_slow", "t_fast", "t_math", "t_dma",
    "sum_slow", "sum_fast", "math_err", "dma_err",
    "rom_id", "sram_mirror",
]
for _i in range(len(PORTS)):
    FIELDS += [f"p{_i}_status", f"p{_i}_data", f"p{_i}_high", f"p{_i}_changes"]
for _i in (0, 2):
    FIELDS += [f"f{_i}_result", f"f{_i}_polls", f"f{_i}_id0", f"f{_i}_id1"]

STEPS = {
    0: "starting", 1: "console", 2: "ROM", 3: "save RAM", 4: "work RAM",
    5: "DSP addresses", 6: "CPU fallback", 7: "CPU and DMA speed", 8: "saving", 9: "finished",
}
FALLBACK = {
    0: "timed out before sending; CPU fallback",
    1: "another answer; CPU fallback",
    2: "DSP-X signature found",
    3: "sent identification but received no complete answer; CPU fallback",
}


def read(data: bytes) -> list[dict]:
    out = []
    for at in range(0, min(len(data), 0x2000), 0x800):
        r = data[at:at + 0x800]
        if len(r) < 32 or r[:8] != b"DSPXREC1" or r[8:16] != b"EDV21   ":
            continue
        build, run, stage, used, done, total = struct.unpack_from("<6H", r, 16)
        body = r[32:32 + used]
        good = used <= 0x7E0 and len(body) == used and sum(body) & 0xFFFF == total
        entries = {}
        i = 0
        while i + 4 <= len(body):
            n = int.from_bytes(body[i + 2:i + 4], "little")
            entries[body[i:i + 2]] = body[i + 4:i + 4 + n]
            i += 4 + n
        values = {}
        raw = entries.get(b"V2", b"")
        if len(raw) == 2 * len(FIELDS):
            values = dict(zip(FIELDS, struct.unpack(f"<{len(FIELDS)}H", raw)))
        text = entries.get(b"TX", b"").decode("ascii", "replace")
        screen = [text[i:i + 32].rstrip() for i in range(0, len(text), 32)]
        out.append(dict(build=build, run=run, stage=stage, done=done == 0x600D, good=good,
                        values=values, screen=screen, system=entries.get(b"SY", b"")))
    return sorted(out, key=lambda r: r["run"])


def show(r: dict) -> str:
    if not r["done"]:
        return f"Run {r['run']}: stopped during {STEPS.get(r['stage'], r['stage'])}"
    if not r["good"] or not r["values"]:
        return f"Run {r['run']}: damaged save"
    v = r["values"]
    lines_s = 15601.9 if v["pal"] else 15734.27

    def check(n: int) -> str:
        return "OK" if n == 0 else f"BAD ({n} errors)"

    out = [
        f"Run {r['run']}, build {r['build']}: finished, checksum good",
        f"Console: {'PAL' if v['pal'] else 'NTSC'}, CPU version {v['cpu']}, PPU1 {v['ppu1']}, PPU2 {v['ppu2']}",
    ]
    sy = r["system"]
    if len(sy) >= 8:
        out.append(f"ROM header: map ${sy[4]:02X}, type ${sy[5]:02X}, ROM size ${sy[6]:02X}, save RAM ${sy[7]:02X}; checksum ${v['rom_id']:04X}")
    if v["prev_good"] or v["prev_bad"]:
        out.append(f"Previous saves: {v['prev_good']} intact, {v['prev_bad']} damaged or unfinished; latest intact run {v['prev_run']}")
    else:
        out.append("Previous saves: none found (expected on the first run)")
    out += [
        f"ROM data, slow banks: {check(v['rom_slow'])}",
        f"ROM data, fast banks: {check(v['rom_fast'])}",
        "Save RAM: not found" if v["sram"] == 0xFFFF else f"Save RAM, 8 KB: {check(v['sram'])}",
        f"Save RAM mirror at $F0:0000: {check(v['sram_mirror'])}",
        f"Work RAM: {check(v['wram'])}",
        "DSP addresses (status, data, samples with bit 7 set out of 256, samples different from the first):",
    ]
    for i, name in enumerate(PORTS):
        out.append(f"  ${name}: ${v[f'p{i}_status']:02X}, ${v[f'p{i}_data']:02X}, {v[f'p{i}_high']}, {v[f'p{i}_changes']}")
    for i in (0, 2):
        result = v[f"f{i}_result"]
        line = f"Fallback ${PORTS[i]}: {FALLBACK.get(result, result)}; {v[f'f{i}_polls']} scanlines"
        if result in (1, 2, 3):
            line += f"; answer ${v[f'f{i}_id0']:04X} ${v[f'f{i}_id1']:04X}"
        out.append(line)
    out.append("CPU baseline:")
    for name, key in (("ROM reads, slow banks", "t_slow"), ("ROM reads, fast banks", "t_fast"),
                      ("CPU multiply and divide", "t_math"), ("DMA from ROM to work RAM", "t_dma")):
        out.append(f"  {name}: {v[key]} scanlines ({1000 * v[key] / lines_s:.2f} ms)")
    if v["t_fast"]:
        out.append(f"  Fast ROM speed compared with slow ROM: {v['t_slow'] / v['t_fast']:.2f}x")
    out += [
        f"ROM read sums: {'same' if v['sum_slow'] == v['sum_fast'] else 'DIFFERENT'}",
        f"CPU math: {check(v['math_err'])}",
        f"DMA data: {check(v['dma_err'])}",
    ]
    return "\n".join(out)


def main() -> None:
    files = [a for a in sys.argv[1:] if a != "--all"]
    if not files:
        sys.exit(__doc__)
    for f in files:
        runs = read(Path(f).read_bytes())
        print(f"== {f}")
        if not runs:
            print("No Super EverDrive v2.1 test results in this file.")
        for n, r in enumerate(runs if "--all" in sys.argv else runs[-1:]):
            if n:
                print()
            print(show(r))


if __name__ == "__main__":
    main()
