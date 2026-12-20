"""Blender add-on: open the game's scenes (.gsc) in Blender. How-to: docs/blender-editor.md.

Interactive: install this file as an add-on (Edit > Preferences > Add-ons > Install from disk), then
File > Import > LEGO POTC scene (.gsc archive path). Headless, from the repository root:

    python tools/guard.py <blender.exe> -b --factory-startup --python-exit-code 1 --python tools/blender_editor.py --
        import levels/hub/hub_a/hub_a_nxg.gsc [...] [--blend out.blend] [--render out.png --view top|pier|x,y,z:x,y,z]

Scenes are read with tools/nu20.py (geometry, materials, textures, display list) from the GAME*.DAT archives through
tools/dat.py. Every object keeps the game's coordinates: a root empty ("game axes") turns the game's Y-up, left-handed
space into Blender's Z-up one, so an object's own matrix is the one stored in the scene.
"""
import math
import pathlib
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
ROOT = TOOLS.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

bl_info = {
    "name": "LEGO POTC scenes",
    "author": "Rebricked",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "File > Import > LEGO POTC scene",
    "description": "Open the game's .gsc scenes with their materials, textures and placements",
    "category": "Import-Export",
}

CACHE = ROOT / "extracted" / "blender"
# Game (x, y, z), Y up, left-handed, row vectors -> Blender (x, z, y), Z up. A mirror: Blender draws it the right way
# round and flips the faces of an object with a negative determinant by itself.
GAME_AXES = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
# Vertex colours (format 9, D3DCOLOR) are stored B, G, R, A. Key 2 is the colour the materials multiply, key 6 the
# light baked per vertex (alpha always 255). Compared with the pier in game (captures/blender_cmp_a1.jpg), the scenery
# matches with colour x texture x baked light, unlit: BAKED. Set it to False to light the scene in Blender instead.
COLOUR_KEY = 2
LIGHT_KEY = 6
LIGHT_SCALE = 1.0
COLOUR_ORDER = (2, 1, 0, 3)
BAKED = True
SEA = (0.08, 0.32, 0.40)  # stand-in colour of the water materials, which have no colour texture


def _short(path):
    return pathlib.PurePosixPath(path).stem.replace("_nxg", "")


def root_object():
    root = bpy.data.objects.get("game axes")
    if root is None:
        root = bpy.data.objects.new("game axes", None)
        root.matrix_world = GAME_AXES
        bpy.context.scene.collection.objects.link(root)
    return root


def images(name, textures):
    """Every texture of a scene as a Blender image, from its DDS bytes (cached in extracted/blender/<scene>/)."""
    folder = CACHE / name
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for i, t in enumerate(textures):
        file = folder / f"{i:03d}.dds"
        if not file.exists() or file.stat().st_size != len(t["dds"]):
            file.write_bytes(t["dds"])
        img = bpy.data.images.load(str(file), check_existing=True)
        img.name = f"{name}:{i:03d} {pathlib.PureWindowsPath(t['name']).name}"
        out.append(img)
    return out


def _multiply(nt, a, b):
    """a x b, component by component."""
    node = nt.nodes.new("ShaderNodeVectorMath")
    node.operation = "MULTIPLY"
    nt.links.new(a, node.inputs[0])
    nt.links.new(b, node.inputs[1])
    return node.outputs[0]


