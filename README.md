# Caught Red-Handed: The Guilty Cat

[![make.fun bounty](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.svg)](https://make.fun/c/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![rank](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/kunala23/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/rank.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![reward](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/kunala23/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/reward.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)

A wordless cartoon of a dramatically guilty cat sitting next to a freshly
knocked-over coffee mug, working very hard to look innocent: pupils dragged
sideways toward the mug, worried brows, flattened ears, one paw raised
mid-denial, a hopeful tilted halo, sweat drops, a puffed tail — and a trail
of coffee paw prints leading straight from the spill to the cat.

## How it works

`main.py` is a stdlib-only procedural rasteriser. It draws the whole scene
from coordinates (scanline ellipses and polygons, stamped thick lines and
arcs) at twice the final resolution, box-downsamples for smooth edges, and
writes a deterministic 1024×1024 PNG with a hand-rolled encoder. No image
assets, no fonts, no third-party packages.

## Run

```sh
python3 main.py            # writes /output/entry.png
ENTRY_OUT=entry.png python3 main.py
python3 test_entry.py      # signature, dimensions, size, determinism
```

## License

MIT — see [LICENSE](LICENSE).
