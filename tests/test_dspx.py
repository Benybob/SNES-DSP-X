"""The DSP-X kit against the frozen DSP-5 program.

Each ready-made command must answer word for word what dsp/dsp5.asm answers,
whatever number it has and whatever else is in the program, and must only
write the RAM it declares.

    python tests/test_dspx.py [seconds for the random mixes] [part ...]

The parts are alone, mixes, whole, and kit. They do not depend on each other.
"""

from __future__ import annotations

import math
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dspx"))
sys.path.insert(0, str(ROOT / "examples" / "aim-demo"))

import dspx  # noqa: E402
from dsp.dspasm import assemble_file  # noqa: E402
from dsp.upd7725 import Upd7725  # noqa: E402

DSP5 = dict(IDENT=0x00, SET_MATRIX=0x01, SET_CAMERA=0x02, SINCOS=0x03, ATAN2=0x04, DISTANCE=0x05, RECIPROCAL=0x06,
            ROTATE=0x07, PROJECT=0x08, MODE7=0x09, DOT=0x0A, RESET=0x0B, CAPS=0x0C, SET_VIEW=0x0D, ANGLES=0x0E,
            WALL=0x0F, SPRITE=0x10, BILLBOARD=0x11, SCREEN=0x12, POLYGON=0x13)
EDGES = [0, 1, 2, 15, 16, 17, 127, 128, 255, 256, 0x3FFF, 0x4000, 0x7FFF, 0x8000, 0x8001, 0xFFFF]


def word(r: random.Random) -> int:
    q = r.random()
    if q < 0.2:
        return r.choice(EDGES)
    return r.randrange(65536 if q < 0.45 else 0x4000 if q < 0.75 else 0x400)


