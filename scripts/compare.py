"""Measure native frames at the original photo resolutions. No photo downloads."""

import base64
import math
import sys
from pathlib import Path

from PIL import Image


def locate(image, x, y, width):
    # Centre of the bounding box of visible red strokes. Limit windows so
    # the tail lamps and the other posts cannot pull the result sideways.
    radius = width // 2 + (12 if width <= 22 else 23)
    half = max(8, width // 5)
    left, top = x - radius, y - half
    crop = image.crop((left, top, x + radius, y + half))
    red = []
    for j in range(crop.height):
        for i in range(crop.width):
            r, g, b = crop.getpixel((i, j))
            if r > g + 14 and r > b + 12 and g <= b + 9:
                red.append((left + i, top + j))
    if len(red) < 8:
        raise ValueError(f"No legible red mark near {x}, {y}")
    xs, ys = zip(*red)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return cx, cy, max(xs) - min(xs) + 1


# Visual control points at original resolution, nearest first. The two
# photos are independent views from different dates and different cameras.
views = [
    (
        "parked",
        "Parking area",
        "Megatron",
        4,
        "9a0f877204c16f868ba262593aa6f69f46629b36",
        (1920, 1440),
        [(1659, 415, 132), (1180, 408, 80), (990, 405, 57), (887, 404, 45)],
        "The photographed car appears to be a facelift Model S. The render uses the shorter Model 3 Highland with its cable stowed. The logo has stronger contrast and less tilt. The truck, road traffic and temporary items are absent. Cable use is unknown in the photograph.",
    ),
    (
        "road",
        "Roadside",
        "Teslari",
        1,
        "e1f4cba3dba15b10e20adc2f8e4a31f39b2f39b9",
        (1280, 891),
        [
            (1107, 436, 61),
            (834, 501, 44),
            (684, 536, 37),
            (591, 559, 30),
            (527, 574, 26),
            (482, 585, 22),
            (445, 592, 19),
        ],
        "The photograph shows construction. The map shows the completed installation. The wall, hotel and terrain are approximate. Weather, traffic, construction materials and windshield framing differ.",
    ),
]


def build(root):
    body = [
        """<!doctype html><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <meta name="referrer" content="no-referrer">
    <title>Arbedo-Castione · Camera comparison</title>
    <style>
    body{font:16px/1.5 system-ui;background:#14181c;color:#f1f3f4;margin:3vw}
    p{max-width:82em;color:#bfc8ce}a{color:#91d5ee}
    section{display:grid;grid-template-columns:1fr 1fr;gap:1em}
    figure{margin:0;min-width:0}img{width:100%;display:block}
    .photo{position:relative;overflow:hidden;background:#262f38}
    .photo img{position:absolute;inset:0}
    .lens{aspect-ratio:4;overflow:hidden;position:relative;margin-top:1em}
    .lens img{position:absolute;max-width:none}
    input{accent-color:#9ed6ee;vertical-align:middle;width:50%}
    article{margin:2em 0 4em}
    table{border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:14px}
    th,td{padding:.3em .65em;text-align:right;border-bottom:1px solid #38414a}
    @media(max-width:680px){section{grid-template-columns:1fr}table{font-size:12px}th,td{padding:.3em}}
    </style>
    <h1>Arbedo-Castione · Camera comparison</h1>
    <p>Photo links load from the Supercharge.info forum. The renders are embedded.
    Each pair uses the same image dimensions and the same crop for the logo detail.
    Move the slider to fade the photograph over the render. The cameras are fitted estimates.
    No image warping or post relocation.</p>"""
    ]
    for name, title, author, post, digest, size, points, note in views:
        path = root / (name + ".png")
        im = Image.open(path).convert("RGB")
        if im.size != size:
            raise ValueError(f"wrong dimensions for {name}")
        w, h = size
        data = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
        ref = f"https://forum.supercharge.info/uploads/default/original/2X/{digest[0]}/{digest}.jpeg"
        link = f"https://forum.supercharge.info/t/supercharger-arbedo-castione-switzerland/2934/{post}"
        x, y, width = points[0]
        span = width * 2

        def column(label, url, overlay, w=w, h=h, x=x, y=y, span=span):
            return f"""<figure><figcaption>{label}</figcaption>
            <div class="photo" style="aspect-ratio:{w}/{h}"><img src="{url}" alt="{label}">{overlay}</div>
            <div class="lens"><img src="{url}" alt="Nearest wordmark"
            style="width:{100 * w / span}%;left:{50 - 100 * x / span}%;top:{50 - 400 * y / span}%"></div></figure>"""

        # Use the identical uncropped source in both elements.
        body.append(f"""<article><h2>{title} · {w} × {h}</h2>
            <p><a href="{link}">{author} on Supercharge.info</a> · <a href="{ref}">Original photo</a></p>
            <section>{column("Photograph", ref, "")}{column("Native render", data, f'<img class="overlay" src="{ref}" alt="" style="opacity:0">')}</section>
            <p><label>Photo overlay <input type="range" min="0" max="100" value="0"
            oninput="this.closest('article').querySelector('.overlay').style.opacity=this.value/100"></label></p>
            <p>{note}</p><table><tr><th>Post</th><th>Photo (px)</th><th>Render (px)</th><th>Offset (px)</th><th>Width (px)</th></tr>""")
        for i, (u, v, d) in enumerate(points, 1):
            cx, cy, span_px = locate(im, u, v, d)
            error = math.hypot(cx - u, cy - v)
            print(name, i, cx, cy, span_px, round(error, 1))
            # The closest lettering is wide enough for tighter limits.
            tolerance = 6 if i == 1 else 22
            width_error = 0.09 if i == 1 else 0.35
            if error > tolerance or abs(span_px / d - 1) > width_error:
                raise ValueError(f"check {name} post {i}")
            body.append(
                f"<tr><td>{i}</td><td>{u}, {v}</td><td>{cx:g}, {cy:g}</td><td>{error:.1f}</td><td>{d} → {span_px}</td></tr>"
            )
        body.append("</table></article>")
    body.append("""<p>Nearest to farthest. Photo marks were read by eye.
    Render marks are centres of red pixel bounds, measured from top left.
    Widths run from photograph to render. The same marks informed the camera fit, so offsets measure framing only.
    Render map data © OpenStreetMap contributors, ODbL. Source: Federal Office
    of Topography swisstopo. Terrain via Mapterhorn.</p>""")
    (root / "index.html").write_text("".join(body))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
