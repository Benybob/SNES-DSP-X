"""Host-port tests for the DSP-5 image.

Runs the assembled program on the clean-room uPD7725 model. Each command
is checked against the values in docs/protocol.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dsp.dspasm import assemble_file
from dsp.upd7725 import Host, Upd7725


def load():
    program, data, labels = assemble_file(ROOT / "dsp" / "dsp5.asm")
    dsp = Upd7725(program, data)
    ordered = sorted(labels.items(), key=lambda item: item[1])
    return Host(dsp), ordered, program, data


def where(ordered, pc: int) -> str:
    name = "reset"
    for label, addr in ordered:
        if addr <= pc:
            name = f"{label}+{pc - addr}"
        else:
            break
    return f"{pc:04X} {name}"


def check(host, ordered, name, opcode, args, expected):
    try:
        got = host.command(opcode, args, len(expected))
    except Exception as exc:
        tail = " ".join(where(ordered, pc) for pc in host.dsp.trace[-12:])
        raise AssertionError(f"{name} raised {exc}; trace {tail}") from exc
    if got != expected:
        tail = " ".join(where(ordered, pc) for pc in host.dsp.trace[-8:])
        raise AssertionError(f"{name}: got {[hex(v) for v in got]} expected {[hex(v) for v in expected]} trace {tail}")
    print(f"  ok  {name}")


def main() -> None:
    host, ordered, program, data = load()
    assert len(program) == 6144
    assert len(data) == 2048
    print(f"image {len(program) + len(data)} bytes, {max(a for _, a in ordered) + 1} instructions")

    check(host, ordered, "IDENT", 0x0000, [], [0x00D5, 0x0100])
    check(host, ordered, "SIN 0", 0x0003, [0x0000], [0x0000, 0x7FFF])
    check(host, ordered, "SIN 90", 0x0003, [0x4000], [0x7FFF, 0x0000])
    check(host, ordered, "SIN 180", 0x0003, [0x8000], [0x0000, 0x8000])
    check(host, ordered, "SIN 270", 0x0003, [0xC000], [0x8000, 0x0000])
    # sine table word 128 is sin(45 degrees)
    sine45 = data[128 * 2] | (data[128 * 2 + 1] << 8)
    check(host, ordered, "SIN 45", 0x0003, [0x2000], [sine45, sine45])

    check(host, ordered, "ATAN +X", 0x0004, [0x0100, 0x0000], [0x0000])
    check(host, ordered, "ATAN +Y", 0x0004, [0x0000, 0x0100], [0x4000])
    check(host, ordered, "ATAN 45", 0x0004, [0x0100, 0x0100], [0x2000])
    check(host, ordered, "ATAN -X", 0x0004, [0xFF00, 0x0000], [0x8000])
    check(host, ordered, "ATAN -Y", 0x0004, [0x0000, 0xFF00], [0xC000])
    check(host, ordered, "ATAN 0,0", 0x0004, [0x0000, 0x0000], [0x0000])

    check(host, ordered, "DIST 3-4-5", 0x0005, [3, 4, 0], [5])
    check(host, ordered, "DIST 6-8-10", 0x0005, [6, 8, 0], [10])
    check(host, ordered, "DIST 0", 0x0005, [0, 0, 0], [0])

    check(host, ordered, "RECIP 2.0", 0x0006, [0x0200], [0x4000, 0x0000])
    check(host, ordered, "RECIP 1.0", 0x0006, [0x0100], [0x7FFF, 0x0002])
    check(host, ordered, "RECIP -2.0", 0x0006, [0xFE00], [0xC000, 0x0000])
    check(host, ordered, "RECIP 0", 0x0006, [0x0000], [0x7FFF, 0x0001])

    check(host, ordered, "ROT 90", 0x0007, [1, 0x4000, 0x0100, 0x0000], [0x0000, 0x0100])
    check(host, ordered, "ROT 180", 0x0007, [1, 0x8000, 0x0100, 0x0000], [0xFF00, 0x0000])
    check(host, ordered, "ROT 270", 0x0007, [1, 0xC000, 0x0100, 0x0000], [0x0000, 0xFF00])

    check(
        host,
        ordered,
        "PROJECT identity",
        0x0008,
        [1, 0x0100, 0x0200, 0x0400],
        [0x0040, 0x0080],
    )
    # Pairs are (x1,x2), (y1,y2), (z1,z2): (1, 0, 0) dot (2, 0, 0).
    check(host, ordered, "DOT", 0x000A, [0x0100, 0x0200, 0x0000, 0x0000, 0x0000, 0x0000], [0x0200])
    check(
        host,
        ordered,
        "MODE7 line 120",
        0x0009,
        [120, 1],
        [0x2000, 0x0000, 0x0000, 0x2000],
    )
    # 90 degrees: A and D are 0, B is the rounded line scale, C is -B.
    check(
        host,
        ordered,
        "SET_CAMERA",
        0x0002,
        [0, 0, 0, 0x4000, 0x0100, 0],
        [0x0002],
    )
    check(
        host,
        ordered,
        "MODE7 at 90",
        0x0009,
        [120, 1],
        [0x0000, 0x2000, 0xE000, 0x0000],
    )
    check(host, ordered, "RESET", 0x000B, [], [0x000B])
    check(host, ordered, "IDENT after reset", 0x0000, [], [0x00D5, 0x0100])
    check(host, ordered, "UNKNOWN", 0x00EE, [], [0xFFFF])
    check(host, ordered, "IDENT after unknown", 0x0000, [], [0x00D5, 0x0100])
    check(host, ordered, "ROT count 0", 0x0007, [0], [])
    check(host, ordered, "IDENT after empty rotate", 0x0000, [], [0x00D5, 0x0100])

    # Matrix doubles X. Point (1.0, 0, 4.0) projects to x = 0x0080.
    check(
        host,
        ordered,
        "SET_MATRIX",
        0x0001,
        [0x0200, 0, 0, 0, 0x0100, 0, 0, 0, 0x0100],
        [0x0001],
    )
    check(
        host,
        ordered,
        "PROJECT scaled",
        0x0008,
        [1, 0x0100, 0x0000, 0x0400],
        [0x0080, 0x0000],
    )
    print("all host tests passed")


if __name__ == "__main__":
    main()