def material(name, look, imgs):
    """colour texture x vertex colour x material colour, with alpha blend, alpha test or addition.

    BAKED (default): the surface is its own light, colour x the baked light of the second vertex colour, as the game
    draws its scenery. Otherwise a Principled BSDF lit by the scene, with the specular map."""
    mat = bpy.data.materials.new(f"{name}:{look['name']}")
    mat.use_nodes = True
    nt = mat.node_tree
    output = nt.nodes["Material Output"]
    bsdf = nt.nodes["Principled BSDF"]
    colour = nt.nodes.new("ShaderNodeRGB")
    colour.outputs[0].default_value = look["colour"]
    if "colour" not in look["textures"] and any(w in look["name"].lower() for w in ("sea", "water")):
        # the game's water shader makes its colour from normal maps and reflections: an editor stand-in tint
        colour.outputs[0].default_value = SEA + (look["colour"][3],)
    out = colour.outputs[0]
    alpha = None
    tex = look["textures"].get("colour")
    if tex is not None and tex < len(imgs):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = imgs[tex]
        out, alpha = _multiply(nt, out, node.outputs["Color"]), node.outputs["Alpha"]
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = f"key{COLOUR_KEY}"
    out = _multiply(nt, out, attr.outputs["Color"])
    # alpha: texture x vertex colour x material colour (the shadow-like overlays of hub_a are vertex alpha 6/255)
    a = nt.nodes.new("ShaderNodeMath")
    a.operation = "MULTIPLY"
    nt.links.new(attr.outputs["Alpha"], a.inputs[0])
    a.inputs[1].default_value = look["colour"][3]
    if alpha is not None:
        a2 = nt.nodes.new("ShaderNodeMath")
        a2.operation = "MULTIPLY"
        nt.links.new(a.outputs[0], a2.inputs[0])
        nt.links.new(alpha, a2.inputs[1])
        a = a2
    alpha = a.outputs[0]
    if BAKED:
        light = nt.nodes.new("ShaderNodeVertexColor")
        light.layer_name = f"key{LIGHT_KEY}"
        surface = nt.nodes.new("ShaderNodeEmission")
        surface.inputs["Strength"].default_value = LIGHT_SCALE
        nt.links.new(_multiply(nt, out, light.outputs["Color"]), surface.inputs["Color"])
        nt.nodes.remove(bsdf)
        shader = surface.outputs[0]
    else:
        bsdf.inputs["Roughness"].default_value = 0.8
        nt.links.new(out, bsdf.inputs["Base Color"])
        spec = look["textures"].get("specular")
        if spec is not None and spec < len(imgs):
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = imgs[spec]
            node.image.colorspace_settings.name = "Non-Color"
            nt.links.new(node.outputs["Color"], bsdf.inputs["Specular IOR Level"])
        shader = bsdf.outputs[0]
    transparent = nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0]
    if look["blend"] == "add":  # added to what is behind
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(transparent, add.inputs[0])
        nt.links.new(shader, add.inputs[1])
        shader = add.outputs[0]
    elif look["blend"] == "alpha" or look["alpha_test"] is not None:
        if look["alpha_test"] is not None:  # cut out below the reference
            step = nt.nodes.new("ShaderNodeMath")
            step.operation = "GREATER_THAN"
            nt.links.new(alpha, step.inputs[0])
            step.inputs[1].default_value = look["alpha_test"]
            alpha = step.outputs[0]
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(alpha, mix.inputs["Fac"])
        nt.links.new(transparent, mix.inputs[1])
        nt.links.new(shader, mix.inputs[2])
        shader = mix.outputs[0]
    nt.links.new(shader, output.inputs["Surface"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED" if look["blend"] != "opaque" else "DITHERED"
    mat.use_backface_culling = not look["two_sided"]
    mat["nu20"] = {k: v for k, v in look.items() if k != "textures"}
    return mat


def mesh(name, d, draw):
    """A Blender mesh of one MESH draw, in its own (local) coordinates."""
    import nu20
    g = nu20.geometry(d, draw)
    me = bpy.data.meshes.new(name)
    pos = g[0].astype(np.float64)
    faces = g["faces"]
    me.vertices.add(len(pos))
    me.vertices.foreach_set("co", pos.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 3))
    me.polygons.foreach_set("loop_total", np.full(len(faces), 3))
    loops = faces.ravel()
    if 5 in g:
        uv = me.uv_layers.new(name="uv")
        u = g[5][loops, :2].copy()
        u[:, 1] = 1 - u[:, 1]
        uv.data.foreach_set("uv", u.ravel())
    colours = {k for vb, _ in draw["streams"] for k, fmt, _ in vb["elements"] if fmt == 9}  # D3DCOLOR elements
    for key in sorted(colours | {COLOUR_KEY, LIGHT_KEY}):
        c = g[key][:, COLOUR_ORDER] / 255 if key in g else np.ones((len(pos), 4))
        a = me.color_attributes.new(f"key{key}", "BYTE_COLOR", "POINT")
        a.data.foreach_set("color", c.ravel())
    me.validate()
    me.update()
    return me


def is_caster(draw, m):
    """A shadow caster: drawn into the shadow map only (the grey copy of the pier in hub_a, the TreeCaster meshes).
    Its vertices have neither UVs nor baked light, its material no texture and the unlit model (u_105 4)."""
    keys = {k for vb, _ in draw["streams"] for k, _, _ in vb["elements"]}
    return m is not None and not (keys & {5, 6}) and m["u_105"] == 4 and all(t == 0xFFFFFFFF for t in m["textures"])


def import_scene(path, d=None):
    """One scene into its own collection: a mesh per draw, an object per placement of the display list."""
    import dat
    import nu20
    d = dat.load(path) if d is None else d
    name = _short(path)
    draws, _ = nu20.meshes(d)
    umtl = nu20.materials(d)
    imgs = images(name, nu20.textures(d))
    disp = nu20.display(d)
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    casters = bpy.data.collections.new(f"{name} shadow casters")
    coll.children.link(casters)
    root = root_object()
    mats = [material(name, nu20.look(m), imgs) for m in umtl["materials"]]
    meshes = {}
    for n, (di, mi, ma, lm) in enumerate(nu20.placements(disp)):
        if di not in meshes:
            me = mesh(f"{name}:draw{di}", d, draws[di])
            if ma is not None:
                me.materials.append(mats[ma])
            meshes[di] = me
        ob = bpy.data.objects.new(f"{name}:{n:04d} draw{di}", meshes[di])
        ob.parent = root
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.matrix_basis = Matrix(nu20.matrix4(disp["matrices"][mi]).T.tolist())
        ob["nu20"] = {"draw": di, "matrix": mi, "material": ma if ma is not None else -1,
                      "lightmap": lm if lm is not None else -1}
        (casters if is_caster(draws[di], umtl["materials"][ma] if ma is not None else None) else coll).objects.link(ob)
    casters.hide_render = casters.hide_viewport = True
    coll["nu20"] = {"path": path, "draws": len(draws), "placements": len(coll.objects),
                    "materials": len(mats), "textures": len(imgs)}
    return coll


def zone_of(path):
    """'a', 'b' or 'c' for a scene of the harbor (levels/hub/hub_<zone>/...), None for any other level."""
    parts = pathlib.PurePosixPath(path.replace("\\", "/").lower()).parts
    return next((p[4] for p in parts if p in ("hub_a", "hub_b", "hub_c")), None)


def harbor_cut(coll, zone):
    """Keep what the merged harbor draws of one zone (docs/seamless-harbor.md): each zone's scene also holds rough
    stand-ins of its neighbours. Same areas as the mod (tools/seamless_patch.py): a placed object (translation) stays
    when the middle of its vertices is inside the zone, baked geometry (at the origin) loses the faces whose middle is
    outside. B is lowered by B_LIFT. What goes moves to a hidden "<scene> stand-ins" collection."""
    import bmesh
    import seamless_patch as sp
    inside = {
        "a": lambda x, z: not sp.in_area(sp.B_AREA, x, z) and not sp.in_area(sp.C_AREA, x, z) and not sp.in_rooms(x, z),
        "b": lambda x, z: sp.in_area(sp.B_AREA, x, z) or sp.in_rooms(x, z),
        "c": lambda x, z: sp.in_area(sp.C_AREA, x, z),
    }[zone]
    gone = bpy.data.collections.new(f"{coll.name} stand-ins")
    coll.children.link(gone)
    gone.hide_render = gone.hide_viewport = True
    cut = moved = 0
    for ob in [o for o in coll.objects if o.type == "MESH"]:
        m = np.array(ob.matrix_basis)
        v = np.empty(len(ob.data.vertices) * 3, np.float32)
        ob.data.vertices.foreach_get("co", v)
        world = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        if np.abs(m[:3, 3]).max() > 1e-4:  # a placed object
            x, _, z = world.mean(0)
            if not inside(x, z):
                coll.objects.unlink(ob)
                gone.objects.link(ob)
                moved += 1
        else:
            faces = [p.vertices[:] for p in ob.data.polygons]
            keep = np.array([inside(*world[list(f)].mean(0)[[0, 2]]) for f in faces], bool)
            if keep.all():
                pass
            elif not keep.any():
                coll.objects.unlink(ob)
                gone.objects.link(ob)
                moved += 1
            else:
                ob.data = ob.data.copy()
                bm = bmesh.new()
                bm.from_mesh(ob.data)
                bm.faces.ensure_lookup_table()
                bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(~keep)], context="FACES")
                bm.to_mesh(ob.data)
                bm.free()
                cut += 1
        if zone == "b":
            ob.matrix_basis = Matrix.Translation((0, sp.B_LIFT, 0)) @ ob.matrix_basis
    coll["harbor"] = {"zone": zone, "moved": moved, "cut": cut}


