# Blender as the editor

`tools/blender_editor.py` opens the game's scenes (`.gsc`) in Blender, straight from the `GAME*.DAT` archives: every
draw of the display list with its mesh, material, textures and placement. It is a Blender add-on and a command line
for headless use. The format it reads is in [nu20.md](nu20.md); the epic is #168.

## Install

- **Interactive**: Edit > Preferences > Add-ons > Install from disk, pick `tools/blender_editor.py`, enable
  "LEGO POTC scenes". File > Import > LEGO POTC scene, then type the archive path (`levels/hub/hub_a/hub_a_nxg.gsc`).
  The add-on finds `tools/` next to itself: install it from the repository, not from a copy.
- **Headless**, from the repository root (Blender 4.2 or later; checked with 5.3):

```
python tools/guard.py "<blender.exe>" -b --factory-startup --python-exit-code 1 --python tools/blender_editor.py -- \
    import levels/hub/hub_a/hub_a_nxg.gsc levels/hub/hub_a/tech/hub_a_tech_nxg.gsc \
    --harbor --logic --blend build/<task>/harbor.blend \
    --render build/<task>/top.png --view top \
    --render build/<task>/pier.png "--view=-10.05,0.886,-6.06:-10.42,0.376,-3.70:45" --size 1600x900
```

`--view` is `top` (orthographic, sky hidden), `pier`, or `eye x,y,z:target x,y,z[:vertical field of view]` in game
coordinates; write it `--view=...` when it starts with a minus sign. One `--render` per `--view`, in order.

The whole harbor (about 10 s, a 14 MB `.blend`): the six scenes `levels/hub/hub_{a,b,c}/hub_?_nxg.gsc` and
`levels/hub/hub_?/tech/hub_?_tech_nxg.gsc` with `--harbor`.

## What you get

- One collection per scene, named after the file (`hub_a`, `hub_a_tech`); every object is one placement of the
  display list, named `<scene>:<placement> draw<mesh>`. A mesh drawn several times is one Blender mesh shared by its
  objects. The custom property `nu20` of an object holds its draw, matrix, material and lightmap indices; that of the
  collection, the counts.
- A root empty `game axes` turns the game's Y-up space into Blender's Z-up one (game x, y, z = Blender x, z, y). An
  object's own matrix is the one stored in the scene, unchanged: read and written as is.
- Materials: colour texture x vertex colour (key 2) x material colour, times the light baked per vertex (key 6), as an
  emission: the game draws its scenery unlit, with its light baked in. A scene with no baked light at all (a prop, a
  hat, a builder model) gets the lit material of a character instead, alone as inside a cutscene. Alpha blend, alpha test (with its reference) and
  additive materials are kept; back faces are culled unless the material is two-sided. The water has no colour texture
  (its shader works from normal maps and reflections), so it gets a stand-in sea colour.
