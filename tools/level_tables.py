"""What the levels place and wire, laid out as tables: gizmos, doors, level editor objects, sounds on objects.

    python tools/level_tables.py list              every side file of the levels: read or not, and why
    python tools/level_tables.py table <folder>    the tables below, for the extracted folder

- files.tsv             every .giz, .led, .sfx, .git, .por, .anm, .dno: its size, and whether a table holds it
- gizmo_types.tsv       per .giz, each gizmo type with the number of its templates
- gizmo_instances.tsv   the instances of a .giz: name, type, template, position
- gizmo_placed.tsv      the names followed by a position inside the templates (ledges, pickups, obstacles...): found
                        by their pattern, not by the record layout of each type
- obstacles.tsv         the obstacles, one column per field of the record: box, kind, flags, scene objects, speeds,
                        studs, sounds, the blowup at the end
- gizmo_records.tsv     the records of the other types whose layout is known (LAYOUTS): their fields by name
- gizmo_templates.tsv   the groups of scene objects of the ComplexGizmo sections, with their parts
- doors.tsv             the doors: name, level they lead to, trigger box and arrival point, flags, cutscene

The fields carry the names LAYOUTS gives them: a plain name is read in the game's code, a name ending in "?" is
inferred from the values, `at_<offset>` is a field not understood yet (where the game keeps it in the gizmo).
- objects.tsv           the objects of the level editor files (.led): locators, areas, sounds, lights, particles, AI
- object_sounds.tsv     the sounds a .sfx ties to the named objects of a scene
- object_effects.tsv    the particle effects a .anm puts on the named objects of a scene
- collision.tsv         the meshes of a .dno: counts and box (the faces: tools/terr.py)
- collision_names.tsv   the objects a .dno names
- collision_shapes.tsv  every shape of a .dno (box, sphere, capsule, cylinder, hull, rope, mesh): its object, its
                        place, its size (tools/dno.py)
- collision_joints.tsv  the joints of a .dno: the two objects each one holds together
- rooms.tsv             the rooms of a .por: the box of each and the openings it has
- room_openings.tsv     the openings between two rooms: their plane and their outline

Formats: docs/level-files.md. The readers of .giz sections, instances and .led are those of tools/seamless_patch.py
and tools/led.py, made for the harbor; this runs them on every level.
"""
import json
import re
import struct
import sys
from pathlib import Path

import guard

KINDS = (".giz", ".led", ".sfx", ".git", ".por", ".anm", ".dno")
# The end of a door record: the arrival point, -2.0, a u8, the name (u8 length with its zero), the trigger point,
# 10 zero bytes (tools/level.py, door_records). The middle of a record varies with what the door asks for.
NAME = re.compile(rb"[A-Za-z][A-Za-z0-9_]*")


def giz_sections(giz):
    """(version, [(type, payload)], offset of the instance list) of a .giz. Versions 7 to 15 have no second u32."""
    version = struct.unpack_from("<I", giz, 0)[0]
    o, out = (8 if version >= 16 else 4), []
    while o + 4 <= len(giz):
        n = struct.unpack_from("<I", giz, o)[0]
        name = giz[o + 4:o + 4 + n]
        if not n or n > 40 or not NAME.fullmatch(name):
            break
        size = struct.unpack_from("<I", giz, o + 4 + n)[0]
        out.append((name.decode(), giz[o + 8 + n:o + 8 + n + size]))
        o += 8 + n + size
    if struct.unpack_from("<I", giz, o)[0] != 0:
        raise ValueError(f"sections end at {o:#x} of {len(giz):#x}")
    return version, out, o + 4


def count(payload, kind=""):
    """The number of templates of a section: u32 version and u32 count, or u8 and u16 (seamless_patch.giz_sections)."""
    if kind == "ShadowEditor":  # settings, no record
        return ""
    if len(payload) < 8:
        return 0
    n = struct.unpack_from("<I", payload, 4)[0] if struct.unpack_from("<I", payload)[0] < 256 \
        else struct.unpack_from("<H", payload, 1)[0]
    return n if n <= len(payload) else ""


def gizmo_end(payload, at, version=17):
    """The part every gizmo record ends with, as the game reads it (0x75fa80, after the type's own reader; `version`
    is the .giz file's): its name (u8 length, text), its position, a u8 of flags (a u32 up to file version 7; 0x1
    "shared": gizmos of other loaded levels can name it; 0x2 and 0x4 from version 15), a u16 the game keeps at +0x6a
    (a u8 in versions 9 to 13, nothing before), a u8 "layer" (from version 13: 0 to 63, a bit of the mask that
    switches gizmos off together), a u32 the game drops, then what it rides (0x73e690): a u8, 1 for a scene object
    (then its name and a vec3, its place on it), 3 for a character (then its name and a u8), and a last u8 (from
    version 12, kept as bit 0x80 of +0x66).
    Returns (name, position, those numbers by name, the object or "", its offset or None, offset after)."""
    n = payload[at]
    raw = payload[at + 1:at + 1 + n]
    if len(raw) != n or not all(c == 0 or 32 <= c < 127 for c in raw):
        raise ValueError(f"no name at {at}")
    at += 1 + n
    position = struct.unpack_from("<3f", payload, at)
    at += 12
    layout = ("B" if version > 7 else "I") + ("H" if version > 13 else "b" if version > 8 else "") + "B" * (version > 12)
    numbers = struct.unpack_from("<" + layout, payload, at)
    end = dict(zip(("flags", "at_6a") if version > 8 else ("flags",), numbers))
    if version > 12:
        end["layer"] = numbers[-1]
    at += struct.calcsize("<" + layout) + 4
    rides = payload[at]
    at += 1
    on, offset = "", None
    if rides in (1, 3) and payload[at]:  # a character: by the name the level gives it (three plugs)
        n = payload[at]
        on = payload[at + 1:at + 1 + n].split(b"\0")[0].decode("latin-1")
        if rides == 1:
            offset = struct.unpack_from("<3f", payload, at + 1 + n)
        at += n + (12 if rides == 1 else 1)
    at += rides in (1, 3)
    if version > 11:
        end["at_66_80"] = payload[at]
        at += 1
    if at > len(payload):
        raise ValueError(f"gizmo end past the section at {at}")
    return raw.split(b"\0")[0].decode("latin-1"), position, end, on, offset, at


