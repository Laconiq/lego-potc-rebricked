"""The lights of every level as tables: the lighting files (`*_lighting.led`) and the light lists of the scenes.

    python tools/lights.py list              counts per kind, and the classes of the lighting files
    python tools/lights.py table <folder>    the four tables below (default folder: extracted/levels)

- lights.tsv          one row per light of a lighting file (class DeferredLight): kind, position, direction, colour,
                      intensities, ranges, spot cone, shadow settings, what casts shadows, platforms
- post_effects.tsv    one row per post effect of a lighting file (class PostEffect): bloom, depth of field, exposure,
                      colour, fog, water distortion, each with its place, its two radii and the values of its type
- light_settings.tsv  one row per lighting file: its counts, its sun, and the widest enabled effect of each type
- scene_lights.tsv    one row per light of a scene's `DLGT` chunks (`.gsc`): the lights the artists placed, the scene's
                      own list and the list of each lighting volume (`IVL4`)

A lighting file names its own fields (tools/led.py); the game's class tables give what the numbers mean and where
each field sits in the light, which names the fields of a scene light, stored without names. What is read in the
game's code and what is inferred: docs/lights.md.
"""
import collections
import json
import re
import struct
import sys
from pathlib import Path

import guard

import dat
import led
import nu20

# The value names of the game's class tables (docs/lights.md gives the address of each).
KINDS = {0: "directional", 1: "point", 2: "spot", 3: "ambient", 4: "sky", 5: "invalid"}
PASSES = {0: "forward", 1: "deferred"}
IMPORTANCE = {0: "gameplay", 2: "incidental"}
SHADING = {0: "additive, no shadows", 1: "additive, with shadows", 2: "shadows only", 3: "additive, no shadows, low quality"}
SHADOW_METHODS = {0: "slices along view", 1: "centered on character", 5: "grid", 2: "automatic spot lights", 3: "cube map"}
EFFECTS = {0: "bloom", 1: "depth of field", 2: "exposure", 3: "process colour", 4: "ssao", 5: "lotr ring", 6: "fog",
           7: "lens filter", 8: "acc motion blur", 9: "water distortion"}
# The fields of a post effect that belong to each type, by the start of their name.
EFFECT_FIELDS = {0: ("Bloom",), 1: ("DOF",), 2: ("Exposure",), 3: ("Process Colour",), 4: ("SSAO",),
                 6: ("Fog", "Lower Fog"), 7: ("Film Grain", "Barrel"), 8: ("Samples Per Frame", "Center Bias", "Shutter", "Jitter"),
                 9: ("Surface Height", "Anim Speed", "Sin Scale", "Cos Scale", "Camera Upper")}
DLGT_VERSIONS = range(0x17, 0x1d)

LIGHT_COLUMNS = ("level", "file", "name", "kind", "enabled", "render_pass", "importance", "shading_model", "x", "y", "z",
                 "dir_x", "dir_y", "dir_z", "red", "green", "blue", "ambient", "diffuse", "specular", "shadow_intensity",
                 "inner_radius", "outer_radius", "falloff_start", "falloff_range", "spot_fov", "spot_inner_fov",
                 "spot_texture", "terrain_shadows", "specials_shadows", "shadow_method", "shadow_ranges",
                 "shadow_falloff_start", "shadow_falloff_range", "soft_shadows", "shadow_boxes", "platforms",
                 "wii_dark_level", "version")
EFFECT_COLUMNS = ("level", "file", "name", "type", "enabled", "x", "y", "z", "inner_radius", "outer_radius", "platforms",
                  "settings")
SETTING_COLUMNS = ("level", "file", "lights", "lights_enabled", "directional", "point", "spot", "post_effects",
                   "sun", "sun_dir_x", "sun_dir_y", "sun_dir_z", "sun_red", "sun_green", "sun_blue", "sun_diffuse",
                   "sun_shadow_intensity", "ambient_sum", "fog", "fog_red", "fog_green", "fog_blue", "fog_lower_red",
                   "fog_lower_green", "fog_lower_blue", "fog_near", "fog_far", "fog_density", "fog_height",
                   "fog_multiplier", "bloom", "bloom_factor", "exposure", "exposure_min", "exposure_max",
                   "exposure_ideal_luminance", "depth_of_field", "dof_fstop", "dof_focal_plane", "process_colour",
                   "water_distortion")
