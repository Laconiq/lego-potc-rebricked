"""Blender background renderer. Launch under tools/guard.py, see docs/print-lab.md."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

OUT = Path(__file__).resolve().parents[1] / "captures" / "atelier-objets"
DEST = OUT / "shots"
FLAT = {"tableround", "tablesquare", "pan", "teagueguitar", "crossbow", "ladder"}
TALL = {"guardspear", "tools_1", "tools_2", "tools_3", "dagger", "swordnorrington"}
ANGLES = {"harp": (19, 10), "teapot": (18, 19), "cup": (-24, 21), "mug": (-25, 16),
          "rowingboat_1": (22, 24), "hatbicorner": (22, 17), "hipflask": (20, 12)}


def material(name, color, roughness):
    mat = bpy.data.materials.new(name)
    if not mat.use_nodes:
        mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    return mat, shader


def point(obj, target=(0, 0, 0)):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def studio(width, samples, flat):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = samples
    s.cycles.max_bounces = 3
    s.cycles.use_denoising = True
    s.render.resolution_x = width
    s.render.resolution_y = round(width * .8)
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.world = bpy.data.worlds.new("Fill")
    s.world.color = (.46, .52, .64)
    bpy.ops.object.camera_add()
    s.camera = bpy.context.object
    s.camera.data.type = "ORTHO"
    for xyz, size, power, color in [
        ((-3, -4, 5), 4, 520, (1, .87, .7)), ((4, -2, 2.5), 3, 250, (.62, .78, 1)),
        ((1, 3, 4), 2.5, 720, (1, .87, .66)), ((0, -4, 1), 5, 115, (.9, .93, 1))]:
        bpy.ops.object.light_add(type="AREA", location=xyz if flat else (xyz[0], xyz[2], -xyz[1]))
        lamp = bpy.context.object
        lamp.data.energy = power * .72
        lamp.data.shape = "DISK"
        lamp.data.size = size
        lamp.data.color = color
        point(lamp)
    bpy.ops.mesh.primitive_plane_add(size=200)
    floor = bpy.context.object
    floor.data.materials.append(material("Slate", (.032, .052, .08), .82)[0])
    return s, floor


def opacity(mesh, tree, data, depth, alpha):
    constants = data["constants"]
    folded = constants[-1] < 0
    if not folded and not constants[22]:
        return alpha
    z = np.array(data["xyz"])[:, 2]
    attr = mesh.attributes.new("PrintZ", "FLOAT", "POINT")
    value = (z + constants[3]) * constants[20] if folded else z * constants[22]
    attr.data.foreach_set("value", value.astype("f"))
    coord = tree.nodes.new("ShaderNodeAttribute")
    coord.attribute_name = attr.name
    layer = tree.nodes.new("ShaderNodeTexImage")
    layer.image = bpy.data.images.load(str(depth))
    layer.image.colorspace_settings.name = "Non-Color"
    layer.interpolation = "Closest"

    def op(kind, *inputs):
        node = tree.nodes.new("ShaderNodeMath")
        node.operation = kind
        for socket, source in zip(node.inputs, inputs):
            if isinstance(source, float):
                socket.default_value = source
            else:
                tree.links.new(source, socket)
        return node.outputs[0]

    value = coord.outputs["Fac"]
    projected = op("ADD", op("ABSOLUTE", value) if folded else value, constants[23])
    diff = op("ABSOLUTE", op("SUBTRACT", layer.outputs[0], projected))
    return op("MULTIPLY", op("LESS_THAN", diff, .025), alpha)


def render(name, args):
    source = OUT / "models" / (name + ".json")
    art = OUT / "prints" / (name + ".png")
    depth = OUT / "prints" / (name + "-depth.png")
    data = json.loads(source.read_bytes())
    s, floor = studio(args.width, args.samples, name in FLAT)
    xyz = np.asarray(data["xyz"])
    xyz = (xyz - (xyz.max(0) + xyz.min(0)) / 2) * (2 / np.ptp(xyz, axis=0).max())
    mesh = bpy.data.meshes.new(name)
    # Collapsed triangles in cut_tools batch 1 crash Blender's custom normal builder.
    faces = np.array(data["faces"])
    a, b, c = xyz[faces].transpose(1, 0, 2)
    valid = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-10
    mesh.from_pydata(xyz, [], faces[valid].tolist())
    mesh.validate()
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.normals_split_custom_set_from_vertices([Vector(n).normalized() for n in data["normals"]])
    uv = mesh.uv_layers.new()
    colors = mesh.color_attributes.new(name="Swatch", type="FLOAT_COLOR", domain="POINT")
    for j, rgb in enumerate(data["rgb"]):
        colors.data[j].color_srgb = (*[v / 255 for v in rgb], 1)
    for loop in mesh.loops:
        u, v = data["uv"][loop.vertex_index]
        uv.data[loop.index].uv = (u, 1 - v)
    obj = bpy.data.objects.new(name, mesh)
    s.collection.objects.link(obj)
    mat, shader = material("ABS", (.3, .3, .3), .285)
    mesh.materials.append(mat)
    tree = mat.node_tree
    swatch = tree.nodes.new("ShaderNodeVertexColor")
    swatch.layer_name = "Swatch"
    target = shader.inputs["Base Color"]
    for variant in args.variant:
        sig = hashlib.sha256(Path(__file__).read_bytes() + source.read_bytes() +
                             (art.read_bytes() + depth.read_bytes() if variant == "b" else b"") +
                             str((args.width, args.samples, bpy.app.version)).encode()).hexdigest()
        if variant == "a":
            tree.links.new(swatch.outputs[0], target)
        else:
            tex = tree.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(str(art))
            tex.extension = "EXTEND"
            mix = tree.nodes.new("ShaderNodeMixRGB")
            tree.links.new(opacity(mesh, tree, data, depth, tex.outputs["Alpha"]), mix.inputs[0])
            tree.links.new(swatch.outputs[0], mix.inputs[1])
            tree.links.new(tex.outputs[0], mix.inputs[2])
            tree.links.new(mix.outputs[0], target)
        for i in args.views:
            path = DEST / f"{name}-{i}{variant}.png"
            stamp = DEST / (path.stem + ".sha256")
            if path.exists() and stamp.exists() and stamp.read_text() == sig:
                continue
            az, el = ANGLES.get(name, (26, 17))
            if i == 1:
                az, el = -42, 33
            if name in FLAT:
                az, el = (11, 24) if i == 0 else (-32, 45)
            if name in {"tableround", "tablesquare"}:
                az, el = (28, 37) if i == 0 else (-38, 63)
            if name in TALL:
                obj.rotation_euler[2] = math.radians(-50 if i == 0 else 35)
                az, el = (15, 19) if i == 0 else (-28, 16)
            az, el = map(math.radians, [az, el])
            right = Vector((math.cos(az), 0, -math.sin(az)))
            front = Vector((math.sin(az)*math.cos(el), math.sin(el), math.cos(az)*math.cos(el)))
            if name in {"tableround", "tablesquare"}:
                right = Vector((math.cos(az), math.sin(az), 0))
                front = Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)))
            up = front.cross(right)
            rot = obj.rotation_euler.to_matrix()
            camera = s.camera
            camera.location = front * 7
            from mathutils import Matrix
            camera.rotation_euler = Matrix([right, up, front]).transposed().to_euler()
            world = xyz @ np.array(rot).T
            screen = world @ np.array([right, up]).T
            mid = (screen.max(0) + screen.min(0)) * .5
            camera.location += right * mid[0] + up * mid[1]
            camera.data.ortho_scale = max(np.ptp(screen, axis=0) * [1, 1.25]) * 1.17
            if name in FLAT:
                floor.rotation_euler = (0, 0, 0)
                floor.location.z = world[:, 2].min() - .003
            else:
                floor.rotation_euler = (-math.pi/2, 0, 0)
                floor.location.y = world[:, 1].min() - .003
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            stamp.write_text(sig)


parser = argparse.ArgumentParser()
parser.add_argument("names", nargs="*")
parser.add_argument("--width", type=int, default=1000)
parser.add_argument("--samples", type=int, default=8)
parser.add_argument("--variant", choices=["a", "b", "ab"], default="ab")
parser.add_argument("--views", type=int, choices=[0, 1], nargs="+", default=[0, 1])
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
DEST.mkdir(exist_ok=True)
for name in args.names or [m["name"] for m in json.loads((OUT / "measurements.json").read_bytes())]:
    render(name, args)