VIEWS = {
    # name: (camera position, target), game coordinates
    "top": ((18, 160, 45), (18, 0, 44)),
    "pier": ((-10.0545, 0.88619, -6.05816), (-10.418, 0.375942, -3.69763), 45),  # Hub_A's pier, game camera
}


def large(ob, size=120):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return max(Vector(map(max, zip(*pts))) - Vector(map(min, zip(*pts)))) > size


def is_sky(ob):
    """The sky dome and the cloud layers: they would hide everything from above."""
    return any(w in (ob.active_material.name.lower() if ob.active_material else "") for w in ("sky", "cloud"))


def bounds():
    """Blender-space box of the scenery: 1st to 99th percentile of the object centres, the sky and sea left out."""
    c = np.array([ob.matrix_world @ (sum((Vector(v) for v in ob.bound_box), Vector()) / 8)
                  for ob in bpy.data.objects if ob.type == "MESH" and not large(ob)])
    return Vector(np.percentile(c, 1, axis=0)), Vector(np.percentile(c, 99, axis=0))


def render(out, view, width=1600, height=900):
    s = bpy.context.scene
    cam = bpy.data.objects.get("camera") or bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    if cam.name not in s.collection.objects:
        s.collection.objects.link(cam)
    cam.data.clip_end = 5000
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            ob.hide_render = view == "top" and is_sky(ob)
    if view == "top":  # orthographic, fitted to the scenery; the sky dome and the clouds are hidden
        lo, hi = bounds()
        c = (lo + hi) / 2
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = max((hi.x - lo.x) * 1.05, (hi.y - lo.y) * 1.05 * width / height)
        cam.location = (c.x, c.y, hi.z + 300)
        cam.rotation_euler = (0, 0, 0)
    else:
        eye, target, *fov = view if isinstance(view, tuple) else VIEWS[view]
        eye, target = GAME_AXES @ Vector(eye), GAME_AXES @ Vector(target)
        cam.data.type = "PERSP"
        cam.location = eye
        cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
        cam.data.sensor_fit = "VERTICAL"
        cam.data.angle = math.radians(fov[0] if fov else 50)
        cam.data.clip_start = 0.05
    s.camera = cam
    sun = bpy.data.objects.get("sun") or bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    if sun.name not in s.collection.objects:
        s.collection.objects.link(sun)
    sun.data.energy = 0 if BAKED else 3
    sun.rotation_euler = (math.radians(40), 0, math.radians(30))
    world = s.world or bpy.data.worlds.new("world")
    s.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0 if BAKED else 1.0
    s.render.engine = "CYCLES"  # EEVEE in the background can draw materials before their shaders are compiled
    s.cycles.samples = 16 if BAKED else 64
    s.cycles.use_denoising = not BAKED  # an emission-only scene has no noise to remove
    s.cycles.max_bounces = 0 if BAKED else 3
    s.render.resolution_x, s.render.resolution_y = width, height
    s.view_settings.view_transform = "Standard"
    s.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)


