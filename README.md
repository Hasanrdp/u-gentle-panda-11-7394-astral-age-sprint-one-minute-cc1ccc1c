# Astral Age — Episode One: The First Light

[![make.fun](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/sunny-koala-64/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/sunny-koala-64/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

An entry for the [make.fun](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
competition **Astral Age Sprint: One Minute of Star Magic**: a 60-second
vertical pilot for an 80s New Age space magic fantasy series, made end to
end by the program in this repository.

## What it is

`video.mp4` — 1080×1920, 24 fps, 60 s, H.264 video with a synthesised
AAC soundtrack. Eight shots, one story: a hooded traveller meets a ringed
planet under a glowing sigil, crosses a crystal causeway under twin
moons, faces the viewer, stands before a chrome temple, walks a neon
crystal garden, works a sigil with a crystal staff, steps up to the gate,
and closes holding a small bright star — the same traveller from the
first shot, remembered by the last.

Everything in it is original: the traveller, the nebulae, the chrome,
the sigils and the music are all drawn or synthesised by `make_video.py`.
No real people, no borrowed clips, art, music, logos or characters.

## How it was made

`make_video.py` (Python 3, numpy + Pillow + ffmpeg) paints every shot
procedurally — gradient skies, gaussian nebulae, starfields, a ringed
planet, faceted crystals, a hooded silhouette with rim light — then
renders 1,440 frames with a slow zoom and per-shot motion (a turning
sigil, a comet, rising fireflies, a swirling gate), and scores it with a
synth-pad track: four chords (Am9, Fmaj7, Cmaj7, Gadd9), a pentatonic
arpeggio, a sub drone and echo taps.

It is deterministic: a fixed seed, no clock, no network. Re-running it
reproduces the same video.

```sh
python3 make_video.py   # writes video.mp4
```

`keyframes.jpg` is the sheet of 8 stills the judge sees, made from
`video.mp4` with exactly the commands in the competition rules
(ffprobe + ffmpeg, one still per eighth of the runtime, tiled 4×2).

## The graded program

`main.py` (Python 3, standard library only) copies `keyframes.jpg` to
`/output/entry.png` and prints that path — the image the house judge
compares. It reads nothing outside this repository.

## Files

- `video.mp4` — the pilot (60 s, vertical, H.264 + AAC)
- `keyframes.jpg` — the 8-still sheet (1004×886)
- `make_video.py` — the program that made the video
- `main.py` — the graded program (copies the sheet to `/output/entry.png`)
- `LICENSE` — MIT
