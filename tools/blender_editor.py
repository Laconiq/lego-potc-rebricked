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
import json
import os
import pathlib
import struct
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
# Vertex colours (format 9) are stored R, G, B, A in the file (the other order made the sky of hub_a yellow, a chest dark blue and brows blue: captures/t_Hub_A_0.jpg). Key 2 is the colour the materials multiply, key 6 the
# light baked per vertex (alpha always 255). Compared with the pier in game (captures/blender_cmp_a1.jpg), the scenery
# matches with colour x texture x baked light, unlit: BAKED. Set it to False to light the scene in Blender instead.
COLOUR_KEY = 2
# The game's shader multiplies the vertex colour by COLOR_FACTOR: "2.0", or "1.0" for a material with baked light
# (the exe at 0x47d8c1 chooses; shader source in extracted/9d5af0.hlsl). So 0x80 is "no change" on a character.
CHARACTER_COLOUR_SCALE = 2.0
DISPLAY_GAMMA = 2.2  # the game multiplies colours as stored (display values); Blender multiplies linear light
LIGHT_KEY = 6
LIGHT_SCALE = 1.0
COLOUR_ORDER = (0, 1, 2, 3)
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


def _write_cache(file, data):
    """A cache file written whole or not at all: several Blender processes may import the same texture at once."""
    part = file.with_name(f"{file.name}.{os.getpid()}.part")
    part.write_bytes(data)
    os.replace(part, file)


def images(name, textures):
    """Every texture of a scene as a Blender image, from its DDS bytes (cached in extracted/blender/<scene>/)."""
    folder = CACHE / name
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for i, t in enumerate(textures):
        file = folder / f"{i:03d}.dds"
        if not file.exists() or file.stat().st_size != len(t["dds"]):
            _write_cache(file, t["dds"])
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


REFLECTION_WIDTH = 512  # of the unrolled cube map: a 128 pixel face spans a quarter of it, as many pixels as it has


