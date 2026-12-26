"""Writes the chip's half of the player: film.asm, built into DSPXFILM.BIN by the DSP-X kit."""
import json
import fmt
from kit import dspx, H as HERE, O
T = json.load(open(HERE/'tables'/'block_codes.json')); SND = json.load(open(HERE/'tables'/'sound_codes.json')); c = []; e = c.append; serial = [0]
def lab(n='q'): serial[0] += 1; return f'{n}_{serial[0]}'
VAR = lambda r: (r << 4) | 15                             # low 15 of rows 8-F
LASTH, DCP, BITS, H = VAR(9), VAR(10), VAR(11), [VAR(12), VAR(13), VAR(14), VAR(15)]
def bit(one):                                             # one bit: carry of B. A's carry must be 0; A survives, DP does not
    e('    shl1 b'); e('    jnzb .+2'); e('    call refill'); e(f'    jcb {one}')
def dp(x): e(f'    ld {x}, dp')
e('''; A film decoder. Blocks of 8x8 pixels come in as bits and leave as 32 words, ready for DMA.
;   rows 0-7: coefficients (low 0-7) and their steps (low 8-F); rows 8-F: half-done block (0-7), hues (8), eight pixels (9), finished words (A-D), variables (F)
.state steps 08-0F,18-1F,28-2F,38-3F,48-4F,58-5F,68-6F,78-7F
.state shift 8F
.command SCENE cmd_scene in=64 out=1 state=steps scratch=00-07,10-17,20-27,30-37,40-47,50-57,60-67,70-77,80-8E,90-FF : the size of a step for every frequency
cmd_scene:
    ld 0, b''')
for v in range(8):
    dp(v*16); [e('    mov b, ram dpinc') for _ in range(8)]
    e('    .rept 8'); e('    mov drq, none'); e('    jrqm .+0'); e('    mov dr, ram dpinc'); e('    .endr')
e('''    ld 0, a
    jmp reply
.command SOUND cmd_sound in=0 out=1 state=shift scratch=80-8E,90-FF : sound starts from the beginning
cmd_sound:
    ld 0x8F, dp
    ld 8, ram
    ld 0, a
    jmp reply
.command FRAME cmd_frame in=? out=? state=steps,shift scratch=00-07,10-17,20-27,30-37,40-47,50-57,60-67,70-77,80-8E,90-FF : blocks: a count, that many words of bits, then 32 words come back; $8001 + n: n words of sound, 18 words come back; $8000 ends the frame
refill:                      ; B ran dry: the next 16 bits, first one into the carry
    mov trb, dp
    mov a, l
    mov dp, a
    mov ram, b
    inc a
    mov a, trb
    ld 0x8000, a
    shl1 a
    shl1 b
    xor a, a
    mov l, a | ret
frame_end:
    ld 0, a
    jmp reply
cmd_frame:
    ld 0, a''')
dp(LASTH); e('    mov a, ram'); dp(DCP); e('    mov a, ram'); dp(BITS); e('    ld 0x8000, b'); e('    mov b, ram')
e('block:'); e('    mov drq, none'); dp(0x80); e('    jrqm .+0'); e('    mov dr, a'); e('    or a, a'); e('    jsa0 sound'); e('    jza b_none')
e('b_in:'); e('    mov drq, none'); e('    jrqm .+0'); e('    dec a | mov dr, k'); c.pop(); e('    dec a'); c.pop()
e('    mov dr, ram | dpinc | dec a'); e('    jnza b_in'); e('b_none:'); e('    ld 0x80, trb'); dp(BITS); e('    mov ram, b'); e('    and a, a')
# ---- class: small (4x4 frequencies) or full
bit('b_small'); e('    ld ZIG8, rp'); e('    ld full, tr'); c.pop(); e('    ld 0, tr'); e('    jmp b_hue'); e('b_small:'); e('    ld ZIG4, rp'); e('    ld 1, tr'); e('b_hue:')
# ---- hues
bit('hue_new'); dp(LASTH); e('    mov ram, a'); e('    jmp hue_all'); e('hue_new:')
for i in range(4):
    n, s = lab('hn'), lab('hs'); bit(n); dp(LASTH); e('    mov ram, a'); e(f'    jmp {s}'); e(n + ':'); e('    ld 0, a')
    for _ in range(4): e('    shl1 b'); e('    jnzb .+2'); e('    call refill'); e('    shl1 a')
    e('    mov a, k'); e('    ld 0x0808, l'); e('    ld 0, a'); e('    add n, a'); dp(LASTH); e('    mov a, ram'); e(s + ':'); dp(H[i]); e('    mov a, ram')
