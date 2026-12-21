"""Host-port tests for the DSP-5 image.

Runs the assembled program on the clean-room uPD7725 model. Each command
is checked against the values in docs/protocol.md.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dsp.dspasm import assemble_file
from dsp.upd7725 import Host, Upd7725, sext16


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


def check_batch(host, ordered, name, opcode, head, items, expected):
    """One item in, its results out, then the next item."""
    try:
        got = host.batch(opcode, head, items, 2)
    except Exception as exc:
        tail = " ".join(where(ordered, pc) for pc in host.dsp.trace[-12:])
        raise AssertionError(f"{name} raised {exc}; trace {tail}") from exc
    for index, (item, have, want) in enumerate(zip(items, got, expected, strict=True)):
        if have != want:
            raise AssertionError(
                f"{name} item {index} {[hex(v & 0xFFFF) for v in item]}: "
                f"got {[hex(v) for v in have]} expected {[hex(v) for v in want]}"
            )
    # The port must be back at the opcode read, with no word left over.
    ident = host.command(0x0000, [], 2)
    if ident != [0x00D5, 0x0100]:
        raise AssertionError(f"{name} left the port out of step: {[hex(v) for v in ident]}")
    print(f"  ok  {name}")


def ref_project(point) -> list[int]:
    """PROJECT through the identity matrix, from docs/protocol.md."""
    x, y, z = (sext16(v) for v in point)
    divisor = max(z, 0x0040)
    out = []
    for value in (x, y):
        size = min(0x7FFF, (min(abs(value), 0x7FFF) << 8) // divisor)
        out.append((-size if value < 0 else size) & 0xFFFF)
    return out


def ref_rotate(point, sine: int, cosine: int) -> list[int]:
    """ROTATE from docs/protocol.md. Each product is rounded on its own."""

    def mul(value: int, fraction: int) -> int:
        return (value * fraction + 0x4000) >> 15

    x, y = (sext16(v) for v in point)
    s, c = sext16(sine), sext16(cosine)
    return [(mul(x, c) - mul(y, s)) & 0xFFFF, (mul(x, s) + mul(y, c)) & 0xFFFF]


def project_and_batch_tests(host, ordered) -> None:
    """Needs the identity matrix."""
    # Z below $0040 divides by $0040, and that includes negative Z.
    for name, z in (
        ("0", 0x0000),
        ("$003F", 0x003F),
        ("$0040", 0x0040),
        ("-1/256", 0xFFFF),
        ("-1.0", 0xFF00),
        ("-128.0", 0x8000),
    ):
        check(host, ordered, f"PROJECT z {name}", 0x0008, [1, 0x0100, 0xFF00, z], [0x0400, 0xFC00])

    # The last quotient that fits, then the first that does not.
    check(host, ordered, "PROJECT largest", 0x0008, [1, 0x1FFF, 0xE001, 0x0040], [0x7FFC, 0x8004])
    check(host, ordered, "PROJECT saturates", 0x0008, [1, 0x2000, 0xE000, 0x0040], [0x7FFF, 0x8001])
    # These quotients do not fit in 16 bits, so the divide itself gives up.
    check(host, ordered, "PROJECT divide overflow", 0x0008, [1, 0x4000, 0xC000, 0x0040], [0x7FFF, 0x8001])
    check(host, ordered, "PROJECT extremes", 0x0008, [1, 0x7FFF, 0x8000, 0x8000], [0x7FFF, 0x8001])

    rng = random.Random(5)
    points = [
        tuple(rng.randint(-limit, limit) & 0xFFFF for _ in range(3))
        for limit in (0x0100, 0x0800, 0x7FFF)
        for _ in range(16)
    ]
    for start in range(0, len(points), 16):
        group = points[start : start + 16]
        check_batch(
            host, ordered, f"PROJECT 16 random points, set {start // 16 + 1}",
            0x0008, [], group, [ref_project(p) for p in group],
        )

    check_batch(
        host, ordered, "ROT 2 points", 0x0007, [0x4000],
        [(0x0100, 0x0000), (0x0200, 0x0000)], [[0x0000, 0x0100], [0x0000, 0x0200]],
    )
    for angle in (0x1234, 0x9ABC, 0xF00D):
        sine, cosine = host.command(0x0003, [angle], 2)
        group = [tuple(rng.randint(-0x0800, 0x0800) & 0xFFFF for _ in range(2)) for _ in range(16)]
        check_batch(
            host, ordered, f"ROT 16 random points at ${angle:04X}", 0x0007, [angle],
            group, [ref_rotate(p, sine, cosine) for p in group],
        )

    # MODE7 has no per-line arguments, so all results follow the count.
    expected = []
    for line in range(112, 128):
        scale = min(0x7FFF, 0x10000 // max(1, line - 112))
        value = (scale * 0x7FFF + 0x4000) >> 15
        expected += [value, 0, 0, value]
    check(host, ordered, "MODE7 16 lines", 0x0009, [112, 16], expected)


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
    project_and_batch_tests(host, ordered)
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