def _cube_faces(dds):
    """The six faces of a cube map DDS (+X, -X, +Y, -Y, +Z, -Z, each with its own mip levels) as six DDS files of one
    image, which Blender can read. None for a DDS that is not a cube map with all its faces."""
    height, width, _, _, mips = struct.unpack_from("<5I", dds, 12)
    flags, fourcc, bits = struct.unpack_from("<I4sI", dds, 80)
    if struct.unpack_from("<I", dds, 112)[0] & 0xFE00 != 0xFE00:
        return None
    block = {b"DXT1": 8, b"DXT3": 16, b"DXT5": 16}.get(fourcc) if flags & 4 else None
    sizes = [(max(1, (width >> m) + 3 >> 2) * max(1, (height >> m) + 3 >> 2) * block) if block
             else max(1, width >> m) * max(1, height >> m) * bits // 8 for m in range(max(1, mips))]
    if 128 + 6 * sum(sizes) > len(dds):
        return None
    head = bytearray(dds[:128])
    struct.pack_into("<I", head, 8, struct.unpack_from("<I", head, 8)[0] & ~0x20000)  # no mip count
    struct.pack_into("<I", head, 28, 0)
    struct.pack_into("<II", head, 108, 0x1000, 0)  # a texture, not a cube map
    return [bytes(head) + dds[128 + f * sum(sizes):][:sizes[0]] for f in range(6)]


def _reflection_image(img):
    """A cube map (a Blender image made from the scene's DDS, of which Blender shows one face) unrolled into the
    picture an Environment Texture node reads, cached beside it (<number>_reflection.png); None if the DDS is not a
    cube map.

    Each pixel of the picture is a direction of Blender's world; the game's direction is the same one with y and z
    swapped (GAME_AXES), and Direct3D's rule gives the face and the place on it. The values are copied as stored."""
    source = pathlib.Path(bpy.path.abspath(img.filepath))
    file = source.with_name(source.stem + "_reflection.png")
    if not file.exists():
        faces = _cube_faces(source.read_bytes())
        if faces is None:
            return None
        cube = []
        for f, data in enumerate(faces):
            part = source.with_name(f"{source.stem}_face{f}.{os.getpid()}.dds")
            part.write_bytes(data)
            face = bpy.data.images.load(str(part))
            px = np.empty(face.size[0] * face.size[1] * 4, np.float32)
            face.pixels.foreach_get(px)
            cube.append(px.reshape(face.size[1], face.size[0], 4)[::-1])  # top row first, as Direct3D counts
            bpy.data.images.remove(face)
            part.unlink()
        cube = np.stack(cube)
        w, h = REFLECTION_WIDTH, REFLECTION_WIDTH // 2
        lon, lat = np.meshgrid(((np.arange(w) + 0.5) / w - 0.5) * 2 * np.pi, ((np.arange(h) + 0.5) / h - 0.5) * np.pi)
        # Blender's direction of that pixel (x, y, z) is the game's (x, z, y)
        d = np.stack([-np.cos(lat) * np.cos(lon), np.sin(lat), np.cos(lat) * np.sin(lon)], -1)
        axis = np.abs(d).argmax(-1)
        major = np.take_along_axis(d, axis[..., None], -1)[..., 0]
        x, y, z = (d[..., i] / np.abs(major) for i in range(3))
        u = np.select([axis == 0, axis == 1], [np.where(major > 0, -z, z), x], np.where(major > 0, x, -x))
        v = np.select([axis == 0, axis == 1], [-y, np.where(major > 0, z, -z)], -y)
        n = cube.shape[1]
        col, row = (np.clip(((c + 1) / 2 * n).astype(int), 0, n - 1) for c in (u, v))
        out = bpy.data.images.new("reflection", w, h, alpha=True)
        out.colorspace_settings.name = "Non-Color"
        px = cube[axis * 2 + (major < 0), row, col]
        px[..., 3] = 1  # the alpha is not a transparency (it stretches the range of some cube maps): not kept
        out.pixels.foreach_set(px.ravel())
        part = file.with_name(f"{file.name}.{os.getpid()}.png")
        out.filepath_raw, out.file_format = str(part), "PNG"
        out.save()
        bpy.data.images.remove(out)
        os.replace(part, file)
    out = bpy.data.images.load(str(file), check_existing=True)
    out.colorspace_settings.name = "Non-Color"
    out.name = f"{img.name} reflection"
    return out


def _reflect(nt, out, look, imgs, specular):
    """The game's cube map reflection added to a lit colour (out, linear), for a material with a cube map of its own.

    The pixel shader adds reflectivity x specular map x cube map(reflected view) x strength to the surface colour
    before the light multiplies it (extracted/9e3018.hlsl, "Add reflections"; the values: nu20.reflection). It adds
    display values, so the colour goes back to display values for the sum. With a Fresnel mode the reflection is
    scaled by facing + (1 - facing) x (1 - normal . view) ^ power, and in one mode the colour fades as it rises.
    The reflected view is Blender's, off the mesh's own normal: the normal map is not read. Not done: the alpha of a
    cube map that stretches it to 0-5 (HDRALPHA_ENVMAP), the materials that refract (water, glass)."""
    r = look.get("reflection")
    cube = look["textures"].get("cubemap")
    env = None
    if r and r["source"] == "cubemap" and r["refraction"] is None and cube is not None and cube < len(imgs):
        env = _reflection_image(imgs[cube])
    if env is None:
        return out
    coords = nt.nodes.new("ShaderNodeTexCoord")
    node = nt.nodes.new("ShaderNodeTexEnvironment")
    node.name = "reflection"
    node.image = env
    nt.links.new(coords.outputs["Reflection"], node.inputs["Vector"])
    added = node.outputs["Color"]
    if specular is not None:
        added = _multiply(nt, added, specular)
    scale = nt.nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = r["reflectivity"] * r["strength"]
    nt.links.new(added, scale.inputs[0])
    added = scale.outputs[0]
    display = nt.nodes.new("ShaderNodeGamma")
    display.inputs["Gamma"].default_value = 1 / DISPLAY_GAMMA
    nt.links.new(out, display.inputs["Color"])
    out = display.outputs["Color"]
    if r["fresnel"]:
        facing = nt.nodes.new("ShaderNodeLayerWeight")  # "Facing" at blend 0.5: 1 - |normal . view|
        rise = nt.nodes.new("ShaderNodeMath")
        rise.operation = "POWER"
        nt.links.new(facing.outputs["Facing"], rise.inputs[0])
        rise.inputs[1].default_value = r["fresnel"]["power"]
        fresnel = nt.nodes.new("ShaderNodeMapRange")
        nt.links.new(rise.outputs[0], fresnel.inputs["Value"])
        fresnel.inputs["To Min"].default_value = r["fresnel"]["facing"]
        scale = nt.nodes.new("ShaderNodeVectorMath")
        scale.operation = "SCALE"
        nt.links.new(added, scale.inputs[0])
        nt.links.new(fresnel.outputs[0], scale.inputs["Scale"])
        added = scale.outputs[0]
        if r["fresnel"]["colour_kept"] < 1:  # the colour x (kept + (1 - kept) x (1 - fresnel))
            fade = nt.nodes.new("ShaderNodeMapRange")
            nt.links.new(fresnel.outputs[0], fade.inputs["Value"])
            fade.inputs["To Min"].default_value = 1
            fade.inputs["To Max"].default_value = r["fresnel"]["colour_kept"]
            scale = nt.nodes.new("ShaderNodeVectorMath")
            scale.operation = "SCALE"
            nt.links.new(out, scale.inputs[0])
            nt.links.new(fade.outputs[0], scale.inputs["Scale"])
            out = scale.outputs[0]
    total = nt.nodes.new("ShaderNodeVectorMath")
    total.operation = "ADD"
    nt.links.new(out, total.inputs[0])
    nt.links.new(added, total.inputs[1])
    linear = nt.nodes.new("ShaderNodeGamma")
    linear.inputs["Gamma"].default_value = DISPLAY_GAMMA
    nt.links.new(total.outputs[0], linear.inputs["Color"])
    return linear.outputs["Color"]


def material(name, look, imgs, baked=None):
    """colour texture x vertex colour x material colour, with alpha blend, alpha test or addition.

    BAKED (default): the surface is its own light, colour x the baked light of the second vertex colour, as the game
    draws its scenery. Otherwise (baked=False: characters, which the game lights) a Principled BSDF lit by the scene,
    with the specular map and, for gold, chrome and the like, the reflection of the material's cube map (_reflect)."""
    baked = BAKED if baked is None else baked
    mat = bpy.data.materials.new(f"{name}:{look['name']}")
    mat.use_nodes = True
    nt = mat.node_tree
    output = nt.nodes["Material Output"]
    bsdf = nt.nodes["Principled BSDF"]
    colour = nt.nodes.new("ShaderNodeRGB")
    colour.outputs[0].default_value = look["colour"] if baked else (*_linear(look["colour"][:3]), look["colour"][3])
    if "colour" not in look["textures"] and any(w in look["name"].lower() for w in ("sea", "water")):
        # the game's water shader makes its colour from normal maps and reflections: an editor stand-in tint
        colour.outputs[0].default_value = SEA + (look["colour"][3],)
    out = colour.outputs[0]
    alpha = None
    tex = look["textures"].get("colour")
    if tex is not None and tex < len(imgs):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.name = "colour"  # found again by _texture_animations and export_fbx
        node.image = imgs[tex]
        out, alpha = _multiply(nt, out, node.outputs["Color"]), node.outputs["Alpha"]
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = f"key{COLOUR_KEY}"
    if baked:
        out = _multiply(nt, out, attr.outputs["Color"])
    else:
        # The game's pixel shader multiplies texture, material colour and vertex colour x COLOR_FACTOR as display
        # values, and its light comes after (extracted/9e3018.hlsl; "LinearLighting = false" in 9b6557.hlsl). Blender
        # multiplies linear light: each factor goes to linear first, which gives the same product (the texture node
        # already does it for the picture). The vertex colour is stored as the file's bytes, so it is converted
        # here. Checked on Jack Sparrow in the harbor (captures/195_jack_idle.jpg): the lines of his face are
        # black, as in the game, where the linear product left them grey.
        gamma = nt.nodes.new("ShaderNodeGamma")
        gamma.inputs["Gamma"].default_value = DISPLAY_GAMMA
        nt.links.new(attr.outputs["Color"], gamma.inputs["Color"])
        out = _multiply(nt, out, gamma.outputs["Color"])
        twice = nt.nodes.new("ShaderNodeVectorMath")
        twice.operation = "SCALE"
        twice.inputs["Scale"].default_value = CHARACTER_COLOUR_SCALE ** DISPLAY_GAMMA
        nt.links.new(out, twice.inputs[0])
        out = twice.outputs[0]
    # alpha: texture x vertex colour x material colour (the shadow-like overlays of hub_a are vertex alpha 6/255)
    a = nt.nodes.new("ShaderNodeMath")
    a.operation = "MULTIPLY"
    a.use_clamp = True
    nt.links.new(attr.outputs["Alpha"], a.inputs[0])
    a.inputs[1].default_value = look["colour"][3] * (1 if baked else CHARACTER_COLOUR_SCALE)
    if alpha is not None:
        a2 = nt.nodes.new("ShaderNodeMath")
        a2.operation = "MULTIPLY"
        nt.links.new(a.outputs[0], a2.inputs[0])
        nt.links.new(alpha, a2.inputs[1])
        a = a2
    alpha = a.outputs[0]
    if baked:
        light = nt.nodes.new("ShaderNodeVertexColor")
        light.layer_name = f"key{LIGHT_KEY}"
        surface = nt.nodes.new("ShaderNodeEmission")
        surface.inputs["Strength"].default_value = LIGHT_SCALE
        nt.links.new(_multiply(nt, out, light.outputs["Color"]), surface.inputs["Color"])
        nt.nodes.remove(bsdf)
        shader = surface.outputs[0]
    else:
        bsdf.inputs["Roughness"].default_value = 0.8
        spec = look["textures"].get("specular")
        specular = None
        if spec is not None and spec < len(imgs):
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = imgs[spec]
            node.image.colorspace_settings.name = "Non-Color"
            specular = node.outputs["Color"]
            nt.links.new(specular, bsdf.inputs["Specular IOR Level"])
        nt.links.new(_reflect(nt, out, look, imgs, specular), bsdf.inputs["Base Color"])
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
    pos = g[0][:, :3].astype(np.float64)  # a character stores x, y, z, 1 as four halves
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
    Its vertices have neither UVs nor baked light, its material no texture and the unlit model (u_105 4). One kind
    has a texture, to cut the shape of leaves out of the shadow: no field found tells it from an unlit object of the
    scene (candles), so it is known by its name."""
    keys = {k for vb, _ in draw["streams"] for k, _, _ in vb["elements"]}
    if m is None or m["u_105"] != 4 or LIGHT_KEY in keys:
        return False
    plain = 5 not in keys and all(t == 0xFFFFFFFF for t in m["textures"])
    return plain or "caster" in str(m.get("name", "")).lower()


def import_scene(path, d=None, baked=None, animate=True):
    """One scene into its own collection: a mesh per draw, an object per placement of the display list. `animate`:
    with the actions of the objects it moves (not for a part of a character, nor in a cutscene, which places the
    objects of its scenes itself)."""
    import dat
    import nu20
    if d is None:  # a file on disk (an exported scene), else an archive path
        d = pathlib.Path(path).read_bytes() if pathlib.Path(path).is_file() else dat.load(path)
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
    # a model without baked light (a prop, a hat, a builder model) has no shadow copy: its plain bricks look like one
    lit = any(k == LIGHT_KEY for m in draws for vb, _ in m["streams"] for k, _, _ in vb["elements"])
    if baked is None and not lit:
        baked = False  # the game lights it like a character: with nothing baked, the unlit view would be flat
    glows = nu20.sprite_placements(disp)
    glowing = {ma for _, _, ma in glows}  # a glow sprite is its own light, whatever the rest of the scene is
    mats = [material(name, nu20.look(m), imgs, True if i in glowing else baked)
            for i, m in enumerate(umtl["materials"])]
    for i, mat in enumerate(mats):
        mat["nu20_index"] = i  # a new object with this material is added to a draw of it (export_scene)
    meshes, skipped, posed, placed = {}, set(), {}, {}
    for n, (di, mi, ma, lm) in enumerate(nu20.placements(disp)):
        if not any(k == 0 for vb, _ in draws[di]["streams"] + draws[di]["instance_streams"] for k, _, _ in vb["elements"]):
            skipped.add(di)  # no positions in the file: none in the game's files
            continue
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
        # the matrix as Blender keeps it (it stores location, rotation and scale, so not the file's bits): an export
        # writes a matrix only where the object moved from this
        ob["nu20_basis"] = [v for row in ob.matrix_basis for v in row]
        caster = lit and is_caster(draws[di], umtl["materials"][ma] if ma is not None else None)
        if draws[di]["instance_streams"]:
            caster = False
            posed.setdefault(di, ob)  # a mesh placed twice is animated through its first object
        (casters if caster else coll).objects.link(ob)
        placed[n] = ob
    casters.hide_render = casters.hide_viewport = True
    count = len(coll.objects)
    sprites = _sprites(name, disp, glows, mats, coll, root)
    actions = _vertex_animations(d, draws, disp, posed)
    moving, frames = _object_animations(d, disp, placed, sprites) if animate else (0, 0)
    playing, unseen = _texture_animations(d, name, mats, imgs, animate)
    coll["nu20"] = {"path": path, "draws": len(draws), "placements": count,
                    "materials": len(mats), "textures": len(imgs), "without_positions": sorted(skipped),
                    "vertex_animated": len(posed), "vertex_clips": actions,
                    "object_animations": moving, "object_animation_frames": frames, "sprites": len(sprites),
                    "texture_animations": playing, "texture_tracks_not_shown": unseen}
    return coll


def _sprites(name, disp, glows, mats, coll, root):
    """The glow sprites of a scene (nu20.sprite_placements: a lamp beam, a candle flame, an explosion, a firework):
    one object per sprite command, a flat quad per point, placed by the special that owns the command. Returns
    {command index: object}.

    A point is x, y, z, two sizes and a colour. Guesses, not read in the renderer: the sizes are half the width and
    half the height (the explosion then stands on the ground), the colour is A, R, G, B with 0x7f for "no change" as
    on a character, and the game turns the quad to the camera. Here it stays in the x, y plane of its special."""
    owner = {c: sp for sp in disp["specials"] if sp["u_b0"] < len(disp["blocks"])
             for c in disp["blocks"][sp["u_b0"]][2]}
    out = {}
    for c, k, ma in glows:
        points = disp["sprites"][k][2]
        if not points:
            continue
        me = bpy.data.meshes.new(f"{name}:sprite{k}")
        co, uv, colour = [], [], []
        for (x, y, z, w, h), argb in points:
            co += [(x - w, y - h, z), (x + w, y - h, z), (x + w, y + h, z), (x - w, y + h, z)]
            uv += [(0, 0), (1, 0), (1, 1), (0, 1)]
            rgb = [min((argb >> shift & 255) / 127, 1.0) for shift in (16, 8, 0)]
            colour += [(*rgb, (argb >> 24) / 255)] * 4
        me.from_pydata(co, [], [tuple(range(i, i + 4)) for i in range(0, len(co), 4)])
        me.uv_layers.new(name="uv").data.foreach_set("uv", np.array(uv, np.float32).ravel())
        for key, values in ((COLOUR_KEY, np.array(colour)), (LIGHT_KEY, np.ones((len(co), 4)))):
            me.color_attributes.new(f"key{key}", "BYTE_COLOR", "POINT").data.foreach_set("color", values.ravel())
        if ma is not None:
            me.materials.append(mats[ma])
            mats[ma].use_backface_culling = False  # it faces the camera in the game
        ob = bpy.data.objects.new(f"{name}:sprite{k}", me)
        ob.parent = root
        ob.matrix_parent_inverse = Matrix.Identity(4)
        if c in owner:
            ob.matrix_basis = Matrix(np.array(owner[c]["floats"][:16]).reshape(4, 4).T.tolist())
        ob["nu20_sprite"] = k  # not a placement: export_scene leaves it alone
        coll.objects.link(ob)
        out[c] = ob
    return out


def _keys(fc, frames, values, constant=False, cycle=False):
    """A curve's keys: only those where the value changes (constant) or the slope does; `cycle`: repeated for ever
    after its last key."""
    frames, values = np.asarray(frames, np.float64), np.asarray(values, np.float64)
    keep = np.ones(len(frames), bool)
    if constant:
        keep[1:-1] = values[1:-1] != values[:-2]
    elif len(frames) > 2:
        slope = np.diff(values) / np.diff(frames)
        keep[1:-1] = np.abs(np.diff(slope)) > 1e-7
    fc.keyframe_points.add(int(keep.sum()))
    fc.keyframe_points.foreach_set("co", np.column_stack((frames[keep], values[keep])).ravel())
    for point in fc.keyframe_points:
        point.interpolation = "CONSTANT" if constant else "LINEAR"
    if cycle:
        modifier = fc.modifiers.new("CYCLES")
        modifier.mode_before, modifier.mode_after = "NONE", "REPEAT"
    fc.update()


def _texture_animations(d, name, mats, imgs, animate=True):
    """The textures a scene changes (nu20.texture_animations, the TANB chunk), on the colour texture of their
    materials. Returns (materials animated, tracks not shown).

    A flipbook (a track that gives the colour slot a picture per frame): the texture node becomes an image sequence
    of the scene's cached pictures (extracted/blender/<scene>/NNN.dds, NNN the index of the texture), one frame long,
    whose offset is keyed: the picture NNN at each frame, as the game picks it. A scroll (the u and v offsets of the
    first layer): a Mapping node before the texture, its location keyed (v the other way: Blender's is 1 - v).
    A track that loops repeats for ever (a Cycles modifier). Frame 1 is the scene's first, at 30 frames a second.
    The other targets (a normal map, the other layers) have no node here and are not shown."""
    import an3
    import nu20
    anims = nu20.texture_animations(d)
    done, unseen, last = set(), 0, 0
    for e in anims["entries"]:
        if e["curve"] is None:
            continue
        clip = an3.Clip.from_scene(e["curve"])
        for mi in e["materials"]:
            mat = mats[mi]
            nt = mat.node_tree
            node = nt.nodes.get("colour")
            action = mapping = None
            for k, track in enumerate(e["tracks"]):
                kind, layer = nu20.TEXTURE_TARGETS.get(track["target"], (None, None))
                length = track["length"]
                if node is None or kind is None or layer != 0 or length <= 0 or not track["playing"]:
                    unseen += 1
                    continue
                # the frames of one loop, or of its one run; a looping track gets one more key, the end of its curve
                begin = 1 if track["wraps"] or not track["loops"] else max(track["start"], 1)
                count = length if track["loops"] else max(track["start"], 1) + length
                frames = list(range(begin, begin + count))
                values = [clip.track(k, track, f) for f in frames]
                if track["loops"]:
                    frames.append(begin + count)
                    values.append(clip.track(k, {**track, "loops": False, "wraps": False}, track["start"] + length)
                                  if begin == track["start"] else values[0])
                # a flipbook step that names no picture of the scene (0xffff in a level of Isla Cruces) is not shown:
                # what the game draws then is not known
                if any(v is None for v in values) or kind == "texture" and any(not 0 <= v < len(imgs) for v in values):
                    unseen += 1
                    continue
                if action is None:
                    action = bpy.data.actions.new(f"{mat.name} textures")
                    nt.animation_data_create().action = action
                if kind == "texture":
                    still = node.image
                    sequence = bpy.data.images.load(str(CACHE / name / f"{values[0]:03d}.dds"), check_existing=False)
                    sequence.name = f"{mat.name} flipbook"
                    sequence.source = "SEQUENCE"
                    node.image = sequence
                    user = node.image_user  # always its first frame, the offset names the file: NNN = 1 + offset
                    user.frame_start, user.frame_duration, user.use_cyclic, user.use_auto_refresh = 1, 1, True, True
                    user.frame_offset = values[0] - 1
                    mat["nu20_flipbook"] = still.name  # export_fbx puts it back: the format has no flipbook
                    fc = _fcurve(action, nt, f'nodes["{node.name}"].image_user.frame_offset', 0, "textures")
                    _keys(fc, frames, [v - 1 for v in values], constant=True, cycle=track["loops"])
                else:
                    if mapping is None:
                        mapping = nt.nodes.new("ShaderNodeMapping")
                        mapping.name = "scroll"
                        coords = nt.nodes.new("ShaderNodeTexCoord")
                        nt.links.new(coords.outputs["UV"], mapping.inputs["Vector"])
                        nt.links.new(mapping.outputs["Vector"], node.inputs["Vector"])
                    fc = _fcurve(action, nt, 'nodes["scroll"].inputs[1].default_value', 0 if kind == "u" else 1,
                                 "textures")
                    _keys(fc, frames, values if kind == "u" else [-v for v in values], cycle=track["loops"])
                done.add(mat.name)
                last = max(last, frames[-1])
    if done and animate:
        sc = bpy.context.scene
        sc.frame_start, sc.render.fps = 1, 30
        sc["nu20_texture_frames"] = max(last, sc.get("nu20_texture_frames", 0))
        if not sc.get("nu20_animation_frames"):  # else the scene keeps the length of what moves: an FBX is that long
            sc.frame_end = sc["nu20_texture_frames"]
        sc.frame_set(1)
    return len(done), unseen


def _object_animations(d, disp, placed, sprites=None):
    """The objects a scene moves, shows and fades (nu20.animations, the ALA3 chunk): one action per object, a key per
    frame of the game from frame 1, at 30 frames a second. placed: {placement index: its object}; sprites: {command
    index: the object of a glow sprite} (_sprites).

    An entry animates a special of DISP, so every draw of that special: its matrix is the curve's, moved by the
    special's rest position. A frame where its track hides it, or where its opacity is 0, has a scale of zero (what
    an FBX can carry); an opacity that changes is also the object's "opacity" property. The action plays once from
    its first key at the speed of the file: an entry's own speed, start and loop are in the object's "nu20_animation"
    (the game starts most of them on an event, and the others with these). Returns (objects animated, last frame)."""
    import an3
    import nu20
    anims = nu20.animations(d)
    if not anims["entries"]:
        return 0, 0
    name = nu20.names(d)
    place = {c: n for n, c in enumerate(nu20.placement_commands(disp))}
    count = last = 0
    for e in anims["entries"]:
        curve = anims["curves"][e["curve"]] if e["curve"] is not None else None
        track = anims["tracks"][e["track"]] if e["track"] is not None else None
        special = disp["specials"][e["special"]]
        commands = disp["blocks"][special["u_b0"]][2]
        obs = [placed[place[c]] for c in commands if place.get(c) in placed]
        obs += [sprites[c] for c in commands if c in (sprites or {})]
        if not obs or (curve is None and track is None):
            continue  # a draw without positions, or an entry that only names its special
        clip = an3.Clip.from_scene(curve) if curve else None
        length = track[0] if track else 1
        if clip:  # the first key is frame 1; the clip's own origin and rate (0 and 1 in most) are in frames too
            length = max(length, int(np.ceil(clip.origin + (clip.keys - 1) / (clip.rate or 1.0))) + 1)
        frames = np.arange(1, length + 1, dtype=np.float64)
        rest = np.array(e["matrix"], dtype=np.float64)
        matrices, opacity = [], np.ones(len(frames))
        for i, f in enumerate(frames):
            m = rest
            if clip:
                m, opacity[i] = clip.placement(f)
                m[3, :3] += rest[3, :3]
            matrices.append(_blender_matrix(m))
        shown = opacity > 0
        if track:
            steps = np.array([t for t, _ in track[1]])
            state = np.array([True] + [on for _, on in track[1]])  # shown until its first step
            shown &= state[np.searchsorted(steps, frames, side="right")]
        label = name(special["u_b4"])
        for ob in obs:
            # a draw also animated by its vertices (8 in the game: shock waves) moves within the clip it holds
            action = _placement_keys(ob, f"{label} {ob.name.rsplit(' ', 1)[-1]}" if len(obs) > 1 else label,
                                     frames, matrices, None if shown.all() else shown,
                                     ob.animation_data.action if ob.animation_data else None)
            if opacity.min() < 1:
                ob["opacity"] = float(opacity[0])
                fc = _fcurve(action, ob, '["opacity"]', 0, "placement")
                fc.keyframe_points.add(len(frames))
                fc.keyframe_points.foreach_set("co", np.column_stack((frames, opacity)).ravel())
                fc.update()
            ob["nu20_animation"] = {"special": label, "frames": length, "speed": e["speed"], "start": e["start"],
                                    "playing": e["playing"], "loops": e["loops"]}
            count += 1
        last = max(last, length)
    if count:
        sc = bpy.context.scene
        sc.frame_start, sc.render.fps = 1, 30
        sc.frame_end = sc["nu20_animation_frames"] = max(last, sc.get("nu20_animation_frames", 0))
        sc.frame_set(1)
    return count, last


def _vertex_animations(d, draws, disp, posed):
    """The draws animated by their vertices (a crowd figure, seaweed, a shock wave: nu20.poses): one shape key per
    pose, "pose 000" (the mesh itself) onwards, and one action per clip of the scene (nu20.pose_clips), a key per
    step with straight lines between them: at 30 frames a second, what the game plays for a crowd figure (0x410e40,
    0x492de0). An action belongs to an object: it moves properties "draw<n> pose NNN" that drive the shape keys, so
    that an FBX holds every clip as a take. A model in several draws (a figure and its sword) has them on its first
    object, which drives the others. posed: {draw index: its object}. Returns the number of actions."""
    import nu20
    if not posed:
        return 0
    name = nu20.names(d)
    clips = dict(nu20.pose_clips(d))
    models = [(offset, [di for di, _ in pairs if di in posed]) for offset, pairs in nu20.special_draws(disp)]
    models = [(offset, mine) for offset, mine in models if mine]
    models += [(None, [di]) for di in posed if not any(di in mine for _, mine in models)]
    count = 0
    for offset, mine in models:
        owner, first = posed[mine[0]], mine[0]
        for di in mine:
            ob, frames = posed[di], nu20.poses(d, draws[di])[:, :, :3]
            if ob.data.shape_keys:
                continue  # a mesh two models share
            ob.shape_key_add(name="pose 000")
            for k in range(1, len(frames)):
                prop = f"draw{first} pose {k:03d}"
                owner[prop] = 0.0
                key = ob.shape_key_add(name=f"pose {k:03d}")
                key.data.foreach_set("co", frames[k].astype(np.float32).ravel())
                driver = key.driver_add("value").driver
                driver.type = "SUM"
                var = driver.variables.new()
                var.targets[0].id = owner
                var.targets[0].data_path = f'["{prop}"]'
        total = max(len(draws[di]["instance_streams"]) for di in mine)
        for clip, entries in clips.get(offset, []):
            weights = np.zeros((len(entries), total))
            for f, (a, b, blend) in enumerate(entries):
                weights[f, a] += 1 - blend / 256
                weights[f, b] += blend / 256
            label = name(clip)
            action = bpy.data.actions.new(label if len(models) == 1 or label == name(offset) else f"{name(offset)} {label}")
            action.use_fake_user = True
            if not owner.animation_data:
                owner.animation_data_create()
            owner.animation_data.action = action
            times = np.arange(1, len(entries) + 1, dtype=np.float64)
            for k in range(1, total):
                # every action keys every pose, so that none stays on from the action played before
                moving = weights[:, k].any()
                fc = _fcurve(action, owner, f'["draw{first} pose {k:03d}"]', 0, "poses")
                fc.keyframe_points.add(len(entries) if moving else 1)
                fc.keyframe_points.foreach_set(
                    "co", np.column_stack((times, weights[:, k])).ravel() if moving else (1.0, 0.0))
                for point in fc.keyframe_points:
                    point.interpolation = "LINEAR"
                fc.update()
            action["nu20"] = {"clip": label, "frames": len(entries), "draw": first}
            count += 1
    return count


def _blender_matrix(m):
    """A game matrix (row vectors) as a Blender one (column vectors)."""
    return Matrix(np.asarray(m).T.tolist())


def armature(name, skel, coll, root):
    """The skeleton of a character as a Blender armature. Each bone keeps the game's rest matrix (its axes are the
    joint's, so an animation of the game applies as it is); its length is only for display."""
    arm = bpy.data.objects.new(f"{name} skeleton", bpy.data.armatures.new(f"{name} skeleton"))
    coll.objects.link(arm)
    arm.parent = root
    arm.matrix_parent_inverse = Matrix.Identity(4)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    bones = []
    for j, world in zip(skel["joints"], skel["world"]):
        b = arm.data.edit_bones.new(j["name"])
        b.head, b.tail = (0, 0, 0), (0, 0.02, 0)
        b.matrix = _blender_matrix(world)
        if j["parent"] >= 0:
            b.parent = bones[j["parent"]]
        b["nu20_flags"] = j["flags"]
        bones.append(b)
    names = [b.name for b in bones]  # Blender renames a second bone of the same name
    bpy.ops.object.mode_set(mode="OBJECT")
    for x in skel["locators"]:
        em = bpy.data.objects.new(f"{name}:{x['name']}", None)
        em.empty_display_size = 0.02
        coll.objects.link(em)
        em.parent = root
        em.matrix_parent_inverse = Matrix.Identity(4)
        em.matrix_basis = _blender_matrix(x["matrix"] @ skel["world"][x["joint"]])
        em["nu20_joint"] = names[x["joint"]]
    return arm, names


def import_character(path, lod=0, d=None, definition=None):
    """A character (.ghg) into its own collection: the armature of one level of detail, a child collection per layer
    (what a character definition turns on and off), an object per draw of each part. A skinned part gets a vertex
    group per joint and an Armature modifier; a rigid part is moved to its joint and weighted to it alone."""
    import dat
    import nu20
    if d is None:
        d = pathlib.Path(path).read_bytes() if pathlib.Path(path).is_file() else dat.load(path)
    name = _short(path)
    skels = nu20.skeletons(d)
    if not skels:
        raise ValueError(f"{path}: no version 6 skeleton (an older character file, not read yet)")
    skel = skels[min(lod, len(skels) - 1)]
    draws, _ = nu20.meshes(d)
    umtl = nu20.materials(d)
    imgs = images(name, nu20.textures(d))
    specials = nu20.special_draws(nu20.display(d))
    part_name = nu20.names(d)
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    root = root_object()
    arm, joints = armature(name, skel, coll, root)
    looks = [nu20.look(m) for m in umtl["materials"]]
    shown, picked = None, {}
    if definition is not None:
        # the definition gives a texture to a material by its slot number, and names the part to show in a layer
        name = definition.name
        coll.name = name
        for slot, stage, file in definition.textures:
            img = _definition_image(file)
            if img is None or stage != 0:
                continue
            imgs.append(img)
            for m, look in zip(umtl["materials"], looks):
                if m["definition_slot"] == slot:
                    look["textures"]["colour"] = len(imgs) - 1
        shown = definition.fields["Default Layers"]
        picked = {layer: part.lower() for layer, part in definition.layer_specials}
    mats = [material(name, look, imgs, baked=False) for look in looks]
    count = 0
    for number, (layer, first, rigid, skinned) in enumerate(skel["layers"]):
        sub = bpy.data.collections.new(f"{name}:{layer}")
        sub["nu20_layer"] = number
        coll.children.link(sub)
        for flags, joint, special in skel["parts"][first:first + rigid + skinned]:
            offset, pairs = specials[special]
            if number in picked and part_name(offset).lower() != picked[number]:
                continue  # another variant of this layer (one of the eight hairs, a peg leg...)
            for di, ma in pairs:
                draw = draws[di]
                me = mesh(f"{name}:draw{di}", d, draw)
                me.materials.append(mats[ma])
                ob = bpy.data.objects.new(f"{name}:{part_name(offset)} draw{di}", me)
                sub.objects.link(ob)
                ob.parent = arm
                ob.matrix_parent_inverse = Matrix.Identity(4)
                ob["nu20"] = {"draw": di, "material": ma, "special": special, "flags": flags, "joint": joint}
                # the expressions of a face: one shape key per blend shape, by its number in the file
                shapes = nu20.morph_targets(draw)
                if shapes:
                    rest = np.empty(len(me.vertices) * 3, np.float32)
                    me.vertices.foreach_get("co", rest)
                    ob.shape_key_add(name="Basis")
                    for target in sorted(shapes):
                        key = ob.shape_key_add(name=f"shape {target:02d}")
                        key.data.foreach_set("co", (rest.reshape(-1, 3) + shapes[target]).ravel())
                g = nu20.geometry(d, draw)
                if 9 in g and 10 in g:
                    palette = nu20.deref(draw["bytes"])
                    index, weight = g[9].astype(int), g[10] / 255
                    for slot in np.unique(index[weight > 0]):
                        vg = ob.vertex_groups.new(name=joints[palette[slot]])
                        for column in range(index.shape[1]):
                            rows = np.nonzero((index[:, column] == slot) & (weight[:, column] > 0))[0]
                            for w in np.unique(weight[rows, column]):
                                vg.add(rows[weight[rows, column] == w].tolist(), float(w), "ADD")
                else:
                    # rigid: vertices in the joint's space, moved to the rest pose and bound to that joint
                    me.transform(_blender_matrix(skel["world"][joint]), shape_keys=True)
                    ob["nu20_joint_space"] = True
                    ob.vertex_groups.new(name=joints[joint]).add(range(len(me.vertices)), 1.0, "REPLACE")
                ob.modifiers.new("skeleton", "ARMATURE").object = arm
                count += 1
        # breakup and blow-up layers hold the loose pieces of a character that falls apart: hidden by default
        if shown is not None:
            hidden = not shown >> number & 1
        else:
            hidden = rigid and not skinned and any(w in layer.lower() for w in ("breakup", "blowup", "blowups"))
        if hidden:
            sub.hide_render = sub.hide_viewport = True
    subs = [c for c in coll.children if c.objects]
    if subs and all(c.hide_viewport for c in subs):
        # a face's own definition turns its one layer off (the character wearing it turns it on): shown when alone
        for c in subs:
            c.hide_render = c.hide_viewport = False
    coll["nu20"] = {"path": path, "lod": min(lod, len(skels) - 1), "lods": len(skels), "joints": len(joints),
                    "objects": count,
                    "layers": len(skel["layers"]), "materials": len(mats), "textures": len(imgs)}
    return coll


def _fcurve(action, arm, path, index, group):
    if hasattr(action, "fcurve_ensure_for_datablock"):  # Blender 4.4 and later: actions with slots
        return action.fcurve_ensure_for_datablock(arm, path, index=index, group_name=group)
    return action.fcurves.new(path, index=index, action_group=group)


def import_animations(arm, skel, pac, only=None):
    """The clips of a character's .pac as Blender actions on its armature, one key per frame of the game (30 a
    second), each named after its clip. Every bone gets location, rotation (quaternion) and scale curves: what the
    clip gives relative to the bone's rest pose. Returns the actions; the last one is left playing."""
    import re
    import an3
    import cbs
    import dat
    data = pathlib.Path(pac).read_bytes() if pathlib.Path(pac).is_file() else dat.load(pac)
    rest = [np.asarray(m, dtype=np.float64) for m in skel["rest"]]
    inverse = [np.linalg.inv(m.T) for m in rest]  # Blender's column vectors
    bones = [b.name for b in arm.data.bones]  # the armature's bones are in joint order
    if not arm.animation_data:
        arm.animation_data_create()
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    actions = []
    faces, shapes, hands = cbs.files(data), _face_drivers(arm), _hand_drivers(arm)
    faces = {n.lower(): v for n, v in faces.items()}
    # the blend shape file an action of the pack's animation set gives each clip, and the parts its objects move
    bound = cbs.bound(pac, data) if not pathlib.Path(pac).is_file() else {}
    parts = _shape_parts(arm)
    for name, packed in an3.clips(data).items():
        if only and not re.search(only, name, re.I):
            continue
        clip = an3.Clip(an3.inflate(packed))
        if clip.joints > len(rest):
            print("skipped", name, f"{clip.joints} joints for a skeleton of {len(rest)}")
            continue
        animated = clip.animated()
        frames = max(clip.frames, 1)
        keys = np.zeros((clip.joints, frames, 10))
        last = [None] * clip.joints
        for f in range(frames):
            locals_ = an3.local_matrices(clip.pose(clip.start + f), animated, rest[:clip.joints])
            for j, m in enumerate(locals_):
                loc, rot, scale = Matrix((inverse[j] @ m.T).tolist()).decompose()
                if last[j] is not None and rot.dot(last[j]) < 0:
                    rot.negate()  # the same rotation, on the side of the previous key
                last[j] = rot
                keys[j, f] = (*loc, *rot, *scale)
        action = bpy.data.actions.new(name.removesuffix(".an3").removesuffix("_ps3"))
        action.use_fake_user = True
        arm.animation_data.action = action
        times = np.arange(1, frames + 1, dtype=np.float64)
        for j in range(clip.joints):
            if not animated[j].any():
                continue
            base = f'pose.bones["{bones[j]}"].'
            for path, first, count in (("location", 0, 3), ("rotation_quaternion", 3, 4), ("scale", 7, 3)):
                for k in range(count):
                    fc = _fcurve(action, arm, base + path, k, bones[j])
                    fc.keyframe_points.add(frames)
                    fc.keyframe_points.foreach_set("co", np.column_stack((times, keys[j, :, first + k])).ravel())
                    fc.update()
        # the face during the clip (its blinks, its mouths): the clip's blend shape animation, as curves of the
        # armature's "shape NN" properties, which drive the shape keys of the face. Every action keys every one of
        # them, so that an expression does not stay on from the action played before.
        face = faces.get(cbs.partner(name))
        keyed = cbs.Shapes(cbs.inflate(face)).keys() if face and shapes else {}
        # the body's own file: the one an action gives the clip, otherwise the "_hands" file of its name, or the
        # file of its name. Each of its objects moves one part of the model (cbs.drives): a hand of a minifig, the
        # face of Davy Jones (his beard) and his right hand, the hands and feet of a monkey, the eyes of an animal.
        stem = re.sub(r"(_ps3)?\.an3$", "", name.lower())
        body = faces.get(bound.get(name.lower()) or cbs.partner(name, "hands")) or faces.get(stem + ".cbs")
        body = cbs.Shapes(cbs.inflate(body)) if body and parts else None
        held = {}
        for number, part in enumerate(cbs.drives(body, parts) if body else ()):
            if part == "shape" and not face:
                keyed = body.keys(number)
            elif part in HAND_OBJECTS:
                held[part] = body.keys(number)
        for target in shapes:
            fc = _fcurve(action, arm, f'["shape {target:02d}"]', 0, "face")
            points = keyed.get(target, [(0, 0.0)])
            fc.keyframe_points.add(len(points))
            fc.keyframe_points.foreach_set("co", np.array([(f + 1, w) for f, w in points], np.float64).ravel())
            for point in fc.keyframe_points:
                point.interpolation = "LINEAR"
            fc.update()
        for side in HAND_OBJECTS:
            for target in hands.get(side, ()):
                fc = _fcurve(action, arm, f'["{side} hand {target:02d}"]', 0, "hands")
                points = held.get(side, {}).get(target, [(0, 0.0)])
                fc.keyframe_points.add(len(points))
                fc.keyframe_points.foreach_set("co", np.array([(f + 1, w) for f, w in points], np.float64).ravel())
                for point in fc.keyframe_points:
                    point.interpolation = "LINEAR"
                fc.update()
        action["nu20"] = {"clip": name, "frames": clip.frames, "keys": clip.keys, "flags": clip.flags,
                          "face": bool(keyed), "hands": bool(held)}
        actions.append(action)
    return actions


def _face_drivers(arm):
    """The numbers of the face's blend shapes, each driven from now on by a property "shape NN" of the armature: an
    action of the armature can then hold the face's animation beside the bones'. The face is the mesh with the most
    shape keys among those hanging from the armature; on a creature it is its body (a monkey has 12, a donkey one).
    The hands of a minifig have their own properties (_hand_drivers)."""
    def hangs(o):
        while o is not None:
            if o == arm:
                return True
            o = o.parent
        return False
    keyed = [o for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys and hangs(o)
             and not any(s in c.name.lower() for c in o.users_collection for s in ("lefthand", "righthand"))]
    if not keyed:
        return []
    most = max(len(o.data.shape_keys.key_blocks) for o in keyed)
    # the face can be several meshes (the skin, and what shows through the mouth): those of its collection follow
    beside = {c for o in keyed if len(o.data.shape_keys.key_blocks) == most for c in o.users_collection}
    targets = set()
    for o in keyed:
        blocks = o.data.shape_keys.key_blocks
        if len(blocks) < most and not beside & set(o.users_collection):
            continue
        for block in blocks[1:]:
            target = int(block.name.split()[-1])
            targets.add(target)
            prop = f"shape {target:02d}"
            if prop not in arm:
                arm[prop] = 0.0
                arm.id_properties_ui(prop).update(min=-1.0, max=3.0, soft_min=0.0, soft_max=1.0)
            block.slider_min, block.slider_max = -1.0, 3.0  # the game's weights leave 0 to 1 (seen: -0.98 to 2.75)
            if o.data.shape_keys.animation_data and o.data.shape_keys.animation_data.drivers.find(
                    f'key_blocks["{block.name}"].value'):
                continue
            driver = block.driver_add("value").driver
            driver.type = "AVERAGE"
            var = driver.variables.new()
            var.type = "SINGLE_PROP"
            var.targets[0].id = arm
            var.targets[0].data_path = f'["{prop}"]'
    return sorted(targets)


# The hands as a blend shape animation numbers them: object 0 the left one. A minifig's hand layers come in that
# order (TT0_LeftHand, TT1_RightHand), and the hand that keeps its clip shape in every sword clip is the right one.
HAND_OBJECTS = ("left", "right")


def _shape_parts(arm):
    """What cbs.slots gives for a character file, from the character in the scene: one entry per layer that holds
    meshes with shape keys, in the order of the layers: ("left" or "right" for a hand layer of a minifig, "shape"
    for another: what _face_drivers drives; None; the target counts of its meshes)."""
    out = []
    home = arm.users_collection[0] if arm.users_collection else None
    for sub in sorted(home.children if home else (), key=lambda c: c.get("nu20_layer", 0)):
        counts = {len(o.data.shape_keys.key_blocks) - 1 for o in sub.objects if o.type == "MESH" and o.data.shape_keys}
        if counts:
            side = next((s for s in HAND_OBJECTS if f"{s}hand" in sub.name.lower()), "shape")
            out.append((side, None, counts))
    return out


def _hand_drivers(arm):
    """{"left": [targets], "right": [targets]}: the grips of each hand of a minifig (the meshes of its hand layers
    that have shape keys), each driven from now on by a property "<side> hand NN" of the armature."""
    out = {}
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.data.shape_keys:
            continue
        side = next((s for s in ("left", "right") if any(f"{s}hand" in c.name.lower() for c in o.users_collection)),
                    None)
        p = o
        while p is not None and p != arm:
            p = p.parent
        if side is None or p is None:
            continue
        for block in o.data.shape_keys.key_blocks[1:]:
            target = int(block.name.split()[-1])
            out.setdefault(side, set()).add(target)
            prop = f"{side} hand {target:02d}"
            if prop not in arm:
                arm[prop] = 0.0
                arm.id_properties_ui(prop).update(min=-1.0, max=3.0, soft_min=0.0, soft_max=1.0)
            block.slider_min, block.slider_max = -1.0, 3.0
            if o.data.shape_keys.animation_data and o.data.shape_keys.animation_data.drivers.find(
                    f'key_blocks["{block.name}"].value'):
                continue
            driver = block.driver_add("value").driver
            driver.type = "AVERAGE"
            var = driver.variables.new()
            var.type = "SINGLE_PROP"
            var.targets[0].id = arm
            var.targets[0].data_path = f'["{prop}"]'
    return {side: sorted(targets) for side, targets in out.items()}


def _definition_image(file):
    """A texture a character definition names (a .tex file, which is a DDS), as a Blender image."""
    import chardef
    import dat
    path = chardef.archive_path(file, "_nxg.tex")
    if path not in dat.A:
        print("missing texture", path)
        return None
    target = CACHE / "definitions" / (pathlib.PurePosixPath(path).stem + ".dds")
    target.parent.mkdir(parents=True, exist_ok=True)
    data = dat.load(path)
    if not target.exists() or target.stat().st_size != len(data):
        _write_cache(target, data)
    return bpy.data.images.load(str(target), check_existing=True)


def import_definition(path, lod=0):
    """A character as the game puts it together from its definition (.cd): the model the definition names, with the
    layers it turns on, the part it picks in each, its textures, and its attachments (a minifig's face is one: a
    character of its own, hung on a locator)."""
    import chardef
    import dat
    import nu20
    definition = chardef.Definition(dat.load(path))
    definition.name = pathlib.PurePosixPath(path).stem
    model = chardef.archive_path(definition.model, "_nxg.ghg")
    coll = import_character(model, lod, definition=definition)
    arm = next(o for o in coll.objects if o.type == "ARMATURE")
    skel = nu20.skeletons(dat.load(model))[coll["nu20"]["lod"]]
    sets = [p for s in definition.anim_sets for p in sorted(dat.A) if p.endswith(f"/{s.lower()}.pac")]
    coll["nu20"] = {**coll["nu20"].to_dict(), "definition": path, "anim_sets": sets}
    _tint(coll.all_objects, definition.fields.get("Default Tint Colour"))
    for a in definition.attachments:
        file = a.get("Resource File")
        order = list(skel["locator_order"])  # a locator's number in the game's files to its place in the skeleton
        if not file or a["Locator"] >= len(order) or order[a["Locator"]] >= len(skel["locators"]):
            continue
        base = chardef.archive_path(file, "")
        try:
            if base + ".cd" in dat.A:
                child = import_definition(base + ".cd", lod)
            elif base + "_nxg.ghg" in dat.A:
                child = import_character(base + "_nxg.ghg", lod)
            else:  # a hat: a scene
                child = import_scene(base + "_nxg.gsc", baked=False, animate=False)
        except (ValueError, KeyError) as e:
            print("attachment not imported:", a["Attachment Name"], e)
            continue
        bpy.context.scene.collection.children.unlink(child)
        coll.children.link(child)
        locator = skel["locators"][order[a["Locator"]]]
        hung = next((o for o in child.objects if o.type == "ARMATURE"), None)
        if hung is None:  # a scene: its objects under one empty
            hung = bpy.data.objects.new(f"{definition.name}:{a['Attachment Name']}", None)
            hung.empty_display_size = 0.02
            child.objects.link(hung)
            # the scene also holds the object's other levels of detail: keep the draws of the object named
            scene = dat.load(base + "_nxg.gsc")
            name_of = nu20.names(scene)
            keep = {di for offset, pairs in nu20.special_draws(nu20.display(scene))
                    if name_of(offset).lower() == a["Object Name"].lower() for di, _ in pairs}
            for o in list(child.all_objects):
                if o is hung or o.type != "MESH":
                    continue
                if keep and o["nu20"]["draw"] not in keep:
                    bpy.data.objects.remove(o)
                    continue
                for c in o.users_collection:  # out of the scene importer's hidden "shadow casters"
                    c.objects.unlink(o)
                child.objects.link(o)
                o.parent = hung
                o.matrix_parent_inverse = Matrix.Identity(4)
        bone = arm.data.bones[locator["joint"]]
        hung.parent, hung.parent_type, hung.parent_bone = arm, "BONE", bone.name
        # a child of a bone hangs from the bone's tail: cancel that, then place it on the locator
        tail = arm.matrix_world @ bone.matrix_local @ Matrix.Translation((0, bone.length, 0))
        hung.matrix_parent_inverse = tail.inverted() @ root_object().matrix_world @ _blender_matrix(
            np.asarray(locator["matrix"]) @ skel["world"][locator["joint"]])
        hung.matrix_basis = Matrix.Identity(4)
        child["nu20_attachment"] = {"name": a["Attachment Name"], "locator": locator["name"], "layer": a["Layer"]}
        _tint(child.all_objects, a.get("Tint Colour"))
    return coll


def _tint(objects, colour):
    """The tint a definition gives a character or an attachment (the red of a pirate's rag, on a hat stored without
    colour): multiplied into the vertex colour, which every material multiplies by. Assumed to multiply."""
    if colour is None or all(abs(c - 1) < 1e-3 for c in colour):
        return
    for me in {o.data for o in objects if o.type == "MESH"}:
        attr = me.color_attributes.get(f"key{COLOUR_KEY}")
        if attr is None:
            continue
        values = np.empty(len(attr.data) * 4, np.float32)
        attr.data.foreach_get("color", values)
        values = values.reshape(-1, 4)
        values[:, :3] *= np.asarray(colour[:3], np.float32)
        attr.data.foreach_set("color", values.ravel())


TINTED_PIXELS = 256 * 256  # the largest texture copied in a colour: the masks of bricks are 16 to 256 pixels wide


def _linear(colour):
    """A display (sRGB) colour as the linear value Blender's shaders work in."""
    c = np.asarray(colour, float)
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).tolist())


