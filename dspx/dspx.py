"""DSP-X: build a chip program that holds only the commands one game needs.

    python dspx/dspx.py list                          the ready-made commands and their sizes
    python dspx/dspx.py new CODE FOLDER               start a project (CODE is 1 to 4 letters or digits)
    python dspx/dspx.py build PROJECT.toml            make the chip program and the SNES constants
    python dspx/dspx.py rom PROJECT.toml GAME.sfc     set the ROM's title and type, and make a copy for Mesen

Everything goes to an "out" folder next to the project file, or to -o FOLDER.
See docs/dsp-x.md.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dsp.dspasm import AssembleError, assemble  # noqa: E402
from dsp.upd7725 import Host, Upd7725  # noqa: E402

SIGNATURE = 0x00D8          # IDENT's first word; DSP-5 answers 0x00D5
WORDS, DATA, RAM = 2048, 1024, 256


class KitError(Exception):
    pass


# ---- reading modules -----------------------------------------------------


@dataclass
class Chunk:
    """Code or data that is kept or dropped as a whole: nothing runs into or out of it."""

    where: str
    labels: list[str]
    lines: list[str]
    data: bool = False
    fixed: bool = False                 # must start at data word 0
    refs: set[str] = field(default_factory=set)


@dataclass
class Command:
    name: str
    entry: str
    note: str
    where: str
    args: str = "?"
    results: str = "?"
    state: list[str] = field(default_factory=list)
    scratch: set[int] = field(default_factory=set)
    needs: list[str] = field(default_factory=list)


@dataclass
class State:
    name: str
    words: set[int]
    init: str | None
    where: str


@dataclass
class Library:
    chunks: list[Chunk] = field(default_factory=list)
    commands: dict[str, Command] = field(default_factory=dict)
    states: dict[str, State] = field(default_factory=dict)
    equs: dict[str, int] = field(default_factory=dict)


def ram_words(text: str, where: str) -> set[int]:
    out: set[int] = set()
    try:
        for part in text.split(","):
            a, _, b = part.partition("-")
            out |= set(range(int(a, 16), int(b or a, 16) + 1))
    except ValueError:
        raise KitError(f"{where}: RAM is written in hex, like 20-2F,40") from None
    if not out or max(out) >= RAM:
        raise KitError(f"{where}: RAM runs from 00 to FF")
    return out


def _number(text: str, where: str) -> int:
    try:
        return int(text, 0)
    except ValueError:
        raise KitError(f"{where}: {text} is not a number") from None


def _strip(line: str) -> str:
    return line.split(";")[0].strip()


def _ends(text: str) -> bool:
    parts = [p.strip().lower() for p in text.split("|")]
    return parts[-1] == "ret" or parts[0] == "ret" or text.split()[0].lower() == "jmp"


def _split(where: str, lines: list[tuple[int, str]], data: bool, fixed: bool) -> list[Chunk]:
    """Cut a run of source at every label nothing falls or skips into."""
    size = 0                            # instructions so far, .rept unrolled
    ended = True
    reach = 0                           # the furthest a ".+N" jumps
    times, inside = 1, 0
    chunks: list[Chunk] = []
    pending: list[str] = []             # comments that belong to the next chunk
    for n, raw in lines:
        text = _strip(raw)
        if not text:
            if chunks and not ended:
                chunks[-1].lines.append(raw)
            else:
                pending.append(raw)
            continue
        if text.endswith(":") and ended and reach <= size and (not data or not fixed or not chunks):
            if not (chunks and chunks[-1].labels and not any(_strip(x) and not _strip(x).endswith(":") for x in chunks[-1].lines)):
                chunks.append(Chunk(f"{where}:{n}", [], [], data, fixed))
        if not chunks:
            raise KitError(f"{where}:{n}: code before the first label can never run")
        chunk = chunks[-1]
        chunk.lines += pending
        pending = []
        if text.startswith(".needs"):
            chunk.refs |= set(text.split()[1:])
            continue
        chunk.lines.append(raw)
        if text.endswith(":"):
            chunk.labels.append(text[:-1])
            continue
        if text.startswith(".rept"):
            times, inside = int(text.split()[1]), 0
            continue
        if text == ".endr":
            size += (times - 1) * inside
            times = 1
            continue
        if data:
            ended = True
            continue
        skip = re.search(r"\.\+(\d+)$", text)
        if skip:
            reach = max(reach, size + int(skip.group(1)))
        size += 1
        inside += 1
        ended = _ends(text) and times == 1
    if chunks and not data and (not ended or reach > size):
        raise KitError(f"{where}: the last routine runs off its end; finish it with ret or jmp")
    return chunks


def read_module(lib: Library, path: Path, name: str | None = None) -> None:
    name = name or path.name
    data = fixed = False
    run: list[tuple[int, str]] = []

    def flush() -> None:
        nonlocal run
        lib.chunks.extend(_split(name, run, data, fixed))
        run = []

    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text, where = _strip(raw), f"{name}:{n}"
        word = text.split()[0].lower() if text else ""
        if word == ".command":
            head, _, note = raw.strip().partition(" : ")
            parts = _strip(head).split()
            if len(parts) < 3:
                raise KitError(f"{where}: .command NAME label [in= out= state= scratch= needs=] : what it does")
            cmd = Command(parts[1].upper(), parts[2], note.strip(), where)
            for item in parts[3:]:
                key, _, value = item.partition("=")
                if key == "in":
                    cmd.args = value
                elif key == "out":
                    cmd.results = value
                elif key == "state":
                    cmd.state = value.split(",")
                elif key == "scratch":
                    cmd.scratch = ram_words(value, where)
                elif key == "needs":
                    cmd.needs = value.upper().split(",")
                else:
                    raise KitError(f"{where}: unknown option {item}")
            if not re.fullmatch(r"[A-Z][A-Z0-9_]*", cmd.name):
                raise KitError(f"{where}: {cmd.name} is not usable as a name")
            if cmd.name in lib.commands:
                raise KitError(f"{where}: {cmd.name} is already defined at {lib.commands[cmd.name].where}")
            lib.commands[cmd.name] = cmd
        elif word == ".state":
            parts = text.split()
            if len(parts) not in (3, 4):
                raise KitError(f"{where}: .state name words [init routine]")
            if parts[1] in lib.states:
                raise KitError(f"{where}: state {parts[1]} is already defined at {lib.states[parts[1]].where}")
            lib.states[parts[1]] = State(parts[1], ram_words(parts[2], where), parts[3] if len(parts) == 4 else None, where)
        elif word == ".equ":
            parts = text.split()
            if len(parts) != 3:
                raise KitError(f"{where}: .equ NAME number")
            if parts[1] in lib.equs:
                raise KitError(f"{where}: {parts[1]} is already defined")
            lib.equs[parts[1]] = _number(parts[2], where)
        elif word in (".data", ".prog"):
            flush()
            data, fixed = word == ".data", text.split()[1:] == ["0"]
        else:
            run.append((n, raw))
    flush()


def load_library(extra: list[Path] = ()) -> Library:
    lib = Library()
    for path in [HERE / "modules" / "core.asm", *sorted((HERE / "modules").glob("*.asm"))]:
        if path.name == "core.asm" and lib.chunks:
            continue
        read_module(lib, path)
    for path in extra:
        if not path.is_file():
            raise KitError(f"{path} is missing")
        read_module(lib, path)
    owner: dict[str, str] = {}
    for chunk in lib.chunks:
        for label in chunk.labels:
            if label in owner or label in lib.equs:
                raise KitError(f"{chunk.where}: the label {label} is already used at {owner.get(label, 'an .equ')}")
            owner[label] = chunk.where
    names = set(owner) | {"reset", "main", "reply", "cmd_unknown"}
    for chunk in lib.chunks:
        for line in chunk.lines:
            chunk.refs |= set(re.findall(r"[A-Za-z_]\w*", _strip(line))) & names
    return lib


# ---- linking -------------------------------------------------------------


def dispatch(table: dict[int, str]) -> list[str]:
    """Code that jumps to the command whose number is in A, with the flags of A set."""
    out: list[str] = []
    serial = 0

    def chain(left: list[tuple[int, str]]) -> list[str]:
        code, at = [], 0
        for value, target in left:
            gap = value - at
            code += ["    dec a"] * gap if gap <= 2 else [f"    ld {gap}, tr", "    sub tr, a"]
            code.append(f"    jza {target}")
            at = value
        return code + ["    jmp cmd_unknown"]

    def tree(left: list[tuple[int, str]]) -> list[str]:
        nonlocal serial
        even = [(v >> 1, t) for v, t in left if not v & 1]
        odd = [(v >> 1, t) for v, t in left if v & 1]
        flat = chain(left)
        if len(left) < 3 or left[-1][0] < 3:
            return flat
        if not odd:
            return ["    shr1 a", "    jca cmd_unknown", *tree(even)]
        if not even:
            return ["    shr1 a", "    jnca cmd_unknown", *tree(odd)]
        serial += 1
        label = f"pick_{serial}"
        return ["    shr1 a", f"    jca {label}", *tree(even), f"{label}:", *tree(odd)]

    out += tree(sorted(table.items()))
    return out


@dataclass
class Program:
    code: str
    title: str
    numbers: dict[str, int]
    image: bytes
    source: str
    ident: tuple[int, int]
    used: int
    data_used: int
    kept: dict[str, set[int]]
    scratch: set[int]
    commands: dict[str, Command]
    labels: dict[str, int]

    def chip(self) -> Host:
        """The program running on the kit's chip model, for tests."""
        return Host(Upd7725(self.image[:WORDS * 3], self.image[WORDS * 3:]))


