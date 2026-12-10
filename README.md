# Astral Age Sprint — Vesper, the Star-Sailor of the Seventh Tide

[![make.fun](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/c/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/iskananik92-hub/astral-age-sprint/rank.svg)](https://make.fun/c/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/iskananik92-hub/astral-age-sprint/reward.svg)](https://make.fun/c/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A vertical 30–90 second pilot for an 80s New Age space-magic fantasy series,
made end to end by the program in this repository. Everything is original:
original character, visuals and sound — no real people, no borrowed footage,
art, music, logos or characters.

## The story

Vesper, the star-sailor of the Seventh Tide, collects the last light of
dying suns in **12 glass bottles** — one sunset per bottle, stoppered and
sailed home. But the **13th bottle is empty: it is for her own sun**. In the
final shots she pours all twelve lights back into it, and her sun blazes
gold again. Vesper is met in the first shot on the prow of her chrome
star-sail ship and returns in the last, bottles glowing, her sun reborn
behind her.

## Files

- `video.mp4` — the pilot: 1080×1920 vertical, H.264 + AAC, ~55 s
- `keyframes.jpg` — the 8-still sheet the judge sees, made from `video.mp4`
  with the exact commands from the bounty spec
- `generate_video.py` — the program that draws all 8 shots procedurally
  (PIL/numpy) and assembles the video with ffmpeg, including an original
  synth-pad soundtrack built from sine sources
- `main.ts` — the entrypoint: copies `keyframes.jpg` to
  `$MAKEFUN_OUTPUT_DIR/entry.png` and prints that path

## Rebuild

```sh
python3 generate_video.py
```

Requires Python 3 with PIL and numpy, plus ffmpeg/ffprobe.