def _hex(colour):
    return "".join(f"{round(float(c) * 255):02x}" for c in colour)


def _tinted(image, colour):
    """A copy of a texture multiplied by a colour, as a PNG of the cache: what a brick's mask looks like on a brick
    of that colour. One file per texture and colour, shared by every scene."""
    if not image.size[0] or (np.asarray(colour) >= 0.9).all():
        return image
    source = pathlib.Path(bpy.path.abspath(image.filepath))
    file = CACHE / "tinted" / f"{source.parent.name} {source.stem} x {_hex(colour)}.png"
    if not file.exists():
        w, h = image.size
        px = np.empty(w * h * 4, np.float32)
        image.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        px[:, :3] *= np.asarray(colour, np.float32)
        new = bpy.data.images.new(file.stem, w, h, alpha=True)
        new.pixels.foreach_set(px.ravel())
        part = file.with_name(f"{file.stem}.{os.getpid()}.png")
        part.parent.mkdir(parents=True, exist_ok=True)
        new.filepath_raw, new.file_format = str(part), "PNG"
        new.save()
        bpy.data.images.remove(new)
        os.replace(part, file)
    return bpy.data.images.load(str(file), check_existing=True)


def _faded(image, opacity, added):
    """A copy of a texture whose alpha holds what the format cannot say otherwise: the opacity its vertices give it
    and, for a texture added to what is behind (caustics, a glow), its brightness."""
    source = pathlib.Path(bpy.path.abspath(image.filepath))
    file = CACHE / "tinted" / f"{source.parent.name} {source.stem} {'add' if added else 'alpha'} {opacity}.png"
    if not file.exists():
        w, h = image.size
        px = np.empty(w * h * 4, np.float32)
        image.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        if added:
            px[:, 3] = px[:, :3].max(1)
        px[:, 3] *= opacity / 16
        new = bpy.data.images.new(file.stem, w, h, alpha=True)
        new.alpha_mode = "CHANNEL_PACKED"
        new.pixels.foreach_set(px.ravel())
        part = file.with_name(f"{file.stem}.{os.getpid()}.png")
        part.parent.mkdir(parents=True, exist_ok=True)
        new.filepath_raw, new.file_format = str(part), "PNG"
        new.save()
        bpy.data.images.remove(new)
        os.replace(part, file)
    return bpy.data.images.load(str(file), check_existing=True)


