"""Smoke checks on actual screenshots, tolerant of GPU and map changes."""

from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageStat

root = Path(sys.argv[1])
groups = {
    (1152, 648): [f"view-{i}" for i in range(6)],
    (896, 512): [f"replay.{i}" for i in range(6)],
    (960, 540): ["night"],
    (390, 844): ["phone"],
    (1280, 480): ["replay.6"],
}
frames = {}
for size, names in groups.items():
    for name in names:
        im = Image.open(root / (name + ".png"))
        if im.size != size:
            raise ValueError(f"{name}: {im.size} instead of {size}")
        frame = im.convert("L")
        stats = ImageStat.Stat(frame)
        if stats.stddev[0] < 10 or not 10 < stats.mean[0] < 220:
            raise ValueError(f"check exposure of {name}")
        frames[name] = frame
if (
    ImageStat.Stat(frames["night"]).mean[0]
    >= 0.65 * ImageStat.Stat(frames["view-0"]).mean[0]
):
    raise ValueError("night lighting regression")
# The centre of the lead loop should change, the surroundings should stay.
delta = ImageChops.difference(frames["replay.0"], frames["replay.4"])
if ImageStat.Stat(delta.crop((575, 270, 660, 343))).mean[0] < 3:
    raise ValueError("missing cable")
if ImageStat.Stat(delta.crop((0, 0, 400, 126))).mean[0] > 6:
    raise ValueError("map moved during connection")