def doors(payload, file_version=17):
    """The records of a Door section of version 9, as the game reads them (0x731c50, tools/re/emu_giz.py), named
    from what the game does with each (docs/level-files.md): "box_size" (the half sizes of the trigger box),
    "box_shape", "heading" and "tilt" (two angles, 65536 a turn), "path" (the points walked through it: a u16, the
    point, its angle), "targets" (three levels it can lead to, the first the usual one), "use_point_angle",
    "at_236", "flags", "cutscene" (`None` mostly), "characters" (those it asks for), "arrive" (where the player
    comes out), "arrive_heading", "arrive_tilt", "at_2f4" (a text), then "name" and "trigger" (the gizmo itself)."""
    version, count = struct.unpack_from("<II", payload, 0)
    if version != 9:
        raise ValueError(f"door section of version {version}")
    at, out = 8, []

    def take(fmt):
        nonlocal at
        v = struct.unpack_from("<" + fmt, payload, at)
        at += struct.calcsize("<" + fmt)
        return v

    def fixed():
        nonlocal at
        at += 32
        return payload[at - 32:at].split(b"\0")[0].decode("latin-1")

    for _ in range(count):
        r = {"box_size": take("3f")}
        r["box_shape"], r["heading"], r["tilt"] = take("BHH")
        points = take("I")[0]
        if points > 64:
            raise ValueError(f"{points} path points at {at}")
        r["path"] = [take("H3fH") for _ in range(points)]
        r["targets"] = [fixed(), fixed(), fixed()]
        r["use_point_angle"], r["at_236"], r["flags"] = take("BBI")
        r["cutscene"] = fixed()
        r["characters"] = [fixed() for _ in range(take("H")[0])]
        r["arrive"] = take("3f")
        r["arrive_heading"], r["arrive_tilt"], n = take("HHB")
        r["at_2f4"] = payload[at:at + n].split(b"\0")[0].decode("latin-1")
        r["name"], r["trigger"], r["end"], r["on"], _, at = gizmo_end(payload, at + n, file_version)
        out.append(r)
    if at != len(payload):
        raise ValueError(f"doors end at {at} of {len(payload)}")
    return out


# The record of a gizmo type, by section version, in the order the game reads it (the type's reader run in
# tools/re/emu_giz.py). A field is `type:name`. Types: f f32, I u32, H u16, B u8, b a signed u8, c a u8 that is a
# letter, v a vec3, T a text (u8 length with its zero, the characters), U a text with a u32 length, <n>t a text of n
# bytes, <n>s that many bytes, O a scene object it hangs from (a text, then a vec3 and a u16 angle when the text is
# not empty: `name_offset`, `name_heading`), { } a list (a u8 count, then the group that many times; I{ a u32
# count, <n>{ that many times without a count). Every record then ends with the part gizmo_end reads.
#
# Names (docs/level-files.md says where each one comes from):
#   plain          read in the game's code: what it does with the value
#   ending in ?    inferred from the values in the files, or from the place of the field next to a known one
#   at_<offset>    not understood: where the reader keeps it in the gizmo (hex; `at_1d8_20` is bit 0x20 of the
#                  flags at +0x1d8, `at_d_44` is +0x44 of the Blowup's own block)
#   unused, unnamed_<n>   read and dropped by the reader; kept by it somewhere that is not the gizmo
# A list of scene objects (the game's 0x863400): its version, then per object its name, the first and last frame of
# its animation to play (which is first is inferred), a u32 of flags, then what the type adds before the brace.
OBJECTS = "B:objects_version {:objects T:object f:first_frame f:last_frame I:flags "
STUDS = "H:studs_angle_a H:studs_angle_b v:studs_offset f:studs_launch? "  # with the amount, given to 0x76e070
BLOWUP = ("T:name T:object v:position I:unused f:touch_radius? T:unnamed_7 T:effect_1? T:effect_2? T:effect_3? "
          "T:at_d_58 T:at_d_5a T:at_d_62 T:at_d_64 T:debris_1? T:debris_2? %s I:stud_value b:stud_multiplier "
          "B:stud_count? T:decal B:at_d_88_7 f:decal_size f:at_d_3c B:at_d_88_8 B:at_d_88_10 H:sound_id_old "
          "T:sound_break ")
BLOWUP_FLAGS = "I:flags I:at_d_34"
SWITCH = ("H:heading " + OBJECTS + "H:at_18 } T:use_anim I:at_17c f:object_anim_speed f:use_offset_x %s"
          "f:use_offset_z f:at_190 f:down_time B:step_count B:at_1a1 B:start_step T:at_19c T:at_19e B:springs_back "
          "B:loops B:at_1a8_4 B:update_use_point B:at_1a8_10 %sB:use_flags B:at_1a8_20 T:hold_anim T:end_anim "
          "B:down_from_object v:offset B:toggle T:at_138")
