"""Any video -> a SNES ROM that plays it, unpacked by the DSP chip.

python make_film.py VIDEO [--start 0:30] [--seconds 30] [--quality 7] [--name "MY FILM"]

Needs Python with numpy, ffmpeg, and a C# compiler for the sound (Windows has one; elsewhere: Mono's mcs).
The result is in build/film-demo. Only share films that you may share.
"""
import os; os.environ['OMP_NUM_THREADS'] = os.environ['OPENBLAS_NUM_THREADS'] = '1'
import argparse, glob, shutil, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
from kit import H, O
FPS = 12; HZ = 11025; W, HT = 160, 96

def read_video(video, start, seconds, ffmpeg):
    """-> frames [n][96][160][3], sound. The picture is cut to the shape of the window, 1.83 : 1."""
    t = ['-ss', str(start)] + (['-t', str(seconds)] if seconds else [])
    def run(a): return subprocess.run([ffmpeg, '-v', 'error', *t, '-i', video, *a, '-'], check=True, capture_output=True).stdout
    v = run(['-an', '-vf', "crop='min(iw,ih*1.83)':'min(ih,iw/1.83)',scale=160:96:flags=area,fps=12", '-f', 'rawvideo', '-pix_fmt', 'rgb24'])
    try: a = run(['-vn', '-ac', '1', '-ar', str(HZ), '-f', 's16le'])
    except subprocess.CalledProcessError: a = b''                                  # no sound in it
    return np.frombuffer(v, np.uint8).reshape(-1, HT, W, 3), np.frombuffer(a, '<i2').astype(float)

def cuts(v):
    """Where a new scene starts: a big change that also changes the mix of colours. A scene has at least 4 frames."""
    m = np.array([f.reshape(12, 8, 20, 8, 3).mean((1, 3)) for f in v]); d = np.abs(np.diff(m, axis=0)).mean((1, 2, 3)); n = len(d)
    near = np.array([np.median(np.r_[d[max(0, i-6):i], d[i+1:i+7]]) if n > 1 else 0 for i in range(n)])
    def hist(f): g = (f >> 5).astype(int); return np.bincount((g[..., 0] << 6 | g[..., 1] << 3 | g[..., 2]).ravel(), minlength=512)/(W*HT)
    change = lambda i: np.abs(hist(v[i])-hist(v[i+1])).sum()/2                      # 0 same colours .. 1 all different
    c = [i+1 for i in range(n) if d[i] > 5 and change(i) > (.2 if d[i] > 14 else .25) and (d[i] > 14 or (d[i] > 4*near[i]+2 and d[i] >= d[max(0, i-2):i+3].max()))]
    return [0] + [a for a, b in zip(c, c[1:]+[n+99]) if b-a >= 4 and a >= 4]

def scene(job):
    import encode, pack
    k, v, q = job; t = time.time(); best = None
    while True:                                                                    # fine steps cut off very sharp things, such as text: bigger ones may look better
        new = encode.run(v, q, pack.BITS)
        if best and new[2] <= best[0][2]: break
        best = new, q
        if new[3] < .1 or q >= 14: break
        q = min(q*1.5, 14)
    (out, sc, db, _), q = best
    return k, out, sc, f'scene {k}: {len(v)} frames, steps {q:.1f}, {db:.1f} dB, {time.time()-t:.0f} s'

def pictures(v, q, jobs, log=print):
    c = cuts(v); log(f'{len(v)} frames, {len(c)} scenes'); J = [(k, v[a:b], q) for k, (a, b) in enumerate(zip(c, c[1:]+[len(v)]))]; J.sort(key=lambda j: -len(j[1])); R = {}
    with Pool(jobs) as p:
        for k, out, sc, text in p.imap_unordered(scene, J, 1): R[k] = out, sc; log(text)
    out, sc = [], []
    for k in range(len(c)): sc += [{**s, 'frame': c[k]+s['frame']} for s in R[k][1]]; out += R[k][0]
    return out, sc