def export_fbx(out, scale=1.0, take=False, moving=False):
    """The open scene as one FBX for other tools: what is shown, one skeleton per character, every action, the
    textures inside the file. It changes the scene to fit the format, so save the .blend before:
    - an attachment (a face, a character of its own; a hat, a scene under an empty) becomes a mesh of the main
      armature bound to the bone it hangs from: Blender's own FBX importer fails on an armature hung on a bone;
    - a material's texture is wired straight into Base Color, the only place the exporter looks for one;
    - the vertex colour and material colour a surface is multiplied by become materials: one per colour of the mesh,
      plain or with a tinted copy of its texture (the vertex colours themselves stay in the mesh, as colour layers).
    `take`: a cutscene. Each object keeps its own action, the file holds one animation, the length of the scene, and
    the cameras are written too (the cuts are not: the format has no place for them).
    `moving`: a scene whose objects move (_object_animations). One animation too, each object with its own action
    from frame 1, and keys only where a value changes: keeping every key gives each still object of a level nine
    curves as long as the scene (1 GB for the 6,001 frames of the maelstrom)."""
    take = take or moving
    for mat in bpy.data.materials:
        # a flipbook (_texture_animations) goes as the picture its material holds: the exporter writes no animation
        # of a material, and a sequence has no pixels to tint
        still = bpy.data.images.get(mat.get("nu20_flipbook", ""))
        node = mat.node_tree.nodes.get("colour") if mat.node_tree else None
        if still and node:
            node.image = still
    for arm in [o for o in bpy.data.objects if o.type == "ARMATURE" and o.parent_type != "BONE"]:
        arm.data.pose_position = "REST"
        held = None
        if take and arm.animation_data and arm.animation_data.action:
            # out of its action while its attachments are bound: an actor not yet shown has a scale of zero
            held = (arm.animation_data.action, getattr(arm.animation_data, "action_slot", None))
            arm.animation_data.action = None
            arm.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        holders = [o for o in bpy.data.objects if o.parent == arm and o.parent_type == "BONE"]
        for o in [o for o in bpy.data.objects if o.type == "MESH"]:
            holder = o
            while holder is not None and holder not in holders:
                holder = holder.parent
            if holder is None:
                continue
            world = o.matrix_world.copy()
            o.data = o.data.copy()
            o.data.transform(arm.matrix_world.inverted() @ world, shape_keys=True)
            o.parent, o.parent_type = arm, "OBJECT"
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.matrix_basis = Matrix.Identity(4)
            o.vertex_groups.clear()
            o.vertex_groups.new(name=holder.parent_bone).add(range(len(o.data.vertices)), 1.0, "REPLACE")
            for m in list(o.modifiers):
                o.modifiers.remove(m)
            o.modifiers.new("skeleton", "ARMATURE").object = arm
        for holder in holders:
            for child in list(holder.children_recursive):
                if child.type != "MESH":
                    bpy.data.objects.remove(child)
            bpy.data.objects.remove(holder)
        arm.data.pose_position = "POSE"
        if held:
            arm.animation_data.action = held[0]
            if held[1] is not None:
                arm.animation_data.action_slot = held[1]
        elif arm.animation_data:
            arm.animation_data.action = None  # every action is exported, none as "the" animation
    for o in bpy.data.objects:
        if take or o.type != "MESH" or not (o.animation_data and o.animation_data.action):
            continue
        # a mesh animated by its vertices (_vertex_animations): the same, and back to its first pose, or the take of
        # another model of the scene would hold this one's clip too
        o.animation_data.action = None
        for prop in [k for k in o.keys() if " pose " in k]:
            o[prop] = 0.0
    # The colour of a brick is in its vertices (x the material's colour), not in a texture: the texture of a LEGO
    # piece is a mask of studs or of its underside. The format has no vertex colour in a material, so a mesh of a few
    # colours gets one material per colour: plain, or with a copy of its texture tinted by it.
    done, made = set(), {}  # meshes seen, and the material of each colour: one for the whole file
    for o in [o for o in bpy.data.objects if o.type == "MESH" and o.visible_get() and o.data.materials]:
        me, mat = o.data, o.data.materials[0]
        attr = me.color_attributes.get(f"key{COLOUR_KEY}")
        if mat is None or attr is None or me.name in done or not len(me.polygons):
            continue
        done.add(me.name)
        node = next((n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image
                     and n.image.colorspace_settings.name != "Non-Color"), None)
        points = np.empty(len(me.vertices) * 4, np.float32)
        attr.data.foreach_get("color", points)
        corners = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", corners)
        starts = np.array([p.loop_start for p in me.polygons])
        faces = np.add.reduceat(points.reshape(-1, 4)[corners], starts) / np.array(
            [p.loop_total for p in me.polygons])[:, None]
        look = mat.get("nu20", {})
        base = np.array(look.get("colour", (1, 1, 1, 1)))
        # scenery carries its baked light in a second vertex colour and its own colour at full value; a character,
        # a hat or a prop has none (the importer fills it with ones) and its colour is 0x80 for "no change". Assumed.
        light = me.color_attributes.get(f"key{LIGHT_KEY}")
        lit = False
        if light is not None:
            values = np.empty(len(me.vertices) * 4, np.float32)
            light.data.foreach_get("color", values)
            lit = bool((values < 0.99).any())
        blend = look.get("blend", "opaque")
        if node is not None and blend != "opaque" and node.image.size[0]:
            # an overlay (foam, clouds, caustics): the opacity of its vertices and material goes into its texture
            # like its colour, the alpha of a mesh without baked light is 0x80 for "all of it" (assumed, from the
            # game's own interface pieces: opaque pictures whose vertices all say 0x80)
            # (not named `scale`: that is the size of the file, and every FBX with such a mesh came out twice as large)
            full = 1.0 if lit else CHARACTER_COLOUR_SCALE
            opacity = int(round(float(np.clip(faces[:, 3].mean() * base[3] * full, 0, 1)) * 16))
            if blend == "add" or opacity < 16:
                key = (mat.name, f"{blend} {opacity}")
                if key not in made:
                    made[key] = new = mat.copy()
                    new.name = f"{mat.name} {key[1]}"
                    copy = next(n for n in new.node_tree.nodes if n.type == "TEX_IMAGE" and n.image == node.image)
                    copy.image = _faded(node.image, max(opacity, 1), blend == "add")
                me.materials.clear()
                me.materials.append(made[key])
            continue
        if node is not None and node.image.size[0] * node.image.size[1] > TINTED_PIXELS:
            continue  # a real texture (ground, wood, a face), shaded by its vertices: kept as it is
        tint = np.clip(faces * base * (1.0 if lit else CHARACTER_COLOUR_SCALE), 0, 1)
        if node is not None or blend == "opaque":
            tint[:, 3] = 1  # see-through only where the material blends (the shadows laid on the ground of hub_a)
        steps, which = np.unique(np.round(tint * 32).astype(int), axis=0, return_inverse=True)
        if len(steps) > 24:  # a gradient, not a few colours: its average
            steps, which = np.round(tint.mean(0, keepdims=True) * 32).astype(int), np.zeros(len(faces), int)
        if node is not None and (steps[:, :3] >= 29).all():
            continue  # a texture that nothing tints
        me.materials.clear()
        for step in steps:
            colour = step / 32  # as the game multiplies them: display values, not linear light
            key = (None if node is None else mat.name,
                   _hex(colour[:3]) + (f" alpha {step[3]}" if step[3] < 32 else ""))
            if key not in made and node is None:
                made[key] = new = bpy.data.materials.new(f"colour {key[1]}")
                new.use_nodes = True
                bsdf = new.node_tree.nodes["Principled BSDF"]
                bsdf.inputs["Base Color"].default_value = (*_linear(colour[:3]), 1)
                bsdf.inputs["Roughness"].default_value = 0.8
                bsdf.inputs["Alpha"].default_value = colour[3]
                if colour[3] < 1 and hasattr(new, "surface_render_method"):
                    new.surface_render_method = "BLENDED"
            elif key not in made:
                made[key] = new = mat.copy()
                new.name = f"{mat.name} x {key[1]}"
                copy = next(n for n in new.node_tree.nodes if n.type == "TEX_IMAGE" and n.image == node.image)
                copy.image = _tinted(node.image, colour[:3])
            me.materials.append(made[key])
        me.polygons.foreach_set("material_index", which.ravel().astype(np.int32))
    for mat in bpy.data.materials:
        nt = mat.node_tree
        if nt is None:
            continue
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image
                    and n.image.colorspace_settings.name != "Non-Color"), None)
        if tex and bsdf is None and any(n.type == "OUTPUT_MATERIAL" for n in nt.nodes):
            # scenery, drawn as its own light (BAKED): the format only knows a lit surface with a texture
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Roughness"].default_value = 0.8
        if bsdf and tex:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            # ... and only on a Principled BSDF that is the surface itself (a cut-out goes through a mix shader)
            nt.links.new(bsdf.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
            look = mat.get("nu20", {})
            if look.get("alpha_test") is not None or look.get("blend", "opaque") != "opaque":
                nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])  # a cut-out (stubble, a feather)
    for img in bpy.data.images:
        if img.filepath and not img.packed_file and pathlib.Path(bpy.path.abspath(img.filepath)).exists():
            img.pack()
    out = pathlib.Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(out), use_visible=True, global_scale=scale,
        object_types={"ARMATURE", "MESH", "EMPTY", "CAMERA"} if take else {"ARMATURE", "MESH", "EMPTY"},
        add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=not take, bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=not moving, bake_anim_simplify_factor=0.01 if moving else 0.0,
        path_mode="COPY", embed_textures=True,
        mesh_smooth_type="FACE")
    return out