DIG = ("v:start_position f:at_100 I:flags " + OBJECTS + "H:unused } f:object_anim_speed T:object_name? B:unused "
       "H:studs " + STUDS + "T:at_132 B:dig_count H:debris_kind")
TURRET = ("T:name " + OBJECTS + "B:at_0 B:at_1 } v:position v:at_b4 v:at_c0 v:at_cc I:yaw_max I:yaw_min I:pitch_max "
          "I:pitch_min I:rest_yaw I:rest_pitch I:flags {:at_f8 v:point } f:at_170 f:fire_range? f:at_178 "
          "f:fire_delay f:yaw_speed f:pitch_speed H:studs " + STUDS + "B:at_1e7 B:at_1e9 "
          "H:heading T:projectile? T:at_1b4 T:at_1b2 T:at_1b6 T:blowup? H:at_1ee")


def obstacle_layout(version):
    """The record of a GizObstacle section (the game's reader: 0x6db7d0). Versions 29 to 34 of levels/builder are
    the record of version 35 with narrower or missing numbers, by the reader's own tests."""
    return ("v:box_centre f:hold_time f:radius v:box_size H:box_angle I:flags I:target_mask B:move_mode B:kind "
            "f:weight_needed f:latch_from f:camera_shake f:at_344 f:interest_weight? b:needed_player_value "
            + OBJECTS + "H:part_flags } f:speed_forward f:speed_backward f:at_330 T:unused "
            + ("I" if version >= 34 else "H") + ":studs " + STUDS + ("H:studs_frame " if version >= 35 else "")
            + "T:sound_forward T:sound_backward T:only_character "
            + ("H:active_frame_first H:active_frame_last " if version >= 34 else "I:active_frame_first I:active_frame_last ")
            + "T:trigger_object B:studs_repeats B:price_payer B:liquid? T:blowup")


LAYOUTS = {
    **{("GizObstacle", v): obstacle_layout(v) for v in (29, 32, 33, 34, 35)},
    ("Ladder", 5): "16t:style H:heading B:rungs B:draw_flags",
    ("Zipup", 12): "v:end_a v:hook v:end_b H:hook_pitch? H:hook_heading B:at_1d8_1 B:at_1d8_2 B:two_way B:hook_model "
                   "B:at_1d8_20 B:at_1d8_4 B:at_1d8_100 B:anchor_a_style B:anchor_b_style B:at_1d8_200 H:ends_pitch? "
                   "H:ends_heading H:at_1d8_400 B:no_ground_snap B:launch_on_activate",
    ("Tube", 13): "H:heading f:length f:radius f:turn_fraction B:at_c8_1 T:object B:at_c8_4 B:horizontal B:pushes "
                  "B:push_reverses f:push_speed B:at_c8_40",
    ("Pole", 2): "H:heading f:length f:radius? f:unused B:unused T:object B:unused v:object_offset B:reversed",
    ("Pole", 3): "H:heading f:length f:radius? f:unused B:unused T:object B:unused v:object_offset B:reversed I:flags "
                 "f:grab_direction f:grab_half_angle",
    ("TightRope", 9): "T:name v:end_a v:end_b v:at_c0 v:at_cc H:at_e4 H:at_e6 H:at_e8 H:at_ea B:end_a_model "
                      "B:end_b_model B:at_ee B:rope_style? T:end_a_object T:end_b_object H:unroll_mode H:at_10c",
    ("Techno", 11): "H:heading T:kind B:target_kind U:target B:at_ea f:reach I:flags f:at_148 f:at_16c",
    ("Ledge", 9): "H:heading c:style T:neighbour_a T:neighbour_b H:flags H:at_11e O:parent",
    ("Grapple", 15): "T:name v:position H:heading f:at_d8 B:at_aa_1 f:rope_length H:pitch? B:at_aa_2 T:object "
                     "B:at_aa_8 B:user_class T:linked_gizmo? B:at_aa_ff0 B:flags2",
    ("GizmoPickup", 13): "c:type B:flags B:group H:at_ae f:at_cc",
    ("MiniCut", 4): "T:name B:at_a2d_1 f:at_a30 f:duration f:blend_in_time f:blend_out_time? f:time_limit {:shots "
                    "T:target_object v:target f:distance H:angle_1 H:angle_2 H:at_40 f:move_time f:shot_time } "
                    "B:flags",
    ("GizSwitch", 18): SWITCH % ("", ""),
    ("GizSwitch", 19): SWITCH % ("f:use_offset_y ", "B:keep_offset_y "),
    ("GizSpellIt", 7): "v:pieces_position v:build_position v:at_120 v:at_130 " + OBJECTS + "} H:studs B:at_1c4 "
                       "f:at_1a4 f:at_1a0 f:at_18c f:at_190 f:at_194 f:at_198 f:scatter_scale " + STUDS
                       + "I:flags B:at_1cc_4 H:at_e8 B:unused",
    ("GizItem", 7): "H:angle_x? H:heading H:angle_z? T:item_type T:object H:at_13c T:linked_gizmo",
    ("Plug", 17): "H:rotation_x? H:heading H:rotation_z? H:type_mask H:flags v:size? B:at_ae "
                  + OBJECTS.replace("objects", "specials") + "}",
    ("GizTurret", 10): TURRET,
    ("GizTurret", 9): TURRET,  # as version 10, which only keeps the last text
    ("GizmoGroup", 2): "H:heading I:members_version I{:members T:name I:flags }",
    ("Teleport", 4): "H:heading B:flags T:teleport_type {:links T:name }",
    ("GizHint", 7): "I:at_f0 v:at_b4 f:at_104 v:at_f8 f:at_d0 f:at_d4 T:at_130 T:at_120 T:hint_type T:hint_text? "
                    "I:at_114_8 I:at_114_2 I:at_114_4 I:at_e0 I:at_e8",
    ("SecurityDoor", 6): "H:heading T:door_type T:object",
    ("Socket", 2): "B:unnamed_0",
    ("PushBlocks2", 2): "T:object B:at_f4 H:at_108",
    ("LightBeam", 14): "H:rotation_x? H:heading H:rotation_z? H:beam_pitch? H:beam_yaw H:direction_angle_1 "
                       "H:direction_angle_2 f:cycle_time_1 f:cycle_time_2 f:at_11c f:at_120 H:flags",
    ("GizCutscene", 2): "{:cutscenes T:folder? T:cutscene } B:at_1c8_1 8{:events T:name I:clip? I:frame? } B:at_1c8_2 "
                        "B:at_1c8_4",
    ("GizDig", 24): DIG + " T:at_15c",
    ("GizDig", 23): DIG,
    ("Blowup", 17): BLOWUP % BLOWUP_FLAGS + "T:sound_break_2 T:sound_hit? f:break_delay f:at_d_44 B:at_d_67 f:at_d_48 "
                                           "f:max_move_distance",
    ("Blowup", 16): BLOWUP % BLOWUP_FLAGS + "f:break_delay f:at_d_44 B:at_d_67 f:at_d_48 f:max_move_distance",
    ("Blowup", 14): BLOWUP % BLOWUP_FLAGS + "f:break_delay f:at_d_44 B:at_d_67 f:at_d_48 T:unused",
    ("Blowup", 12): BLOWUP % "I:unused I:flags" + "f:break_delay f:at_d_44 B:at_d_67",  # the flags: the second u32
    # No reader in the game (its exe has no such type name, and the file loader 0x775410 drops a section whose type
    # it does not know): one record in buildertreesbasic, split by eye.
    ("GizBuildit", 14): "B:unnamed_0 H:unnamed_1 f:unnamed_2 f:unnamed_3 I:unnamed_4 B:unnamed_5 B:unnamed_6 "
                        "f:unnamed_7 21s:unnamed_8 f:unnamed_9 I:unnamed_10 B:unnamed_11",
}