SCENE_COLUMNS = ("level", "file", "list", "name", "kind", "enabled", "render_pass", "importance", "shading_model",
                 "x", "y", "z", "dir_x", "dir_y", "dir_z", "red", "green", "blue", "ambient", "diffuse", "specular",
                 "shadow_intensity", "inner_radius", "outer_radius", "falloff_start", "falloff_range", "spot_fov",
                 "spot_inner_fov", "terrain_shadows", "specials_shadows", "shadow_method", "shadow_ranges",
                 "shadow_falloff_start", "shadow_falloff_range", "soft_shadows", "shadow_boxes", "version", "other")


def num(v):
    """A number as the tables write it: six significant digits, no trailing zero."""
    return "%.6g" % v if isinstance(v, float) else str(v)


def level_of(path):
    """The level folder of a file: its folder under levels/, without the tech folder."""
    parts = path.lower().split("/")[:-1]
    if parts and parts[0] == "levels":
        parts = parts[1:]
    if parts and parts[-1] == "tech":
        parts = parts[:-1]
    return "/".join(parts)


def named(table, v):
    return table.get(v, str(v))


def lighting_files():
    return sorted(p for p in dat.A if p.lower().endswith("_lighting.led"))


def read_lighting(path):
    """(lights, post effects) of a lighting file, each a dict of its fields (tools/led.py)."""
    lists = dict(led.Led(dat.load(path)).lists)
    return lists.get("DeferredLight", []), lists.get("PostEffect", [])


def platforms(x):
    return "0x%02x" % (x["Placeable"]["Platform"] & 0xFF)


def light_row(path, x):
    pos, way, colour = x["Position"], x["Direction"], x["Base Color"]
    boxes = sum(1 for k, v in x.items() if k.startswith("Bounding Box") and any(v[:11]))   # a box with a size
    ranges = [x.get("Shadow Range %d" % i, 0.0) for i in range(5)]
    return (level_of(path), path, x["Placeable"]["Name"], named(KINDS, x["Type"]), x["Enabled"],
            named(PASSES, x["Render Pass"]), named(IMPORTANCE, x["Importance"]), named(SHADING, x["Shading Model"]),
            *pos, *way, *colour, x["Ambient Intensity"], x["Diffuse Intensity"], x["Specular Intensity"],
            x["Shadow Intensity"], x["Inner Radius"], x["Outer Radius"], x.get("Light Falloff Start", ""),
            x.get("Light Falloff Range", ""), x["Spot FOV"], x["Spot Cone Inner FOV"], x["Spot Texture"],
            x["Terrain Shadows"], x["Specials Shadows"], named(SHADOW_METHODS, x["Shadow Method (Dir)"]),
            " ".join(num(v) for v in ranges), x["Shadow Falloff Start"],
            x["Shadow Falloff Range"] if "Shadow Falloff Range" in x else x["Shadow Falloff End"] - x["Shadow Falloff Start"],
            x["Soft Shadows"], boxes, platforms(x), x["Wii Dark level"], x["Version"])


def effect_row(path, x):
    starts = EFFECT_FIELDS.get(x["Type"], ())
    own = {k: v for k, v in x.items() if k.startswith(starts) and not k.endswith("'")} if starts else {}
    own = {k: [round(a, 6) for a in v] if isinstance(v, list) else round(v, 6) if isinstance(v, float) else v
           for k, v in own.items()}
    return (level_of(path), path, x["Placeable"]["Name"], named(EFFECTS, x["Type"]), x["Enabled"], *x["Position"],
            x["Inner Radius"], x["Outer Radius"], platforms(x), json.dumps(own))


def widest(effects, kind):
    """The enabled effect of a type with the largest outer radius: the one that holds over the most of the level."""
    found = [x for x in effects if x["Type"] == kind and x["Enabled"]]
    return max(found, key=lambda x: x["Outer Radius"]) if found else None