def call_depth(image: bytes, labels: dict[str, int]) -> int:
    """The deepest nesting of calls. The chip keeps four return addresses and says nothing past that."""
    prog = [int.from_bytes(image[i:i + 3], "little") for i in range(0, WORDS * 3, 3)]
    names = {addr: name for name, addr in labels.items()}
    known: dict[int, int] = {}

    def depth(entry: int, path: tuple[int, ...]) -> int:
        if entry in path:
            raise KitError(f"{names.get(entry, entry)} calls itself")
        if entry in known:
            return known[entry]
        most, seen, todo = 0, set(), [entry]
        while todo:
            pc = todo.pop() & (WORDS - 1)
            if pc in seen:
                continue
            seen.add(pc)
            op = prog[pc]
            kind, branch, target = op >> 22, op >> 13 & 0x1FF, op >> 2 & 0x7FF
            if kind == 1:
                continue
            if kind == 2 and branch == 0x140:
                most = max(most, 1 + depth(target, (*path, entry)))
            elif kind == 2:
                todo.append(target)
                if branch == 0x100:
                    continue
            todo.append(pc + 1)
        known[entry] = most
        return most

    return depth(0, ())


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1 ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def link(lib: Library, numbers: dict[str, int], ident: tuple[int, int] | None = None, code: str = "TEST",
         title: str = "") -> Program:
    numbers = {"IDENT": 0, **{k.upper(): v for k, v in numbers.items()}}
    if numbers["IDENT"] != 0:
        raise KitError("IDENT is always command 0, so that a game can ask any program who it is")
    seen: dict[int, str] = {}
    for name, number in numbers.items():
        if name not in lib.commands:
            raise KitError(f"there is no command {name}; run 'list', or add your own with .command")
        if not isinstance(number, int) or not 0 <= number <= 0xFF:
            raise KitError(f"{name}: a command number is 0x00 to 0xFF")
        if number in seen:
            raise KitError(f"{name} and {seen[number]} are both number 0x{number:02X}")
        seen[number] = name
    commands = {name: lib.commands[name] for name in numbers}
    kept: dict[str, set[int]] = {}
    inits: list[str] = []
    scratch: set[int] = set()
    for name, cmd in commands.items():
        missing = [n for n in cmd.needs if n not in numbers]
        if missing:
            raise KitError(f"{name} also needs {', '.join(missing)}")
        for state in cmd.state:
            if state not in lib.states:
                raise KitError(f"{cmd.where}: there is no .state {state}")
            if state not in kept:
                kept[state] = lib.states[state].words
                if lib.states[state].init:
                    inits.append(lib.states[state].init)
        scratch |= cmd.scratch
    owners = list(kept)
    for i, a in enumerate(owners):
        for b in owners[i + 1:]:
            if kept[a] & kept[b]:
                raise KitError(f"the kept RAM of {a} and {b} overlaps at {spans(kept[a] & kept[b])}")
        for name, cmd in commands.items():
            if a not in cmd.state and kept[a] & cmd.scratch:
                raise KitError(f"{name} would overwrite the kept RAM of {a} at {spans(kept[a] & cmd.scratch)}")

    # Everything the commands reach, and nothing else.
    home = {label: chunk for chunk in lib.chunks for label in chunk.labels}
    early = [f"    or a, a", "    jsa0 op_high"] if "op_high" in home else []   # a program may take every command word with bit 15 set itself
    todo = ["read_word", "write_word", *(["op_high"] if early else []), *inits, *(c.entry for c in commands.values())]
    take: set[int] = set()
    while todo:
        label = todo.pop()
        if label in ("reset", "main", "reply", "cmd_unknown"):
            continue
        if label not in home:
            raise KitError(f"there is no routine or table called {label}")
        chunk = home[label]
        if id(chunk) not in take:
            take.add(id(chunk))
            todo += chunk.refs
    chunks = [c for c in lib.chunks if id(c) in take]
    fixed = [c for c in chunks if c.fixed]
    if len(fixed) > 1:
        raise KitError(f"{fixed[0].where} and {fixed[1].where} both want data word 0")

    lines = [f"; {code}: made by the DSP-X kit. Do not edit; change the project and build it again.", ".prog", "reset:"]
    lines += [f"    call {init}" for init in inits]
    lines += ["main:", "    ld 0x0000, trb", "    call read_word", *early, "    ld 0x00FF, tr", "    and tr, a"]
    lines += dispatch({number: commands[name].entry for name, number in numbers.items()})
    lines += ["cmd_unknown:", "    ld 0xFFFF, a", "reply:", "    call write_word", "    jmp main", ""]
    for chunk in chunks:
        if not chunk.data:
            lines += chunk.lines
    lines.append(".data")
    for chunk in fixed + [c for c in chunks if c.data and not c.fixed]:
        lines += chunk.lines

    def finish(pair: tuple[int, int]) -> tuple[str, bytes, dict[str, int]]:
        equs = {**lib.equs, "IDENT_A": pair[0], "IDENT_B": pair[1], "CAPS_WORD": max(numbers.values())}
        pattern = re.compile(r"\b(" + "|".join(sorted(map(re.escape, equs), key=len, reverse=True)) + r")\b")
        text = []
        for line in lines:
            body, mark, comment = line.partition(";")
            text.append(pattern.sub(lambda m: str(equs[m.group()]), body) + mark + comment)
        source = "\n".join(text) + "\n"
        try:
            prog, data, labels = assemble(source)
        except AssembleError as exc:
            message = str(exc)
            if "longer than" in message:
                raise KitError(f"{message}: leave out a command, or shorten your own") from None
            at = re.match(r"line (\d+): ", message)
            if at:
                message += f"\n  {source.splitlines()[int(at.group(1)) - 1].strip()}"
            raise KitError(message) from None
        except ValueError as exc:
            raise KitError(f"a name or number the assembler does not know: {exc}") from None
        return source, prog + data, labels

    if ident is None:
        _, blank, _ = finish((SIGNATURE, 0))
        ident = (SIGNATURE, crc16(blank) or 1)
    source, image, labels = finish(ident)
    used = _count(source)
    deep = call_depth(image, labels)
    if deep > 4:
        raise KitError(f"calls go {deep} deep, and the chip only remembers 4")
    return Program(code, title, numbers, image, source, ident, used[0], used[1], kept, scratch, commands, labels)