PREAMBLE = {"GizmoPickup": 28}  # a u32 and six f32, the same in every file: 0, 10, 1, 100, 5, -6, -6 (0x6bf8d0)


def complex_gizmos(payload, file_version=17):
    """(templates, placed) of a ComplexGizmo section, version 4 or 5: a group of scene objects the level moves, breaks
    or shows as one. A template is a name, a place, a u32 (1) and its parts (object name, u32 of flags); then each
    placed one (the game's reader: 0x71dc70): its heading, its template, a u32 of flags (from version 4; 0x1:
    "off"), and the end every gizmo record has."""
    version, count = struct.unpack_from("<II", payload, 0)
    if version not in (4, 5):
        raise ValueError(f"ComplexGizmo section of version {version}")
    at = 8

    def text():
        nonlocal at
        n = payload[at]
        raw = payload[at + 1:at + 1 + n]
        if len(raw) != n or not all(c == 0 or 32 <= c < 127 for c in raw):
            raise ValueError(f"no text at {at}")
        at += 1 + n
        return raw.split(b"\0")[0].decode("latin-1")

    templates, placed = [], []
    for _ in range(count):
        name = text()
        x, y, z, number, parts = struct.unpack_from("<3f2I", payload, at)
        at += 20
        template = {"name": name, "position": (x, y, z), "number": number, "parts": []}
        for _ in range(parts):
            part = text()
            template["parts"].append((part, struct.unpack_from("<I", payload, at)[0]))
            at += 4
        templates.append(template)
    count = struct.unpack_from("<I", payload, at)[0]
    at += 4
    for _ in range(count):
        heading = struct.unpack_from("<H", payload, at)[0]
        at += 2
        template = text()
        flags = struct.unpack_from("<I", payload, at)[0]
        name, position, end, on, _, at = gizmo_end(payload, at + 4, file_version)
        placed.append({"name": name, "position": position, "end": end, "on": on,
                       "values": {"heading": heading, "template": template, "flags": flags}})
    if at != len(payload):
        raise ValueError(f"ComplexGizmo section ends at {at} of {len(payload)}")
    return templates, placed


def shadow_settings(payload):
    """The numbers of a ShadowEditor section (four files of levels/builder, version 13, 70 bytes): u8 version, u8 1,
    a vec3 (a direction: the light's, (-2, -10, -2) or the same of length 1), 12 f32, a u32 (0 or 1), an f32 (15).
    The game has no reader for this type: split by eye, from the values."""
    if len(payload) != 70 or payload[0] != 13:
        raise ValueError(f"ShadowEditor section of version {payload[0]}, {len(payload)} bytes")
    return list(struct.unpack_from("<B15fIf", payload, 1))


def giz_header(payload):
    """(version, record count, where the records start) of a section: two u32, or a u8 and a u16 for the types
    written like the obstacles (GizDig, GizSpellIt, GizHint, GizTurret, GizmoGroup, GizBuildit)."""
    if len(payload) >= 8:
        version, count = struct.unpack_from("<II", payload, 0)
        if version < 64 and count < 5000:
            return version, count, 8
    return *struct.unpack_from("<BH", payload, 0), 3


