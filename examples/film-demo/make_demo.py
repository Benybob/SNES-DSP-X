"""The film demo itself: 3 seconds of credits and 29 seconds of Big Buck Bunny.

python make_demo.py BigBuckBunny_640x360.m4v [--ffmpeg PATH]

The film: https://download.blender.org/peach/bigbuckbunny_movies/BigBuckBunny_640x360.m4v.zip
(c) copyright 2008, Blender Foundation / www.bigbuckbunny.org, CC BY 3.0
"""
import sys
import numpy as np
import make_film
from kit import font
MARK = {'.': [0, 0, 0, 0, 0, 0, 0x60, 0x60], '-': [0, 0, 0, 0x78, 0, 0, 0, 0]}
def text(im, c, r, s, col):
    for k, ch in enumerate(s):
        g = MARK.get(ch) or (font.CHR[(ord(ch)-32)*16:(ord(ch)-32)*16+16:2] if hasattr(font, 'CHR') else font._ART.get(ch, bytes(8)))
        for y in range(8):
            for x in range(8):
                if g[y] >> 7-x & 1: im[r*8+y, (c+k)*8+x] = col
def demo(v, a):
    """v, a: 30 seconds from 391 s on"""
    card = np.zeros((96, 160, 3), np.uint8); W, G = (240, 240, 240), (150, 150, 150)
    for r, s, col in ((1, 'BIG BUCK BUNNY', W), (3, 'COPYRIGHT 2008', G), (4, 'BLENDER FOUNDATION', G), (5, 'WWW.BIGBUCKBUNNY.ORG', G), (7, 'LICENSE CC BY 3.0', G), (8, 'CUT AND RESIZED', G), (10, 'PLAYED WITH DSP-X', W)): text(card, (20-len(s))//2, r, s, col)
    n = 349; v = v[:n]; a = a[:n*make_film.HZ//12].copy()                            # ends at a scene cut; the next second is too busy for 12 fps
    a[:1100] *= np.linspace(0, 1, 1100); a[-6000:] *= np.linspace(1, 0, 6000)
    return np.concatenate([np.repeat(card[None], 36, 0), v]), np.r_[np.zeros(3*make_film.HZ), a].astype('<i2').astype(float)
SET = dict(name='Film Demo', q=4.5, small=.17, head='DSP-X FILM DEMO', credit='BIG BUCK BUNNY CC BY', title='FILM DEMO')
if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    ff = sys.argv[sys.argv.index('--ffmpeg')+1] if '--ffmpeg' in sys.argv else 'ffmpeg'
    make_film.film(*demo(*make_film.read_video(sys.argv[1], 391, 30, ff)), **SET)