- Textures are written once to `extracted/blender/<scene>/NNN.dds` and packed by name (`<scene>:NNN <texture name>`).
- `<scene> shadow casters`, hidden: the grey copies of the scenery drawn into the shadow map only.
- A draw animated by its vertices (a crowd figure of `levels/krawlies/`, seaweed, a shock wave:
  [nu20.md](nu20.md#vertex-animation-the-crowd-figures)) is a mesh with one shape key per pose (`pose 000`, the mesh
  itself, onwards) and one action per clip (`Idle`, `Walk`, `Fly`...), a key per step. The action belongs to the
  object: it moves its `draw<n> pose NNN` properties, which drive the shape keys, so an FBX holds every clip as a
  take. A figure in two draws (the pirate and his sword) has them on its first object.
- An object the scene moves, shows or fades (a door, the bricks of a model that builds itself, a bolt of lightning:
  [nu20.md](nu20.md#ala3-the-objects-that-move-appear-and-fade), 243 scenes) has an action of its own: a key per
  frame from frame 1 at 30 frames a second, a scale of zero while it is hidden, its `opacity` as a property when it
  fades. All run once from frame 1; the speed, start and loop the game gives each are in the object's
  `nu20_animation`. `--fbx` writes them as one animation the length of the longest, with keys only where a value
  changes. A static viewer shows frame 1, as the game does before anything starts: an object hidden then is not
  drawn. `export` leaves an animated object where the scene has it.
- A glow sprite (a candle flame, a coin, an explosion, a lamp beam: 32 scenes) is an object `<scene>:spriteN`, a
  flat quad per point with its material as its own light. The game turns it to the camera (a guess, like its
  size: [nu20.md](nu20.md#disp-the-display-list)); here it stays flat in its own x, y plane. `export` ignores it.
- A texture the scene changes ([nu20.md](nu20.md#tanb-the-textures-that-change), 143 scenes) plays on the colour
  texture of its material: a flipbook (fire, an explosion, the firework) as an image sequence of the cached
  pictures whose offset is keyed, a scroll (a sea, a sky, a waterfall) as a Mapping node whose location is keyed,
  both repeated for ever when the game loops them. Play the timeline to see them. A normal map that plays and the
  second and third layers are not shown. **`--fbx` holds none of it**: the format's exporter writes no animation
  of a material, so a flipbook goes as the one picture its material holds.
- With `--harbor`, `<scene> stand-ins`, hidden: what each zone's scene draws of its neighbours, cut away with the
  areas the mod uses in the merged harbor ([seamless-harbor.md](seamless-harbor.md)). A placed object goes when the
  middle of its vertices is outside its zone; baked geometry (at the origin) loses its faces outside. B is lowered by
  0.14, as in the merge. A's tech scene is not cut.

## Characters (`.ghg`)

`import chars/creatures/lego_horse/lego_horse_nxg.ghg [--lod N]` opens a character with its skeleton (format in
[nu20.md](nu20.md#hgol-the-skeleton-of-a-character)):

- An armature `<name> skeleton`: one bone per joint, with the game's names and rest matrices (a bone's axes are the
  joint's, its length is only for display). Empties for the locators (`Hat_Locator`, `RightHand_Locator`...).
- A child collection per layer (`lego_horse:TT0_Horse`), an object per draw of each part, named after the part. A
  skinned object has a vertex group per joint; a rigid one is moved to its joint and weighted to it alone. All follow
  the armature through an Armature modifier: pose a bone and the model moves.
- The breakup and blow-up layers (the loose pieces of a character that falls apart) are hidden.
- `--lod` picks the level of detail: 0 the most detailed (the horse has 3, a face up to 6).

`super_minifig` holds every variant of a minifigure at once (peg leg, skeleton limbs, eight hairs) with a placeholder
texture: hide what you do not want. Checked in Blender only (rest pose, bones inside the model, a pose per bone), not
against the game. The 13 older files with a version 5 skeleton (`willturner`, `zombiepirate`, `pirateaccess`, `ufo`,
three faces...) are read too: their layers hold the parts ([nu20.md](nu20.md#older-versions)); twelve come out with
their meshes, and `dummychar` has none to show. Not yet: writing a character back.

### A character as the game shows it (`.cd`)

```sh
blender -b --python tools/blender_editor.py -- import chars/minifigs/jacksparrow/jacksparrow_captain.cd --blend jack.blend
```

Give the character's definition instead of a model (`python -B tools/dat.py ls "jacksparrow.*\.cd"` lists them;
`python -B tools/chardef.py <.cd>` prints one). The importer then does what the game does with it:

- opens the model the definition names (`super_minifig` for every minifig);
- shows the layers of `Default Layers` and hides the others, and in a layer the definition names a part for (one of
  the eight hairs, a peg leg, a claw) keeps that part only;
- gives each material the texture the definition sets for its slot (`.tex` files, which are DDS);
- hangs the attachments on their locator's bone: the face (a character of its own) on `Head_Locator`, a hat (a
  scene) on `Hat_Locator`. They follow the head in an animation.

The collection is named after the definition; its `nu20` property lists the character's animation packs
(`anim_sets`), also printed at import. Characters get a material lit by Blender's lights (the scenery keeps its baked
light). Checked by eye on Jack Sparrow, Barbossa, Elizabeth, Blackbeard, Davy Jones and the horse
(`captures/blender_characters_five.png`, `blender_characters_lit.png`), not side by side with the game. Not done:
the 8 definitions in an older layout (`super_minifig.cd` itself, the builder's), tint colours, an attachment's own
offset, what a character holds (weapons come from the game's code, not from the definition).

### To another tool (`--fbx`)

```sh
blender -b --python tools/blender_editor.py -- import chars/minifigs/jacksparrow/jacksparrow_captain.cd \
    --anims chars/minifigs/jacksparrow/jacksparrow_captain_default.pac --clip "^(Run|WALK|IDLE1)_DEF" \
    --blend jack.blend --fbx jack.fbx [--fbx-scale 100]
```

A character's material counts its vertex colour twice, as the game does: its shader multiplies the vertex colour by
`COLOR_FACTOR`, which the exe sets to `2.0`, or to `1.0` for a material with baked light (`0x47d8c1`). The shader
multiplies texture, material colour and vertex colour as display values and lights the result afterwards, so the lit
material converts each of them to linear light before Blender multiplies them (see "Checked against the game").

Gold, chrome and the other materials with a cube map of their own get the game's reflection in that lit material
(the rule and the numbers: [nu20.md](nu20.md#the-cube-map-reflection)). The cube map is unrolled once into the picture
an Environment Texture node reads (`extracted/blender/<scene>/<number>_reflection.png`), looked up along Blender's
reflected view, and reflectivity x specular map x cube map x strength is added to the colour as display values
before it goes to Base Color, with the game's Fresnel factor for the materials that have one. Read in the game's
shader and exe: the sum, its four factors, the Fresnel formula. Approximations:

- the reflected view comes off the mesh's own normal. The game uses the normal map (the importer reads none) and
  turns the result by a rotation of the level, taken as none here: the engraving of the medallion shows through its
  specular map only, and the sky of the cube map may face another way than in the game;
- the picture is the cube map's largest level, never blurred, and its alpha is dropped: the 36 materials whose alpha
  stretches the cube map to five times its range (`HDRALPHA_ENVMAP`) reflect too little;
- the colour x light comes out of a Principled BSDF under Blender's sun and sky, not the game's lights, and the
  game's own highlight (specular colour x specular light) is the BSDF's, as before;
- not done: the scene's cube map that plain plastic reflects (nothing of it here, so plastic
  renders as before), the materials that refract (water, glass), the rim light, and scenery drawn with its baked
  light, where a gold brick stays as dark as its colour texture. The FBX does not carry the reflection either: its
  material is the colour texture alone.

`--fbx` writes what was imported as one FBX: the meshes shown, one skeleton, every action as a take, the textures
inside the file. The scale is the game's (a minifig is 0.4 unit tall). The format cannot hold all the .blend does, so
the export changes three things (after the .blend is saved, which keeps the full version):

- an attachment becomes a mesh of the main skeleton bound to the bone it hangs from (the face to `Head`, a hat to
  `Hat`): Blender's own FBX importer fails on a skeleton hung on a bone;
- a texture is wired straight into the material's colour, a cut-out (stubble) into its alpha. Scenery, which Blender
  shows as its own light, gets a lit material for that;
- the colour of a brick is in its vertices (times the material's colour), not in a texture: the texture of a LEGO
  piece is a mask of studs or of its underside. A mesh of a few colours gets one material per colour, shared by the
  whole file: `colour <rrggbb>`, or `<material> x <rrggbb>` with a copy of its mask texture in that colour (textures
  up to 256 x 256; a larger one is a real texture and is kept as it is). Colours are multiplied as the game does,
  as display values. The vertex colours themselves stay in the mesh, as colour layers;
- an overlay keeps its opacity: a plain one (a shadow laid on the ground) in its material, a textured one (foam,
  clouds) in the alpha of a copy of its texture (`<texture> alpha N.png`, N sixteenths). On a mesh without baked
  light (an icon, a prop) the vertex alpha counts twice, like its colour: `0x80` is opaque. What the file itself
  keeps fainter stays fainter: the character icons of `stuff/icons` are at half opacity, the pictures of the
  credits fade towards their edges. The texture at full opacity is in `extracted/textures/`. A texture added to what is behind (caustics, a glow) gets its
  brightness as alpha: close to the game on a dark ground, not the same blend.

A draw without positions (the sea of the "tech" scene of seven levels, shaped as the game runs) is left out.

The expressions of a face are shape keys (`shape 00` to `shape 19`: closed eyes, looks, brows, mouths), kept in the
FBX as blend shapes. They are the blend shapes of the model (`nu20.morph_targets`). With `--anims`, each action also holds the face of its
clip (`tools/cbs.py`, docs/an3.md): curves of the armature's `shape NN` properties, which drive the shape keys, so one
action plays body and face together. In the FBX each take has its blend shape curves.

A minifig's hands have four shape keys each (`shape 00` to `shape 03`, stored as one offset per vertex: a looser
clip, closed, flat, wide open), driven by the armature's `left hand NN` and `right hand NN` properties. With
`--anims` an action holds the curves of the blend shape file its clip plays with: the one an action of the pack's
animation set pairs with the clip, otherwise the file of its name ([an3.md](an3.md#which-file-goes-with-a-clip)).
Each object of the file moves one layer of the model, in the order of the layers: the left hand then the right
hand of a minifig, the face then the right hand of Davy Jones, the hands and feet of a monkey, the eyes of an
animal ([an3.md](an3.md#which-mesh-an-object-moves): inferred from the files, not read in the game's code). Seen
on Jack Sparrow walking with his sword drawn, in Blender and in the FBX read back (`captures/206_hands.jpg`): the
left hand closes and opens, the right hand keeps the clip shape that holds the hilt. Davy Jones blinks. Not
compared with the game.

Checked by reading the FBX back in an empty Blender scene and rendering it: characters with their skeleton, actions,
textures and the 20 shape keys of the face; props, hats, a minikit and a builder model of the older versions; the
harbor (1,531 meshes, 46 MB). Not tried in another program. A skeleton read back from FBX shows very long bones: the
format does not keep their length.

### The whole game (`extract_fbx.py`, `extract_all.py`)

```sh
python -B tools/extract_fbx.py plan                       # what would be written
python -B tools/extract_fbx.py run [--only <regex>] [--kind characters,animations,models,scenes,cutscenes] [--jobs 6]
python -B tools/extract_all.py [files] [textures] [packs] [readme]
```

`extract_fbx.py` runs one Blender per file, several at once, and writes under `extracted/fbx/`: `characters/` (one
per definition, dressed, with the clips of its own packs), `animations/` (one per pack shared by several characters,
on one of them: the bones have the same names on every character of that skeleton, so the takes play on the
others; the minifigs and the small characters each have a `Common_Shared` pack, 114 and 87 joints, and a
definition means the one of its own family, `chars/<family>/sharedanims/`), `models/` (character files no
definition uses), `scenes/` (levels, props, hats, hair) and `cutscenes/` (one per take: actors, props and cameras
as one animation). A file already there is kept; `report.tsv` lists each file with its result and the reason of a
failure.

`extract_all.py` lays out the rest in `extracted/`: `game/` (every archive file under its path), `textures/` (the
`.tex` files and the textures inside every scene and character, as PNG), `packs/` (the clips, sounds and scripts of
each `.pac`; a clip also inflated) and a `README.md` of what each folder holds. Nothing of `extracted/` is committed.
The sounds are laid out by `extract_audio.py` ([audio.md](audio.md)), the tables of the animation sets by
`animset.py`, those of the cutscenes by `cu2.py` ([cutscenes.md](cutscenes.md)), those of the particle effects by
`ptl.py` ([particles.md](particles.md)) and those of the levels by `level_tables.py` ([level-files.md](level-files.md)).

`python -B tools/review_fbx.py [--only <regex>] [--jobs 6]` opens every FBX again in an empty Blender scene, renders
it and lays the pictures out as contact sheets in `extracted/fbx/review/`, with `review.tsv` (meshes, materials,
textures missing, result). In a level it hides the few objects far larger than the rest (sky domes, the sea) so the
level itself fills the picture. `--only` renders the files it matches again, changed or not, and nothing else:
the sheets and `review.tsv` are still written for every file, from the pictures already there. What the sheets show and is the game's own data, not a fault of the export:

- 149 files are `empty`: scenes and characters without a single draw (the camera rails `_cam`, `_terr`, a few
  stubs and skeleton-only dummies; listed in [nu20.md](nu20.md#scenes-without-geometry)). The animation curves 14
  of them carry move no object: unused copies. The three effects made of glow sprites alone (a firework, an
  explosion, a lamp beam) are quads since the sprites are imported (149 is 152 less these three, not a new run);
- 24 cutscenes are `empty` too: takes without an actor, 22 of them never played, whose props are the marks of a
  synchronisation leader (`Synch_Line`, `Synch_Bar`, `Synch_Dot`) and come out without a mesh;
- about 25 definitions are stubs without textures or layers (`bailiff`, `barmaid`, `skeleton_setup`...): the
  bare minifig with its yellow head and placeholder torso;
- a hat or a hair piece exported alone is white: its colour comes from the definition that wears it.
### Animations (`--anims`)

```sh
blender -b --python tools/blender_editor.py -- import chars/creatures/lego_horse/lego_horse_nxg.ghg \
    --anims chars/creatures/lego_horse/lego_horse.pac --blend horse.blend
blender -b --python tools/blender_editor.py -- import chars/minifigs/super_characters/super_minifig/super_minifig_nxg.ghg \
    --anims chars/minifigs/jacksparrow/jacksparrow_captain_default.pac --clip "^(Run|WALK)_DEF" --blend jack.blend
```

`--anims` takes the archive path of a `.pac` and turns its clips into actions on the armature, named after the clip
(`run_DEF`, `Swordcombo1_DEF`); `--clip` keeps those matching a regular expression (a minifig pack has dozens, each
takes a few seconds). One key per frame of the game, 30 a second, on the location, rotation and scale of every bone
the clip drives; each action has a fake user, so it stays in the file. Pick one in the Action editor to play it. A
minifig's clips are spread over its own pack and the shared ones (`chars/minifigs/sharedanims/`), all for the 114
joints of `super_minifig`. Format in [an3.md](an3.md). Checked by eye (a gallop, a run, a sword swing), not against
the game; writing an edited action back is not done.

### Cutscenes (`.cu2`)

    blender -b --python tools/blender_editor.py -- import \
        cut/1-theblackpearl/1-1portroyal/1-1portroyal_introa3_pc.cu2 --blend a3.blend \
        [--cast "Elizabeth|James"] [--no-set] [--render shot.png --view frame:250] [--fbx a3.fbx]

A cutscene plays in Blender, one frame of the game per frame (30 a second, from frame 0):

- **the set**: the level its list names (`cu2.scripts()`), a scene like any other. `--no-set` leaves it out, except
  its objects that the take moves as props (1,845 props of 95 takes are objects of their set);
- **each actor** from its definition, under the name `<cutscene>:actor NNN <name>`: one action holds its body clip
  (every bone whole: a cutscene clip does not lean on the rest pose) and its root clip on the armature object;
- **each prop**: the objects of that name in the scene the game takes it from, under an empty the clip moves from
  the place of the prop's entry. The scenes are searched in the game's order
  ([cutscenes.md](cutscenes.md#where-a-props-model-comes-from), `cu2.prop_sources()`): the set and its level's
  common scene (the chairs of the palace, in its `tech` scene), the builder scenes (`levels/builder/`: a sword, a
  rifle, a chest) and `stuff/things` (the hearts and coins of the HUD), which the game always has loaded, then the
  prop scenes of the take's list. Each scene that gives a prop is imported;
- **the cameras**, one object each, with the focal length of the file and the width of film the game shows for
  it (the film's width, or its height times the picture's proportions: [cutscenes.md](cutscenes.md#cameras-and-cuts)),
  moved and zoomed by their clips, and **a timeline marker per cut** bound to its camera: Blender changes
  camera at such a marker, in the viewport and in a render of the animation;
- **the blur of the background**: each camera gets the depth of field of the file, its f-stop and the distance of
  the focus point of its cuts, keyed when they change. A camera without a focus point has none, as in the game.
  The amount of blur is Blender's for these numbers, not compared with the game's.

An actor or a prop has a scale of zero at the frames where it is not drawn: outside the span of its clip, when
its clip says "not shown" (the animators hide a character between its shots), or when the prop's own step list
turns it off ([cutscenes.md](cutscenes.md#cameras-and-cuts)). `--view frame:N` renders frame N through
the camera of its cut. The collection's `nu20` property lists what was not placed (`not_placed`). `--fbx` writes one
animation the length of the take, with the cameras; the cuts are not in the file (the format has no place for
them: `cameras.tsv` of `cu2.py table` has them). `extract_fbx.py` writes every cutscene without its set.

- **the faces and the hands**: a face is an actor of its own in the file, without a body. It goes to the body whose
  definition wears a face of that name, and the faces no definition names (`face_Male` for a soldier) to the
  minifigs left, in the order of the list. The grips of the hands are in the body's own entry (its first object
  the left hand, as in a pack). Both are curves of
  the armature's `shape NN` and `<side> hand NN` properties, as with `--anims`.

Over the 228 cutscenes: 3,002 of the 3,029 bodies have a definition of their name (the 27 others are leftovers,
`KingGeorge_OLD`, `TheEmpress_TEMP`, a bare `horse`: the game's own table of character names, `chars/hgopathnames.txt`, has none of them, so the
game does not draw them either). Of the 7,455 props of the takes the game plays, 4,455 come from a scene of
their list, 1,845 from the set, 132 from the level's common scene, 516 from a builder scene and 9 from
`stuff/things`; 498 have no model in any scene the game searches, so it draws nothing for them and they are left
out (`not_placed`): 391 names no scene of the game has (the sync marks of the animators, `_OLD` and `_TEMP`
objects, water and splashes), 60 objects of a prop scene the take's list does not name (oars in a take whose list
has no boat), 47 objects of another level. `python tools/cu2.py props` lists them by take and name, and
`cast.tsv` has the source of every prop. All 228 exported to FBX before the props were placed from their entry;
checked again on two takes since.

The layers a root clip turns on are applied: Jack without his hat in the smithy, a ship without its rigging
(`captures/blender_cutscene_midtro1_jack.jpg`). A layer that changes during the take is keyed on its objects
(`hide_viewport`, `hide_render`), which an FBX file does not carry. The cameras take the clip planes of the list.

Not drawn: the fades of the list and its motion blur. They are kept on the cutscene's collection
(`collection["nu20"]`: `fades`, one entry per fade with `first`, `last`, `way` (`in` or `out`), `colour` and `iris`;
`camera_blur_exposure`, `character_blur_exposure`), and an FBX file carries neither them nor, depending on the
program that reads it, the depth of field. Checked by eye on `1-1portroyal_introa3`
(Elizabeth faints on the battlement,
`captures/blender_cutscene_a3_*.png`), the opening (`blender_cutscene_a1a_sheet.jpg`) and the smithy
(`blender_cutscene_midtro1_sheet.jpg`): poses, placements, hats, expressions, open and closed hands and framings
are plausible; not yet laid over a capture of the game. Those captures predate the placement of the props from
their entry: until then every prop with a clip lay near the level's origin, out of the picture. Since:
the medallion in Elizabeth's hand (`blender_cutscene_medallion.png`) and the HUD of `3-5maelstrom_outroa2`
(`blender_cutscene_hud_hearts.png`). The medallion was dark grey in that picture; it is gold since its cube map is read
(`captures/234_medallion.jpg`).

## Checked against the game

`captures/blender_pier_side.jpg`: the game on Hub_A's pier (left) and Blender from the same camera (right; camera read
in game with `tools/re/live.py`). The planks, posts, ropes, map board frame, flags, mansion and hill match in place and
colour. Not in the scene files, so not in Blender: the characters, the ship, the map's picture (a dynamic texture),
the sky's colour (drawn by the game's sky shader). `captures/blender_harbor_top.jpg`: the three zones from above.

Measured in the game in original mode, with the scene stopped and the free camera (`seam cam`):

- **Field of view**: 42.92 degrees top to bottom in a 1280 x 692 window (72.05 across), found by turning the camera
  12 degrees and reading how far the character moved. `--view x,y,z:x,y,z:42.92` gives the game's framing:
  `captures/195_pier.jpg` (game, Blender, both laid over each other) has every plank and post in place. The baked
  view keeps the mean colour of the wood and stone within a third of the game's; it is flatter, without the
  game's normal maps, shadows and sun highlights.
- **A character at rest** (`captures/195_jack_rest.jpg`, Jack Sparrow with "portrait pose on"): body, hat, hair and
  prints fall on the game's. The hands differ, since that game pose drops the rotation of the rigid parts, and the
  face of the rest pose has its eyes shut: a face is only right inside a clip.
- **A character in a clip** (`captures/195_jack_idle.jpg`, `195_jack_face.jpg`): among every frame of his idle clips,
  frame 2 of `IDLE1_DEF` covers the game's silhouette at 95 % (the rest is the sword, which the game's code puts in
  his hand). Pose, hands, expression, eyes and beard match. The lines of the face were grey before the colours were
  multiplied as display values, and are black as in the game since.
- **Not settled**: the run. The nearest frames of `Run_DEF` and `WALK_DEF` cover 80 to 83 % of a running Jack, about
  the same for both, which suggests the game mixes two clips at that speed; which ones is not read yet. The lit view
  is duller than the game, whose plastic shines under its own sun: light, not colours. `cut_bigchest` was not
  compared with the game either (see below).

- **A cutscene** (`captures/224_cutscene.jpg`, two shots of `1-1portroyal_introa1a`): set, actors, animals and
  faces are the game's, once the cameras fit the film's height ([cutscenes.md](cutscenes.md#cameras-and-cuts)).
  Missing in that picture: the medallion, placed and gold since (`captures/234_medallion.jpg`: the game, Blender at
  frame 30, and the prop alone before and after its cube map was read; the reflections of the clouds differ, see
  the approximations under "To another tool"). Colours under a flat white light are the textures'
  own (the gold gown is a dull gold, `lego_gold`); the game's light is what makes it bright yellow. The game does
  not stop a cutscene with the scene ("still on"), so the frames were matched by eye, not by number.

- **Three more characters** (`captures/194_characters.jpg`, Port Royal's courtyard in original mode above, Blender
  below with the game's camera): Barbossa, a generic pirate (`lego_pirate1`) and the zombie pirate have the game's
  prints, faces, hats and colours of skin, brows and beard; Will Turner's hair is brown as in the game. No blue brow,
  grey face or white hat is left. Blender stays duller (the zombie's hat is brown where the game's sun makes it
  orange). A face must be read inside a clip: in the rest pose every mouth and brow of the face is drawn at once.
- **A model and its FBX**: Barbossa and the zombie pirate render alike from the import and from their FBX read back
  into an empty Blender; so does the prop `cut_bigchest` (`captures/196_chest_blend_fbx.jpg`, 5 levels of 255 apart
  at most). The chest's colour in the game was not compared: every cutscene that shows it is at night or under water.

`--render` on a character or a prop lights it (a sun and a sky); scenery keeps its baked light.

## Logic overlays (`--logic`)

For every hub zone imported, a collection `hub_<zone> logic` with one child per overlay, each can be hidden:

| Overlay | Read from | Drawn as |
|---|---|---|
| `collision` | `tech/hub_<zone>_tech_terr.dno` (`seamless_patch.meshes`) | one see-through object per mesh, a colour per surface type (the u8 per face; 7 types in A: 0 to 6) |
| `rails` | `tech/hub_<zone>_tech_cam_nxg.gsc` (`HGXT` splines) | tubes, named after the spline |
| `gizmos` | `tech/hub_<zone>_tech.giz` | a named empty per instance (with its template), per door its arrival point, trigger and the line between, and the templates of the placed sections |
| `dyno` | `tech/hub_<zone>_tech.dno` (`tools/dno.py`) | every shape that is not a mesh, at its place and size: boxes, hulls, cylinders, capsules, spheres, and the ropes as tubes (planks, gates, rafts, winches: what moves or breaks). Grey: its object never moves; orange: left to the physics; blue: moved by the game. A thin yellow tube per joint, between its two objects |
| `ai` | `hub_<zone>_ai_graph.led`, `hub_<zone>_ai.led` (`tools/led.py`) | the walking graph's convex nodes as faces; locators, areas (boxes), wander paths, links, creatures |

Empties do not render: each carries a small solid marker. With `--harbor`, the overlays are the files the merged
harbor reads (`seamless_patch.build_files`): A's camera, gizmo and AI files then hold B's and C's too, every ground is
cut to its zone and B's is lowered; B's and C's own logic collections hold only their ground and dyno objects.
`--overlay collision,rails` (one per `--render`, `-` for none) chooses what each render shows; `top:x,z,width` frames
a top view on a point.

**`*_tech.dno`**: the format is in [level-files.md](level-files.md#dno).

What the overlays show of the harbor's known defects:

- `captures/blender_logic_bridge.jpg`: B's drawbridge over the crocodile pond. The dyno markers stand 0.14 above the
  planks, which `--harbor` lowers with B: the collision of B's dyno objects is not lowered (#147).
- `captures/blender_logic_cgate.jpg` (`top:3.4,-2.5,14`, collision): C's ground ends at x 3.4 north of the gate,
  A's takes over west of it.
- `captures/blender_logic_top_coll.jpg`: every ground of the merged harbor by surface type; the stand-ins are in the
  hidden `stand-ins` collections.
- `captures/blender_logic_pier.jpg`: rails, gizmos, walking graph and locators over A's pier.

## Export: a new model in a scene of the game

```sh
blender -b --python tools/blender_editor.py -- export my.blend \
    --object Crate=levels/hub/hub_a/hub_a_nxg.gsc \
    --object Crate=levels/hub/hub_a/freeplay/hub_a_freeplay_nxg.gsc \
    --ground Crate.ground=levels/hub/hub_a/tech/hub_a_tech_terr.dno --out build/props
python tools/props.py build/props/PATCH.DAT build/props [<base PATCH.DAT>]
```

Each `--object` adds a Blender mesh object to a scene of the game, written under its archive path in `--out` (the
day and the night harbor are two scenes: name both). Each `--ground` adds the faces of an object to a ground
collision (`<path>.json` in `--out`: faces in game space with their outward normal; faces turned down are left out).
A plain box with the model's transform makes a good collision object, hidden from render (`Crate.ground`): the
model's bevels are not worth the faces. `tools/props.py` then builds a PATCH.DAT with them: scenes replaced, faces
added (`tools/terr.py`, `add_faces`) to the ground as the base PATCH.DAT has it (in the merged harbor, A's ground is
already cut), or as the game has it. Both harbors share A's ground. Blender's Python has no PIL: the PATCH.DAT is
built by the system Python.

The object is added to the draw it stands on (`ground_draw`: the opaque draw with the highest triangle under its
origin), with `nu20.extend_draw`: it gets that draw's material and texture, its UVs map onto that texture, and each of
its vertices takes the baked colour and light of the nearest vertex of the draw, so it is lit like what it stands on.
Positions, normals and tangents are its own, in the draw's space (through the draw's placement). The draw's box and
`BNDS` entry grow to hold it; no other draw moves. Blender's triangle order is kept: checked in game, the other one
shows the inside of a box.

Checked: a crate of 0.16 on Hub_A's pier, before (`captures/blender_crate_before.jpg`), after by day
(`blender_crate_after.jpg`, `blender_crate_close.jpg`) and by night (`blender_crate_night.jpg`), and its Blender
render (`import` of the exported scene). The player still walks on the pier.

**Ground**: the new faces go into the leaf of the nearest face of the ground, as triangles, with the attributes of the
nearest faces turned the same way (the top of a box on the pier takes the pier's surface type, so its footsteps);
the format and what is not decoded are in [seamless-harbor.md](seamless-harbor.md#walking-between-the-zones) ("Ground
collision format"). Checked in game with the crate, 0.4 x 0.12 x 0.4: the player stands on it by day and by night
(`captures/blender_ground_on.jpg`, `blender_ground_night.jpg`), jumps on it from the pier, walks off it, is stopped by
its sides (`blender_ground_side.jpg`), and Will follows (`blender_ground_follow.jpg`).

Not yet: a texture or material of its own (a draw's are used).

**What did not work**, kept for whoever tries again:

- A scene of its own, written from the torch compass icon (`levels/compassicons/icon_torch_nxg.gsc`, two draws, one
  shared buffer set) and added as a scene resource of `hub_a_tech.led`: the game loads it (`seam file` in
  `remaster.log`) and draws nothing, even 30 times bigger. Its draws are specials (past the `0x87`, see
  [nu20.md](nu20.md)), drawn only on request; moved into its material block, still nothing.
- **The merged harbor takes no tenth scene.** Its `hub_a_tech.led` lists nine (A_TECH, B, B_TECH, B_TERR, C, C_TECH,
  C_TERR, A_TERR, A_CAM). A tenth before A_TERR, even the torch icon unchanged, loads but A's ground is gone: the
  player falls through the pier at (-10.3, -4.3). After A_TERR the game crashes on load (`seam crash at 7f80d7`).
  The game's original three-scene `hub_a_tech.led` with a fourth works. The size of that list in the exe is not
  found yet: adding to a scene already loaded avoids it.

## Export: an imported scene, edited

```sh
blender -b --python tools/blender_editor.py -- import levels/hub/hub_a/hub_a_nxg.gsc \
    levels/hub/hub_a/freeplay/hub_a_freeplay_nxg.gsc --blend harbor.blend
# edit harbor.blend: move objects, add meshes with a material of the scene
blender -b --python tools/blender_editor.py -- export harbor.blend \
    --scene levels/hub/hub_a/hub_a_nxg.gsc --scene levels/hub/hub_a/freeplay/hub_a_freeplay_nxg.gsc --out build/props
python tools/props.py build/props/PATCH.DAT build/props [<base PATCH.DAT>]
```

`--scene` writes back a scene imported in the .blend (its collection keeps the archive path) with what changed in
Blender, starting from the game's bytes:

- **Unchanged**: the game's bytes, byte for byte (checked on the day and the night harbor, 46.8 and 46.9 MB). Each
  imported object keeps its matrix as Blender stored it at import (`nu20_basis`; Blender keeps location, rotation and
  scale, not the file's floats), and only an object that moved from it is written.
- **Moved**: its `DISP` matrix (`nu20.set_matrix`), the `BNDS` item of each placement that uses it (the world box,
  `nu20.set_bnds`) and, for a draw past the `0x87`, its special (found by its copy of the old matrix; not for an
  identity matrix, which many share). A matrix shared by several objects moves them all.
- **New mesh object**: added with `export_into`. A material of the scene (each imported material keeps its index,
  `nu20_index`) sends it to the nearest draw with that material; it is lit like the draw it stands on (the baked colour
  and light of its nearest vertex), not like the draw it joins. Without one, it joins the draw it stands on, as above.

Checked in game on Hub_A's pier: a hut (walls of `millWall` bricks, a roof of the pier's planks) and the map board's
frame raised by 0.6 (its posts' ropes, two specials, with it), before (`captures/blender_scene_before.jpg`), after by
day (`blender_scene_after.jpg`, `blender_scene_moved.jpg`) and by night (`blender_scene_night.jpg`). The map picture
inside the frame stays: it is not part of this scene. A first try with the sea wall's rocks (`seaWallRocks`) came out
almost black: that draw is under the water and its baked light is dark, hence the light of the ground.

Not yet: deleting an object, a new draw with a material or texture of its own (an object always joins a draw).

## A level of its own

A room made only in Blender, as a new level of the harbor that a door of Hub_A leads to (and back), by day and by
night. Checked in game:
`captures/blender_level_room.jpg` (the room, lit), `blender_level_corner.jpg` and `blender_level_front.jpg` (the
camera following, the walls holding), `blender_level_enter.jpg` (coming in from Hub_A), `blender_level_back.jpg`
(back on Hub_A's pier); by night `blender_level_night_room.jpg` (come in from Hub_A_Freeplay, by a door on a
side wall) and `blender_level_night_back.jpg` (back on the night harbor's pier).

### 1. Make the room in Blender

Blender's axes (z up) become the game's through `GAME_AXES` (game x = Blender x, game y = Blender z, game z = -Blender
y). One unit is a metre, a minifigure about 0.4 high. The room tested was 4 by 4 with walls 1.2 high.

- **Rendered meshes**: every visible mesh object (not ending in `.ground`) is drawn. One part per material; a material
  with an image texture keeps it (256 × 256, DXT1), otherwise its base colour, any number of them (up to 65,535
  vertices per material). The light is baked into the vertices from the
  first sun of the .blend: 0.5 + 0.5 × the sun's light on the face, times its colour.
- **Ground**: one or more mesh objects named `<anything>.ground`, the faces the player stands on and is stopped by.
  The faces must face the walkable side (normal up for a floor, into the room for a wall). Leave out the side the
  camera looks from if the player should not hit it; a box with no ceiling is enough. Every face counts, at any size.
- **Camera**: curves named `sock_a_NN`, `sock_b_NN` (two lines on either side of the player's area) and `sock_cam_NN`
  (the camera's rail), NN being `01` or `02` (the template's `sock_start` blocks, in `<name>.txt`). For a room seen
  from one side: A and B along the walls at either side, the cam rail out in front, above the floor.
- **Door**: an empty `Door`, where the trigger is (on the door, a little in front of the wall), and an empty
  `Door.arrive`, where a player coming in stands (inside, 0.5 to 1 m from the trigger). The door faces from
  `Door.arrive` to `Door`: a player leaves walking that way, on any wall.

### 2. Export

```sh
blender -b --python tools/blender_editor.py -- level room.blend --name Hub_R \
    --entrance=-5.0,0.061,-3.6,-6.0,0.061,-3.6 --out build/level
python tools/props.py build/level/PATCH.DAT build/level [<base PATCH.DAT>]
```

`--name`: the level, with as many letters as `Hub_D` (5), its template. `--entrance`: the door of the harbor that leads
to it, trigger x,y,z and where the player stands coming back, game coordinates (`tools/game.py state` gives the
player's). The door faces from the second point to the first. The example's is on the pier east of the start, opened
walking east. `tools/props.py` appends the level's row to `levels.txt`, adds it to the HUB area of `areas.txt` and the
entrance door to the harbor's `.giz` by day (`hub_a_tech.giz`) and by night (`hub_a_nite.giz`), all in the PATCH.DAT.

### 3. Check in game

`tools/game.py goto Hub_R` loads it directly (the player comes in at the door of the template's nearest to (0,0,0)
when it has none of the name: check the ground holds there), or walk into the door on Hub_A's pier. By night:
`game.py var CurrentDayNight 1`, then `goto Hub_A_Freeplay` (from a loaded save too), and the same door.

### What each file is

`tools/level.py` writes them (its docstring has the details):

| File | From |
| --- | --- |
| `<name>_nxg.gsc` | written from nothing by `nu20.new_scene`: one draw, material (a clone of Hub_D's material 7) and texture per Blender material; Hub_D's header and shader cache, the empty chunks of a small scene (`icon_torch`) |
| `<name>_terr.dno` | written from nothing by `terr.build`: triangles, a new tree, each triangle's 12-bit value from its shape |
| `<name>_cam_nxg.gsc` | Hub_D's camera file with the .blend's rails |
| `<name>_lighting.led` | Hub_A's (by day): with Hub_D's candle-lit one the room is nearly black |
| `tech/<name>_tech.giz` | a Door section only: the room's door to Hub_A and the one to Hub_A_Freeplay, at the same place, from Hub_D's |
| `tech/<name>_tech.git` | the level logic: by day the door to Hub_A on and the other off, by night the other way |
| `.led`, `_terr_nxg.gsc`, `.txt`, `.dno`, AI | Hub_D's, renamed in place (same length) |

### What the game needs, found on the way

- **A level must be in an area of `areas.txt`.** One only appended to `levels.txt` loads, draws and runs, but the game
  makes no character in it (`state` says `player=-1`). Added to the HUB area (`hub_area`, `no_completion_points`), the
  players appear: Hub_D copied whole as a new level then works.
- **Doors are linked by name.** Leaving by a door with a target, the player comes in on the path of the door of the
  same name in the target level: `BSTART_Day` in Hub_A and Hub_B, `DoorToCustard_Day` in Hub_B and Hub_D. With the
  room's door named `Door`, the player landed on Hub_A's door named `door` (names are compared without case).
  A door record (format in [seamless-harbor.md](seamless-harbor.md#walking-between-the-zones)): its trigger is in its own level; its path
  (the walk of a player coming in) starts off the trigger (0.7 m for `BSTART_Day`, or he leaves again); its
  "arrive" point is where a player leaving walks to, beyond the trigger.
- **The face value of a ground decides whether it holds.** The 12-bit value of each face is not a material flag: it
  follows the shape (see `tools/terr.py`). A ground built with the template's values let the player fall through
  everything; with the value its shape gives, it holds.
- **Day and night are two doors.** The harbor by night is another level (`Hub_A_Freeplay`, with its own `.giz`,
  `hub_a_nite.giz` in the mod). Hub_D has a door to each harbor, and its level logic turns on the one of the time of
  day, on the message `CurrentDayNight` (0 by day, 1 by night; set by the clock rooms). The room does the same.
- **A door faces a way.** Its heading turns the trigger; the player passes it walking the way it faces. With the
  template's heading, the room's door on a side wall never opened. The target's field is 16 bytes: copied from a
  target of another length, the door broke the night harbor, which closed the game on loading. Both in
  [seamless-harbor.md](seamless-harbor.md#walking-between-the-zones).
- **A scene written from nothing must count like the game.** Every count copied from another scene broke the level, and
  most only later: the game loaded the room, then crashed on the next level (its heap) or never left it. A reference
  is the object's id plus one; a material holds its colour texture twice; a texture has a running number and a name in
  `META`; the list before `BNDS` has an entry per item. Rewriting `icon_torch` from its own geometry gives the game's
  `MESH` bytes. Details in [nu20.md](nu20.md#writing-a-scene-from-nothing).
- **The light is the level's `_lighting.led`**, not only the baked vertex light: 255 or 200 in the vertices changed
  little under Hub_D's.

### Not yet

- A level not in the HUB area. Hub_D's `.dno` and name table still name its three moving objects, absent from the room
  (harmless in the tests).
- The two u16 of a ground face (copied from a face turned the same way, which holds).