def type_records(kind, payload, file_version=17):
    """[{"name", "position", "values", "end", "on", "offset"}] of a section whose type is in LAYOUTS, read to the
    section's last byte. "values" has the type's own fields by name (see LAYOUTS), "end" the numbers every gizmo
    ends with (gizmo_end)."""
    version, count, at = giz_header(payload)
    layout = LAYOUTS.get((kind, version))
    if layout is None:
        raise ValueError(f"{kind} section of version {version}")
    at, out = at + PREAMBLE.get(kind, 0), []

    def text(size="B"):
        nonlocal at
        n = struct.unpack_from("<" + size, payload, at)[0]
        at += struct.calcsize(size)
        s = payload[at:at + n]
        at += n
        if len(s) != n or not all(c == 0 or 32 <= c < 127 for c in s):
            raise ValueError(f"no text at {at - n}")
        return s.split(b"\0")[0].decode("latin-1")  # most end with a zero, a few do not

    def fields(tokens):
        nonlocal at
        values, k = {}, 0
        while k < len(tokens):
            token, _, name = tokens[k].partition(":")
            k += 1
            if name in values:  # two fields the reader drops, or two with one name
                name += f"_{sum(x.startswith(name) for x in values) + 1}"
            if token in "TU":
                values[name] = text("B" if token == "T" else "I")
            elif token == "O":
                values[name] = text()
                if values[name]:
                    values[name + "_offset"] = struct.unpack_from("<3f", payload, at)
                    values[name + "_heading"] = struct.unpack_from("<H", payload, at + 12)[0]
                    at += 14
            elif token == "v":
                values[name] = struct.unpack_from("<3f", payload, at)
                at += 12
            elif token == "c":
                values[name] = chr(payload[at])
                at += 1
            elif token.endswith("{"):  # a list: its count (a u8, a u32, or written before the brace), then the group
                depth, end = 1, k
                while depth:
                    depth += tokens[end].partition(":")[0].endswith("{") - (tokens[end] == "}")
                    end += 1
                if token == "{":
                    n = payload[at]
                elif token == "I{":
                    n = struct.unpack_from("<I", payload, at)[0]
                else:
                    n = int(token[:-1])
                at += {"{": 1, "I{": 4}.get(token, 0)
                if n > 255:
                    raise ValueError(f"a list of {n} at {at}")
                group, k = tokens[k:end - 1], end
                values[name] = [fields(group) for _ in range(n)]
            elif token[-1] in "st":
                raw = payload[at:at + int(token[:-1])]
                values[name] = raw.hex() if token[-1] == "s" else raw.split(b"\0")[0].decode("latin-1")
                at += len(raw)
            else:
                values[name] = struct.unpack_from("<" + token, payload, at)[0]
                at += struct.calcsize(token)
        return values

    for _ in range(count):
        values = fields(layout.split())
        name, position, end, on, offset, at = gizmo_end(payload, at, file_version)
        out.append({"name": name, "position": position, "values": values, "end": end, "on": on, "offset": offset})
    if at != len(payload):
        raise ValueError(f"{kind} records end at {at} of {len(payload)}")
    return out


def obstacles(payload, file_version=17):
    """The records of a GizObstacle section, as type_records gives them (obstacle_layout)."""
    if giz_header(payload)[0] not in (29, 32, 33, 34, 35):
        raise ValueError(f"obstacle section of version {giz_header(payload)[0]}")
    return type_records("GizObstacle", payload, file_version)


def _columns(layout):
    """The columns a record of this layout fills in a table: one per field, three per vec3; a list is one column."""
    out = []
    tokens = layout.split()
    k = 0
    while k < len(tokens):
        token, _, name = tokens[k].partition(":")
        k += 1
        if token.endswith("{"):
            while tokens[k] != "}":
                k += 1
            k += 1
        out += [f"{name}_{axis}" for axis in "xyz"] if token == "v" else [name]
    return out


OBSTACLE_COLUMNS = [c for c in _columns(obstacle_layout(35)) if c != "objects"] + ["objects", "parts"]


def obstacle_cells(values):
    """The cells of an obstacle for OBSTACLE_COLUMNS: "objects" is the names of its scene objects, "parts" their
    numbers in the same order (first frame, last frame, flags, the obstacle's own flags)."""
    cells = {}
    for name, v in values.items():
        if isinstance(v, tuple):
            cells.update({f"{name}_{axis}": f"{x:.3f}" for axis, x in zip("xyz", v)})
        elif name == "objects":
            cells["objects"] = ",".join(o["object"] for o in v)
            cells["parts"] = json.dumps([[_short(x) for x in list(o.values())[1:]] for o in v], separators=(",", ":"))
        else:
            cells[name] = f"{v:.6g}" if isinstance(v, float) else str(v)
    return [cells.get(c, "") for c in OBSTACLE_COLUMNS]


def placed(payload):
    """[(name, x, y, z)]: the names of a section followed by a world position (seamless_patch.move_placed)."""
    import seamless_patch as sp
    out = []
    for m in sp.NAMED.finditer(payload):
        if m.group(1)[0] != len(m.group(2)) + 1 or m.end() + 12 > len(payload):
            continue
        x, y, z = struct.unpack_from("<3f", payload, m.end())
        if all(v == 0 or 1e-3 < abs(v) < 2000 for v in (x, y, z)) and (x, y, z) != (0, 0, 0):
            out.append((m.group(2).decode("latin-1"), x, y, z))
    return out


