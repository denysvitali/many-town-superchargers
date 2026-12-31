"""Smoke checks on actual screenshots, tolerant of GPU and map changes."""

import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageStat

root = Path(sys.argv[1])
groups = {
    (1152, 648): [f"view-{i}" for i in range(7)],
    (896, 512): [f"replay.{i}" for i in range(6)] + ["replay.7"],
    (960, 540): ["night"],
    (390, 844): ["phone"],
    (1280, 480): ["replay.6"],
    (1200, 800): ["wordmark", "illuminated"],
    (1000, 800): ["grid"],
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

# Compare isolated bright/dark pixels in the live car region. The original
# cutaway produced over 500 outliers in this crop on SwiftShader.
live = frames["replay.6"].crop((130, 105, 1050, 360))
noise = ImageChops.difference(live, live.filter(ImageFilter.MedianFilter(3)))
if sum(noise.histogram()[95:]) > 300:
    raise ValueError("check for live camera cutaway artifacts")
if (
    ImageStat.Stat(ImageChops.difference(frames["replay.7"], frames["replay.0"])).mean[
        0
    ]
    < 10
):
    raise ValueError("illustrative fallback was not exercised")

# Project red pigment onto the horizontal axis. The close-up should show
# five separate letters even if the antialiasing varies across devices.
with Image.open(root / "wordmark.png") as image:
    panel = image.convert("RGB").crop((440, 310, 760, 435))
    columns = []
    for x in range(panel.width):
        pixels = (panel.getpixel((x, y)) for y in range(panel.height))
        columns.append(
            sum(r > 80 and r > 1.4 * g and r > 1.4 * b for r, g, b in pixels) >= 3
        )
    runs = "".join("1" if hit else "0" for hit in columns).split("0")
    if len([run for run in runs if len(run) >= 15]) != 5:
        raise ValueError("check V4 lettering and panel UVs")

# In the actual connected scene the mark is about 50 px wide and in
# shadow. The old offset strokes disappear against the panel at this scale.
with Image.open(root / "replay.1.png") as image:
    panel = image.convert("RGB").crop((555, 95, 627, 155))
    red = sum(
        count
        for count, (r, g, b) in panel.getcolors(panel.width * panel.height)
        if r > 80 and r > 1.35 * max(g, b)
    )
    if red < 40:
        raise ValueError("V4 lettering lost in connected view")

# Identical optics. All five glyphs must emit light in the night frame.
# Keep the white face outside the logo free of red contamination.
with Image.open(root / "illuminated.png") as image:
    panel = image.convert("RGB")
    centres = [504, 552, 600, 648, 696]
    for x in centres:
        crop = panel.crop((x - 16, 338, x + 16, 390))
        hot = sum(
            count
            for count, (r, g, b) in crop.getcolors(32 * 52)
            if r > 180 and r > max(g, b) * 1.55
        )
        if hot < 40:
            raise ValueError(f"missing illuminated letter at {x}")
    if ImageStat.Stat(panel.crop((500, 418, 700, 480))).mean[0] > 110:
        raise ValueError("excess V4 glow on enclosure")

if len(sys.argv) > 2:
    features = Path(sys.argv[2])
    for name in ["after-dark", "last-light", "enamel", "charging.0", "charging.1"]:
        with Image.open(features / (name + ".png")) as image:
            height = 1080 if name.startswith("charging") else 900
            if image.size != (1920, height):
                raise ValueError(f"wrong still size for {name}")
            if height == 1080:
                # Native replay ignores the night flag without live lighting.
                # Check the sky separately from red tail lamps on the car.
                sky = image.crop((0, 0, 1920, 160)).convert("L")
                if ImageStat.Stat(sky).mean[0] > 125:
                    raise ValueError(f"expected a night sky in {name}")
            if name == "charging.0":
                letters = image.crop((1280, 150, 1530, 255)).convert("RGB")
                if sum(letters.getchannel("R").histogram()[180:]) < 60:
                    raise ValueError("unlit logo in connected night view")