def _fcurves(ob):
    """The curves of an object's own action, with or without slots (Blender 4.4 and later)."""
    data = ob.animation_data
    if not data or not data.action:
        return []
    if hasattr(data.action, "layers") and getattr(data, "action_slot", None) is not None:
        return [fc for layer in data.action.layers for strip in layer.strips
                for fc in (strip.channelbag(data.action_slot).fcurves if strip.channelbag(data.action_slot) else [])]
    return list(data.action.fcurves)


def _placement_keys(ob, name, frames, matrices, shown=None, action=None):
    """An action that moves an object: one Blender matrix per frame, as location, rotation and scale curves. A frame
    where it is not shown has a scale of zero (what an FBX file can carry). With `action`, the curves are added to
    that action of the object instead of a new one."""
    if not ob.animation_data:
        ob.animation_data_create()
    ob.rotation_mode = "QUATERNION"
    if action is None:
        action = bpy.data.actions.new(name)
        ob.animation_data.action = action
    keys, last = np.zeros((len(frames), 10)), None
    for i, m in enumerate(matrices):
        loc, rot, scale = m.decompose()
        if last is not None and rot.dot(last) < 0:
            rot.negate()
        last = rot
        keys[i] = (*loc, *rot, *(scale if shown is None or shown[i] else (0, 0, 0)))
    for path, first, count in (("location", 0, 3), ("rotation_quaternion", 3, 4), ("scale", 7, 3)):
        for k in range(count):
            fc = _fcurve(action, ob, path, k, "placement")
            fc.keyframe_points.add(len(frames))
            fc.keyframe_points.foreach_set("co", np.column_stack((frames, keys[:, first + k])).ravel())
            fc.update()
    ob.matrix_basis = matrices[0]
    return action


CAMERA_AXES = Matrix.Diagonal((1, 1, -1, 1))  # a camera of the game looks along +z, Blender's along -z


def import_cutscene(path, lod=0, cast=None, scenery=True):
    """A cutscene (.cu2, tools/cu2.py) played in Blender, one frame of the game per frame: the set its list names,
    each actor from its definition with its body clip as an action and its root clip on the armature, each prop from
    the prop scenes of the list or from the set, and the cameras, with a timeline marker per cut (Blender changes
    camera at a marker bound to one). `cast`: a regular expression, only the actors and props it matches.
    Returns the collection; what could not be placed is in its "nu20" property."""
    import re
    import an3
    import chardef
    import cu2
    import dat
    import nu20
    c = cu2.Cutscene(dat.load(path))
    script = cu2.scripts().get(path.lower(), {})
    name = _short(path).removesuffix("_pc")
    top = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(top)
    root = root_object()
    frames = np.arange(0, c.frames + 1, dtype=np.float64)
    missing, files = [], {}
    for p in dat.A:
        files.setdefault(p.rsplit("/", 1)[-1], p)

    def adopt(coll):
        bpy.context.scene.collection.children.unlink(coll)
        top.children.link(coll)
        return coll

    def moved(ob, label, entry, prop=False):
        clip = c.clip(entry["root"]["at"]) if entry["root"] else None
        body = c.clip(entry["clip"]["at"]) if entry["clip"] else None
        if clip is None:
            ob.matrix_basis = _blender_matrix(entry["matrix"])
            if not entry.get("switch"):
                return
            _placement_keys(ob, label, frames, [ob.matrix_basis.copy()] * len(frames),
                            [c.drawn(entry, f) for f in frames])
            return
        values = [clip.values(f)[0] for f in frames]
        # a prop's clip counts from the place of its entry, an actor's root clip from the level's origin
        places = [_blender_matrix(c.placement(clip, v, entry if prop else None)) for v in values]
        _placement_keys(ob, label, frames, places,
                        [c.shown(clip, v, f, body) and c.drawn(entry, f) for v, f in zip(values, frames)])

    # the set, and the scenes the game takes the props from, in its order (cu2.prop_scenes): the level's own, the
    # builder scenes and stuff/things, which it always has loaded (a sword, a chest, a heart), and the prop scenes of
    # the list. An object of the game ("special") is named, and a prop takes those of its name
    sets = [files[f"{x.lower()}_nxg.gsc"] for x in script.get("level", []) if f"{x.lower()}_nxg.gsc" in files]
    sources = cu2.prop_sources(c, script)
    named = {}  # prop name -> (scene collection, draws)
    props = sorted({scene for _, scene in sources.values()} - set(sets))
    if not scenery:  # without the set, the props that are objects of the set still come, alone
        props += [scene for scene in sets if any(source == scene for _, source in sources.values())]
    for scene in (sets if scenery else []) + props:
        coll = adopt(import_scene(scene, baked=None if scene in sets else False, animate=False))
        data = dat.load(scene)
        name_of = nu20.names(data)
        for offset, pairs in nu20.special_draws(nu20.display(data)):
            if sources.get(name_of(offset).lower(), ("", ""))[1] == scene:
                named.setdefault(name_of(offset).lower(), (coll, {di for di, _ in pairs}))
    used, holders = {}, set()
    for n, x in enumerate(c.props):
        if cast and not re.search(cast, x["name"], re.I):
            continue
        if x["name"].lower() not in named:
            missing.append(x["name"])
            continue
        coll, draws = named[x["name"].lower()]
        holder = bpy.data.objects.new(f"{name}:prop {n:03d} {x['name']}", None)
        holder.empty_display_size = 0.05
        top.objects.link(holder)
        holder.parent = root
        holder.matrix_parent_inverse = Matrix.Identity(4)
        again = used.setdefault(x["name"].lower(), 0)
        used[x["name"].lower()] += 1
        for o in [o for o in coll.all_objects if o.type == "MESH" and o.get("nu20", {}).get("draw") in draws
                  and not o.get("cu2_copy")]:
            if again:  # the same prop a second time: its meshes shared
                o = o.copy()
                o["cu2_copy"] = True
                top.objects.link(o)
            o.parent = holder
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.matrix_basis = Matrix.Identity(4)  # the clip places the object, not the scene it comes from
        moved(holder, f"{name}:{x['name']} {n:03d}", x, True)
        holders.add(holder)
    for scene in props:  # what no prop of this take uses in a prop scene would lie at the origin
        coll = top.children.get(_short(scene))
        for o in list(coll.all_objects) if coll else ():
            if o.parent not in holders:
                bpy.data.objects.remove(o)

    # a face is an actor of its own, without a body: it goes to the next body whose definition wears that face
    faces = [x for x in c.actors if not x["clip"] and x["shapes_at"] is not None]
    waiting = []

    def weights(action, arm, prop, group, points):
        fc = _fcurve(action, arm, prop, 0, group)
        fc.keyframe_points.add(len(points))
        fc.keyframe_points.foreach_set("co", np.array(points, np.float64).ravel())
        for point in fc.keyframe_points:
            point.interpolation = "LINEAR"
        fc.update()

    for n, x in enumerate(c.actors):
        if cast and not re.search(cast, x["name"], re.I):
            continue
        if not x["clip"]:
            continue
        cd = files.get(x["name"].lower() + ".cd")
        try:
            if cd is None:
                raise ValueError("no definition of that name")
            coll = adopt(import_definition(cd, lod))
        except (ValueError, KeyError) as e:
            missing.append(f"{x['name']} ({e})")
            continue
        coll.name = f"{name}:actor {n:03d} {x['name']}"
        arm = next(o for o in coll.objects if o.type == "ARMATURE")
        arm.name = f"{name}:actor {n:03d} {x['name']}"
        skel = nu20.skeletons(dat.load(coll["nu20"]["path"]))[coll["nu20"]["lod"]]
        clip = c.clip(x["clip"]["at"])
        if clip.joints > len(skel["rest"]):
            missing.append(f"{x['name']} ({clip.joints} joints for a skeleton of {len(skel['rest'])})")
            continue
        rest = [np.asarray(m, dtype=np.float64) for m in skel["rest"]][:clip.joints]
        inverse = [np.linalg.inv(m.T) for m in rest]
        bones = [b.name for b in arm.data.bones]
        every = np.ones((clip.joints, 3), bool)  # a cutscene clip gives every joint whole
        keys, last = np.zeros((clip.joints, len(frames), 10)), [None] * clip.joints
        for i, f in enumerate(frames):
            v = clip.values(f)
            pose = np.ones((clip.joints, 3, 3))
            pose[:, 0], pose[:, 1] = v[:, 0:3], v[:, 3:6]
            if clip.channels >= 9:
                pose[:, 2] = v[:, 6:9]
            for j, m in enumerate(an3.local_matrices(pose, every, rest)):
                loc, rot, scale = Matrix((inverse[j] @ m.T).tolist()).decompose()
                if last[j] is not None and rot.dot(last[j]) < 0:
                    rot.negate()
                last[j] = rot
                keys[j, i] = (*loc, *rot, *scale)
        moved(arm, f"{name}:{x['name']} {n:03d}", x)  # the armature's own action; the bones go in the same one
        action = arm.animation_data.action if arm.animation_data and arm.animation_data.action else None
        if action is None:
            arm.animation_data_create()
            action = arm.animation_data.action = bpy.data.actions.new(f"{name}:{x['name']} {n:03d}")
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        for j in range(clip.joints):
            moving = np.ptp(keys[j], axis=0)
            base = f'pose.bones["{bones[j]}"].'
            for prop, first, count in (("location", 0, 3), ("rotation_quaternion", 3, 4), ("scale", 7, 3)):
                still = moving[first:first + count].max() < 1e-6
                for k in range(count):
                    fc = _fcurve(action, arm, base + prop, k, bones[j])
                    rows = np.column_stack((frames, keys[j, :, first + k]))[:1 if still else None]
                    fc.keyframe_points.add(len(rows))
                    fc.keyframe_points.foreach_set("co", rows.ravel())
                    fc.update()
        # the layers the root clip turns on (a hat taken off, a ship without its rigging): -1 leaves the definition's
        root = c.clip(x["root"]["at"]) if x["root"] else None
        if root is not None and root.channels >= 12:
            masks = [c.layers(root, root.values(f)[0]) for f in frames]
            inside = [m for m, f in zip(masks, frames) if root.origin <= f <= root.last_frame] or masks
            subs = {re.sub(r"\.\d+$", "", sub.name.split(":", 1)[-1]): sub for sub in coll.children}
            for number, layer in enumerate(skel["layers"]):
                sub = subs.get(layer[0])
                states = {bool(m >> number & 1) for m in inside if m != -1}
                if sub is None or not states:
                    continue
                if len(states) == 1:
                    sub.hide_render = sub.hide_viewport = not states.pop()
                    continue
                sub.hide_render = sub.hide_viewport = False  # it changes during the take: keyed on its objects
                for o in sub.objects:
                    last = None
                    for m, f in zip(masks, frames):
                        hidden = last if m == -1 and last is not None else not m >> number & 1
                        if hidden != last:
                            o.hide_render = o.hide_viewport = last = hidden
                            o.keyframe_insert("hide_render", frame=f)
                            o.keyframe_insert("hide_viewport", frame=f)
                    for fc in _fcurves(o):
                        for point in fc.keyframe_points:
                            point.interpolation = "CONSTANT"
        # the face and the grips of the hands, as in import_animations: curves of the armature's properties
        shapes, hands = _face_drivers(arm), _hand_drivers(arm)
        worn = {pathlib.PureWindowsPath(a.get("Resource File") or "").stem.lower()
                for a in chardef.Definition(dat.load(cd)).attachments}
        face = next((f for f in faces if f["name"].lower() in worn), None)
        own = c.shapes(x)
        keyed = {}
        if face is not None and shapes:
            faces.remove(face)
            keyed = c.shapes(face).keys()
        elif own is not None and own.objects == 1 and own.targets == len(shapes):
            keyed = own.keys()  # a creature: its own shapes
        elif shapes and clip.joints == 114:
            waiting.append((action, arm, shapes))  # a minifig whose face has another name here (face_Male)
            shapes = []
        for target in shapes:
            weights(action, arm, f'["shape {target:02d}"]', "face", keyed.get(target, [(0, 0.0)]))
        for number, side in enumerate(HAND_OBJECTS):
            held = own.keys(number) if own is not None and own.objects == 2 else {}
            for target in hands.get(side, ()):
                weights(action, arm, f'["{side} hand {target:02d}"]', "hands", held.get(target, [(0, 0.0)]))

    for action, arm, shapes in waiting:  # in the order of the list, the faces no definition names
        keyed = c.shapes(faces.pop(0)).keys() if faces else {}
        for target in shapes:
            weights(action, arm, f'["shape {target:02d}"]', "face", keyed.get(target, [(0, 0.0)]))

    def plane(key, default):
        """A clip plane of the list; a line for another machine ("5000 wii") does not count."""
        for value in script.get(key, []):
            try:
                return float(value)
            except ValueError:
                continue
        return default

    cams = []
    for k, cam in enumerate(c.cameras):
        ob = bpy.data.objects.new(f"{name}:camera {k:02d}", bpy.data.cameras.new(f"{name}:camera {k:02d}"))
        top.objects.link(ob)
        # the game sets the width of film a camera shows (cu2.Cutscene.film: the film's height times the picture's
        # proportions for a camera fitted on it, checked in game; the film's width for the others). The fit stays
        # vertical: past 16/9 the mod keeps the height and lets the width follow the window (docs/cutscenes.md)
        ob.data.sensor_fit, ob.data.sensor_width = "VERTICAL", c.film(k)
        ob.data.sensor_height = c.film(k) / min(c.aspect or 16 / 9, 16 / 9)
        ob.data.clip_start, ob.data.clip_end = plane("nearclip", 0.05), plane("farclip", 5000)
        views = [c.view(k, f) for f in (frames if cam["joint"] is not None else frames[:1])]
        world = [GAME_AXES @ _blender_matrix(m) @ CAMERA_AXES for m, _ in views]
        ob.data.lens = views[0][1] or 35
        if len(views) > 1:
            _placement_keys(ob, f"{name}:camera {k:02d}", frames, world)
            if max(f for _, f in views) - min(f for _, f in views) > 1e-4:
                ob.data.animation_data_create()
                zoom = ob.data.animation_data.action = bpy.data.actions.new(f"{name}:camera {k:02d} lens")
                fc = _fcurve(zoom, ob.data, "lens", 0, "lens")
                fc.keyframe_points.add(len(frames))
                fc.keyframe_points.foreach_set("co", np.column_stack((frames, [f for _, f in views])).ravel())
                fc.update()
        else:
            ob.matrix_world = world[0]
        # the blur of the background: the f-stop of the lens and the distance of the focus point of each cut
        # (cu2.Cutscene.lens). Without a point the game draws none.
        shots = [f for f in frames if c.camera(f) == k]
        lens = [(f, *c.lens(k, f)[1:]) for f in shots]
        lens = [(f, stop, far) for f, stop, far in lens if far is not None and far > 0 and stop >= 0.1]
        if lens:
            dof = ob.data.dof
            dof.use_dof, dof.aperture_fstop, dof.focus_distance = True, lens[0][1], lens[0][2]
            for prop, at in (("dof.focus_distance", 2), ("dof.aperture_fstop", 1)):
                if max(x[at] for x in lens) - min(x[at] for x in lens) > 1e-4:
                    for x in lens:
                        setattr(dof, prop.split(".")[1], x[at])
                        ob.data.keyframe_insert(prop, frame=x[0])
        cams.append(ob)
    s = bpy.context.scene
    s.frame_start, s.frame_end = 0, c.frames
    s.render.fps = int(cu2.RATE)
    if c.aspect:
        s.render.resolution_x, s.render.resolution_y = 1920, round(1920 / c.aspect)
    for frame, k in c.cuts:
        if k < len(cams) and frame <= c.frames:
            s.timeline_markers.new(f"camera {k:02d}", frame=max(int(frame), 0)).camera = cams[k]
    first = c.camera(0)
    if first is not None and first < len(cams):
        s.camera = cams[first]
    top["nu20"] = {"path": path, "frames": c.frames, "actors": len([x for x in c.actors if x["clip"]]),
                   "props": len(c.props), "cameras": len(cams), "cuts": len(c.cuts), "sets": sets,
                   "not_placed": missing, "faces_without_a_body": [f["name"] for f in faces],
                   # what the list asks of the picture and Blender does not draw: the fades (first frame, last
                   # frame, in or out, colour, iris) and the exposure of the motion blur. One dict per fade: Blender
                   # refuses a list that mixes numbers and text as a custom property
                   "fades": [{"first": a, "last": b, "way": way, "colour": list(colour), "iris": bool(iris)}
                             for a, b, way, colour, iris in cu2.fades(script, c.frames)],
                   "camera_blur_exposure": " ".join(script.get("camera_blur_exposure", [])),
                   "character_blur_exposure": " ".join(script.get("character_blur_exposure", []))}
    return top


