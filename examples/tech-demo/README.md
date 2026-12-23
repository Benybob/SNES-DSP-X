# Example: the tech demo

![Five shows and the results page](demo.png)

Five shows at 60 frames per second, with music and a voice. Everything that moves is worked out by the DSP
chip while you watch. It lasts about two minutes and repeats. [A short clip](demo.gif) (no sound).

**[Download the demo pack](https://github.com/Benybob/SNES-DSP-X/raw/main/examples/tech-demo/dspx-demo-pack.zip)**: this
demo and the [hardware test](../hardware-test/README.md), for Mesen and for a cartridge. How to start them:
[docs/run.md](../../docs/run.md).

D-pad: play with the show. A or Start: next show.

> Tested in Mesen 2.1.1 only. All five shows need the SNES to read the chip at full speed by DMA. Whether
> a real cartridge allows that is not known yet; if not, the picture breaks up. Run the hardware test first.

## The idea: the chip feeds the screen

The usual way to use a DSP is to ask, wait, and copy the answer to where it is needed. The chip is quick;
the copying is what costs. Here the SNES's DMA units take the answers straight from the chip's port
and put them into the picture registers, a few words on every screen line. The CPU sends some numbers at the start of a
frame and is then free.

| Show | What the chip does | How it reaches the screen | CPU left free |
| --- | --- | --- | --- |
| Solid 3D | turns, lights and outlines a box | two window ranges and three colours on every line. No picture of the box exists | 86% |
| Light and water | two moving light shapes, and water made of 48 springs | windows and scroll position on every line | 93% |
| Rolling hills | finds how far away the ground is on every line | a new Mode 7 matrix on every line, so the flat floor bends | 89% |
| 64 balls | turns, projects and sorts them by depth | DMA from the port into the sprite table | 96% |
| A real flag | cloth of 32 points and 52 threads, with wind and weight | DMA into the sprite table | 98% |
| The voice | a model of a throat, 1,000 bytes of data per second | sound blocks, ready for the sound chip | only used between shows |

"CPU left free" is measured by the ROM itself, and shown on the screen and on the results page. The music
driver runs on the sound chip and costs the CPU almost nothing.

## Worth copying

- **Solid 3D without drawing.** Two windows overlap to make three areas, and each area shows one colour.
  Changing the edges and colours on every line gives three shaded faces. The worst line takes 377 of
  about 483 chip steps.
- **Hills on Mode 7.** For each line the chip finds the ground that a ray from the eye hits first, and sends
  the matrix for that distance. It needs about 49 lines of time before the first answer, so the SNES keeps
  the sky lines itself.
- **Cloth without square roots.** Pulling a thread back to its length normally takes a square root and
  a division. Close to the right length, a few multiplications are enough.
- **Multiply and add in one step.** `mov` to `klr` or `klm` loads both factors at once, so a chain of
  products costs one instruction each. The kit's assembler has no names for these yet;
  [kit.py](kit.py) adds them.

The chip program uses 2,040 of 2,048 instructions and 732 of 1,024 table words, so this is about as much as one
program can hold. A game would pick one or two of these.

## Known flaws

- The flag is made of 16-pixel sprites and looks blocky where it folds.
- A screen line holds 17 of the balls. In 11 of 1,140 frames there are more, and some are cut off.
- The voice sounds like a robot.

## Build it

You need Python 3.11, numpy and Pillow, and Windows for its Arial font. Other versions of these may give slightly
different pictures.

```
python examples/tech-demo/make.py       the ROM, the chip program, and the Mesen file, in build/tech-demo
python examples/tech-demo/pack.py       the zip above (build the hardware test first)
```

| File | What it is |
| --- | --- |
| [chip.py](chip.py), [scenes.py](scenes.py) | the chip program: the box and the shared parts, then the other shows and the voice |
| [rom.asm](rom.asm) | the SNES program |
| [make.py](make.py) | what happens in each show, and the ROM layout |
| [art.py](art.py), [snd/](snd) | every picture, the song, the sound driver and the speech, all made for this demo. The speech starts as Windows text to speech |
| [voice.py](voice.py) | recordings to throat movements |
| [t_box.py](t_box.py), [t_scenes.py](t_scenes.py) | compare the shows with plain floating-point versions |

## What was tested

- About 450,000 words that came out of the chip in Mesen, from the first seconds of all five shows,
  against the chip model in this repository: no difference.
- Box: 0.4 to 1.1% of pixels differ from an exact drawing, all at the edges. Balls: within 0.51 pixels.
- Voice: Windows speech recognition picked the right sentences from a list with similar ones.
- Without the chip program the ROM shows a message and stops there.