def _count(source: str) -> tuple[int, int]:
    n = {False: 0, True: 0}
    data, times, inside = False, 1, 0
    for raw in source.splitlines():
        text = _strip(raw)
        if not text or text.endswith(":"):
            continue
        if text in (".prog", ".data"):
            data = text == ".data"
        elif text.startswith(".rept"):
            times, inside = int(text.split()[1]), 0
        elif text == ".endr":
            n[False] += (times - 1) * inside
        elif data:
            op, rest = text.split(None, 1)
            n[True] += len(rest.split(",")) if op == ".dw" else int(rest)
        else:
            n[False] += 1
            inside += 1
    return n[False], n[True]


def spans(words: set[int]) -> str:
    out, run = [], []
    for w in sorted(words) + [None]:
        if run and w != run[-1] + 1 if w is not None else run:
            out.append(f"{run[0]:02X}" if len(run) == 1 else f"{run[0]:02X}-{run[-1]:02X}")
            run = []
        if w is not None:
            run.append(w)
    return " ".join(out) or "none"


# ---- projects ------------------------------------------------------------


def load_project(path: Path) -> Program:
    try:
        cfg = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise KitError(f"{path} is missing") from None
    except tomllib.TOMLDecodeError as exc:
        raise KitError(f"{path.name}: {exc}") from None
    extra = set(cfg) - {"code", "title", "source", "commands", "ident"}
    if extra:
        raise KitError(f"{path.name}: unknown setting {', '.join(sorted(extra))}")
    code = str(cfg.get("code", ""))
    if not re.fullmatch(r"[A-Z0-9]{1,4}", code):
        raise KitError(f"{path.name}: code must be 1 to 4 capital letters or digits, like \"WOLF\"")
    if not cfg.get("commands"):
        raise KitError(f"{path.name}: list at least one command under [commands]")
    ident = cfg.get("ident")
    if ident is not None and (not isinstance(ident, list) or len(ident) != 2 or not all(isinstance(v, int) and 0 <= v <= 0xFFFF for v in ident)):
        raise KitError(f"{path.name}: ident is two numbers, like [0x00D5, 0x0100]")
    lib = load_library([path.parent / name for name in cfg.get("source", [])])
    return link(lib, cfg["commands"], tuple(ident) if ident else None, code, str(cfg.get("title", "")))