def sound(a, small):
    """-> the SNES's own sound format, one byte per block that says how the chip unpacks it"""
    exe = O/'SoundEnc.exe'; src = H/'sound'/'SoundEnc.cs'; run = [str(exe)] if os.name == 'nt' else ['mono', str(exe)]
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        cc = sorted(glob.glob(os.environ.get('WINDIR', 'C:/Windows') + '/Microsoft.NET/Framework64/v4*/csc.exe')) or [shutil.which('mcs') or sys.exit('No C# compiler found (csc or mcs).')]
        subprocess.run([cc[-1], '-nologo', '-o+', f'-out:{exe}', str(src)], check=True, stdout=subprocess.DEVNULL)
    a = np.r_[a, np.zeros(-len(a) % 64 + (64 if not len(a) else 0))]*(.85*32767/max(np.abs(a).max() if len(a) else 1, 1))          # as loud as it goes without clipping
    np.clip(np.round(a), -32768, 32767).astype('<i2').tofile(O/'sound.s16')
    subprocess.run([*run, str(O/'sound.s16'), str(O/'sound.brr'), str(small), '0.7', '0.9', str(H/'tables'/'sound_bits.txt'), '5168', '225'], check=True, stdout=subprocess.DEVNULL)
    return (O/'sound.brr').read_bytes(), (O/'sound.brr.md').read_bytes()

def in_time(info):
    """Estimated from times measured in Mesen: ms per frame, and frames that will be late"""
    ms = np.array(info, float)@MS[1:] + MS[0]; P = 5/60.0988*1000; show = []; done = 0; late = 0
    for i, t in enumerate(ms):                                                     # one frame is made ahead of the one that waits
        done = max(done, show[i-2] if i > 1 else 0) + t; due = show[-1]+P if show else done+40; late += done > due; show.append(max(due, done))
    return ms, late
MS = np.array([7.0882, 0.2961, -0.1508, 0.2087, 0.0264, 4.0241])          # start, copy orders, moved, new, words, new palette

def film(v, a, name, q=7, small=.17, head='DSP-X FILM', credit='', title='FILM', smooth=False, jobs=None, out=None, log=print):
    import pack, rom
    jobs = jobs or max(1, min(8, (os.cpu_count() or 2)-1)); o, sc = out or pictures(v, q, jobs, log); brr, modes = sound(a, small)
    frames, info, used, size = pack.pack(o, sc, brr, modes); sec = len(frames)/FPS
    cart, chipbin, n = rom.build(frames, info, head, credit, title, smooth); ms, late = in_time(info)
    (O/f'DSPX {name}.sfc').write_bytes(cart); (O/f'DSPX {name} (Mesen).sfc').write_bytes(cart+chipbin); (O/'DSPXFILM.BIN').write_bytes(chipbin)
    log(f'{sum(map(len, frames))/1024:.0f} KB in a {n/2**20:g} MB ROM, ' + ', '.join(f'{k} {b/1024/sec:.2f}' for k, b in size.items()) + ' KB/s')
    log(f'about {ms.mean():.0f} ms per frame of {5/60.0988*1000:.0f}, slowest {ms.max():.0f}; ' + (f'about {late} frames will be LATE: use a higher number for --quality' if late else 'no late frames expected'))
    log(f'written to {O}'); return o, sc, frames, info, used

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0]); p.add_argument('video'); p.add_argument('--start', default='0'); p.add_argument('--seconds'); p.add_argument('--name', default='Film')
    p.add_argument('--quality', type=float, default=7, help='size of a step: 4.5 best, 7 good, 14 small'); p.add_argument('--sound', type=float, default=.17, help='0.17 good, 0.4 smaller'); p.add_argument('--ffmpeg', default='ffmpeg'); p.add_argument('--jobs', type=int)
    x = p.parse_args(); v, a = read_video(x.video, x.start, x.seconds, x.ffmpeg)
    if not len(v): sys.exit('No frames in that part of the video.')
    film(v, a, x.name, x.quality, x.sound, head=x.name.upper()[:28], jobs=x.jobs)
