"""Render the GLBs in Cycles at the reviewed photo cameras. Needs bpy, see README."""

import argparse
import json
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from PIL import Image
from vehicle_fit import REFERENCES, basis

STEM = {"model3": "highland-white", "cybercab": "cybercab"}


def scene(glb, samples, threads):
    """Neutral daylight. The sky gives paint and glass a horizon to reflect."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.cycles.caustics_reflective = s.cycles.caustics_refractive = False
    # Blender counts host cores and ignores a container's CPU quota.
    s.render.threads_mode, s.render.threads = "FIXED", threads
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = -2.4
    world = bpy.data.worlds.new("sky")
    s.world = world
    world.use_nodes = True
    sky = world.node_tree.nodes.new("ShaderNodeTexSky")
    sky.sun_elevation, sky.sun_rotation = 0.75, 0.6
    sky.sun_size, sky.sun_intensity = 0.12, 0.35
    background = world.node_tree.nodes["Background"]
    world.node_tree.links.new(sky.outputs[0], background.inputs[0])
    bpy.ops.mesh.primitive_plane_add(size=200)
    ground = bpy.data.materials.new("asphalt")
    ground.use_nodes = True
    shader = ground.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.13, 0.13, 0.135, 1)
    shader.inputs["Roughness"].default_value = 0.85
    bpy.context.object.data.materials.append(ground)
    return s


def aim(s, view, scale):
    """Vehicle forward, left, up becomes Blender Y, -X, Z after the glTF import."""
    eye, right, down, forward = basis(view["pose"])
    f, cx, cy = view["pose"][-3:]
    w, h = view["size"]

    def world(p):
        return Vector((-p[1], p[0], p[2]))

    axes = [world(right), -world(down), -world(forward)]
    lens = bpy.data.cameras.new(view["view"])
    lens.sensor_width = 36
    lens.lens = 36 * f / w
    lens.shift_x, lens.shift_y = (w / 2 - cx) / w, (cy - h / 2) / w
    camera = bpy.data.objects.new(view["view"], lens)
    rotation = Matrix(axes).transposed().to_4x4()
    camera.matrix_world = Matrix.Translation(world(eye)) @ rotation
    s.collection.objects.link(camera)
    s.camera = camera
    s.render.resolution_x, s.render.resolution_y = round(w * scale), round(h * scale)


def crop(s, view, box):
    """Limit the render to left, top, width, height in reference pixels."""
    s.render.use_border = s.render.use_crop_to_border = bool(box)
    if box:
        (w, h), (x, y, dx, dy) = view["size"], box
        s.render.border_min_x, s.render.border_max_x = x / w, (x + dx) / w
        s.render.border_min_y, s.render.border_max_y = 1 - (y + dy) / h, 1 - y / h


def beside(photo, render, dest, view, box):
    """Stack the photograph above the render."""
    x, y, w, h = box or (0, 0, *view["size"])
    with Image.open(photo) as a, Image.open(render) as b:
        k = a.width / view["size"][0]
        a = a.convert("RGB").crop([round(k * v) for v in (x, y, x + w, y + h)])
        a = a.resize(b.size, Image.Resampling.LANCZOS)
        sheet = Image.new("RGB", (b.width, b.height * 2))
        sheet.paste(a)
        sheet.paste(b.convert("RGB"), (0, b.height))
        sheet.save(dest, quality=92)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("views", nargs="*", help="view names, all by default")
    parser.add_argument("--models", type=Path, default=Path("out/vehicles"))
    parser.add_argument("--photos", type=Path, default=Path("out/photos"))
    parser.add_argument("--output", type=Path, default=Path("out/cycles"))
    parser.add_argument("--samples", type=int, default=12)
    parser.add_argument("--scale", type=float, default=0.75)
    parser.add_argument(
        "--crop", type=int, nargs=4, metavar=("X", "Y", "W", "H"), help="in reference pixels"
    )
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    views = json.loads(REFERENCES.read_text())
    if unknown := set(args.views) - {v["view"] for v in views}:
        parser.error(f"unknown views: {', '.join(sorted(unknown))}")
    args.output.mkdir(parents=True, exist_ok=True)
    current = None
    for view in sorted(views, key=lambda v: v["model"]):
        if args.views and view["view"] not in args.views:
            continue
        if view["model"] != current:
            current = view["model"]
            s = scene(
                (args.models / (STEM[current] + ".glb")).resolve(), args.samples, args.threads
            )
        aim(s, view, args.scale)
        crop(s, view, args.crop)
        frame = args.output / (view["view"] + ".png")
        s.render.filepath = str(frame.resolve())
        bpy.ops.render.render(write_still=True)
        photo = args.photos / (view["view"] + ".jpg")
        if photo.exists():
            beside(photo, frame, args.output / (view["view"] + "-pair.jpg"), view, args.crop)


if __name__ == "__main__":
    main()
