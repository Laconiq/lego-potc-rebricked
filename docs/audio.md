# Sounds, voices and music

Everything audible is in the archives in the clear: 950 samples as PCM WAV under `audio/samples`, 161 tracks as
Ogg Vorbis under `audio/tracks`, and text tables that name them. Two tools lay them out and say what plays them.

    python -B tools/extract_audio.py [--out <folder>]     # extracted/audio/
    python tools/animset.py table extracted/animations    # which animation plays which sound

## The files

| Folder of `extracted/audio/` | Content | Count |
| --- | --- | --- |
| `sfx/<folder>/` | effects: every sample outside `vo` | 757 |
| `voices/<character>/` | shouts, laughs and grunts (the game has no spoken lines) | 193 |
| `music/` | music of levels and menus | 41 |
| `ambience/` | ambient loops (tracks of class `Ambience`) | 30 |
| `cutscenes/` | the sound track of each cutscene, voices and music mixed | 87 |
| `testing/` | three test tracks | 3 |
| `config/` | the game's own text tables, as they are | 5 |

`audio/globalsfx_pc.pac` and `audio/restsfx_pc.pac` hold the same samples again (what the game loads at start and
per level); they are not laid out twice.

## The tables

| File | From | Says |
| --- | --- | --- |
| `samples.tsv` | `audio/samples.cfg` | a sample's name in the game, its file, length, volume, random volume and pitch, near and far range, flags |
| `groups.tsv` | `audio/samples.cfg` | names that stand for several samples: the game picks one at random |
| `tracks.tsv` | `audio/tracks.cfg` | per bank (a level, a menu) its tracks, their class and cue points |
| `events.tsv` | `audio/sfxtypemap.cfg` | the engine's own events (menus, pickups, hits) and the sample of each |

A name used by the game is a sample or a group: look in `groups.tsv` first.

## What plays a sound

- **Animations.** Each character plays from animation sets (`.as`, read by `tools/animset.py`). An action of a set
  names its clips and carries triggers at given frames: 1,106 of the 2,973 triggers are sounds.
  `extracted/animations/triggers.tsv` lists them: set, action, frames, the sample or group, chance and volume.
  A trigger that says `CHARSFX n` plays the character's own sound number n: `character_sfx.tsv` gives it per
  character (Jack's `CHARSFX 0` is `VO_Jack_Jump`), which is how one shared jump animation has each character's
  voice. `character_sets.tsv` says which sets a character plays from; `actions.tsv` lists every action with its
  clips, frames, rate and blends.
- **Foot steps** are triggers of their own (1,317): the sample comes from the ground walked on, not from the set.
- **The engine's events** (`events.tsv`): menus, studs, hits, building.
- **Levels**: `<level>_audio.led` places ambient emitters, `<level>_tech.sfx` gives sounds to moving scenery
  (a name of an object, then the sample and two numbers), and scripts (`.scp`) play samples by name. These three
  are not laid out as tables yet.

## Animation sets (`.as`)

The same tree of chunks as a character definition ([characters.md](characters.md)), with one
`Character Anim Entry` per action. Three things differ from what the definitions need:

- a field named `Base ...` is the parent class: its type number is the place of that class in the class list, and
  the parent's fields come first, inline;
- a `ClassObject` field is one byte (present or not), the class name, then the object as a `MOBJ` chunk;
- `Int64` is four bytes in these files (the type list says so).

Lists nest: an entry's chunk holds its triggers, a trigger's chunk its frame ranges.

Trigger types and counts: Foot Step 1,317, SFX 1,106, Item Modifier 166, Trigger Attachment 147, Trigger Layers
143, Particle 67, RagDoll 19, VFX 5, Camera Shake 2, Floor Impact 1.

## Checked

- Every sample and track named by the tables exists; none is left out.
- All 308 sets read (2,577 actions).
- Not checked in the game: that a trigger's chance and volume are percentages.

## Videos

Three `.fmv` files (logos and intro): header `FMV!`, version 18 or 19, 30 frames per second, 1280x720, audio in
`FMA` chunks. The picture codec is TT Games' own; ffmpeg does not read it and it is not decoded (issue #205).