e('    and a, a'); e('    jmp dc'); e('hue_all:')
for i in range(4): dp(H[i]); e('    mov a, ram')
# ---- first coefficient
e('dc:')
def tree(t, leaf):
    if isinstance(t, list): o = lab('t'); bit(o); tree(t[0], leaf); e(o + ':'); tree(t[1], leaf)
    else: leaf(t)
def dleaf(s):
    k = int(s[1:])
    if k == 0: e('    ld 0, a'); e('    jmp dc_go')
    else: e('    ld 1, a'); e(f'    jmp dc_{k}')
tree(T['dc'], dleaf)
for k in range(8, 1, -1): e(f'dc_{k}:'); e('    shl1 b'); e('    jnzb .+2'); e('    call refill'); e('    shl1 a')
e('dc_1:'); bit('dc_neg'); e('    jmp dc_go'); e('dc_neg:'); e('    not a'); e('    inc a'); e('dc_go:'); dp(DCP); e('    add ram, a'); e('    mov a, ram'); e('    jmp keep')
# ---- the others
e('minus:'); e('    not a'); e('    inc a')
e('keep:'); e('    mov a, k'); e('    mov rom, dp | rpdec'); e('    mov ram, l'); e('    mov rom, dp | rpdec'); e('    ld 0, a'); e('    add n, a'); e('    mov a, ram'); e('    and a, a')
runs = set()
def aleaf(s):
    if s == 'E': e('    jmp turn'); return
    if s == 'X': e('    jmp escape'); return
    r, l = map(int, s.split(',')); runs.add(r); e(f'    ld {l}, a'); e(f'    jmp run_{r}')
tree(T['ac'], aleaf)
e('escape:'); e('    ld 0, a')
for _ in range(6): e('    shl1 b'); e('    jnzb .+2'); e('    call refill'); e('    shl1 a')
e('    mov a, k'); e('    ld 1, l'); e('    mov rp, a'); e('    sub n, a'); e('    mov a, rp'); e('    ld 0, a')
for _ in range(7): e('    shl1 b'); e('    jnzb .+2'); e('    call refill'); e('    shl1 a')
e('    jmp run_0')
for r in range(max(runs), 0, -1): e(f'run_{r}:'); e('    mov none, none | rpdec'); e('    mov none, none | rpdec')
e('run_0:'); bit('minus'); e('    jmp keep')
# ---- the turn from frequencies to pixels
V8 = [0, 2, 4, 6, 7, 5, 3, 1]; V4 = [0, 2, 3, 1]; M = lambda x: x       # temporary pixel x lives in row y^M(x), low 9
rom = {}
def first(name, V, lo, cols, tab):
    e(name + ':'); e(f'    ld {cols}, trb'); dp(lo); e(name + '_c:'); e(f'    ld {tab}, rp'); t = []
    for y in range(4):
        e('    ld 0, a'); e('    ld 0, b')
        for i, v in enumerate(V):
            nx = V[i+1] if i+1 < len(V) else (8 | y); x = v ^ nx; ad = '' if i == 0 else f"add m, {'b' if V[i-1] & 1 else 'a'} | "; e(f'    {ad}mov ram, klr | rpdec | dpx {x}'); t.append(int(fmt.L1[v, y]))
        last = 'b' if V[-1] & 1 else 'a'; assert last == 'b'
        e('    add m, b | mov a, tr'); e('    add b, a'); e('    mov a, ram | dpx 7'); e('    mov tr, a'); e('    sub b, a'); e(f"    mov a, ram | dpx {(8 | 7-y)}" + (' | dpinc' if y == 3 else ''))
    e('    mov trb, b'); e('    dec b'); e('    mov b, trb'); e(f'    jnzb {name}_c'); rom[tab] = t