class ImportScene(bpy.types.Operator):
    """Import a scene of the game (archive path, such as levels/hub/hub_a/hub_a_nxg.gsc)"""
    bl_idname = "import_scene.lego_potc"
    bl_label = "LEGO POTC scene"
    path: bpy.props.StringProperty(name="Archive path", default="levels/hub/hub_a/hub_a_nxg.gsc")

    def execute(self, context):
        import_scene(self.path)
        return {"FINISHED"}

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)


def _menu(self, context):
    self.layout.operator(ImportScene.bl_idname, text="LEGO POTC scene (.gsc)")


def register():
    bpy.utils.register_class(ImportScene)
    bpy.types.TOPBAR_MT_file_import.append(_menu)


def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(_menu)
    bpy.utils.unregister_class(ImportScene)


def main(argv):
    import argparse
    p = argparse.ArgumentParser(prog="blender_editor.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    imp = sub.add_parser("import")
    imp.add_argument("paths", nargs="+")
    imp.add_argument("--blend")
    imp.add_argument("--render", action="append", default=[], help="out.png, one per --view")
    imp.add_argument("--view", action="append", default=[])
    imp.add_argument("--size", default="1600x900")
    imp.add_argument("--harbor", action="store_true",
                     help="the merged harbor: each hub zone cut to its own area, as the mod draws it")
    a = p.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for path in a.paths:
        coll = import_scene(path)
        # the mod cuts the zone scenes and the tech scenes of B and C, never A's tech (docs/seamless-harbor.md)
        if a.harbor and zone_of(path) and not (zone_of(path) == "a" and "tech" in path.lower()):
            harbor_cut(coll, zone_of(path))
        print(path, dict(coll["nu20"]), dict(coll.get("harbor", {})))
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(pathlib.Path(a.blend).resolve()))
    w, h = map(int, a.size.split("x"))
    for out, view in zip(a.render, a.view or ["top"] * len(a.render)):
        if ":" in view:  # eye x,y,z : target x,y,z [: vertical field of view in degrees], game coordinates
            parts = view.split(":")
            view = tuple(tuple(map(float, v.split(","))) for v in parts[:2]) + tuple(float(v) for v in parts[2:])
        render(pathlib.Path(out).resolve(), view, w, h)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
