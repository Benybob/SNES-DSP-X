"""Blocks and sound -> the bytes of every frame."""
import json, numpy as np
from collections import Counter
import fmt
from kit import H
def ac(L, four):
    z = L.reshape(64)[fmt.z4 if four else fmt.z8]; o = []; last = 0
    for j in np.nonzero(z[1:])[0]+1: o.append((int(j)-last-1, int(z[j]))); last = int(j)
    return o
def codes(t, p='', o=None):
    o = {} if o is None else o
    if isinstance(t, list): codes(t[0], p+'0', o); codes(t[1], p+'1', o)
    else: o[t] = p
    return o
T = json.load(open(H/'tables'/'block_codes.json')); A, D = codes(T['ac']), codes(T['dc'])
TS = {k: codes(t) for k, t in json.load(open(H/'tables'/'sound_codes.json')).items()}
BITS = {k: len(v) for k, v in {**A, **D}.items()}; BITS['mv'] = 11
for _r in range(64):
    for _l in range(1, 80): BITS.setdefault(f'{_r},{_l}', len(A['X']) + 13)
def units(a, md):                                             # sound: a string of bits for every four blocks of the SNES's format
    a = np.frombuffer(a, np.uint8).reshape(-1, 9); o = []; sh = 8; pad = 200*4
    a = np.concatenate([a, np.tile(np.array([0x80] + [0]*8, np.uint8), (pad, 1))]); md = md + bytes(pad)
    for b in range(0, len(a), 4):
        s = ''
        for q, m in zip(a[b:b+4].tolist(), md[b:b+4]):
            v = [x - 16*(x > 7) for z in q[1:] for x in (z >> 4, z & 15)]; s += TS['mode'][m*4 + (q[0] >> 2 & 3)] + TS['dsh'][(q[0] >> 4)-sh]; sh = q[0] >> 4
            if m == 0: s += ''.join(TS['pair'][(v[i]+1)*3+v[i+1]+1] for i in range(0, 16, 2))
            else: s += ''.join(TS['mag'][abs(x)] + ('' if x == 0 else '1' if x < 0 else '0') for x in v)
        o.append(s)
    return o, a.tobytes()
def runs(ix, limit):                                     # (gap, length) from the block after the last one
    o = []; at = 0; ix = list(ix); k = 0
    while k < len(ix):
        n = 1
        while k+n < len(ix) and ix[k+n] == ix[k]+n and n < limit: n += 1
        o.append((ix[k]-at, n)); at = ix[k]+n; k += n
    return o
def pack(out, sc, brr, modes):
    """out, sc: frames and scenes; brr, modes: the sound. -> bytes of every frame, (copy orders, moved, new, words, scene?) of every frame, the sound as used, sizes"""
    NF = len(out); U, brr = units(brr, modes); ua = 0; ui = -1; frames = []; size = Counter(); info = []
    scn = {s['frame']: s for s in sc}
    for fi, f in enumerate(out):
        b = bytearray(); mode = f['mode']; ui += 1; un = int(np.ceil((ui+3)*918.75/64)) + 30*(ui == NF-1)
        if fi in scn:
            s = scn[fi]; p = s['pal'].reshape(256, 3); b += b''.join(int(r | g << 5 | bl << 10).to_bytes(2, 'little') for r, g, bl in p)
            W = s['W'][:, fmt.P]; b += W.astype('<u2').tobytes(); size['scene'] += 640          # rows v, columns in the chip's order
        n0 = len(b); by = {}
        for i in np.nonzero(mode == 1)[0]: by.setdefault(tuple(map(int, f['mv'][i])), []).append(int(i))
        ops = 0
        for (dy, dx), ix in sorted(by.items()):
            b.append((dy+7)*15+dx+7+1)                   # 1..225, 0 ends the list
            for g, n in runs(ix, 15):
                while g > 15: k = min(g >> 4, 15); b.append(k << 4); g -= k*16
                b.append(g << 4 | n); ops += 1
            b.append(0)
        b.append(0); size['moves'] += len(b)-n0; lm = len(b)-n0
        ls = bytearray([un-ua]); bits = ''; pd = 0; ph = 0; at = 0; have = 0; words = 0
        for s in U[ua:un]:
            bits += s; need = 0
            while have < len(s): have += 16; need += 1
            have -= len(s); assert need <= 15, need; words += need; ls.append(need)
        if len(ls) & 1: ls[1:] = bytes(x | y << 4 for x, y in zip(ls[1::2], ls[2::2]))
        else: ls[1:] = bytes(x | y << 4 for x, y in zip(ls[1::2], ls[2::2] + b'\0'))
        size['sound'] += len(ls) + len(bits)//8; size['list'] -= len(ls); size['pictures'] -= len(bits)//8; ua = un
        for i in np.nonzero(mode == 2)[0]:
            L = f['L'][i]; four = bool(f['four'][i]); hu = [int(x) for x in f['hue'][i]]; s = '1' if four else '0'
            if hu == [ph]*4: s += '0'
            else:
                s += '1'
                for h in hu: s += '0' if h == ph else '1' + format(h, '04b'); ph = h
            ph = hu[3]; x = int(L[0, 0]); d = x-pd; pd = x; k = abs(d).bit_length(); s += D['d%d' % k]
            if k: s += format(abs(d), 'b')[1:] + ('1' if d < 0 else '0')
            for r, l in ac(L, four):
                q = A.get(f'{r},{abs(l)}')
                if q is None: assert abs(l) < 128, l; q = A['X'] + format(r, '06b') + format(abs(l), '07b')
                s += q + ('1' if l < 0 else '0')
            s += A['E']; bits += s; need = 0
            while have < len(s): have += 16; need += 1
            have -= len(s); assert need <= 15, need; g = int(i)-at; at = int(i)+1; words += need
            while g > 14: ls.append(0xF0); g -= 15
            ls.append(g << 4 | need)
        ls.append(0xFF); bits += '0'*(-len(bits) % 16); w = np.array([int(bits[j:j+16], 2) for j in range(0, len(bits), 16)], '<u2').tobytes(); assert len(w) == words*2
        b[n0:n0] = lm.to_bytes(2, 'little') + len(ls).to_bytes(2, 'little'); b += ls; size['list'] += len(ls); size['pictures'] += len(w); b += w; frames.append(bytes(b)); info.append((ops, int((mode == 1).sum()), int((mode == 2).sum()), words, fi in scn))
    return frames, info, brr[:ua*36], size