def constants(p: Program) -> dict[str, str]:
    """The numbers the SNES side needs, for three assemblers."""
    pairs = [("DSPX_SIG", p.ident[0], "IDENT's first word"), ("DSPX_ID", p.ident[1], "IDENT's second word: this exact program")]
    for name, number in sorted(p.numbers.items(), key=lambda t: t[1]):
        c = p.commands[name]
        pairs.append((f"DSPX_{name}", number, f"in {c.args}, out {c.results}: {c.note}"))
    head = f"; DSPX{p.code}: made by the DSP-X kit together with DSPX{p.code}.BIN. Always use the two from one build."
    forms = {
        "asar": lambda n, v: f"!{n} = ${v:04X}",
        "ca65": lambda n, v: f"{n} = ${v:04X}",
        "wla": lambda n, v: f".DEFINE {n} ${v:04X}",
    }
    return {kind: "\n".join([head, *(f"{form(n, v):34}; {note}" for n, v, note in pairs)]) + "\n" for kind, form in forms.items()}


def report(p: Program) -> str:
    kept = set().union(*p.kept.values()) if p.kept else set()
    lines = [f"DSPX{p.code}.BIN  IDENT {p.ident[0]:04X} {p.ident[1]:04X}",
             f"  program  {p.used:4} of {WORDS} instructions, {WORDS - p.used} free",
             f"  tables   {p.data_used:4} of {DATA} words, {DATA - p.data_used} free",
             f"  RAM      {len(kept):4} of {RAM} words kept between commands ({spans(kept)})",
             f"           untouched by any command: {spans(set(range(RAM)) - kept - p.scratch)}"]
    for name, number in sorted(p.numbers.items(), key=lambda t: t[1]):
        c = p.commands[name]
        lines.append(f"  ${number:02X} {name:11} in {c.args:2} out {c.results:2} {c.note}")
    return "\n".join(lines)