def import_any(path, lod=0):
    """A character from its definition (.cd), a character file (.ghg) with its skeleton, a cutscene, or a scene."""
    low = path.lower()
    if low.endswith(".cu2"):
        return import_cutscene(path, lod)
    if low.endswith(".cd"):
        return import_definition(path, lod)
    return import_character(path, lod) if low.endswith(".ghg") else import_scene(path)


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


# ---------------------------------------------------------------------------------------------------------------------
# Logic overlays (#171): what the level holds besides its scenery, each in its own collection.

SURFACE_COLOURS = {  # ground collision, by surface type (the u8 per face of the .dno); names are guesses from where
    0: (0.9, 0.1, 0.1), 1: (0.2, 0.8, 0.2), 2: (0.9, 0.9, 0.1), 3: (0.2, 0.5, 1.0),  # each type lies in the harbor
    4: (1.0, 0.5, 0.0), 5: (0.7, 0.3, 0.9), 6: (0.1, 0.9, 0.9),
}
OVERLAY_COLOURS = {"rails": (1.0, 0.85, 0.1), "gizmos": (1.0, 0.2, 0.6), "doors": (0.2, 0.6, 1.0),
                   "graph": (0.1, 1.0, 0.4), "ai": (1.0, 0.55, 0.1)}


def flat(name, colour, alpha=1.0):
    """An unlit overlay material, drawn over the scenery (see-through when alpha < 1)."""
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = tuple(colour) + (1,)
    shader = emit.outputs[0]
    if alpha < 1:
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
        nt.links.new(shader, mix.inputs[2])
        shader = mix.outputs[0]
    nt.links.new(shader, nt.nodes["Material Output"].inputs["Surface"])
    mat.diffuse_color = tuple(colour) + (alpha,)
    return mat


def overlay(parent, name):
    coll = bpy.data.collections.new(name)
    parent.children.link(coll)
    return coll


def place(ob, coll):
    ob.parent = root_object()
    ob.matrix_parent_inverse = Matrix.Identity(4)
    coll.objects.link(ob)
    return ob


def collision(coll, name, dno):
    """Every mesh of a *_tech_terr.dno (tools/seamless_patch.py, meshes): one object, a material per surface type."""
    import seamless_patch as sp
    for k, (at, nv, nn, nf, nl) in enumerate(sp.meshes(dno)):
        verts = np.frombuffer(dno, ">f4", nv * 3, at).reshape(-1, 3).astype(np.float32)
        quads = np.frombuffer(dno, ">u2", nf * 5, at + nv * 12).reshape(-1, 5)[:, :4]
        kinds = np.frombuffer(dno, "u1", nf, at + nv * 12 + nf * 10 + nl * 32 + nf * 4)
        faces = [list(dict.fromkeys(q.tolist())) for q in quads]  # a triangle repeats an index
        me = bpy.data.meshes.new(f"{name} collision {k}")
        me.from_pydata(verts.tolist(), [], faces)
        used = sorted(set(kinds.tolist()))
        for t in used:
            me.materials.append(flat(f"collision type {t}", SURFACE_COLOURS.get(t, (1, 1, 1)), 0.45))
        me.polygons.foreach_set("material_index", np.array([used.index(t) for t in kinds], np.int32))
        ob = place(bpy.data.objects.new(f"{name} collision {k}", me), coll)
        ob["surface types"] = {str(t): int((kinds == t).sum()) for t in used}


