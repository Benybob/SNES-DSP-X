# Example: a video player

![Four frames as the SNES shows them](dspx-film-demo.png)

Full-motion video with sound, played from the ROM. The DSP chip unpacks the picture and the sound.
This demo shows 29 seconds of *Big Buck Bunny* in a 1 MB ROM. [A moving piece of it](dspx-film-demo.gif),
[all of it with sound](dspx-film-demo.mp4).

**[Download the film demo](https://github.com/Benybob/SNES-DSP-X/raw/main/examples/film-demo/dspx-film-demo.zip)**, for
Mesen and for a cartridge. How to start it: [docs/run.md](../../docs/run.md). The chip program is `DSPXFILM.BIN`.

> Tested in Mesen 2.1.1 only. The player needs the SNES to read the chip at full speed by DMA. Whether a real
> cartridge allows that is not known yet; if not, the picture breaks up.

| | |
| --- | --- |
| Picture | 160x96, stretched to the full width; 256 colors, chosen again for every scene |
| Frames | 12 per second |
| Sound | 11 kHz, one voice of the sound chip |
| Size of this demo | about 17 KB per second: 13.5 picture, 3.5 sound |
| Time per frame | 39 ms on average, 137 ms at most, of 83 ms (one frame is made ahead) |
| Late frames | 0 of 385 |

At lower quality a film takes 9 to 12 KB per second. That is about 5 to 7 minutes in a 4 MB ROM.

## Make your own

```
python make_film.py video.mp4 --start 1:20 --seconds 30 --name "My Film"
```

You need Python 3.11 or newer with numpy, [ffmpeg](https://ffmpeg.org), and a C# compiler for the sound part. Windows
has one built in; elsewhere, Mono's `mcs` should do, but that has not been tried. The result is in `build/film-demo`.

- `--quality 7` is the size of the steps: 4.5 looks best, 14 is smallest.
- The script estimates the time per frame and says how many frames would be late. A new scene is no problem,
  but many completely new frames in a row are.
- A film may use up to 4 MB. The player has code for larger ROMs, but Mesen never offers the chip and
  more than 4 MB together, so that has not been tested.
- **Share only films that you may share.** Most films and shows are not yours to give away, not even 30 seconds.

`make_demo.py` builds this demo from Blender's own file.

## Who does what

A frame is 240 blocks of 8x8 dots. For every block the film says one of three things:

1. **It stays.** Nothing happens.
2. **It moved**, up to 7 dots in any direction. The SNES copies it from the frame before. That costs two or three
   bytes of ROM, often shared by many blocks.
3. **It is new.** The chip makes it from a few numbers, as in a JPEG picture.

For a new block, the chip:

- reads the packed bits and turns them back into up to 64 frequencies
- turns the frequencies into 64 brightness levels: sums of products, first down, then across
- adds a dither pattern, so 16 levels look like more
- puts one of 16 colour ramps on each quarter of the block
- hands out 32 finished words, which DMA carries to work RAM

The sound is packed too. Between two blocks the chip unpacks it into the sound chip's own format. The SNES only
passes it on.

The screen is in Mode 7, because there a dot is simply one byte. All of the next frame is uploaded in the black bars
above and below the picture, where the screen is switched off.

The picture follows the sound: when the two drift apart, a frame stays for 4 or 6 screen refreshes instead of 5.

## Worth copying

- **A multiply and add in one step.** The transform is nothing but sums of products. With `klr`, the chip loads both factors
  and adds the last product in a single instruction. The kit's assembler has no name for it yet; [kit.py](kit.py) adds it.
- **The even and odd halves.** Each half of a sum is used twice, for a dot and for its mirror image. That is half the work.
- **Code tables as code.** The codes of the picture are a tree of jumps, not a table. It is long, but quick.
- **Colour ramps that change tint.** A ramp has 16 brightness levels, but its colour may change from dark to bright.
  [encode.py](encode.py) fits the ramps to each scene. That gave more quality than finer steps did.

The chip program uses 2,036 of 2,048 instructions and all of its table, so nothing else fits beside it.

## Known flaws

- Big smooth areas such as the sky show bands.
- Fast movement looks soft, and colours have a resolution of 4x4 dots.
- Many new frames in a row are too much for 12 per second. The demo stops just before such a place.
- Any button except the D-pad switches an experimental smoothing on. It moves the picture half a dot on every other
  refresh, and looks like vibration on many screens. It is off at the start.

## Files

| File | |
| --- | --- |
| `make_film.py` | the whole way from a video to a ROM |
| `make_demo.py` | this demo, with its credits |
| `encode.py` | decides what every block does, and fits the colours |
| `pack.py` | writes the bits; also the description of the format |
| `fmt.py` | the chip's arithmetic, exactly, for the encoder |
| `chip.py` | writes the chip program |
| `player.asm`, `rom.py` | the SNES part, and the ROM around it |
| `sound/` | the sound encoder and the sound chip's program |
| `tables/` | the codes. They are part of the chip program |

## Credits

The film is part of *Big Buck Bunny*, (c) copyright 2008, Blender Foundation / [www.bigbuckbunny.org](https://www.bigbuckbunny.org),
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). About 29 seconds were cut out, made smaller, reduced in colours and frame rate,
and converted for the SNES; a credit card was added in front. This applies to the ROMs, the video and the pictures here. The
Blender Foundation has nothing to do with this demo.

The player, the chip program and the tools are part of DSP-X, [MIT license](../../LICENSE).
