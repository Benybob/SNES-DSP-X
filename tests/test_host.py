"""Host-port tests for the DSP-5 image.

Runs the assembled program on the clean-room uPD7725 model. Each command
is checked against the values in docs/protocol.md.
"""

from __future__ import annotations

import math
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


FOCAL, CENTRE, HEIGHT = 22682, 14451, 22936  # Q8.8: 88.6 columns, column 56.45, 89.6 rows
COLUMNS, SETBACK = 112, 64


BOARD_AHEAD = [0x01FF, 0x0023, 0x004E, 0x0104, 0x0171, 0x1666, 0xE99A]
BOARD_CUT = [0x01FF, 0x0000, 0x0017, 0x1E74, 0x0171, 0x1666, 0xE99A]


def ref_sprite(dx: int, dy: int, sine: int, cosine: int, width: int) -> list[int]:
    """SPRITE from docs/protocol.md. Steps drop their fraction, towards zero."""

    def mul(value: int, fraction: int) -> int:
        size = abs(value * fraction) >> 15
        return size if (value < 0) == (fraction < 0) else -size

    def half_height(depth: int) -> int:
        return min(0x7FFF, (HEIGHT << 7) // depth)

    depth = mul(dx, cosine) + mul(dy, sine)
    if depth < 0:
        return [0]
    depth = min(depth, 0x1FFF)
    right = mul(dx, sine) - mul(dy, cosine)
    if abs(right) >= depth + (depth >> 1):
        return [0]
    off = (2 * half_height(max(depth, 1)) * abs(right)) >> 8  # Q8.8 columns; the last step rounds down
    centre = COLUMNS // 2 + (-off >> 8 if right < 0 else off >> 8)
    half = half_height(max(depth - SETBACK, 1))
    wide = (width * half) >> 13
    if wide == 0:
        return [0]
    first = centre - (wide >> 1)
    last = first + wide - 1
    if first >= COLUMNS or last < 0:
        return [0]
    return [half, first & 0xFFFF, last & 0xFFFF, (width << 8) // wide]


def ref_polygon(screen, x, y, zoom, shape):
    """POLYGON's exact arithmetic: first row and one word per row, or None when out of view."""
    x_scale, x_offset, width, y_scale, y_offset, height = screen

    def size(value):
        return ((value * zoom) & 0xFFFF) >> 6

    def column(value):
        return x_offset + (value * x_scale >> 14)

    def row(value):
        return y_offset + (value * y_scale >> 14)

    wide, tall, count = size(shape[0]), size(shape[1]), shape[2]
    left, top = x - (wide >> 1), y - (tall >> 1)
    if left >= width or left + wide < 0 or top >= height or top + tall < 0:
        return None
    a, b, line = left + size(shape[3]), left + size(shape[4]), top
    last, rows = None, []
    for i in range(count):
        dy, da, db = shape[5 + 3 * i:8 + 3 * i]
        end = max(top + size(dy) - (i == count - 1), line)
        a2, b2, high = left + size(da), left + size(db), end - line
        for step in range(max(high, 1)):
            at = line + step
            if at >= height:
                return row(max(top, 0)), rows
            if at < 0 or row(at) == last:
                continue
            last = row(at)
            edges = [
                p + (1 if q >= p else -1) * (step * abs(q - p) // high) if high else p
                for p, q in ((a, a2), (b, b2))
            ]
            low, far = min(edges), max(edges)
            if far < 0 or low >= width:
                rows.append(0x00FF)
            else:
                rows.append(column(min(far, width - 1)) << 8 | column(max(low, 0)))
        line, a, b = end, a2, b2
    return row(max(top, 0)), rows


def polygon(host, x, y, zoom, shape):
    data = list(shape) + [0] * (len(shape) % 2)
    words = [x & 0xFFFF, y & 0xFFFF, zoom] + [data[i] | data[i + 1] << 8 for i in range(0, len(data), 2)]
    host.write_word(0x0013)
    for word in words:
        host.write_word(word)
    first = host.read_word()
    if first == 0xFFFF:
        return None
    rows = []
    while (word := host.read_word()) != 0x00FE:
        rows.append(word)
        assert len(rows) <= 256, "POLYGON never ends"
    return first, rows


def polygon_tests(host, ordered) -> None:
    """SCREEN and POLYGON."""
    check(host, ordered, "SCREEN", 0x0012, [0x4000, 0, 256, 0x4000, 0, 224], [0x0012])
    check(
        host, ordered, "POLYGON triangle", 0x0013, [0x0064, 0x0032, 0x0040, 0x0408, 0x0401, 0x0404, 0x0800],
        [0x0030, 0x6464, 0x6563, 0x6662, 0x00FE],
    )
    check(host, ordered, "POLYGON off view", 0x0013, [400, 50, 64, *[1032, 1025, 1028, 2048]], [0xFFFF])
    rng = random.Random(19)
    screens = [
        (0x4000, 0, 256, 0x4000, 0, 224), (11456, 16, 320, 13108, 0, 200),
        (0x2000, 0, 512, 0x2000, 0, 448), (0x4000, 32, 192, 0x4000, 16, 160),
    ]
    seen = 0
    for index in range(300):
        screen = screens[index * len(screens) // 300]
        if index * len(screens) % 300 < len(screens):
            assert host.command(0x0012, list(screen), 1) == [0x0012]
        zoom = rng.choice((64, 64, rng.randint(1, 512)))
        wide, tall, count = rng.randint(0, 255), rng.randint(0, 255), rng.randint(1, 12)
        shape = [wide, tall, count, rng.randint(0, wide), rng.randint(0, wide)]
        for down in sorted(rng.randint(0, tall) for _ in range(count)):
            shape += [down, rng.randint(0, wide), rng.randint(0, wide)]
        x, y = rng.randint(-40, screen[2] + 40), rng.randint(-40, screen[5] + 40)
        want, got = ref_polygon(screen, x, y, zoom, shape), polygon(host, x, y, zoom, shape)
        assert got == want, f"POLYGON {screen} {x} {y} {zoom} {shape}: got {got} expected {want}"
        seen += got is not None
    check(host, ordered, "IDENT after POLYGON", 0x0000, [], [0x00D5, 0x0100])
    print(f"  ok  POLYGON random, {seen} in view, word for word")


def view_tests(host, ordered) -> None:
    """SET_VIEW, ANGLES, WALL, SPRITE, and BILLBOARD."""
    check(host, ordered, "CAPS", 0x000C, [], [0x0013])
    view = [0x0800, 0x0800, 0, FOCAL, CENTRE, HEIGHT, SETBACK, COLUMNS, 0, 0x7FFF]
    check(host, ordered, "SET_VIEW", 0x000D, view, [0x000D])
    check(host, ordered, "ANGLES ahead and left", 0x000E, [0x0A00, 0x0800, 0x0800, 0x0600], [0x0000, 0x4000])
    check(
        host, ordered, "WALL 4 columns", 0x000F, [0, 0x0200, 0x0800, 54, 4],
        [0x2030, 0x1663, 0x2020, 0x1663, 0x2000, 0x1663, 0x1FF0, 0x1663],
    )
    check(host, ordered, "WALL count 0", 0x000F, [0, 0x0200, 0x0800, 54, 0], [])
    check(host, ordered, "SPRITE ahead", 0x0010, [0x0A00, 0x0800, 32], [0x19A7, 0x002C, 0x0044, 0x0147])
    check(host, ordered, "SPRITE behind", 0x0010, [0x0600, 0x0800, 32], [0])
    check(host, ordered, "IDENT after SPRITE", 0x0000, [], [0x00D5, 0x0100])

    # Two tiles ahead: a tile square on the floor, 64 texels across, eye half a tile up.
    check(
        host, ordered, "BILLBOARD ahead", 0x0011, [0x0A00, 0x0800, 0x0100, 0x0100, 0xFF80, 64],
        BOARD_AHEAD,
    )
    # The same one further left, cut off by the edge of the view.
    check(
        host, ordered, "BILLBOARD cut off", 0x0011, [0x0A00, 0x06C0, 0x0100, 0x0100, 0xFF80, 64],
        BOARD_CUT,
    )
    check(host, ordered, "BILLBOARD behind", 0x0011, [0x0600, 0x0800, 0x0100, 0x0100, 0xFF80, 64], [0])
    check(host, ordered, "BILLBOARD off view", 0x0011, [0x0A00, 0x0400, 0x0100, 0x0100, 0xFF80, 64], [0])
    check(host, ordered, "BILLBOARD no width", 0x0011, [0x0A00, 0x0800, 0, 0x0100, 0xFF80, 64], [0])
    check(host, ordered, "IDENT after BILLBOARD", 0x0000, [], [0x00D5, 0x0100])

    rng = random.Random(16)
    turn = 2 * math.pi / 65536
    angle_error = texture_error = height_error = 0.0
    seen = 0
    for _ in range(150):
        px, py = rng.randint(0x0100, 0x3F00), rng.randint(0x0100, 0x3F00)
        facing = rng.randrange(65536)
        # SPRITE's own pair, in steps of 1/256 as a caller with a coarse table has it.
        sine, cosine = (max(-255, min(255, round(256 * f(facing * turn)))) << 7 for f in (math.sin, math.cos))
        view = [px, py, facing, FOCAL, CENTRE, HEIGHT, SETBACK, COLUMNS, sine & 0xFFFF, cosine & 0xFFFF]
        assert host.command(0x000D, view, 1) == [0x000D]

        points = [rng.randrange(0x4000) for _ in range(4)]
        for got, x, y in zip(host.command(0x000E, points, 2), points[::2], points[1::2], strict=True):
            if (x, y) != (px, py):
                want = math.atan2(py - y, x - px) / turn - facing
                angle_error = max(angle_error, abs((got - want + 32768) % 65536 - 32768))

        # A wall that is in front of every column asked for.
        tilt = rng.randint(-0x2800, 0x2800)
        distance, offset = rng.randint(0x0060, 0x1000), rng.randrange(0x1000)
        mirror = rng.choice((1, -1))
        first = rng.randint(0, COLUMNS - 1)
        count = rng.randint(1, COLUMNS - first)
        args = [tilt & 0xFFFF, (distance * mirror) & 0xFFFF, offset, first, count]
        got = host.command(0x000F, args, 2 * count)
        focal = FOCAL / 256
        for column in range(count):
            x = CENTRE / 256 - first - column
            forward = focal * math.cos(tilt * turn) - x * math.sin(tilt * turn)
            if forward < 0.05 * focal:
                continue
            across = focal * math.sin(tilt * turn) + x * math.cos(tilt * turn)
            position = (offset + mirror * distance * across / forward) / 256
            depth = distance / 256 * focal / forward
            if 0 <= position < 32 and depth < 20:
                texture_error = max(texture_error, abs(got[2 * column] / 1024 - position))
            if HEIGHT / 512 / depth < 127:
                height_error = max(height_error, abs(got[2 * column + 1] / 256 - HEIGHT / 512 / depth))

        for _ in range(4):
            ahead, aside = rng.uniform(-1, 14), rng.uniform(-1.6, 1.6)
            aside *= ahead
            a = facing * turn
            x = int(px + 256 * (ahead * math.cos(a) + aside * math.sin(a)))
            y = int(py - 256 * (ahead * math.sin(a) - aside * math.cos(a)))
            if not (0 <= x < 0x4000 and 0 <= y < 0x4000):
                continue
            width = rng.choice((8, 20, 33, 64))
            want = ref_sprite(x - px, py - y, sine, cosine, width)
            got_sprite = host.command(0x0010, [x, y, width], len(want))
            if got_sprite != want:
                raise AssertionError(f"SPRITE {x:04X},{y:04X} width {width}: {got_sprite} expected {want}")
            seen += len(want) > 1
    assert angle_error <= 2, angle_error
    assert texture_error <= 0.02, texture_error
    assert height_error <= 0.05, height_error
    assert seen >= 100, seen
    print(f"  ok  ANGLES random, within {angle_error:.1f}/65536 of a turn")
    print(f"  ok  WALL random, within {texture_error:.3f} tile and {height_error:.3f} row")
    print(f"  ok  SPRITE random, {seen} in view, all exact")
    check(host, ordered, "IDENT after the view tests", 0x0000, [], [0x00D5, 0x0100])


def billboard_tests(host, ordered) -> None:
    """BILLBOARD against the same thing in floating point, for many shapes of view."""
    rng = random.Random(17)
    turn = 2 * math.pi / 65536
    seen = 0
    edge_error = texel_error = row_error = 0.0
    for _ in range(250):
        columns = rng.choice((64, 112, 128, 160, 200, 224))
        px, py = rng.randint(0x0100, 0x3F00), rng.randint(0x0100, 0x3F00)
        facing = rng.randrange(65536)
        focal = min(0x7FFF, int(256 * columns * rng.uniform(0.6, 1.4)))
        centre = min(0x7FFF, int(256 * (columns / 2 + rng.uniform(-6, 6))))
        height = min(0x7FFF, int(focal * rng.uniform(0.6, 1.3)))
        view = [px, py, facing, focal, centre, height, 0, columns, 0, 0x7FFF]
        assert host.command(0x000D, view, 1) == [0x000D]
        sine, cosine = math.sin(facing * turn), math.cos(facing * turn)
        for _ in range(6):
            ahead = rng.choice((rng.uniform(0.2, 3), rng.uniform(0.2, 20), rng.uniform(5, 50)))
            aside = ahead * rng.uniform(-1, 1)
            x = int(px + 256 * (ahead * cosine + aside * sine))
            y = int(py - 256 * (ahead * sine - aside * cosine))
            if not (0 <= x < 0x4000 and 0 <= y < 0x4000):
                continue
            width, tall, foot = rng.randint(1, 0x0480), rng.randint(0, 0x0300), rng.randint(-300, 300)
            texels = rng.randint(1, 255)
            depth = ((x - px) * cosine + (py - y) * sine) / 256
            right = ((x - px) * sine - (py - y) * cosine) / 256
            left_edge = centre / 256 + focal / 256 * (right - width / 512) / depth
            right_edge = centre / 256 + focal / 256 * (right + width / 512) / depth
            first, last = max(0, math.ceil(left_edge)), min(columns, math.ceil(right_edge)) - 1
            got = host.command(0x0011, [x, y, width, tall, foot & 0xFFFF, texels], 1)
            if got[0] == 0:
                if last >= first:  # only when an edge falls on the very column
                    edge_error = max(edge_error, min(right_edge - math.floor(right_edge), columns - left_edge))
                continue
            assert abs(got[0] / 256 - depth) < 0.01, (got, depth)
            got_first, got_last, position, step, top, bottom = (host.read_word() for _ in range(6))
            assert 0 <= got_first <= got_last < columns
            assert position + step * (got_last - got_first) < texels * 256, "past the edge of the picture"
            for have, want, edge in ((got_first, first, left_edge), (got_last, last, right_edge)):
                if have != want:
                    edge_error = max(edge_error, abs(edge - round(edge)))
            if (got_first, got_last) == (first, last):
                true_step = texels / (right_edge - left_edge)
                for column, have in ((first, position), (last, position + step * (last - first))):
                    miss = abs(have / 256 - (column - left_edge) * true_step) / max(1, true_step)
                    texel_error = max(texel_error, miss)
            for have, z in ((top, tall + foot), (bottom, foot)):
                want = max(-127.99, min(127.99, z / 256 * height / 256 / depth))
                row_error = max(row_error, abs(sext16(have) / 256 - want))
            seen += 1
        assert host.command(0x0000, [], 2) == [0x00D5, 0x0100]
    assert seen >= 500, seen
    assert edge_error <= 0.02, edge_error
    assert texel_error <= 1, texel_error
    assert row_error <= 0.15, row_error
    print(f"  ok  BILLBOARD random, {seen} in view, edges within {edge_error:.3f} column,")
    print(f"      texture within {texel_error:.2f} texel or column, rows within {row_error:.3f}")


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
    view_tests(host, ordered)
    billboard_tests(host, ordered)
    polygon_tests(host, ordered)
    # The view has its own memory. The matrix that doubles X is still there.
    check(host, ordered, "PROJECT after the view tests", 0x0008, [1, 0x0100, 0x0000, 0x0400], [0x0080, 0x0000])
    print("all host tests passed")


if __name__ == "__main__":
    main()