def settings_row(path, lights, effects):
    on = [x for x in lights if x["Enabled"]]
    kinds = collections.Counter(x["Type"] for x in lights)
    # the sun: the first enabled directional light that adds light (not a shadows-only one)
    sun = next((x for x in on if x["Type"] == 0 and x["Shading Model"] != 2), None)
    fog, bloom, exposure, dof, colour, water = (widest(effects, k) for k in (6, 0, 2, 1, 3, 9))
    name = lambda x: x["Placeable"]["Name"] if x else ""
    get = lambda x, *keys: [x[k] if x else "" for k in keys]
    return (level_of(path), path, len(lights), len(on), kinds[0], kinds[1], kinds[2], len(effects),
            name(sun), *(sun["Direction"] if sun else [""] * 3), *(sun["Base Color"] if sun else [""] * 3),
            *get(sun, "Diffuse Intensity", "Shadow Intensity"), sum(x["Ambient Intensity"] for x in on),
            name(fog), *(fog["Fog Colour"] if fog else [""] * 3), *(fog["Lower Fog Colour"] if fog else [""] * 3),
            *get(fog, "Fog Near", "Fog Far", "Fog Density", "Fog Height", "Fog Multiplier"),
            name(bloom), *get(bloom, "Bloom Factor (Next-Gen)"),
            name(exposure), *get(exposure, "Exposure Min Exposure", "Exposure Max Exposure", "Exposure Ideal Luminance"),
            name(dof), *get(dof, "DOF FStop", "DOF Focal Plane"), name(colour), name(water))


# ---- the lights of a scene (DLGT): the game's reader 0x488f20, its common part 0x4880e0 ----

def scene_light(r, v):
    """One light of a `DLGT` chunk of version v (0x17 to 0x1c), in the order the game reads it. A field is named after
    the lighting file's field stored at the same place in the light, `at_<offset>` when no field is."""
    f32, u32, u8 = r.f32, r.u32, r.u8
    vec = lambda n=3: [f32() for _ in range(n)]
    x = {"name": r.bytes_array(), "Enabled": u8(), "at_20": u32(), "Type": u32(), "at_28": u32(),
         "Shading Model": u32(), "at_30": u32(), "Importance": u32(), "bits_38": [u32() for _ in range(4)]}
    x["at_40"], x["Up"], x["Direction"], x["Position"] = vec(4), vec(4), vec(4), vec(4)
    x["at_80"], x["Base Color"], x["at_a0"], x["at_b0"] = vec(), vec(), vec(), vec()
    for k in ("Ambient Intensity", "Diffuse Intensity", "Specular Intensity", "Shadow Intensity"): x[k] = f32()
    x["at_c0"] = u8()
    for k in ("Inner Radius", "Outer Radius", "Light Falloff Start", "Light Falloff Range"): x[k] = f32()
    x["Spot Texture id"] = u32()
    for k in ("Spot FOV", "at_ec", "Spot Cone Inner FOV", "at_f4", "Spot Near Plane", "Spot Aspect Ratio",
              "Spot Negative Distance"): x[k] = f32()
    mask = u8()   # one bit per shadow box, then the matrix of each box present (0x47fb80)
    x["Bounding Boxes"] = [vec(16) for i in range(6) if mask >> i & 1]
    x["at_11c"], x["Render Pass"], x["Shadow Method"], x["at_118"] = u32(), u32(), u32(), u32()
    x["Shadow Ranges"] = vec(5)
    if v >= 0x19:
        x["Shadow Ranges (cutscene)"], x["Use cutscene shadow ranges"] = vec(5), u8()
    if v >= 0x1a:
        x["Spot Shadow Box (In Game)"], x["Spot Shadow Box (Cutscenes)"] = u8(), u8()
    if v >= 0x1b:
        x["Shadows from Front faces"] = u8()
    x["at_2f6"], x["at_2f8"] = u8(), vec()
    if v >= 0x1c:
        x["Dynamic Cascades Count"] = u32()
    for k in ("Shadow Falloff Start", "Shadow Falloff Range", "Shadow Z Bias", "Additional 2sided Z Bias"): x[k] = f32()
    x["Shadow Intensity"] = f32()   # read a second time, at the same place: the second value stays
    x["Soft Shadows"], x["at_31c"], x["at_320"] = u8(), f32(), f32()
    x["Sample Count"], x["Shadowmap Overlap"], x["Noise"] = u32(), f32(), u8()
    x["Noise Scale"], x["Noise Intensity"] = f32(), f32()
    x["Specials Shadows"], x["Terrain Shadows"], x["at_33a"] = u8(), u8(), u8()
    return x


def scene_lists(d):
    """[(list name, version, [light])] of a scene: "scene" for its own list, "volume <n>" for the list of the n-th
    lighting volume that has one (the chunks found after the scene's `TANB`)."""
    tanb = d.find(b"BNAT")
    out, volume = [], 0
    for m in re.finditer(b"TGLD", d):
        v = struct.unpack_from(">I", d, m.start() + 4)[0]
        if not 0x15 <= v <= 0x1c:
            continue
        inside = 0 <= tanb < m.start()
        if inside:
            volume += 1
        r = nu20.Reader(d, m.start())
        r.chunk("DLGT")
        if v not in DLGT_VERSIONS:   # an older layout (0x47fbe0), met with no light in it
            if r.u32():
                raise ValueError("lights of DLGT version %#x" % v)
            continue
        lights = r.array(lambda: scene_light(r, v))
        if lights:
            out.append(("volume %d" % volume if inside else "scene", v, lights))
    return out