def object_sounds(sfx):
    """[(object, sound, kind, a, b)] of a .sfx: version 5, the objects with their number of sounds, then the sounds."""
    version, objects, sounds = struct.unpack_from("<3I", sfx, 0)
    if version != 5:
        raise ValueError(f"version {version}")
    o, owners = 12, []
    for _ in range(objects):
        n = struct.unpack_from("<H", sfx, o)[0]
        name = sfx[o + 2:o + 2 + n].decode("latin-1")
        owners += [name] * struct.unpack_from("<H", sfx, o + 2 + n)[0]
        o += 4 + n
    out = []
    for k in range(sounds):
        n = struct.unpack_from("<H", sfx, o)[0]
        kind, a, b = struct.unpack_from("<Bff", sfx, o + 2 + n)
        out.append((owners[k] if k < len(owners) else "", sfx[o + 2:o + 2 + n].decode("latin-1"), kind, a, b))
        o += 11 + n
    if o != len(sfx) or len(owners) != sounds:
        raise ValueError(f"read to {o} of {len(sfx)}, {len(owners)} owners for {sounds} sounds")
    return out


def _short(v):
    """A field's value for a table cell: numbers rounded, a long list cut to its length."""
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, bytes):
        return v.hex()
    if isinstance(v, (list, tuple)):
        return f"{len(v)} values" if len(v) > 16 else [_short(x) for x in v]
    if isinstance(v, dict):
        return {k: _short(x) for k, x in v.items() if not k.startswith("_")}
    return v


def led_objects(data):
    """[(class, name, position or None, other fields)] of a .led, children included (class "Parent/Child")."""
    import led
    out = []

    def walk(cls, objs):
        for x in objs:
            base = x.get("Placeable") if isinstance(x.get("Placeable"), dict) else {}
            name = base.get("Name") or x.get("Name") or x.get("ObjectName") or ""
            if not name and x.get("_prm"):
                name = (led.prm_text(x) or [""])[0]
            matrix = base.get("Mtx") or x.get("Local Mtx")
            position = matrix[12:15] if matrix else x.get("Position")
            if not (isinstance(position, list) and len(position) >= 3):
                position = None
            rest = {}
            for k, v in x.items():
                if k.startswith("_") or k in ("Placeable", "Name", "ObjectName", "Local Mtx") or (k == "Position" and position):
                    continue
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    walk(f"{cls}/{k}", v)
                else:
                    rest[k] = _short(v)
            out.append((cls, name, position[:3] if position else None, rest))

    for cls, objs in led.Led(data).lists:
        walk(cls, objs)
    return out


def portals(data):
    """A .por: the rooms of a level and the openings between them, which the game uses to draw only the rooms that
    can be seen (docs/level-files.md). Big-endian, read as the game does (0x4cec90). Returns (name, rooms, openings):
    a room is {"matrix": 4x4 rows (a box: its half sizes on the diagonal, its centre in the last row), "radius",
    "planes": its faces as (nx, ny, nz, d), "portals": the openings it has}; an opening is {"rooms": the two it
    joins, "plane", "corners": its outline}."""
    size, version, magic, kind = struct.unpack_from(">II4sI", data, 0)
    if magic != b"TROP" or kind != 2:
        raise ValueError(f"not a portal file: {magic!r} {kind}")
    at = 16

    def take(fmt):
        nonlocal at
        v = struct.unpack_from(">" + fmt, data, at)
        at += struct.calcsize(">" + fmt)
        return v

    openings = []
    for _ in range(take("I")[0]):
        first, corners, *plane, a, b, flag, one = take("IH4fHHBI")
        openings.append({"first": first, "count": corners, "plane": plane, "rooms": (a, b), "flag": flag})
    rooms = []
    for _ in range(take("I")[0]):
        matrix = take("16f")
        first_plane, first_portal, radius, one, _, plane_count, portal_count, _ = take("IIffHxBBB")
        rooms.append({"matrix": [matrix[i:i + 4] for i in range(0, 16, 4)], "radius": radius,
                      "first_plane": first_plane, "plane_count": plane_count,
                      "first_portal": first_portal, "portal_count": portal_count})
    planes = [take("4f") for _ in range(take("I")[0])]
    corners = [take("3f") for _ in range(take("I")[0])]
    lists = take(f"{take('I')[0]}H")
    order = take(f"{take('I')[0]}H")
    count, _, length = take("III")      # the openings again; the second is the name's length, or 0 without a name
    name = data[at:at + length].split(b"\0")[0].decode("latin-1")
    at += length
    if at != len(data):
        raise ValueError(f"portal file ends at {at} of {len(data)}")
    for o in openings:
        o["corners"] = corners[o["first"]:o["first"] + o["count"]]
    for r in rooms:
        r["planes"] = planes[r["first_plane"]:r["first_plane"] + r["plane_count"]]
        r["portals"] = list(lists[r["first_portal"]:r["first_portal"] + r["portal_count"]])
    return name, rooms, openings


def collision_names(data):
    """(version, names) of a .dno: the names its objects and joints carry (tools/dno.py reads the whole file)."""
    import dno
    d = dno.read(data)
    return d["version"], d["names"]


