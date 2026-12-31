"""Build a local side-by-side review from checked renderer output."""

import sys
from pathlib import Path

root = Path(sys.argv[1])
html = [
    """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Arbedo-Castione · Render review</title>
<style>
body{background:#10161c;color:#dee7ee;font:16px/1.5 system-ui;margin:4%;max-width:1800px}
h2{margin:2em 0 .4em}p{max-width:85ch;color:#b4c4ce}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(440px,100%),1fr));gap:16px}
figure{margin:0}img{width:100%;object-fit:contain;max-height:75vh}a{color:#8bded3}figcaption{font-size:14px;margin-bottom:12px}
</style>
<p>SWITZERLAND &nbsp; / &nbsp; 46.2327° N &nbsp; 9.0400° E</p>
<h1>Arbedo-Castione · Native render review</h1>
<p>many-town and fsdviz share a local map store. The driver inputs, movement, host selection and connection signal are synthetic. Select a picture to inspect it at full resolution.</p>"""
]


def pair(title, description, *items):
    html.append(f"<h2>{title}</h2><p>{description}</p><section>")
    for name, label in items:
        file = name + ".png"
        if not (root / file).is_file():
            raise FileNotFoundError(file)
        html.append(
            f'<figure><figcaption>{label}</figcaption><a href="{file}"><img loading="lazy" src="{file}" alt="{label}"></a></figure>'
        )
    html.append("</section>")


if (root / "previous-v4.png").exists():
    pair(
        "V4 revision",
        "Same car, post and camera in fsdviz. Compare the panel lettering, silhouette and cable outlet.",
        ("previous-v4", "Previous model"),
        ("replay.1", "Revised model"),
    )
pair(
    "Enamel and illuminated lettering",
    'Same camera, different lighting. The red inserts share the panel curvature. Compare the proportions with the <a href="https://voltflow.fr/medias/tesla-supercharger-v4-500-kw.webp">daylight photograph</a>. Night brightness is approximate.',
    ("wordmark", "Daylight"),
    ("illuminated", "Night · map lamps on"),
)
pair(
    "Panel and cable",
    'The red lettering follows the curved enamel. Compare the <a href="https://forum.supercharge.info/t/supercharger-arbedo-castione-switzerland/2934/4">completed installation</a> with the <a href="https://www.rexelenergy.com/uploads/1/0/4/4/10445827/tesla_supercharger_datasheet.pdf#page=4">V4 dimensions</a>. The shell profile and letter spacing are approximate.',
    ("wordmark", "many-town · fixed equipment"),
    ("replay.6", "fsdviz · live camera preset with movable leads"),
)
pair(
    "Original and mapped",
    "Same camera and synthetic seven-stall connection. The first frame uses the original fsdviz placement algorithm with the map disabled. The second uses OSM nodes and the selected pedestal.",
    ("replay.7", "fsdviz · illustrative row"),
    ("replay.0", "fsdviz · mapped row"),
)
pair(
    "Connection",
    "The host selects the fourth mapped pedestal from the north. Compare the position of the posts and car between frames.",
    ("replay.0", "Charging"),
    ("replay.4", "Disconnected"),
)
pair(
    "Physical detail",
    'The cable leaves the opposite side from the cradle. The terminal and lead curve are estimates. Compare with the <a href="https://forum.supercharge.info/t/supercharger-arbedo-castione-switzerland/2934">site photographs</a>.',
    ("replay.1", "Pedestal and active lead"),
    ("replay.2", "Charge port"),
)
if (root / "swissimage.png").exists():
    pair(
        "Swiss aerial comparison",
        "The two views share the same ground centre, grid heading and nominal ground extent. The viewer uses perspective, so roofs appear displaced. Cars obscure the pavement in the 2024 aerial. It predates the present installation and cannot verify pedestal placement.",
        (
            "swissimage",
            "SWISSIMAGE 2024 · Source: Federal Office of Topography swisstopo",
        ),
        ("grid", "many-town · LV95 grid north · 100 × 80 m"),
    )
pair(
    "Location",
    "The seven posts have individual mapped positions. Paving beyond the row follows the visible parking strip. The model omits non-charging bay markings, roof planting, some street furniture and electrical equipment.",
    ("grid", "Railway, road, parking strip and hotel"),
    ("view-2", "Overhead · heading 334°"),
)
pair(
    "Hotel roofline",
    "The front roof is at 254.19 m and the rear tiers rise to 260.81 m and 264.12 m LN02. Rectangles simplify the actual 3D footprint. The window spacing is approximate.",
    ("view-6", "Elevated view"),
    ("view-3", "Street elevation"),
)
pair(
    "Arrival",
    "Distant industrial features are incomplete. Other nearby charging networks retain their generic many-town geometry.",
    ("view-4", "Approach"),
    ("view-5", "Entry area"),
)
pair(
    "Station",
    "The explorer shows fixed hardware. The fsdviz scene also renders the movable cables.",
    ("view-0", "From the aisle"),
    ("view-1", "Along the row"),
)
pair(
    "Manoeuvre",
    "The synthetic replay has no parking sensor stream.",
    ("replay.5", "Reversing"),
    ("replay.3", "Driver side"),
)
live = [("replay.6", "Current default camera")]
if (root / "default-live.png").exists():
    live.insert(0, ("default-live", "Earlier camera with foreground cutaway"))
pair(
    "Automotive viewport",
    "Synthetic live mode at 1280 × 480. The mapped preset looks from the aisle. No camera gesture is scripted.",
    *live,
)
pair(
    "Lighting and aspect ratio",
    "Night lighting is incomplete. The portrait render checks framing only.",
    ("night", "Night"),
    ("phone", "Portrait · 390 × 844"),
)
html.append("""<p>© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> · ODbL 1.0.
Terrain and backdrop via <a href="https://mapterhorn.com/attribution/">Mapterhorn and its providers</a>.
Source: Federal Office of Topography <a href="https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices">swisstopo</a> · SWISSIMAGE 2723-1121 and swissBUILDINGS3D 1313-22.</p>""")
(root / "index.html").write_text("\n".join(html))