def scene_row(path, where, v, x):
    known = {"name", "Type", "Enabled", "Render Pass", "Importance", "Shading Model", "Position", "Direction",
             "Base Color", "Ambient Intensity", "Diffuse Intensity", "Specular Intensity", "Shadow Intensity",
             "Inner Radius", "Outer Radius", "Light Falloff Start", "Light Falloff Range", "Spot FOV",
             "Spot Cone Inner FOV", "Terrain Shadows", "Specials Shadows", "Shadow Method", "Shadow Ranges",
             "Shadow Falloff Start", "Shadow Falloff Range", "Soft Shadows", "Bounding Boxes"}
    other = {k: [round(a, 6) for a in val] if isinstance(val, list) else round(val, 6) if isinstance(val, float) else val
             for k, val in x.items() if k not in known}
    name = x["name"].split(b"\0")[0].decode("latin1")
    return (level_of(path), path, where, name, named(KINDS, x["Type"]), x["Enabled"], named(PASSES, x["Render Pass"]),
            named(IMPORTANCE, x["Importance"]), named(SHADING, x["Shading Model"]), *x["Position"][:3],
            *x["Direction"][:3], *x["Base Color"], x["Ambient Intensity"], x["Diffuse Intensity"],
            x["Specular Intensity"], x["Shadow Intensity"], x["Inner Radius"], x["Outer Radius"],
            x["Light Falloff Start"], x["Light Falloff Range"], x["Spot FOV"], x["Spot Cone Inner FOV"],
            x["Terrain Shadows"], x["Specials Shadows"], named(SHADOW_METHODS, x["Shadow Method"]),
            " ".join(num(a) for a in x["Shadow Ranges"]), x["Shadow Falloff Start"], x["Shadow Falloff Range"],
            x["Soft Shadows"], len(x["Bounding Boxes"]), v, json.dumps(other))


def rows():
    """(lights, post effects, settings, scene lights): the rows of the four tables."""
    lights, effects, settings, scene = [], [], [], []
    for path in lighting_files():
        ls, es = read_lighting(path)
        lights += [light_row(path, x) for x in ls]
        effects += [effect_row(path, x) for x in es]
        settings.append(settings_row(path, ls, es))
    for path in sorted(p for p in dat.A if p.lower().endswith(".gsc")):
        for where, v, ls in scene_lists(dat.load(path)):
            scene += [scene_row(path, where, v, x) for x in ls]
    return lights, effects, settings, scene


def table(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    counts = []
    for name, columns, data in zip(("lights", "post_effects", "light_settings", "scene_lights"),
                                   (LIGHT_COLUMNS, EFFECT_COLUMNS, SETTING_COLUMNS, SCENE_COLUMNS), rows()):
        lines = ["\t".join(columns)] + ["\t".join(num(v) for v in row) for row in data]
        if any(len(row) != len(columns) for row in data):
            raise ValueError("columns of " + name)
        (folder / (name + ".tsv")).write_text("\n".join(lines) + "\n", encoding="utf-8")
        counts.append(len(data))
    return counts


def listing():
    lights, effects, settings, scene = rows()
    print("lighting files: %d, %d with no light and no effect" % (len(settings), sum(1 for s in settings if not s[2] + s[7])))
    for title, data, column in (("lights of the lighting files", lights, 3), ("post effects", effects, 3),
                                ("lights of the scenes", scene, 4)):
        kinds = collections.Counter(r[column] for r in data)
        print("%s: %d (%s)" % (title, len(data), ", ".join("%s %d" % kv for kv in kinds.most_common())))
    print("scenes with lights: %d" % len({r[1] for r in scene}))


if __name__ == "__main__":
    guard.limit()
    if len(sys.argv) >= 2 and sys.argv[1] == "table":
        print("lights, post effects, lighting files, scene lights:", table(sys.argv[2] if len(sys.argv) > 2 else "extracted/levels"))
    elif len(sys.argv) == 2 and sys.argv[1] == "list":
        listing()
    else:
        sys.exit(__doc__)