def object_effects(data):
    """A .anm (one file, buildercore): the particle effects that play on named objects of the scene.
    Returns (object, [(effect, number, on, (x, y, z))]): where each effect sits on the object. u32 version (6),
    u32 count; an object is a 20-byte name, u32 effect count, 20 zero bytes, its effects, 12 zero bytes; an
    effect is a 16-byte name, u32 number (the same for one name: 60 SPARK1, 39 BULLET_SPARK), u32 1, 3 f32,
    4 bytes."""
    version, count = struct.unpack_from("<II", data, 0)
    if version != 6:
        raise ValueError(f"effect file version {version}")
    at, out = 8, []
    for _ in range(count):
        name = data[at:at + 20].split(b"\0")[0].decode("latin-1")
        n = struct.unpack_from("<I", data, at + 20)[0]
        at += 44
        effects = []
        for _ in range(n):
            number, on, x, y, z = struct.unpack_from("<II3f", data, at + 16)
            effects.append((data[at:at + 16].split(b"\0")[0].decode("latin-1"), number, on, (x, y, z)))
            at += 40
        at += 12
        out.append((name, effects))
    if at != len(data):
        raise ValueError(f"effect file ends at {at} of {len(data)}")
    return out


def paths():
    import dat
    return sorted(k for k in dat.A if k.endswith(KINDS))