def build(path: Path, out: Path) -> Program:
    p = load_project(path)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"DSPX{p.code}.BIN").write_bytes(p.image)
    (out / f"dspx{p.code.lower()}.asm").write_text(p.source, encoding="utf-8", newline="\n")
    for kind, text in constants(p).items():
        (out / f"dspx{p.code.lower()}.{kind}.inc").write_text(text, encoding="utf-8", newline="\n")
    return p


# ---- ROM files -----------------------------------------------------------


def find_header(rom: bytes) -> int:
    best = (0, -1)
    for off, maps in ((0x7FC0, (0x20, 0x22, 0x30, 0x32)), (0xFFC0, (0x21, 0x31)), (0x40FFC0, (0x25, 0x35))):
        if off + 0x40 > len(rom):
            continue
        h = rom[off:off + 0x40]
        score = 4 * (h[0x15] in maps) + 4 * ((h[0x1C] | h[0x1D] << 8) ^ (h[0x1E] | h[0x1F] << 8) == 0xFFFF)
        score += h[0x3D] >= 0x80 and all(32 <= c < 127 or c >= 0xA0 for c in h[:21])
        best = max(best, (score, off))
    if best[0] < 4:
        raise KitError("no SNES header found in this file")
    return best[1]


def checksum(rom: bytes) -> int:
    """The header's sum. The part past the largest power of two counts as often as it is mirrored."""
    big = 1 << (len(rom).bit_length() - 1)
    rest = rom[big:]
    total = sum(rom[:big])
    if rest:
        if big % len(rest):
            raise KitError("this ROM's size has no simple mirror; pad it to a power of two")
        total += sum(rest) * (big // len(rest))
    return total & 0xFFFF


def make_rom(rom: bytes, p: Program) -> bytes:
    if len(rom) % 1024 == 512:
        rom = rom[512:]                 # copier header
    if len(rom) % 0x8000 == 0x2000:
        raise KitError("this file already has a chip program at its end; use the game ROM alone")
    if len(rom) % 0x8000:
        raise KitError("the size of this file is not that of a SNES ROM")
    out = bytearray(rom)
    h = find_header(out)
    kind = {0x00: 0x03, 0x01: 0x04, 0x02: 0x05, 0x03: 0x03, 0x04: 0x04, 0x05: 0x05}.get(out[h + 0x16])
    if kind is None:
        raise KitError(f"cartridge type ${out[h + 0x16]:02X}: this game already uses another chip")
    title = f"DSPX{p.code} " + (p.title or bytes(out[h:h + 21]).decode("ascii", "replace").strip())
    if not title.isascii():
        raise KitError("set a plain title in the project file")
    out[h:h + 21] = title[:21].ljust(21).encode("ascii")
    out[h + 0x16] = kind
    out[h + 0x1C:h + 0x20] = b"\xff\xff\x00\x00"
    total = checksum(out)
    out[h + 0x1C:h + 0x20] = (total ^ 0xFFFF).to_bytes(2, "little") + total.to_bytes(2, "little")
    return bytes(out)


STARTER = '''# A DSP-X project. Build it with:  python dspx/dspx.py build {name}.toml
code = "{code}"                # the ROM title starts DSPX{code}, the chip program is DSPX{code}.BIN
title = "MY GAME"            # the rest of the 21-character title
source = ["{name}.asm"]        # your own commands; leave the list empty for none

# Give each command any number from 0x01 to 0xFF. IDENT is always 0x00.
# "python dspx/dspx.py list" shows the ready-made ones.
[commands]
SINCOS = 0x01
SCALE = 0x02
'''

STARTER_ASM = '''; Your own commands. docs/protocol.md explains the number formats, and the files
; in dspx/modules are examples. End a command with "jmp reply" (sends A) or "jmp main".
;
; When a command starts, TRB is 0. read_word and write_word use A; read_dp reads
; a word into RAM at DP and steps DP. Scratch RAM is yours until the command ends.

.command SCALE cmd_scale in=2 out=1 : a number times a Q8.8 factor

cmd_scale:
    call read_word
    mov a, k
    call read_word
    mov a, l
    call q88
    jmp reply
'''


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("list")
    q = sub.add_parser("new")
    q.add_argument("code")
    q.add_argument("folder", type=Path)
    q = sub.add_parser("build")
    q.add_argument("project", type=Path)
    q.add_argument("-o", dest="out", type=Path)
    q = sub.add_parser("rom")
    q.add_argument("project", type=Path)
    q.add_argument("rom", type=Path)
    q.add_argument("-o", dest="out", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.do == "list":
            lib = load_library()
            base = link(lib, {}).used
            print(f"Every program starts with {base} instructions. Commands share routines, so together they take less than the sum.\n")
            print(f"{'command':12}{'alone':>6}  in  out")
            for name, c in lib.commands.items():
                if name != "IDENT":
                    p = link(lib, {n: i + 1 for i, n in enumerate([name, *c.needs])})
                    print(f"{name:12}{p.used - base:6}  {c.args:3} {c.results:3} {c.note}" + (f" (with {', '.join(c.needs)})" if c.needs else ""))
        elif a.do == "new":
            if not re.fullmatch(r"[A-Z0-9]{1,4}", a.code):
                raise KitError("CODE is 1 to 4 capital letters or digits")
            name = a.code.lower()
            files = {a.folder / f"{name}.toml": STARTER, a.folder / f"{name}.asm": STARTER_ASM}
            if any(f.exists() for f in files):
                raise KitError(f"{a.folder} already has a project called {name}")
            a.folder.mkdir(parents=True, exist_ok=True)
            for f, text in files.items():
                f.write_text(text.replace("{code}", a.code).replace("{name}", name), encoding="utf-8", newline="\n")
                print("wrote", f)
        else:
            out = a.out or a.project.parent / "out"
            p = build(a.project, out)
            print(report(p))
            if a.do == "rom":
                rom = make_rom(a.rom.read_bytes(), p)
                (out / f"DSPX{p.code}.sfc").write_bytes(rom)
                (out / f"DSPX{p.code} (Mesen).sfc").write_bytes(rom + p.image)
                print(f"  DSPX{p.code}.sfc for the cartridge, DSPX{p.code} (Mesen).sfc for the emulator")
                if len(rom) & (len(rom) - 1):
                    print("  note: this size is not a power of two")
            print("written to", out)
    except (KitError, OSError) as exc:
        print("error:", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