def tube(name, points, coll, colour, radius=0.03):
    """A polyline drawn as a tube, so that it shows in renders."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    sp_ = cu.splines.new("POLY")
    sp_.points.add(len(points) - 1)
    for p, v in zip(sp_.points, points):
        p.co = (v[0], v[1], v[2], 1)
    cu.materials.append(flat(f"overlay {colour}", OVERLAY_COLOURS[colour]))
    return place(bpy.data.objects.new(name, cu), coll)


def marker(name, at, coll, colour, size=0.12, shape="CUBE"):
    """A named empty at a game position, with a small solid marker under it (empties do not render)."""
    import bmesh
    key = f"marker {shape} {colour}"
    me = bpy.data.meshes.get(key)
    if me is None:
        me = bpy.data.meshes.new(key)
        bm = bmesh.new()
        (bmesh.ops.create_cube(bm, size=1) if shape == "CUBE" else bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.5))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(flat(f"overlay {colour}", OVERLAY_COLOURS[colour]))
    em = place(bpy.data.objects.new(name, None), coll)
    em.empty_display_type = "PLAIN_AXES"
    em.empty_display_size = size * 2
    em.location = at
    solid = bpy.data.objects.new(f"{name} marker", me)
    solid.parent = em
    solid.scale = (size,) * 3
    coll.objects.link(solid)
    return em


def rails(coll, cam_gsc):
    """The camera rails: the HGXT splines of a *_tech_cam_nxg.gsc (tools/seamless_patch.py, splines)."""
    import seamless_patch as sp
    for name, pts in sp.splines(cam_gsc)[0]:
        tube(name, np.frombuffer(pts, ">f4").reshape(-1, 3).tolist(), coll, "rails")


def gizmos(coll, giz):
    """The gizmos of a *_tech.giz: every instance at its position, every door with its arrival point and trigger, and
    the templates of the placed sections that give a world position after their name."""
    import struct
    import seamless_patch as sp
    secs, records = sp.giz_sections(giz)
    for start, end, name, kind, template, after in sp.giz_instances(records):
        at = struct.unpack_from("<3f", records, after)
        ob = marker(f"{kind} {name}", at, coll, "gizmos")
        ob["template"] = template
    for target, name, first, trigger in sp.door_list(giz):
        marker(f"Door {name} arrival", first, coll, "doors", shape="SPHERE")
        ob = marker(f"Door {name} trigger", trigger, coll, "doors")
        ob["target"] = target
        tube(f"Door {name}", [first, trigger], coll, "doors", 0.015)
    seen = set()
    for sname, head, count, body in secs:
        if sname not in sp.PLACED or sname == "Door":
            continue
        for m in sp.NAMED.finditer(body):
            if m.group(1)[0] != len(m.group(2)) + 1 or m.end() + 12 > len(body):
                continue
            x, y, z = struct.unpack_from("<3f", body, m.end())
            if all(v == 0 or 1e-3 < abs(v) < 200 for v in (x, y, z)) and -5 < y < 20 and (x, y, z) != (0, 0, 0):
                label = f"{sname} {m.group(2).decode('latin1')}"
                if (label, round(x, 2), round(z, 2)) not in seen:
                    seen.add((label, round(x, 2), round(z, 2)))
                    marker(label, (x, y, z), coll, "gizmos", 0.06, "SPHERE")


def ai(coll, graph_led, ai_led):
    """The walking graph (ConvexGraph of *_ai_graph.led: its convex nodes as faces) and the AI objects of *_ai.led:
    locators, areas (boxes), wander paths, links between locators and creatures."""
    import led
    g = led.Led(graph_led).objects("ConvexGraph")[0]
    me = bpy.data.meshes.new(f"{coll.name} walking graph")
    me.from_pydata([list(v[:3]) for v in g["Vertices"]], [], [n["V2Verts"] for n in g["Nodes"]])
    me.materials.append(flat("overlay graph", OVERLAY_COLOURS["graph"], 0.45))
    ob = place(bpy.data.objects.new(f"{coll.name} walking graph", me), coll)
    ob["nodes"] = len(g["Nodes"])
    f = led.Led(ai_led)
    lists = dict(f.lists)
    locs = lists.get("Locator", [])
    for x in locs:
        marker(f"Locator {x['Name']}", x["Position"][:3], coll, "ai", 0.05, "SPHERE")
    for x in lists.get("Area", []):
        em = marker(f"Area {x['Name']}", x["Position"][:3], coll, "ai", 0.05)
        em.empty_display_type = "CUBE"
        em.scale = [v / 2 for v in x["Size"][:3]]
        em.children[0].scale = [0.05 / max(v / 2, 1e-3) for v in x["Size"][:3]]
    for x in lists.get("Wander", []):
        if len(x["Points"]) > 1:
            tube(f"Wander {x['Name']}", [p["Pos"][:3] for p in x["Points"]], coll, "ai", 0.015)
    for x in lists.get("Link", []):
        a, b = x["FromSaveID"], x["ToSaveID"]
        if 0 <= a < len(locs) and 0 <= b < len(locs):
            tube(f"Link {x['Name']}", [locs[a]["Position"][:3], locs[b]["Position"][:3]], coll, "ai", 0.01)
    for x in lists.get("CreatureAI", []):
        ob = marker(f"Creature {x['Name']}", x["Position"][:3], coll, "ai", 0.2, "SPHERE")
        ob["script"] = x["Script Name"]
        ob["type"] = x["AI Type Name"]


DYNO_COLOURS = {"fixed": (0.55, 0.55, 0.6), "physics": (1.0, 0.45, 0.1), "moved": (0.2, 0.6, 1.0), "": (0.8, 0.2, 0.8)}


def dyno(coll, data):
    """The shapes of a *_tech.dno that are not meshes (tools/dno.py): the boxes, hulls, cylinders and ropes of what
    moves or breaks (planks, gates, rafts, winches), each at its place and size, coloured by how its object moves
    (grey: fixed, orange: left to the physics, blue: moved by the game). At their stored height: B's are not lowered
    with B in the merged harbor (docs/seamless-harbor.md)."""
    import dno
    d = dno.read(data)
    for n, s in enumerate(d["shapes"]):
        if s["kind"] == 5:  # a mesh: `collision` draws those of the ground file
            continue
        name, motion = dno.owner(d, s)
        points, faces, edges = dno.solid(d, s)
        label = f"dyno {n:03d} {name}".rstrip()
        if edges:
            ob = tube(label, points, coll, "doors", max(s["radius"], 0.01))
        else:
            me = bpy.data.meshes.new(label)
            me.from_pydata(points, [], faces)
            me.materials.append(flat(f"dyno {motion}".rstrip(), DYNO_COLOURS.get(motion, DYNO_COLOURS[""]), 0.45))
            ob = place(bpy.data.objects.new(label, me), coll)
        ob["kind"], ob["motion"] = dno.KINDS.get(s["kind"], str(s["kind"])), motion
    for j in d["joints"]:
        ends = [np.array(d["matrices"][d["objects"][k]["matrix"]]).reshape(4, 4)[3, :3].tolist()
                for k in j["objects"] if k != dno.NONE and d["objects"][k]["matrix"] != dno.NONE]
        if len(ends) == 2:
            name = d["names"][j["name"]].split("|")[-1] if j["name"] != dno.NONE else ""
            tube(f"joint {name}".rstrip(), ends, coll, "rails", 0.008)


def logic_files(zone, harbor):
    """{kind: bytes} of a hub zone's logic files; with harbor, the ones the merged harbor reads (tools/seamless_patch.py
    build_files): A's camera, gizmo and AI files then hold B's and C's too, and every ground is cut (B's lowered)."""
    import dat
    f = f"levels/hub/hub_{zone}/"
    paths = {"collision": f + f"tech/hub_{zone}_tech_terr.dno", "rails": f + f"tech/hub_{zone}_tech_cam_nxg.gsc",
             "gizmos": f + f"tech/hub_{zone}_tech.giz", "graph": f + f"hub_{zone}_ai_graph.led",
             "ai": f + f"hub_{zone}_ai.led", "dyno": f + f"tech/hub_{zone}_tech.dno"}
    if not harbor:
        return {k: dat.load(p) for k, p in paths.items()}
    import seamless_patch as sp
    built = _built_harbor(sp)
    out = {"collision": built[paths["collision"]], "dyno": dat.load(paths["dyno"])}
    if zone == "a":
        out |= {k: built.get(p) or dat.load(p) for k, p in paths.items() if k not in out}
    return out


_BUILT = {}


def _built_harbor(sp):
    if not _BUILT:
        _BUILT.update(sp.build_files())
    return _BUILT


def import_logic(zone, harbor=False):
    """One collection "<zone> logic" with a hidden child per overlay: collision, rails, gizmos, ai."""
    name = f"hub_{zone} logic"
    top = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(top)
    files = logic_files(zone, harbor)
    makers = {"collision": lambda c, b: collision(c, f"hub_{zone}", b), "rails": rails, "gizmos": gizmos, "dyno": dyno}
    for kind in ("collision", "rails", "gizmos", "dyno"):
        if kind in files:
            makers[kind](overlay(top, f"hub_{zone} {kind}"), files[kind])
    if "graph" in files:
        ai(overlay(top, f"hub_{zone} ai"), files["graph"], files["ai"])
    for c in top.children:
        c["overlay"] = c.name.split(" ", 1)[1]
    return top


def show_overlays(kinds):
    """Renders only these overlays (collision, rails, gizmos, dyno, ai) of the logic collections, every other one hidden."""
    for c in bpy.data.collections:
        if "overlay" in c:
            c.hide_render = c["overlay"] not in kinds

# ---------------------------------------------------------------------------------------------------------------------
# Export (#172): a Blender object added to a scene of the game (tools/nu20.py, extend_draw).

def object_geometry(ob, materials=False):
    """(positions, normals, uvs, colours, triangles) of a Blender mesh object, in game coordinates relative to its
    origin (rotation and scale applied), one vertex per face corner; with materials, also the material slot of each
    triangle."""
    import bmesh
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.calc_loop_triangles() if hasattr(me, "calc_loop_triangles") else None
    rot = ob.matrix_world.to_3x3()
    to_game = GAME_AXES.to_3x3()
    n = len(me.loops)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    vi = np.empty(n, np.int64)
    me.loops.foreach_get("vertex_index", vi)
    m = np.array(to_game @ rot)
    pos = co.reshape(-1, 3)[vi] @ m.T
    nor = np.empty(n * 3, np.float32)
    me.corner_normals.foreach_get("vector", nor) if hasattr(me, "corner_normals") else me.loops.foreach_get("normal", nor)
    nor = nor.reshape(-1, 3) @ np.array(to_game @ rot.inverted_safe().transposed()).T
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    uv = np.zeros((n, 2), np.float32)
    if me.uv_layers.active:
        me.uv_layers.active.data.foreach_get("uv", uv.ravel())
    uv[:, 1] = 1 - uv[:, 1]
    col = np.ones((n, 4), np.float32)
    attr = me.color_attributes.active_color
    if attr is not None and attr.domain == "CORNER":
        attr.data.foreach_get("color", col.ravel())
    tris = np.empty(len(me.polygons) * 3, np.int64)
    slots = np.empty(len(me.polygons), np.int64)
    me.polygons.foreach_get("material_index", slots)
    me.polygons.foreach_get("loop_start", tris[::3])
    tris[1::3], tris[2::3] = tris[::3] + 1, tris[::3] + 2  # Blender's order: checked in game, the other one shows
    # the inside of a box (the mirror of GAME_AXES and the game's culling cancel out)
    ob.evaluated_get(dg).to_mesh_clear()
    if materials:
        return pos, nor, uv, col, tris.reshape(-1, 3), slots
    return pos, nor, uv, col, tris.reshape(-1, 3)


def ground_draw(d, x, y, z):
    """(draw index, 4x4 row placement) of the scene's draw the point stands on: the opaque draw with the highest
    triangle under x, z that is not above y + 0.05 (a vertical ray down, in the world through each placement)."""
    import nu20
    draws, _ = nu20.meshes(d)
    disp, umtl = nu20.display(d), nu20.materials(d)
    best = None
    for di, mi, ma, lm in nu20.placements(disp):
        m = draws[di]
        if ma is None or nu20.look(umtl["materials"][ma])["blend"] != "opaque" or len(m["streams"]) != 1:
            continue
        place = nu20.matrix4(disp["matrices"][mi])
        g = nu20.stream(d, m["streams"][0][0], 0, m["base"], m["vertices"])
        w = (np.c_[g, np.ones(len(g))] @ place)[:, :3]
        lo, hi = w.min(0), w.max(0)
        if not (lo[0] <= x <= hi[0] and lo[2] <= z <= hi[2]):
            continue
        a, b, c = (w[nu20.indices(d, m["ib"], m["first"], m["count"]).reshape(-1, 3)[:, i]] for i in range(3))
        det = (b[:, 0] - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (b[:, 2] - a[:, 2])
        ok = np.abs(det) > 1e-9
        u = ((x - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (z - a[:, 2])) / np.where(ok, det, 1)
        v = ((b[:, 0] - a[:, 0]) * (z - a[:, 2]) - (x - a[:, 0]) * (b[:, 2] - a[:, 2])) / np.where(ok, det, 1)
        inside = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
        h = (a[:, 1] + u * (b[:, 1] - a[:, 1]) + v * (c[:, 1] - a[:, 1]))[inside]
        h = h[h <= y + 0.05]
        if len(h) and (best is None or h.max() > best[0]):
            best = (h.max(), di, place)
    if best is None:
        raise ValueError(f"no draw under ({x}, {z})")
    return best[1], best[2]


def ground_polygons(ob):
    """[(points, up)] of a Blender mesh object for the ground collision (tools/terr.py, add_faces): each face in game
    space (world, through GAME_AXES), its outward normal as up. Quads stay quads, bigger faces become triangle fans.
    Faces turned down are left out: the bottom of a box lies on the ground it stands on."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    mw = GAME_AXES @ ob.matrix_world
    normal = (GAME_AXES.to_3x3() @ ob.matrix_world.to_3x3().inverted_safe().transposed())
    out = []
    for poly in me.polygons:
        pts = [tuple(mw @ me.vertices[i].co) for i in poly.vertices]
        up = tuple((normal @ poly.normal).normalized())
        if up[1] < -0.7:
            continue
        if len(pts) <= 4:
            out.append((pts, up))
        else:
            out += [([pts[0], pts[i], pts[i + 1]], up) for i in range(1, len(pts) - 1)]
    ob.evaluated_get(dg).to_mesh_clear()
    return out


def material_draw(d, index, x, y, z):
    """(draw index, 4x4 row placement) of the nearest draw with material index to the point (by its world box)."""
    import nu20
    draws, _ = nu20.meshes(d)
    disp = nu20.display(d)
    best = None
    for di, mi, ma, lm in nu20.placements(disp):
        if ma != index or len(draws[di]["streams"]) != 1:
            continue
        place = nu20.matrix4(disp["matrices"][mi])
        lo, hi = nu20.world_box(d, draws[di], place)
        dist = float(np.linalg.norm(np.maximum(0, np.maximum(lo - (x, y, z), (x, y, z) - hi))))
        if best is None or dist < best[0]:
            best = (dist, di, place)
    if best is None:
        raise ValueError(f"no draw with material {index}")
    return best[1], best[2]


def export_into(ob, path, d=None):
    """A scene of the game (archive path, or its bytes d after an earlier export) with the object added to a draw
    (nu20.extend_draw): drawn with that draw's material, texture, baked light and fog, in the scene's own display
    list. The object's UVs map onto that texture. The draw is the nearest one with the object's material when that
    material was imported from the scene (its "nu20_index"), else the draw the object stands on. Checked in game on
    Hub_A's pier, day and night."""
    import dat
    import nu20
    d = dat.load(path) if d is None else d
    pos, nor, uv, col, tris = object_geometry(ob)
    origin = np.array(GAME_AXES @ ob.matrix_world.translation)
    mat = ob.active_material
    gk, gplace = ground_draw(d, *origin)
    colours = None
    if mat is not None and "nu20_index" in mat:
        k, place = material_draw(d, int(mat["nu20_index"]), *origin)
        if k != gk:  # lit like the ground it stands on, not like the draw it joins (the sea wall's rocks are dark)
            draws, _ = nu20.meshes(d)
            g = nu20.geometry(d, draws[gk])
            w = (np.c_[g[0], np.ones(len(g[0]))] @ gplace)[:, :3]
            near = np.argmin((((pos + origin)[:, None, :] - w[None, :, :]) ** 2).sum(2), 1)
            colours = {key: g[key][near] for key in (2, 6) if key in g and g[key].shape[1] == 4}
    else:
        k, place = gk, gplace
    inv = np.linalg.inv(place)
    local = (np.c_[pos + origin, np.ones(len(pos))] @ inv)[:, :3]
    local_n = nor @ inv[:3, :3]
    local_n /= np.linalg.norm(local_n, axis=1, keepdims=True)
    print(f"{ob.name} -> draw {k} of {path}")
    return nu20.extend_draw(d, k, local, local_n, uv, tris, colours)


def export_scene(coll, d):
    """The scene d (its bytes, as the collection was imported from) with what changed in the collection: each object
    of a placement whose matrix changed gets it (nu20.set_matrix, its BNDS item and, past the 0x87, its special), each
    new mesh object is added (export_into). Nothing changed: the same bytes. Returns (bytes, moved, added)."""
    import nu20
    disp = nu20.display(d)
    draws, _ = nu20.meshes(d)
    pl = nu20.placements(disp)
    commands = nu20.placement_commands(disp)
    items = nu20.bnds_items(d, disp)
    # a special holds a copy of its placement's matrix (all 712 of hub_a match one): found by that copy
    special_m = np.array([sp["floats"][:16] for sp in disp["specials"]], "f4").reshape(-1, 4, 4)[:, :, :3]
    first_special = next(i for i, (op, _, _) in enumerate(disp["commands"]) if op == 0x87)
    moved, added = [], []
    obs = list(coll.all_objects)
    for ob in obs:
        if "nu20" not in ob:
            continue
        mi = int(ob["nu20"]["matrix"])
        if "nu20_animation" in ob:
            continue  # where it is now is a frame of its action (_object_animations), not a new placement
        if np.allclose([v for row in ob.matrix_basis for v in row], ob["nu20_basis"], rtol=0, atol=1e-5):
            continue
        m = np.array(ob.matrix_basis, "f4").T  # rows, translation last
        new = [*m[0, :3], *m[1, :3], *m[2, :3], *m[3, :3]]
        old = np.float32(disp["matrices"][mi]).reshape(4, 3)
        d = nu20.set_matrix(d, mi, new)
        n = [i for i, p in enumerate(pl) if p[1] == mi]
        for i in n:
            lo, hi = nu20.world_box(d, draws[pl[i][0]], nu20.matrix4(new))
            if commands[i] in items:
                d = nu20.grow_bnds(d, items[commands[i]], lo, hi)
        past = [i for i in n if commands[i] > first_special]
        same = np.abs(special_m - old).reshape(len(special_m), -1).max(1) < 1e-6
        if past and not np.allclose(old, np.eye(4, 3)):  # an identity matrix names no special
            same = np.where(same)[0]
        else:
            same = []
        for k in same:
            lo, hi = nu20.world_box(d, draws[pl[past[0]][0]], nu20.matrix4(new))
            d = nu20.set_special(d, int(k), nu20.matrix4(new), lo, hi, float(np.linalg.norm(hi - lo) / 2))
        moved.append(ob.name)
    for ob in obs:
        if "nu20" in ob or "nu20_sprite" in ob or ob.type != "MESH" or ob.hide_render:
            continue
        d = export_into(ob, coll["nu20"]["path"], d)
        added.append(ob.name)
    return d, moved, added