def table(out):
    import dat
    import seamless_patch as sp
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t = {"files": ["file\tkind\tbytes\tresult"],
         "gizmo_types": ["file\tversion\ttype\ttemplates\tbytes"],
         "gizmo_instances": ["file\tname\ttype\ttemplate\tx\ty\tz"],
         "gizmo_placed": ["file\ttype\tname\tx\ty\tz"],
         "obstacles": ["file\tname\tx\ty\tz\t" + "\t".join(OBSTACLE_COLUMNS) + "\trides\tend"],
         "gizmo_records": ["file\ttype\tname\tx\ty\tz\tfields\trides\tend"],
         "gizmo_templates": ["file\ttemplate\tx\ty\tz\tnumber\tparts"],
         "doors": ["file\tname\ttarget\ttrigger_x\ttrigger_y\ttrigger_z\tarrive_x\tarrive_y\tarrive_z\tpath_points"
                   "\ttarget_b\ttarget_c\tcharacters\theading_degrees\ttilt\tbox_size_x\tbox_size_y\tbox_size_z"
                   "\tbox_shape\tuse_point_angle\tat_236\tflags\tcutscene\tarrive_heading\tarrive_tilt\tat_2f4"
                   "\tend"],
         "objects": ["file\tclass\tname\tx\ty\tz\tfields"],
         "object_sounds": ["file\tobject\tsound\tkind\ta\tb"],
         "object_effects": ["file\tobject\teffect\tnumber\tx\ty\tz"],
         "collision": ["file\tmesh\tvertices\tfaces\tleaves\tsurface_types\tmin_x\tmin_y\tmin_z\tmax_x\tmax_y\tmax_z"],
         "collision_names": ["file\tname"],
         "collision_shapes": ["file\tshape\tkind\tobject\tmotion\tx\ty\tz\tsize_x\tsize_y\tsize_z\tradius\titem"
                              "\tdetail"],
         "collision_joints": ["file\tname\tkind\tobject_a\tobject_b"],
         "rooms": ["file\troom\tx\ty\tz\thalf_x\thalf_y\thalf_z\tradius\tfaces\topenings"],
         "room_openings": ["file\topening\troom_a\troom_b\tnx\tny\tnz\td\tcorners"]}
    xyz = lambda p: "\t".join(f"{v:.3f}" for v in p)
    packed = lambda v: json.dumps(_short(v), separators=(",", ":"))
    for k in paths():
        data, kind, result = dat.load(k), k[k.rindex("."):], "read"
        try:
            if kind == ".giz":
                version, sections, at = giz_sections(data)
                for name, payload in sections:
                    t["gizmo_types"].append(f"{k}\t{version}\t{name}\t{count(payload, name)}\t{len(payload)}")
                    if name == "GizObstacle":
                        try:
                            for r in obstacles(payload, version):
                                t["obstacles"].append(f"{k}\t{r['name']}\t{xyz(r['position'])}\t"
                                                      + "\t".join(obstacle_cells(r["values"]))
                                                      + f"\t{r['on']}\t{packed(r['end'])}")
                        except (ValueError, struct.error) as e:
                            result = f"read; obstacles not laid out: {str(e)[:60]}"
                    elif name == "ShadowEditor":
                        t["gizmo_records"].append(f"{k}\t{name}\t\t\t\t\t{packed(shadow_settings(payload))}\t\t")
                    elif name in {kind_ for kind_, _ in LAYOUTS} and count(payload):
                        try:
                            for r in type_records(name, payload, version):
                                t["gizmo_records"].append(f"{k}\t{name}\t{r['name']}\t{xyz(r['position'])}\t"
                                                          f"{packed(r['values'])}\t{r['on']}\t{packed(r['end'])}")
                        except (ValueError, struct.error) as e:
                            result = f"read; {name} not laid out: {str(e)[:60]}"
                    if name == "ComplexGizmo":
                        try:
                            templates, placed_ = complex_gizmos(payload, version)
                            for r in templates:
                                t["gizmo_templates"].append(f"{k}\t{r['name']}\t{xyz(r['position'])}\t{r['number']}\t"
                                                            + ",".join(f"{part}:{flags:x}" for part, flags in r["parts"]))
                            for r in placed_:
                                t["gizmo_records"].append(f"{k}\t{name}\t{r['name']}\t{xyz(r['position'])}\t"
                                                          f"{packed(r['values'])}\t{r['on']}\t{packed(r['end'])}")
                        except (ValueError, struct.error) as e:
                            result = f"read; {name} not laid out: {str(e)[:60]}"
                    if name == "Door" and len(payload) > 8:
                        for d in doors(payload, version):
                            t["doors"].append(f"{k}\t{d['name']}\t{d['targets'][0]}\t{xyz(d['trigger'])}\t"
                                              f"{xyz(d['arrive'])}\t{len(d['path'])}\t{d['targets'][1]}\t"
                                              f"{d['targets'][2]}\t{','.join(d['characters'])}\t"
                                              f"{d['heading'] * 360 / 65536:.1f}\t{d['tilt']}\t{xyz(d['box_size'])}\t"
                                              f"{d['box_shape']}\t{d['use_point_angle']}\t{d['at_236']}\t"
                                              f"{d['flags']}\t{d['cutscene']}\t{d['arrive_heading']}\t"
                                              f"{d['arrive_tilt']}\t{d['at_2f4']}\t{packed(d['end'])}")
                    elif name in sp.PLACED:
                        for name_, x, y, z in placed(payload):
                            t["gizmo_placed"].append(f"{k}\t{name}\t{name_}\t{x:.3f}\t{y:.3f}\t{z:.3f}")
                records = data[at:-1]
                for s, e, name, type_, template, after in (sp.giz_instances(records) if records else []):
                    t["gizmo_instances"].append(f"{k}\t{name}\t{type_}\t{template}\t"
                                                f"{xyz(struct.unpack_from('<3f', records, after))}")
            elif kind == ".led":
                for cls, name, position, rest in led_objects(data):
                    t["objects"].append(f"{k}\t{cls}\t{name}\t{xyz(position) if position else chr(9) * 2}\t"
                                        f"{json.dumps(rest, ensure_ascii=True, separators=(',', ':'))}")
            elif kind == ".sfx":
                for row in object_sounds(data):
                    t["object_sounds"].append(f"{k}\t{row[0]}\t{row[1]}\t{row[2]}\t{row[3]:.6g}\t{row[4]:.6g}")
            elif kind == ".por":
                _, rooms, openings = portals(data)
                for n, r in enumerate(rooms):
                    m = r["matrix"]
                    half = [sum(v * v for v in row[:3]) ** 0.5 for row in m[:3]]
                    t["rooms"].append(f"{k}\t{n}\t{xyz(m[3][:3])}\t{xyz(half)}\t{r['radius']:.3f}\t{len(r['planes'])}\t"
                                      + ",".join(map(str, r["portals"])))
                for n, o in enumerate(openings):
                    t["room_openings"].append(f"{k}\t{n}\t{o['rooms'][0]}\t{o['rooms'][1]}\t{xyz(o['plane'])}\t"
                                              + " ".join(",".join(f"{v:.3f}" for v in c) for c in o["corners"]))
            elif kind == ".anm":
                for name, effects in object_effects(data):
                    for effect, number, on, position in effects or [("", "", "", ())]:
                        t["object_effects"].append(f"{k}\t{name}\t{effect}\t{number}\t"
                                                   + (xyz(position) if position else chr(9) * 2))
            elif kind == ".git":
                result = "text"
            elif kind == ".dno":
                import dno
                d = dno.read(data)
                t["collision_names"] += [f"{k}\t{name}" for name in d["names"]]
                for n, m in enumerate(d["meshes"]):
                    t["collision"].append(f"{k}\t{n}\t{m['vertices']}\t{m['faces']}\t{m['leaves']}\t{m['surfaces']}\t"
                                          f"{xyz(m['min'])}\t{xyz(m['max'])}")
                for n, s in enumerate(d["shapes"]):
                    item = d[dno.ITEMS[s["kind"]]][s["item"]] if s["kind"] in dno.ITEMS else None
                    detail = {4: lambda: f"{len(item['corners'])} corners, {len(item['faces'])} faces",
                              5: lambda: f"{item['vertices']} vertices, {item['faces']} faces",
                              6: lambda: f"{len(item['points'])} points"}.get(s["kind"], lambda: "")()
                    t["collision_shapes"].append(
                        f"{k}\t{n}\t{dno.KINDS.get(s['kind'], s['kind'])}\t" + "\t".join(dno.owner(d, s))
                        + f"\t{xyz(dno.matrix(d, s)[3, :3])}\t{xyz(s['size'])}\t"
                        + (f"{s['radius']:.3f}" if s["radius"] != -1 else "") + "\t"
                        + (str(s["item"]) if item is not None else "") + "\t" + detail)
                for j in d["joints"]:
                    t["collision_joints"].append(
                        f"{k}\t{d['names'][j['name']] if j['name'] != dno.NONE else ''}\t{j['kind']}\t"
                        + "\t".join(dno.owner(d, {"object": o})[0] for o in j["objects"]))
            else:
                result = "not read"
        except (ValueError, struct.error, IndexError, StopIteration, KeyError, TypeError, UnicodeDecodeError) as e:
            result = f"not read: {type(e).__name__} {str(e)[:80]}"
        t["files"].append(f"{k}\t{kind[1:]}\t{len(data)}\t{result}")
    listed = out / "files.tsv"  # the rows tools/scripts.py adds for the .scp and .as files stay
    if listed.exists():
        t["files"] += [x for x in listed.read_text(encoding="utf-8").splitlines() if x.split("\t")[1:2] in (["scp"], ["as"])]
    for name, lines in t.items():
        (out / f"{name}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {name: len(lines) - 1 for name, lines in t.items()}


if __name__ == "__main__":
    guard.limit()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "table":
        print(table(sys.argv[2]))
    elif cmd == "list":
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            table(folder)
            sys.stdout.write((Path(folder) / "files.tsv").read_text(encoding="utf-8"))