def second(name, four):
    n = 4 if four else 8; us = [0, 2, 1, 3, 4, 6, 5, 7][:n]; tab = 'L2S' if four else 'L2F'; D = fmt.DI4 if four else fmt.DI8; t = []
    e(name + ':'); dp(0x80); e(name + '_h:')
    for y in range(4):                                   # rows 0-3, then the same code for rows 4-7
        e(f'    ld {tab}-{y*4*(n+2)}, rp')
        for x in range(4):
            w = ''
            if four and x == 0: e('    mov none, none | dpinc'); e('    mov none, none | dpinc'); w = ' | dpinc'
            elif four: e('    mov trb, dp')
            d0, d1 = int(D[y, x]) + 640, int(D[y, 7-x]) + 640; assert not (d0+d1) & 1
            t += [(d0+d1)//2, (d0-d1)//2] + [int(fmt.L2[u, x]) for u in us]
            e('    mov rom, a | rpdec' + w); e('    mov rom, b | rpdec' + w)
            if w: e('    mov dp, trb')
            for i, u in enumerate(us): ad = '' if i == 0 else f"add m, {'b' if us[i-1] & 1 else 'a'} | "; e(f'    {ad}mov ram, klr | rpdec | dpinc')
            m0, m1 = M(x), M(7-x); e(f'    add m, b | mov a, tr | dpinc | dpx {m0}'); e('    add b, a'); e(f'    mov a, ram | dpx {m0 ^ m1}'); e('    mov tr, a'); e('    sub b, a')
            e(f'    mov a, ram | dpx {m1} | ' + ('dpdec' if x == 3 else 'dpclr'))
        e(f"    call pack_{'odd' if y & 1 else 'even'}")
    e('    mov none, none | dpx 4'); e('    mov dp, a'); e('    ld 0x40, b'); e('    and a, b'); e(f'    jnzb {name}_h'); e('    jmp send' + ('_s' if four else '_f')); rom[tab] = t
def pack(odd):
    e(f"pack_{'odd' if odd else 'even'}:"); e('    ld 384, k'); e('    ld 21845, l')                     # M = 00FF, N = FF00
    order = [3, 2, 1, 0] if odd else [0, 1, 2, 3]; f0 = 2*order[0]
    e(f"    mov ram, {'trb' if odd else 'tr'} | dpx 1"); e(f"    mov ram, {'tr' if odd else 'trb'} | dpinc | dpx {1 ^ M(f0)}")
    for n, j in enumerate(order):
        a, b = 2*j, 2*j+1; w = lambda i: ' | dpinc' if n > i else ''
        e(f'    mov ram, rp | dpx {M(a) ^ M(b)}'); e('    mov rom, a'); e(f'    and m, a | mov ram, rp | dpinc | dpx {M(b)}'); e('    mov rom, b' + (' | dpinc' if n > 0 else ' dpinc'*0)); e('    and n, b' + w(1)); e('    or b, a' + w(2)); e(f"    or {'tr' if j < 2 else 'trb'}, a")
        if n == 3: e(f'    mov a, ram | dpclr | dpx {3 if odd else 1} | ret')
        else:
            nx = M(2*order[n+1])
            for i in range(n): e('    mov a, ram | dpdec' if i == 0 else '    mov none, none | dpdec')
            e((f'    mov a, ram' if n == 0 else '    mov none, none') + f' | dpdec | dpx {nx}')
def send(name, clear):
    e(name + ':'); dp(0x8A); r = 0
    for y in range(8):
        for j in range(4):
            s = f' | dpx {y ^ (y+1) if y < 7 else 0}' if j == 3 else ' | dpdec' if y & 1 else ' | dpinc'; e('    mov ram, drq' + (s if not s.endswith('dpx 0') else '')); e('    jrqm .+0')
    e(name + '_clear:'); e('    ld 0, a'); rows, lo, n = clear; dp(lo)
    for v in range(rows):
        for j in range(n): e('    mov a, ram' + (f' | dpx {v ^ (v+1)}' if j == n-1 else ' | dpdec' if v & 1 else ' | dpinc'))
    e('    jmp block')
e('turn:'); dp(BITS); e('    mov b, ram')
for i in range(4):
    dp(H[i]); e('    mov ram, a'); r = 8 + 4*(i >> 1) + (i & 1); dp(r << 4 | 8); e('    mov a, ram | dpx 2'); e('    mov a, ram')
e('    mov tr, a'); e('    or a, a'); e('    jnza first_s')
first('first_f', V8, 0, 8, 'L1F'); second('second_f', False); first('first_s', V4, 4, 4, 'L1S'); second('second_s', True)
pack(0); pack(1); send('send_f', (8, 0, 8)); send('send_s', (4, 4, 4))
# ---- sound: four blocks of 16 samples in the SNES's own format, 36 bytes
PEND, PTR, MODEV, HI, N8, NB, SHV = 0x90, 0xA0, 0xB0, 0xC0, 0xD0, 0xE0, 0x8F
def I(t): [e('    ' + x.strip() if not x.strip().endswith(':') else x.strip()) for x in t.split(';')]
I(f'''sound:; ld 0x7FFF, tr; and tr, a; jza frame_end; dec a; jza a_none
 ;a_in:; mov drq, none; jrqm .+0; mov dr, ram | dpinc | dec a; jnza a_in
 ;a_none:; ld 0x80, trb; ld {BITS}, dp; mov ram, b; ld {PEND}, dp; ld 0xFFFF, ram; ld {PTR}, dp; ld 0, ram; ld {NB}, dp; ld 4, ram; and a, a
 ;a_blk:; ld MODET, rp; call walk; ld {MODEV}, dp; mov a, ram; and a, a''')
def shleaf(d): e(f'    ld {d}, a'); e('    jmp a_sh')
tree(SND['dsh'], shleaf)
I(f'''a_sh:; ld {SHV}, dp; add ram, a; mov a, ram; shl4 a; ld {MODEV}, dp; and ram, a; call pb; ld {N8}, dp; ld 8, ram
 ;a_lp:; ld {MODEV}, dp; mov ram, a; shl1 a; and a, a; jsa0 a_two; ld PAIRT, rp; call walk; jmp a_put
 ;a_two:; call val; shl4 a; ld {HI}, dp; mov a, ram; and a, a; call val; ld 0xFFF0, tr; or tr, a; ld {HI}, dp; and ram, a
 ;a_put:; call pb; ld {N8}, dp; mov ram, a; dec a; mov a, ram; jnza a_lp; ld {NB}, dp; mov ram, a; dec a; mov a, ram; jnza a_blk; ld 0, dp''')
for i in range(18): e('    mov ram, drq | ' + (f'dpclr | dpx {(i >> 3) ^ ((i >> 3)+1)}' if i & 7 == 7 else 'dpinc')); e('    jrqm .+0')
I(f'''jmp send_f_clear
 ;walk:; shl1 b; jnzb .+2; call refill; jcb wk_r; mov none, none | rpdec; jmp wk_t
 ;wk_r:; mov rom, a; mov a, rp
 ;wk_t:; mov rom, a; or a, a; jnsa0 walk; mov none, none | ret
 ;val:; ld MAGT, rp; call walk; ld 15, tr; and tr, a; jza v_ret; shl1 b; jnzb .+2; call refill; jncb v_ret; not a; inc a
 ;v_ret:; mov none, none | ret
 ;pb:; ld 255, tr; and tr, a; mov a, tr; ld {BITS}, dp; mov b, ram; ld {PEND}, dp; mov ram, a; or a, a; jnsa0 pb_two; mov tr, ram; jmp pb_end
 ;pb_two:; ld 0xFFFF, ram; mov tr, b; xchg b; or b, a; ld {PTR}, dp; mov ram, b; mov b, dp; mov a, ram; inc b; ld 8, a; and b, a; add a, b; ld {PTR}, dp; mov b, ram
 ;pb_end:; ld {BITS}, dp; mov ram, b | ret''')
def flat(t, leaf):                                        # node = where the right half starts, the left half follows it; leaves are negative
    if not isinstance(t, list): return [leaf(t)]
    l, r = flat(t[0], leaf), flat(t[1], leaf); f = lambda x, by: ('at', x[1]+by) if isinstance(x, tuple) else x
    return [('at', 1+len(l))] + [f(x, 1) for x in l] + [f(x, 1+len(l)) for x in r]
nib = lambda v: v & 15
rom['PAIRT'] = flat(SND['pair'], lambda s: 0x8000 | nib(s//3-1) << 4 | nib(s % 3-1))
rom['MAGT'] = flat(SND['mag'], lambda s: 0x8000 | s)
rom['MODET'] = flat(SND['mode'], lambda s: 0x80F0 | (s & 3) << 2 | (0x4000 if s >> 2 else 0))
# ---- tables, read downwards
z = lambda order, lo: [w for i in order for v, p in [(i >> 3, fmt.P.index(i & 7))] for w in (v << 4 | 8 | p, v << 4 | lo + p)]
rom['ZIG8'] = z(fmt.z8, 0); rom['ZIG4'] = z(fmt.z4, 4)
data = ['.data 0', 'CLAMP0:'] ; tail = []; place = {}; at = 512
words = [0]*0
for n, t in rom.items(): place[n] = at + len(t) - 1; at += len(t)
# the levels must sit at 512-1023 (RP keeps ten bits), so the other tables go below
at = 0; order = []
for n, t in rom.items(): place[n] = at + len(t) - 1; order += [place[n]-w[1] if isinstance(w, tuple) else w for w in t][::-1]; at += len(t)
assert at <= 512, at
order += [0]*(512-at) + [min(15, max(0, (i-128) >> 4))*0x101 for i in range(512)]
src = '\n'.join(c)
import re
for n, a in place.items(): src = re.sub(rf'ld {n}(-\d+)?, rp', lambda m: f'ld {a + int(m[1] or 0)}, rp', src)
src += '\n'
src += '.data 0\nTABLES:\n' + '\n'.join('    .dw ' + ','.join(str(w & 0xFFFF) for w in order[i:i+16]) for i in range(0, 1024, 16)) + '\n'
src = src.replace('cmd_scene:\n', 'cmd_scene:\n.needs TABLES\n')
(O/'film.asm').write_text(src)
def build(title='FILM'):
    (O/'film.toml').write_text(f'code = "FILM"\ntitle = "{title}"\nsource = ["film.asm"]\n\n[commands]\nSCENE = 1\nFRAME = 2\nSOUND = 3\n'); return dspx.build(O/'film.toml', O)
if __name__ == '__main__': print(dspx.report(build())); print('table words', at)