def material_rgb(mat):
    """The image of a material's first image texture node, as (h, w, 3) 0-255, top row first. Without one, its colour:
    the Base Color of its Principled BSDF (what Blender shows), else its viewport colour, both linear, made sRGB."""
    nodes = mat.node_tree.nodes if mat.use_nodes else []
    node = next((n for n in nodes if n.type == "TEX_IMAGE" and n.image), None)
    if node is None:
        bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
        c = np.array(bsdf.inputs["Base Color"].default_value[:3] if bsdf else mat.diffuse_color[:3])
        return np.tile(np.clip(c, 0, 1) ** (1 / 2.2) * 255, (4, 4, 1))
    im = node.image
    px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(px)
    rgb = px.reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
    return np.clip(rgb ** (1 / 2.2) if im.colorspace_settings.name == "sRGB" and im.is_float else rgb, 0, 1) * 255


def sun_light(nor):
    """Light baked per vertex, 0-1 (n, 3): the .blend's first sun, half of it on every face and the other half by
    the angle to it; without a sun, light from above and to the side."""
    sun = next((o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "SUN"), None)
    if sun is None:
        to, colour = np.array([0.4, 0.8, 0.45]), np.ones(3)
    else:
        to = np.array(GAME_AXES.to_3x3() @ (sun.matrix_world.to_3x3() @ Vector((0, 0, 1))))  # towards the sun
        colour = np.array(sun.data.color[:3])
    to /= np.linalg.norm(to)
    return np.clip((0.5 + 0.5 * np.maximum(nor @ to, 0))[:, None] * colour, 0, 1)


def level_from_blend(name, entrance=None):
    """{archive path: bytes} of a level made in the open .blend (tools/level.py): its rendered mesh objects (one part
    per material, lit by sun_light), its <name>.ground objects (the ground, every face), its curves sock_a_NN,
    sock_b_NN and sock_cam_NN (the camera), its empties Door (where the door's trigger is) and Door.arrive (where the
    player comes in). The door leads to Hub_A by day, Hub_A_Freeplay by night; entrance: (trigger, arrival) of the
    door of the harbor (day and night) that leads here."""
    import level
    to_game = lambda v: [float(x) for x in GAME_AXES @ v]
    parts = {}
    for ob in bpy.data.objects:
        if ob.type != "MESH" or ob.hide_render or ob.name.endswith(".ground"):
            continue
        pos, nor, uv, col, tris, slots = object_geometry(ob, materials=True)
        pos = pos + np.array(GAME_AXES @ ob.matrix_world.translation)
        light = sun_light(nor) * col[:, :3]
        for s, ms in enumerate(ob.material_slots):
            keep = tris[slots == s]
            if not len(keep) or ms.material is None:
                continue
            used, back = np.unique(keep, return_inverse=True)
            p = parts.setdefault(ms.material.name, {"mat": ms.material, "pos": [], "nor": [], "uv": [], "light": [],
                                                     "tris": [], "n": 0})
            for k, v in (("pos", pos), ("nor", nor), ("uv", uv), ("light", light)):
                p[k].append(v[used])
            p["tris"].append(back.reshape(-1, 3) + p["n"])
            p["n"] += len(used)
    parts = [{"rgb": material_rgb(p["mat"]), **{k: np.concatenate(p[k]) for k in ("pos", "nor", "uv", "light", "tris")}}
             for p in parts.values()]
    polygons = [poly for ob in bpy.data.objects if ob.type == "MESH" and ob.name.endswith(".ground")
                for poly in ground_polygons(ob)]
    rails = []
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        if ob.type == "CURVE" and ob.name.lower().startswith("sock_"):
            pts = [ob.matrix_world @ (p.co.xyz if hasattr(p.co, "xyz") else p.co) for sp in ob.data.splines
                   for p in (sp.bezier_points if sp.type == "BEZIER" else sp.points)]
            rails.append((ob.name.lower(), np.array([to_game(p) for p in pts], "f4")))
    trig = np.array(to_game(bpy.data.objects["Door"].matrix_world.translation))
    arrive = np.array(to_game(bpy.data.objects["Door.arrive"].matrix_world.translation))
    import dat
    _, _, records = level.door_records(dat.load(f"{level.TEMPLATE[1]}/tech/{level.TEMPLATE[0].lower()}_tech.giz"))
    templates = {}
    for r in records:  # the first door to each level: DoorFromCustard_Day, DoorFromCustard_Night
        templates.setdefault(r["target"], r)
    # both sides of a door share its name: leaving by it, the player comes in on the path of the door of that name
    # in the other level (see docs/blender-editor.md, "A level of its own"). One door per harbor, day and night, at
    # the same place: the level's logic turns on the one of the time of day (level.day_night_git)
    sides = [(f"DoorTo{name}", "Hub_A", b"Hub_B", "levels/hub/hub_a/tech/hub_a_tech.giz", "BSTART_Day"),
             (f"DoorTo{name}_Night", "Hub_A_Freeplay", b"Hub_B_Freeplay", "levels/hub/hub_a/tech/hub_a_nite.giz",
              "Bstart_Night")]
    doors = [level.door(templates[t], d, target, trig, templates[t]["size"], *level.door_walks(trig, arrive))
             for d, target, t, _, _ in sides]
    files = level.files(name, parts, polygons, rails, doors)
    if entrance:
        t, a = np.array(entrance[0]), np.array(entrance[1])
        out, path = level.door_walks(t, a)
        for d, _, _, giz, template in sides:
            files[giz + ".doors.json"] = json.dumps([{
                "template": template, "name": d, "target": name, "trigger": t.tolist(),
                "arrive": list(out), "path": [list(p) for p in path]}]).encode()
    return files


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
                  for ob in bpy.data.objects if ob.type == "MESH" and not large(ob)
                  and not any("overlay" in u for u in ob.users_collection) and not ob.name.endswith(" marker")])
    return Vector(np.percentile(c, 1, axis=0)), Vector(np.percentile(c, 99, axis=0))


def render(out, view, width=1600, height=900):
    s = bpy.context.scene
    cam = bpy.data.objects.get("camera") or bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    if cam.name not in s.collection.objects:
        s.collection.objects.link(cam)
    cam.data.clip_end = 5000
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            ob.hide_render = str(view).startswith("top") and is_sky(ob)
    if str(view).startswith("frame:"):  # a cutscene's own camera at that frame (import_cutscene)
        s.frame_set(int(view.split(":")[1]))
        marks = sorted((m.frame, m.name) for m in s.timeline_markers if m.camera and m.frame <= s.frame_current)
        cam = s.timeline_markers[marks[-1][1]].camera if marks else s.camera
    elif str(view).startswith("top"):  # orthographic; the sky dome and the clouds are hidden
        if view == "top":  # fitted to the scenery
            lo, hi = bounds()
            c = (lo + hi) / 2
            scale = max((hi.x - lo.x) * 1.05, (hi.y - lo.y) * 1.05 * width / height)
        else:  # top:x,z,width in game coordinates
            x, z, scale = map(float, view.split(":")[1].split(","))
            c = GAME_AXES @ Vector((x, 0, z))
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = scale
        cam.location = (c.x, c.y, 300)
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
    # a character or a prop has a lit material (material(baked=False)): without a light it would render black
    baked = BAKED and not any(n.type == "BSDF_PRINCIPLED" and n.outputs[0].is_linked for m in bpy.data.materials
                              if m.users and m.node_tree for n in m.node_tree.nodes)
    sun.data.energy = 0 if baked else 3
    sun.rotation_euler = (math.radians(40), 0, math.radians(30))
    world = s.world or bpy.data.worlds.new("world")
    s.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0 if baked else 1.0
    s.render.engine = "CYCLES"  # EEVEE in the background can draw materials before their shaders are compiled
    s.cycles.samples = 16 if baked else 64
    s.cycles.use_denoising = not baked  # an emission-only scene has no noise to remove
    s.cycles.max_bounces = 0 if baked else 3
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
        import_any(self.path)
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
    imp.add_argument("--lod", type=int, default=0, help="a character's level of detail, 0 the most detailed")
    imp.add_argument("--anims", action="append", default=[],
                     help="archive path of a .pac of the character, as many times as needed: its clips become actions "
                          "on the armature")
    imp.add_argument("--clip", help="with --anims: only the clips whose name matches this regular expression")
    imp.add_argument("--cast", help="a cutscene: only the actors and props whose name matches this regular expression")
    imp.add_argument("--no-set", action="store_true", help="a cutscene: without the level it plays in")
    imp.add_argument("--fbx", help="out.fbx: the characters imported, with their actions and textures, for other tools")
    imp.add_argument("--fbx-scale", type=float, default=1.0, help="with --fbx: the size (a minifig is 0.4 unit tall)")
    imp.add_argument("--logic", action="store_true",
                     help="also the ground collision, camera rails, gizmos and AI of the hub zones imported")
    imp.add_argument("--overlay", action="append", default=[],
                     help="per --render: the overlays drawn, comma-separated (collision,rails,gizmos,dyno,ai), - for none")
    imp.add_argument("--harbor", action="store_true",
                     help="the merged harbor: each hub zone cut to its own area, as the mod draws it")
    lev = sub.add_parser("level", help="a level of its own from a .blend (tools/level.py)")
    lev.add_argument("blend")
    lev.add_argument("--name", default="Hub_R", help="as many letters as Hub_D, the template")
    lev.add_argument("--entrance", help="x,y,z,ax,ay,az: trigger and arrival of a door of Hub_A to the level")
    lev.add_argument("--out", required=True, help="folder for the files (archive paths kept); then tools/props.py")
    exp = sub.add_parser("export", help="objects of a .blend added to scenes of the game")
    exp.add_argument("blend")
    exp.add_argument("--scene", action="append", default=[],
                     help="archive path of a scene imported in the .blend: its moved and new objects written into it "
                          "(export_scene); unchanged, the scene's own bytes")
    exp.add_argument("--object", action="append", default=[],
                     help="<object>=<archive path of a scene>, once per object and scene (the day and night harbor "
                          "are two scenes)")
    exp.add_argument("--ground", action="append", default=[],
                     help="<object>=<archive path of a _terr.dno>: the object's faces added to that ground collision "
                          "(written as <path>.json, applied by tools/props.py)")
    exp.add_argument("--out", required=True, help="folder for the .gsc files (archive paths kept); then "
                     "tools/props.py builds the PATCH.DAT that loads them")
    a = p.parse_args(argv)
    if a.cmd == "level":
        bpy.ops.wm.open_mainfile(filepath=str(pathlib.Path(a.blend).resolve()))
        e = [float(v) for v in a.entrance.split(",")] if a.entrance else None
        for path, b in level_from_blend(a.name, (e[:3], e[3:]) if e else None).items():
            f = pathlib.Path(a.out) / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b)
            print("level file", path, len(b))
        return
    if a.cmd == "export":
        bpy.ops.wm.open_mainfile(filepath=str(pathlib.Path(a.blend).resolve()))
        scenes = {}
        for path in a.scene:
            import dat
            coll = next(c for c in bpy.data.collections if c.get("nu20", {}).get("path") == path)
            scenes[path], moved, added = export_scene(coll, dat.load(path))
            print("scene", path, "moved", len(moved), "added", added, len(scenes[path]), "bytes")
            f = pathlib.Path(a.out) / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(scenes[path])
        for spec in a.object:
            name, _, path = spec.partition("=")
            d = scenes.get(path)
            scenes[path] = export_into(bpy.data.objects[name], path, d)
            print("exported", name, "->", path, len(scenes[path]), "bytes")
            f = pathlib.Path(a.out) / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(scenes[path])
        grounds = {}
        for spec in a.ground:
            name, _, path = spec.partition("=")
            grounds.setdefault(path, []).extend(ground_polygons(bpy.data.objects[name]))
        for path, polys in grounds.items():
            f = pathlib.Path(a.out) / (path + ".json")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps([[list(map(list, pts)), list(up)] for pts, up in polys]))
            print("ground", path, len(polys), "faces")
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for path in a.paths:
        coll = (import_cutscene(path, a.lod, a.cast, not a.no_set) if path.lower().endswith(".cu2")
                else import_any(path, a.lod))
        if "anim_sets" in coll["nu20"]:
            print("animation sets", list(coll["nu20"]["anim_sets"]))
        if a.anims and path.lower().endswith((".ghg", ".cd")):
            import dat
            import nu20
            skel = nu20.skeletons(dat.load(coll["nu20"]["path"]))[coll["nu20"]["lod"]]
            arm = next(o for o in coll.objects if o.type == "ARMATURE")
            for pac in a.anims:
                actions = import_animations(arm, skel, pac, a.clip)
                print("animations", pac, len(actions), [x.name for x in actions][:12])
        # the mod cuts the zone scenes and the tech scenes of B and C, never A's tech (docs/seamless-harbor.md)
        if a.harbor and zone_of(path) and not (zone_of(path) == "a" and "tech" in path.lower()):
            harbor_cut(coll, zone_of(path))
        print(path, dict(coll["nu20"]), dict(coll.get("harbor", {})))
    if a.logic:
        zones = sorted({zone_of(p) for p in a.paths if zone_of(p)})
        for z in (["a"] if a.harbor and "a" in zones else []) + [z for z in zones if not (a.harbor and z == "a")]:
            print("logic", z, [c.name for c in import_logic(z, a.harbor).children])
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(pathlib.Path(a.blend).resolve()))
    w, h = map(int, a.size.split("x"))
    overlays = a.overlay + ["collision,rails,gizmos,dyno,ai"] * (len(a.render) - len(a.overlay))
    for out, view, shown in zip(a.render, a.view or ["top"] * len(a.render), overlays):
        show_overlays(set(shown.split(",")))
        if ":" in view and not view.startswith(("top", "frame")):  # eye x,y,z : target x,y,z [: vertical field of view in degrees], game coordinates
            parts = view.split(":")
            view = tuple(tuple(map(float, v.split(","))) for v in parts[:2]) + tuple(float(v) for v in parts[2:])
        render(pathlib.Path(out).resolve(), view, w, h)
    if a.fbx:  # last: it changes the scene
        for coll in bpy.data.collections:  # a prop whose every mesh was taken for a shadow caster: it is the model
            hidden = [c for c in coll.children if c.name.endswith(" shadow casters") and c.hide_viewport]
            if hidden and not any(o.type == "MESH" for o in coll.objects):
                for c in hidden:
                    c.hide_viewport = c.hide_render = False
        bpy.context.view_layer.update()  # what is shown decides what is exported
        take = any(p.lower().endswith(".cu2") for p in a.paths)
        moving = not take and any(c.get("nu20", {}).get("object_animations") for c in bpy.data.collections)
        out = export_fbx(a.fbx, a.fbx_scale, take=take, moving=moving)
        print("fbx", out, out.stat().st_size, "bytes", len(bpy.data.actions), "actions")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
