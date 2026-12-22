"""Turn a finished DSP-5 game into one with its own DSP-X program.

The commands keep their numbers, so the game's code stays as it is. Three things
change: the two words it expects from IDENT, the title, and the checksum. Any
DSP-5 game can move over this way: list the commands it uses in a project file,
and list every place where it compares the IDENT answer.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "dspx")]


def convert(rom, project, words, halves=()):
    """words: ROM offsets of the two 16-bit compare values. halves: offsets of the four single bytes, low byte first."""
    import dspx

    out = ROOT / "build" / "dspx"
    p = dspx.build(Path(project), out)
    d = bytearray(rom)
    new = b"".join(v.to_bytes(2, "little") for v in p.ident)
    spots = [(at + i, 2 * n + i) for n, at in enumerate(words) for i in (0, 1)] + [(at, i) for i, at in enumerate(halves)]
    for at, i in spots:
        if d[at] != b"\xD5\x00\x00\x01"[i]:
            raise SystemExit(f"no DSP-5 check at {at:#x}; nothing was written")
        d[at] = new[i]
    game = dspx.make_rom(bytes(d), p)
    name = f"DSPX{p.code}"
    (out / f"{name}.sfc").write_bytes(game)
    (out / f"{name} (Mesen).sfc").write_bytes(game + p.image)
    print(dspx.report(p))
    print("wrote", ", ".join((f"{name}.BIN", f"{name}.sfc", f"{name} (Mesen).sfc")), "to", out)