def shape(r: random.Random) -> list[int]:
    n = r.randint(1, 12)
    w, h = r.randint(1, 255), r.randint(1, 255)
    data = [w, h, n, r.randint(0, w), r.randint(0, w)]
    for _ in range(n):
        data += [r.randint(0, max(1, 2 * h // n)) & 0xFF, r.randint(0, w), r.randint(0, w)]
    data += [0] * (len(data) & 1)
    return [data[i] | data[i + 1] << 8 for i in range(0, len(data), 2)]


class Chip(Upd7725):
    """Knows which way the port is waiting. A program may ask early and wait much later."""

    wants = False                       # True: for a word from the host. False: for the host to take one
    main = 0                            # where the call that reads a command returns

    def step(self) -> None:
        op = self.prog[self.pc]
        if op >> 22 < 2:
            if op & 0xF == 6:
                self.wants = False
            elif op >> 4 & 0xF == 8:
                self.wants = True
        super().step()


class Ram(list):
    """The chip's RAM, noting which words are written."""

    written: set[int]

    def __setitem__(self, i, value):
        self.written.add(i)
        super().__setitem__(i, value)


def session(chip: Chip, numbers: dict[str, int], names: list[str], seed: int, count: int, watch=None) -> list:
    """Random commands; the chip decides when it wants a word and when it has one."""
    r = random.Random(seed)
    chip.reset()
    if watch is not None:
        chip.ram = Ram(chip.ram)
        chip.ram.written = set()
    out: list = []
    done, name, arg, feed = 0, None, 0, []
    while True:
        chip.halted = None
        for _ in range(20000):
            chip.step()
            if chip.halted:
                break
        else:
            return out + [(name, "never came back to the port")]
        if watch is not None:
            if name:
                watch.setdefault(name, set()).update(chip.ram.written)
            chip.ram.written.clear()
        if chip.wants:
            if chip.sp == 1 and chip.stack[0] == chip.main:
                if done == count:
                    return out
                done += 1
                name, arg = r.choice(names), 0
                value = numbers[name] | r.choice([0, 0, 0, 0x100, 0xA500])
                out.append(name)
                near = lambda: r.randrange(0x1000) if r.random() < 0.8 else word(r)  # most things in view
                feed = []
                if name == "POLYGON":
                    feed = [r.randint(-40, 360) & 0xFFFF, r.randint(-40, 240) & 0xFFFF, r.randint(1, 0x90), *shape(r)]
                elif name in ("SET_VIEW", "ANGLES", "SPRITE"):
                    feed = [near() for _ in range(4 if name == "ANGLES" else 2)]
                elif name == "BILLBOARD":
                    feed = [near(), near(), r.randint(1, 0x300), r.randint(1, 0x300), r.randint(-0x200, 0x100) & 0xFFFF, r.randint(1, 256)]
                elif name == "SCREEN":
                    feed = [r.choice([0x4000, 11456, 0x2000]), r.randint(0, 40), r.randint(1, 256),
                            r.choice([0x4000, 13108, 0x2000]), r.randint(0, 20), r.randint(1, 224)]
            else:
                value = word(r)
                arg += 1
                if feed:
                    value = feed.pop(0)
                elif name in ("ROTATE", "PROJECT") and arg == 1 or name == "MODE7" and arg == 2:
                    value = r.randint(0, 4)
                elif name == "SET_VIEW" and arg == 8 or name == "WALL" and arg == 5:
                    value = r.randint(0, 40)
            chip.data_write(value & 0xFF)
            chip.data_write(value >> 8)
        else:
            low = chip.data_read()
            out.append(low | chip.data_read() << 8)


def chip_of(image: bytes, labels: dict[str, int]) -> Chip:
    chip = Chip(image[:6144], image[6144:])
    chip.main = labels["main"] + 2
    return chip


def compare(a, na, b, nb, names, seeds, watch=None) -> int:
    asked = 0
    for seed in seeds:
        x = session(a, na, names, seed, 10)
        y = session(b, nb, names, seed, 10, watch)
        if x != y:
            i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
            raise AssertionError(f"seed {seed}: DSP-5 answered {x[max(0, i - 8):i + 2]}, the kit's program {y[max(0, i - 8):i + 2]}")
        asked += sum(isinstance(v, str) for v in x)
    return asked


def fails(why: str, make) -> None:
    try:
        make()
    except dspx.KitError as exc:
        assert why in str(exc), f"wanted {why!r}, got {exc}"
        return
    raise AssertionError(f"nothing complained: {why}")


def main(seconds: float = 10, parts: tuple[str, ...] = ("alone", "mixes", "whole", "kit"), seed: int = 2026) -> None:
    program, data, labels = assemble_file(ROOT / "dsp" / "dsp5.asm")
    old = chip_of(program + data, labels)
    lib = dspx.load_library()
    assert set(lib.commands) == set(DSP5), "the library and DSP-5 have different commands"
    as_dsp5 = (0x00D5, 0x0100)

    if "alone" in parts:
        alone(old, lib, as_dsp5)
    if "mixes" in parts:
        mixes_of(old, lib, as_dsp5, seconds, seed)
    if "whole" in parts:
        p = dspx.link(lib, DSP5, as_dsp5)
        n = compare(old, DSP5, chip_of(p.image, p.labels), DSP5, list(DSP5), range(9000, 9040))
        print(f"  ok  all of DSP-5 from the modules: {n} commands the same, {p.used} instructions")
    if "kit" in parts:
        kit(lib)
        demo()


def alone(old, lib, as_dsp5) -> None:
    """Each command alone, under a number of its own, writing only what it declares."""
    smallest = {}
    for name, cmd in lib.commands.items():
        names = ["IDENT", *dict.fromkeys([*cmd.needs, name])]
        r = random.Random(name)
        free = r.sample(range(1, 256), len(names))
        numbers = {n: 0 if n == "IDENT" else free[i] for i, n in enumerate(names)}
        p = dspx.link(lib, numbers, as_dsp5)
        watch: dict = {}
        ask = [n for n in names if n != "CAPS"]
        compare(old, DSP5, chip_of(p.image, p.labels), numbers, ask, range(25), watch)
        for n, words in watch.items():
            c = lib.commands[n]
            allowed = c.scratch.union(*(lib.states[s].words for s in c.state))
            assert words <= allowed, f"{n} writes {dspx.spans(words - allowed)}, which it does not declare"
        smallest[name] = p.used
        for number in set(range(256)) - set(numbers.values()):
            assert p.chip().command(number, [], 1) == [0xFFFF], f"number {number:02X} is not answered as unknown"
            if name != "WALL":
                break
    print(f"  ok  {len(smallest)} commands alone: same answers as DSP-5, no RAM written but their own")


def mixes_of(old, lib, as_dsp5, seconds: float, seed: int) -> None:
    """Random mixes with random numbers, for the time given."""
    t0, mixes, asked, largest = time.time(), 0, 0, 0
    r = random.Random(seed)
    while time.time() - t0 < seconds or not mixes:
        names = r.sample([n for n in DSP5 if n not in ("IDENT", "CAPS")], r.randint(2, 18))
        for n in list(names):
            names += [m for m in lib.commands[n].needs if m not in names]
        span = r.choice([len(names) + 2, 40, 256])
        numbers = {"IDENT": 0, **dict(zip(names, r.sample(range(1, max(span, len(names) + 1)), len(names))))}
        try:
            p = dspx.link(lib, numbers, as_dsp5)
        except dspx.KitError as exc:
            assert "longer than" in str(exc), exc
            continue
        asked += compare(old, DSP5, chip_of(p.image, p.labels), numbers, ["IDENT", *names], [r.randrange(1 << 30) for _ in range(5)])
        largest = max(largest, p.used)
        mixes += 1
    print(f"  ok  {mixes} random mixes, {asked} commands: same answers as DSP-5 (largest {largest} instructions)")


def demo() -> None:
    """The demo's own command against floating point, and its ROM on the 65816 model."""
    import make_demo

    p = dspx.load_project(ROOT / "examples" / "aim-demo" / "demo.toml")
    chip, r, worst = p.chip(), random.Random(5), 0.0
    for _ in range(4000):
        dx, dy, speed = r.randint(-2000, 2000), r.randint(-2000, 2000), r.randint(0, 0x7FFF)
        x, y = (v - 0x10000 if v & 0x8000 else v for v in chip.command(2, [dx & 0xFFFF, dy & 0xFFFF, speed], 2))
        far = math.hypot(dx, dy) or 1
        ideal = (dx / far * speed, dy / far * speed) if dx or dy else (speed, 0)
        worst = max(worst, abs(x - ideal[0]) - speed / 4096, abs(y - ideal[1]) - speed / 4096)
    assert worst < 2, f"AIM is off by {worst}"
    make_demo.check()
    print("  ok  the demo's own command, and the demo ROM with its program, with DSP-5, and with no chip")


def kit(lib) -> None:
    # A program knows itself, and two programs never look alike.
    a, b = dspx.link(lib, {"SINCOS": 1}), dspx.link(lib, {"SINCOS": 2})
    assert a.chip().command(0, [], 2) == list(a.ident) and a.ident[0] == dspx.SIGNATURE and a.ident != b.ident
    assert dspx.link(lib, {"SINCOS": 1}).image == a.image, "the same project must build the same bytes"
    print("  ok  every program has its own ID, and the same project always builds the same bytes")

    # Mistakes are caught with a reason.
    fails("no command NOPE", lambda: dspx.link(lib, {"NOPE": 1}))
    fails("both number", lambda: dspx.link(lib, {"DOT": 1, "SINCOS": 1}))
    fails("also needs SET_VIEW", lambda: dspx.link(lib, {"WALL": 1}))
    fails("always command 0", lambda: dspx.link(lib, {"IDENT": 4}))
    fails("0x00 to 0xFF", lambda: dspx.link(lib, {"DOT": 256}))
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "mine.asm"

        def own(text: str, **numbers):
            f.write_text(text)
            return dspx.link(dspx.load_library([f]), numbers or {"MINE": 1})

        fails("runs off its end", lambda: own(".command MINE mine\nmine:\n    inc a\n"))
        fails("already used", lambda: own(".command MINE q88\nq88:\n    ret\n"))
        fails("no routine or table", lambda: own(".command MINE nowhere\nmine:\n    ret\n"))
        fails("unknown frob", lambda: own(".command MINE mine\nmine:\n    frob a\n    jmp main\n"))
        fails("overwrite the kept RAM of view", lambda: own(".command MINE mine scratch=40\nmine:\n    jmp main\n", MINE=1, SET_VIEW=2))
        fails("overlaps", lambda: own(".state mine 10\n.command MINE mine state=mine\nmine:\n    jmp main\n", MINE=1, SET_CAMERA=2))
        fails("longer than", lambda: own(".command MINE mine\nmine:\n    .rept 2040\n    inc a\n    .endr\n    jmp main\n"))
        fails("5 deep", lambda: own(".command MINE mine\nmine:\n    call a1\n    jmp main\n" + "".join(f"a{i}:\n    call a{i + 1}\n    ret\n" for i in range(1, 5)) + "a5:\n    ret\n"))
        fails("calls itself", lambda: own(".command MINE mine\nmine:\n    call a1\n    jmp main\na1:\n    call a1\n    ret\n"))
        p = own(".equ SPOT 0x33\n.command MINE mine in=1 out=1 scratch=33\nmine:\n    call read_word\n    ld SPOT, dp\n"
                "    mov a, ram\n    add ram, a\n    jmp reply\n")
        assert p.chip().command(1, [21], 1) == [42]
        assert dspx.main(["new", "ABC", tmp]) == 0 and dspx.main(["build", str(Path(tmp) / "abc.toml")]) == 0
        p = dspx.load_project(Path(tmp) / "abc.toml")
        assert p.chip().command(2, [300, 0x0180], 1) == [450] and p.chip().command(1, [0x4000], 2) == [0x7FFF, 0]

        # The ROM step.
        for size, at, kind, want in ((0x8000, 0x7FC0, 0, 3), (0x100000, 0xFFC0, 2, 5), (0x300000, 0xFFC0, 0, 3)):
            rom = bytearray(random.Random(size).randbytes(size))
            rom[0x7FC0:0x8000] = bytes(64)
            rom[at:at + 0x40] = b"SOME GAME".ljust(21) + bytes([0x31 if at > 0x8000 else 0x20, kind, 9, 0, 1, 0x33, 0, 0xFF, 0xFF, 0, 0]) + bytes(28) + b"\x00\x80\x00\x80"
            made = dspx.make_rom(bytes(512) + bytes(rom), p)
            assert len(made) == size and made[at:at + 21] == b"DSPXABC MY GAME".ljust(21) and made[at + 0x16] == want
            s = made[at + 0x1E] | made[at + 0x1F] << 8
            real = sum(made) if size != 0x300000 else sum(made[:0x200000]) + 2 * sum(made[0x200000:])
            assert s == real & 0xFFFF and s ^ (made[at + 0x1C] | made[at + 0x1D] << 8) == 0xFFFF
            fails("already has a chip program", lambda: dspx.make_rom(made + p.image, p))
        rom[at + 0x16] = 0x13
        fails("another chip", lambda: dspx.make_rom(bytes(rom), p))
    print("  ok  mistakes are caught, the starter project works, ROM headers come out right")


if __name__ == "__main__":
    args = sys.argv[1:]
    numbers = [a for a in args if a.isdigit()]
    names = tuple(a for a in args if not a.isdigit())
    main(float(numbers[0]) if numbers else 10, names or ("alone", "mixes", "whole", "kit"), int(numbers[1]) if len(numbers) > 1 else 2026)
