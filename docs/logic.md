# The gizmo logic of the levels (`.git`, `_flow.led`)

A level wires its gizmos with a graph of boxes: a box waits for outputs of other boxes, then drives its gizmos or
runs actions. The graph is drawn in the studio's editor and saved in one of two forms, which hold the same things:

| Form | Files | With boxes | Boxes |
| --- | --- | --- | --- |
| `.git`, text | 99 | 98 | 13,435 |
| `GizFlow` objects of a `_flow.led` | 29 | 18 (19 flows) | 2,021 |

A level zone has one or the other. Ten `_flow.led` sit next to a `.git` and are empty (555 to 607 bytes, no
`GizFlow`), as is `global/gameglobal_flow.led`; one `.git` is empty too
(`4-4poncedeleon_b/tech/4-4poncedeleon_c_tech.git`, a stray copy). The game opens the text form by name
(`levels\%s\%s.git`); the other one comes with the level editor files.

`tools/logic.py` reads both and lays them out next to the level tables ([level-files.md](level-files.md)) and the
script tables ([scripts.md](scripts.md)):

    python tools/level_tables.py table extracted/levels    # first: the gizmo names are looked up in its tables
    python tools/scripts.py table extracted/levels         # second: the script ends come from script_refs.tsv
    python tools/logic.py table extracted/levels
    python tools/logic.py list                             # every logic file with its boxes by kind
    python tools/logic.py show levels/builder/builder_cannon/builder_cannon_flow.led    # one file, box by box

## The text form

```
GitOptions {
	CameraPos -1150.806396 676.488220 824.694702      the editor's view, not read by the game
}

Collapse {                             a frame of the editor's sheet: wires go through it
	BoxID -5                           frames count down from -1
	Child 12
	x -3700.000000
	y 700.000000
	Name "Furnace"
}

FlowBox {
	BoxID 12                           boxes count up from 0
	Parent -5 0                        a wire that comes in: the box it leaves, and by which output
	Child 13                           a wire that goes out: the box it enters
	Child 135
	x -3700.000000
	y 500.000000
	Name "FIX_FURNACE_1"
	Num_Gizmos 1
	Gizmo {
		Type "GizDig"
		Name "FIX_FURNACE"
		FinishedDeactive
	}
}

FlowBox {
	BoxID 259
	Parent 2 0
	Parent 26 0
	x -700.000000
	y 500.000000
	Name "Default Action 1"
	Action {
		ActivateGizmo "name=TROUGH_SP_IT" "FALSE"
		SetGizmoVisibility "name=TROUGH_SP_IT" "FALSE"
	}
}
```

A `FlowBox` holds one kind of block, never two:

| Kind | Boxes (`.git` + `.led`) | Holds |
| --- | --- | --- |
| gizmo | 6,839 + 1,242 | one or more `Gizmo` blocks (7,944 in the `.git`): `Type`, `Name`, flags |
| timer | 1,022 + 78 | a gizmo of type `GizTimer` with `Timer <seconds>`; 66 have `RandomTime` and a second number, the least time |
| condition | 1,389 + 126 | a `Condition` block: `Type`, and `MonitorInputs` in 415 |
| action | 3,159 + 328 | an `Action` block: one action per line, 6,341 lines |
| collapse | 1,026 + 247 | nothing: a named frame; 377 have wires coming in |

- **Wires.** Each wire is written at both ends: `Parent <box> <output>` in the box it enters, `Child <box>` in the
  box it leaves. All 13,245 wires of the `.git` files are written both ways, and none names a box that is not there.
  The game keeps at most 16 `Parent` and 32 `Child` lines per box.
- **Flags of a gizmo block**: `StartInvisible` (1,996 boxes), `OutputOnly` (1,299: the box only watches the gizmo),
  `FinishedInvisible` (702), `FinishedDeactive` (334), `Reverse` (180), `RevInvis` (32), `NotStoryMode` (187),
  `NotFreeplay` (179). The game also knows `NumRandomOutputs` and `RandomOutputChance`, which no file uses. Its
  reader sets the flags to `OutputOnly` alone when it meets that word, so a flag written before it is lost.
- **Condition types**, in the order of the game's table: `All` (664), `Any` (238), `None` (208), `Sum <n>` (23),
  `Loop` (366), `Exactly <n>` (16).
- **`AiAssistID <n>`** on 75 boxes (`AI Trigger Group` in a `.led`).
- **Actions** are script actions: all 49 names are in the game's action tables
  ([memory/script-actions.tsv](memory/script-actions.tsv)). Their words are quoted, `key=value` or a word alone
  (`"name=FURNACE_DOOR" "TRUE"`). By number of lines: `SetVisibility` 1,387, `SetGizmoVisibility` 1,129,
  `ActivateGizmo` 828, `SetAIMessage` 522, `SetGizmoDynamic` 468, `TurnOnFlowBox` 296, `PlayLEDAnimation` 242,
  `HitBlowup` 218, `SetLEDObjectVisible` 139, `NodeGroup` 131, `PlayObstacle` 99, `EnableSock` 98,
  `SetCompassTrailComplete` 90, `ActivateChar` 81, `StartSound` 74, `SetObstacleLooping` 58, `ActivateEffect` 51,
  `StopSound` 50, `SetGizmoFlickerOff` 40, `StopObstacle` 36, `GoThroughDoor` 29, `SetObstacleSpeed` 28,
  `ActivatePartEffect` 25, `ActivateCompassTrail` 25, `PlayLEDAnimationInstance` 24, `EdgeGroupFlags` 24,
  `ChangeTechnoTarget` 24, `PlayUVTexAnimation` 22, `ResetGizmoTimer` 21, `SetPickupVisibility` 19,
  `Joint_SetEnabled` 18, `ResetObstacle` 12, `ChangeObstTriggerType` 10, `PlayCutscene` 8, `StartSpawner` 7,
  `SetTrackBank` 7, `KrawlySpawnerToggle` 6, `GoToNewLevel` 6, `StopSpawner` 5, `GizCutSetNextClip` 5,
  `SetGizHintComplete` 3, `RespawnPlugItem` 3, `ResetPushBlock` 3, `ClearTrackBank` 3, `CompleteLevel` 2,
  `ActivateEpisodeLevelSelect` 2, `SetCompassWaypointComplete` 1, `ResetSwitch` 1,
  `PlayLEDParticleHolderAnimation` 1. Five action lines of the `.led` files have no name.

Every word of the 99 files is one the game's reader knows, case aside (its tables start at `0xe1a7bc`): nothing
is outside the grammar.

## The `.led` form

A `GizFlow` object ([level-files.md](level-files.md#led)) holds its gizmo boxes as `FlowObjectGizmo` children, and
under `Flow` the `FlowObjectCondition`, `FlowObjectAction` and `FlowObjectPassThrough` (the `Collapse` of a `.git`).
Each has a `FlowObject` with the fields every box shares:

| `.led` field | `.git` word |
| --- | --- |
| `ID`, `Name`, `XCoord`, `YCoord` | `BoxID`, `Name`, `x`, `y` |
| `ParentFlowLink`: `FixupIx` (the other box's `ID`), `OutputIx` | `Parent <box> <output>` |
| `ChildFlowLink`: `FixupIx` | `Child <box>` |
| `Start Invisible`, `End Invisible`, `End Deactivate`, `Output Only` | `StartInvisible`, `FinishedInvisible`, `FinishedDeactive`, `OutputOnly` |
| `Reverse If Inputs False`, `Invisible If Inputs False` | `Reverse`, `RevInvis` |
| `Story Mode` 0, `Freeplay` 0 | `NotStoryMode`, `NotFreeplay` |
| `Monitor Inputs`, `AI Trigger Group` | `MonitorInputs`, `AiAssistID` |
| `GizmoTarget`: `GizmoType`, `GizmoName` | a `Gizmo` block |
| `GizTimer`: `Time`, `MinTime`, `Random` (in place of a `GizmoTarget`) | `Type "GizTimer"`, `Timer`, `RandomTime` |
| `Type` 0 to 5 and `Param` of a condition | `Type All`, `Any`, `None`, `Sum <n>`, `Loop`, `Exactly <n>` |
| `ActionTarget`: `ActionDef`, `ActionParams` | a line of an `Action` block |

- The `OutputIx` of a **child** link is not kept up by the editor: it is 0 for 111 wires that leave by another
  output. The parent link of the other box says which output, as in a `.git`.
- `builder_compass_flow.led` holds two flows whose box numbers both start at 0: the tables give the flow's number in
  the `flow` column for that file.
- Not read: `CollapseState`, `CollapseTarget`, `CollapseTime`, `CollapseX`, `CollapseY`, `PrePasteID` (the
  editor's own) and the `Attributes` of boxes and links (0 or 1).

## What the game does with it

Read in `LEGOPirates.exe` ([memory/symbols.tsv](memory/symbols.tsv), `logic.*`). **Nothing here was run in the
game**: each rule says "read" (the code was followed instruction by instruction) or "inferred" (what a helper does
was taken from how it is called).

### A box and its state

Every box is one object (`0x5c` bytes) whose class says how it fires and what its outputs answer: gizmo box
(`FlowObjectGizmo`), condition (`FlowObjectCondition`), action (`FlowObjectAction`), frame
(`FlowObjectPassThrough`). The word at `+0x38` holds the flags of the file and the state (read, `0x88a741` for
the first, `0x585d90` for the second):

| Bit | Flag of the file | Bit | State |
| --- | --- | --- | --- |
| `0x1` | `StartInvisible` | `0x100` | armed: the box is tested at each update |
| `0x2` | `FinishedInvisible` | `0x400` | has fired |
| `0x4` | `FinishedDeactive` | `0x8` | waits for its children to fire (`Finished...`) |
| `0x10` | `Reverse` | `0x40` | watches its inputs (`Reverse`, `RevInvis`) |
| `0x20` | `RevInvis` | `0x200`, `0x800` | a `Loop` in its first two turns |
| `0x80` | `MonitorInputs` | | |
| `0x1000` | `OutputOnly` | | |

`NotStoryMode` and `NotFreeplay` clear the bits `0x2` and `0x1` of the word at `+0x46`.

- **At the start of a level** (read, `0x5857d0`): every box loses its state. A box with no wire coming in is
  armed; so is a `Loop` whose inputs all come from its own loop. Every gizmo of a gizmo box that is not
  `OutputOnly` is made inactive (still visible). The gizmos of a `StartInvisible` box that has a wire coming in
  are also made invisible, as are those of a box that is not for this mode (`NotStoryMode` in the story,
  `NotFreeplay` in free play).
- **At each update** (read, `0x58c8f0` then `0x585d90`): the game goes through the boxes that are armed or that
  watch their inputs. An armed box whose test passes **fires**: it is no longer armed, it is marked as fired, it
  arms every box its wires go to, and those are tested in the same pass. So a box is tested from the moment one
  of its inputs has fired, and it fires once: only a `Loop` arms a box that has fired before.
- **A gizmo box fires when every wire that comes in is true** (read, `0x8893f0`); it then makes each of its gizmos
  visible and active, unless it is `OutputOnly` or not for this mode. An action box fires on the same test and
  runs its lines in order (read, `0x57c6e0`); a frame fires on the same test and does nothing (read, `0x57d050`).
- **An output of a gizmo box is true when every gizmo of the box has it** (read, `0x889480`), asked from the gizmo
  at that moment: it is not kept. The output of an action box or of a frame is "has fired", whatever its number
  (read, `0x574e50`).

### Conditions

A condition fires when its test passes (read, `0x57c7d0`); *n* is the number after `Sum` and `Exactly`:

| Type | Fires when | With no wire coming in |
| --- | --- | --- |
| `All` | every input is true | fires |
| `Any` | at least one input is true | never |
| `None` | no input is true | fires |
| `Sum n` | at least *n* inputs are true | fires if *n* is 0 |
| `Exactly n` | exactly *n* inputs are true | fires if *n* is 0 |
| `Loop` | every input is true; for its first two turns, as many inputs as do not come from its own loop | fires |

- **Its output 0 is "has fired"** and stays true from then on. **Output 1 is the opposite**: true as long as the
  condition has not fired. Any other output is never true (read, `0x574f80`; 13 wires leave by output 1, none by
  another).
- **`MonitorInputs` makes the output follow the inputs**: the test above is run again each time the output is
  asked, so output 0 goes false again when the inputs do, and output 1 true (read, same function). The game also
  sets it by itself on every condition wired into a `Reverse` or `RevInvis` gizmo box when that box fires.
- **`Loop` starts the boxes after it again** (read, `0x585e78`, `0x57cca0`): when it fires, the gizmos of every
  gizmo box down its wires, up to the loop itself, are made inactive (`OutputOnly` boxes left alone), then its
  children are armed as for any box, so the chain fires once more as its inputs come true. The loop counts the
  wires that come back to it from its own chain (`0x57cc50`): for its first two turns it asks for that many true
  inputs fewer, then for all of them. It cannot fire twice within 1.0 of the game's clock (inferred: one second).
  Of the 366 loops, 356 have all their inputs from their own loop, 9 some and 1 none; the tables give the count
  (`Loop (1 of 2 inputs from its own loop)`).

### What a wire does to a gizmo

Turning a gizmo on is two calls of its class (read, `0x6af0f0`): **visible** (slot 8), then **active** (slot 35).
Every gizmo keeps the two as the bits `0x1` and `0x2` of its word at `+0x66`, and most outputs are false while the gizmo is
not both, unless the box that asks is `OutputOnly`.

| Flag | What the game does | Read at |
| --- | --- | --- |
| `StartInvisible` | invisible and inactive at the start of the level, until the box fires | `0x585912` |
| `FinishedInvisible` | once every box its wires go to has fired, its gizmos are made inactive then invisible | `0x57cda0`, `0x6af130` |
| `FinishedDeactive` | the same moment: inactive, still visible. With both flags, `FinishedInvisible` wins | `0x57cda0` |
| `Reverse` | once fired, the box asks its inputs at each update: while one is false its gizmos are reversed (slot 36), and put forward again when all are true | `0x57cd40`, `0x6cd100` |
| `RevInvis` | the same watch, and the gizmo is also made invisible and inactive while reversed, visible again after | `0x6cd100` |
| `OutputOnly` | the box never touches its gizmos; its outputs are asked even from a gizmo that is off | `0x8893b0`, `0x889480` |

A box with a `Finished...` flag and no wire going out never finishes. A child that is itself `Reverse` or
`RevInvis` counts as fired only once it has finished too. A type whose class has no reverse (slot 36 answers 0)
ignores `Reverse` and `RevInvis` altogether, the invisible part included.

What "visible", "active" and "reversed" do, type by type (read in the three slots of each class; "flag only"
means the class keeps the bit and its own update does the rest, which was not read; what a field of a gizmo
holds, such as "dig progress", is inferred from its use):

| Type | Visible | Active | Reversed |
| --- | --- | --- | --- |
| `GizObstacle` | shows or hides its scene object (`0x8101b0`) | on: its animation is put at its start and the obstacle plays as its own settings say; off: stopped and put back (`0x74a440`) | stopped, then played backwards at its own speed, and inactive; forward: active again (`0x718fa0`) |
| `NuSpecial` | shows or hides its scene object | on: its animation plays forward from the start at speed 1; off: stopped and put back (`0x6c3300`) | plays at speed -1, then 1 again (`0x6c33a0`) |
| `GizTimer` | flag only | on: the countdown starts, at `Timer`, or between the least time and `Timer` with `RandomTime`; `Ping` is true once it reaches 0 (`0x6c30d0`, `0x6c3090`) | none |
| `ComplexGizmo` | passed to every part | on: every part is reset and its own logic starts again from nothing (`0x5857d0`); off: every part made inactive, its boxes disarmed (`0x71d700`) | none |
| `Blowup` | shows or hides its object | flag only | inactive while reversed |
| `GizSwitch` | flag, and its handle is refreshed | off: lets go of the character using it and puts its animation back | inactive while reversed |
| `GizDig` | shows or hides its scene object | on: animation and dig progress put back to the start | none |
| `MiniCut` | flag only | on: reset, then asked to play (`0x6f47d0`, inferred) | own, not read |
| `Plug` | flag only | on: its count of plugged pieces is put back to 0 | inactive while reversed |
| `Door` | flag only | passed to the gizmo it is tied to, and the door is reset when turned on | inactive while reversed |
| `GizItem`, `GizmoPickup`, `LightBeam`, `CustomFlowBox` | own, not read | own, not read | inactive while reversed |
| `Message`, `PushBlocks2`, `Techno` | flag only | flag only | none |
| `GizSpellIt`, `Grapple`, `Ledge`, `Ladder`, `TightRope`, `SecurityDoor`, `GizHint`, `GizCutscene` | own, not read | own, not read | none |
| `Tube`, `Pole`, `Teleport`, `GizTurret`, `Zipup` | own, not read | own, not read | own, not read |

In the files, `Reverse` is on 170 `GizObstacle` boxes and 10 others, `RevInvis` on 22 `GizObstacle`, 6 `Tube` and 4
`GizItem`; 4 of the `Reverse` boxes hold a type that ignores it (2 `Grapple`, 1 `Ledge`, 1 `GizSpellIt`).

### Output names

The gizmo's class answers for its own outputs (slot 32) and gives each a name (slot 34):

| Type | Outputs, from 0 |
| --- | --- |
| `GizObstacle` | `AtEnd`, `NotAtStart`, `Proximity`, `AtStart`, `PlayingForward`, `Destroyed`, `WithinActiveFrames`, `Interact Complete (Grappled/Whipped)` |
| `Blowup` | `BlownUp`, `Punched`, `HitCharacter`, `Thrown` |
| `GizSwitch` | `Down`, `Failing`, `(unused)`, `Pulling`, then `Output 4` to `Output 7` |
| `GizDig` | `AtEnd`, `NotAtStart`, `AtStart` |
| `Door` | `Active`, `Was Used`, `Triggered`, `Come out of`, `Goal Level Loaded` |
| `Plug` | `Plugged`, `ID1` to `ID5`, `NotPlugged` |
| `PushBlocks2` | `Unplugged`, `Plugged`, `Being Pushed`, `Plugged 1` to `Plugged 5` |
| `Ledge` | `CanUse`, `Occupied`, `MultiOccupied`, `SetOccupied`, `SetMultiOccupied` |
| `Grapple` | `Active`, `Occupied`, `Occupied By 2` |
| `Teleport` | `Occupied`, `Not Occupied`, `In`, `Out` |
| `Techno` | `Active`, `Special Button Down`, `Got Handle` |
| `SecurityDoor` | `Finished`, `Failed Entry`, `Entry Granted`, `Success Trigger` |
| `MiniCut` | `Played`, `Playing` |
| `GizSpellIt` | `Finished`, `Building` |
| `GizHint` | `Played`, `Active` |
| `NuSpecial` | `AtEnd`, `NotAtStart` |
| `GizTurret` | `destroyed`, `fired`, then `Fired <n> Shots` |
| `TightRope`, `Zipup` | `Active`, then `Occupied` and `InUse` |
| `GizItem`, `GizmoPickup`, `GizTimer`, `LightBeam` | `Picked Up`, `Collected`, `Ping`, `Got Beam` |
| `Ladder`, `Tube`, `Pole` | `Active` |

The wires use these outputs: `GizObstacle` 0 (2,459 wires), 2 (494), 4 (465), 6 (209), 3 (103), 1 (100), 5 (2);
`Blowup` 0 (1,733); `MiniCut` 1 (123) and 0 (51); `GizSwitch` 0 (228), 3 (62), 5 (32), 4 (27); `Plug` 0 (227);
`GizSpellIt` 0 (217); `GizDig` 0 (137); `Grapple` 1 (114); `PushBlocks2` 1 (61) and 2 (2); `NuSpecial` 0 (7) and
1 (1). None leaves by an output its type does not have. `CustomFlowBox` (outputs 0 and 1 in use) and
`GizCutscene` (0, 5, 6: its events, in the `.giz`) have no name here: the tables give the number.

**The outputs of a `ComplexGizmo` are those of its parts** (read, `0x71e770`). Its template in the `.giz`
([level-files.md](level-files.md)) lists its parts with a u32 each: the game makes one output per bit set,
among the bits under the number of outputs of the part's type, part after part, eight at most. The output
answers what the part's own output answers and is called `<part>.<its name>` (`0x6e00b0`, `0x6e0120`): for the
sword target, `Target_Plug:80000000, Target_Ob:1, blow_TARGET:80000000` gives the single output
`Target_Ob.AtEnd`. Bits 30 and 31 were not read. Of the 450 wires that leave a `ComplexGizmo`, 447 get their
name this way, and none leaves by an output its template does not make; 3 name a copy of `template1`, which
several shared sets hold with different parts, and 44 names end in `output <n>` because the part is in no
gizmo table. That a copy placed in a level keeps the order of its template is inferred.

### Messages and gizmos made of others

- **A message is a gizmo too** (type `Message`, named `msg_X` for the message `X`, `msg_Level.X` as well). The
  level's text file gives each output a number: `AIMessage "X" output0 0 output1 1`. **Output n is true while the
  message holds the number of `output<n>`** (`0x6c5450`), up to eight outputs; the gizmo must be visible and
  active, or its box `OutputOnly`. The tables show the number (`= 1`).
- **The game makes three messages itself** at the start of a level (read, `0x89e730`; the function that finds a
  message makes it when it is not there): `FreePlay`, which holds the free play flag, `Player2Active` and
  `MissionMode`, each with `output0 1 output1 0`. No text file declares them; 19 boxes hold `msg_FreePlay`,
  which the tables give as found (`made by the game`).
- **A wire that enters a `msg_X` box does not set the message.** It turns the gizmo on like any other, and the
  class of this gizmo does nothing more with it. A message is set by the action `SetAIMessage "Name=X" "Val=1"`
  (same function as the script action, with `increment=` and `decrement=`) or by a script (`SetMessage`).
- **A level text file can make a gizmo out of others**: `flowbox_start ... flowbox_end` (6 blocks, in three
  levels, all of `type sequence`) declares a `CustomFlowBox` with a `name` and the gizmo outputs it watches. The
  logic and the scripts then name it like any gizmo (`GizmoActive "SQ_Two"`).

## The tables

| Table | Rows | One row per |
| --- | --- | --- |
| `logic_boxes.tsv` | 15,456 | box: kind, name, place on the sheet, what it holds (for a `Loop`, how many of its inputs come from its own loop), flags, timer, number of wires in and out |
| `logic_wires.tsv` | 15,184 | wire: the box and output it leaves (with the output's name: 11,749 have one), the box it enters |
| `logic_gizmos.tsv` | 9,186 | gizmo of a box: `driven` or `watched` (`OutputOnly`), where the level has it, the script lines that name it |
| `logic_actions.tsv` | 6,386 | name an action line gives (6,225; 161 lines give none): its kind, and where the level has it |
| `logic_chains.tsv` | 12,853 | effect, end to end: see below |
| `logic_unresolved.tsv` | 505 | thing that leads nowhere |

`files.tsv` gets the box counts of each `.git` in its `result` column.

### Following a wire

`logic_chains.tsv` has one row per **effect**: a gizmo a box drives, or an action line. `waits_for` lists the gizmo
outputs the effect waits for, found by walking up the wires through the conditions, timers, frames and action
boxes on the way (listed in `via`; a wire that leaves a condition by its output 1 is marked `when false`, 11
rows); `the level's start` stands for a box no wire enters. `scripts` gives the far
end: the script states that read the message an action sets, or the script lines that name the gizmo.
`sets_of_the_messages` says who sets each message the effect waits for.

From a gizmo to a script, in Tortuga A (`1-2tortuga_a_tech.git`, box 315):

| effect | waits_for | scripts |
| --- | --- | --- |
| `SetAIMessage Name=apple Val=1` | `Plug HORSE_FEED: Plugged` | `1-2tortuga_a/ai/donkey.scp Base`, `donkey.scp Update`, `piggy2.scp Follow2`... |

From a script to a gizmo, in Port Royal A (`1-1portroyal_a_tech_flow.led`, boxes 28 and 12):

| effect | waits_for | sets_of_the_messages |
| --- | --- | --- |
| `GizObstacle JACKTRIG` | `Message msg_Level.JackA: = 1` | `jacka: 1-1portroyal_a/ai/jack.scp Init`, `jack.scp RunAway1`, `jack.scp WAVE2Fight` |
| `MiniCut JACK1` | `GizObstacle JACKTRIG: Proximity` | |

Of the 12,853 effects, 949 have a script at the far end, 1,459 wait for a message and 2,264 wait for nothing but
the level's start. For one wire at a time, filter `logic_wires.tsv` on a box number; for a script line,
`script_refs.tsv` ([scripts.md](scripts.md#following-a-wire)); for a message, `script_messages.tsv` lists the
scripts and the logic boxes that set and read it.

### What resolves

| | Rows | Found | Not checked | Leads nowhere |
| --- | --- | --- | --- | --- |
| wires | 15,184 | 15,182 written at both ends, every one from a box that exists and by an output its type has | | 2, and 8 child links without their wire (`.led` only) |
| gizmos of the boxes | 9,186 | 9,075 | 14 (`NuSpecial`, `CustomFlowBox`) | 97 |
| names in action lines | 6,225 | 5,644 | 341 | 159, and 81 messages nobody reads |

A gizmo is looked up as the scripts' names are: the gizmo tables of the level, its level editor objects, the shared
sets of its `legosets.txt`, the `flowbox_start` blocks of its text files, then the level's `.giz` as raw text. Not
checked: scene objects that are in no collision file (240), cutscenes, music banks, node groups given as a number
(62, most likely a zone of the walk graph). A `sock` (`EnableSock "name=DOCKMAIN_01"`, a camera zone) and a compass
trail are looked up in the `sock_start` and `Trail_Start` blocks of the level's text files; all 65 socks and 112 of
116 trails are there.

`logic_unresolved.tsv`, 505 rows in 62 files:

- **256 names name nothing.** 97 gizmos of boxes: `Blowup` 43 (`ibu_SkelPuzzPaddle1` in Shipwreck Cove B),
  `GizObstacle` 36 (`PillarBeams0_Ob` in Isla de Muerta A), `Message` 3: `msg_cheat_always_score_multipl`, cut at
  30 letters where the harbor's text file declares `cheat_always_score_multiply`. 159 names of action lines: `SetGizmoVisibility` 53, `ActivateGizmo` 50
  (`name=chrome_bell_block` in Tortuga A), `ActivateChar` 15, `SetGizmoDynamic` 12, `TurnOnFlowBox` 5 (`LoopTrue1`
  in Shipwreck Cove A: no box has that name). `builderbonus.git` alone has 46: its gizmos are in none of its files.
- **81 messages set and never read** (52 names): `LowerSpawner` in London A (11 lines), `LastPillar`, `Parrot_Fly`.
- **44 message boxes read a message nobody sets**: `msg_Level.SpyglassInUse` 30 and `msg_Level.SpyglassOnTarget`,
  which the game's code most likely sets itself (as for the scripts), `msg_RollBoat` 4, `msg_BlackSmithOpen`. Such
  a box can still be true on the output whose number is the value the message starts with (most likely 0, not
  checked).
- **114 results nothing uses**: 86 frames with no wire going out, 21 timers and 7 conditions.
- **10 links written at one end only**, all in three `.led` files (`1-1portroyal_b`, `3-2locker_c`, `4-2queenann_a`).

## Not done

- **Nothing here was checked in the running game.** The rules come from the disassembly, the counts from the
  files. One level played with a watch on the state word of a few boxes (`+0x38`) would confirm: the firing
  order within one update, the two first turns of a `Loop` and its one second, what `Reverse` looks like on an
  obstacle, and that a copy of a `ComplexGizmo` keeps the output order of its template.
- **Gizmo types read only as far as their flags**: the rows marked "own, not read" in the table above, and what
  the update of each type does with `active` once the bit is set. The actions' own functions were not read either.
- **Bits 30 and 31 of a part of a `ComplexGizmo`**, the names of the outputs of a `CustomFlowBox`, and the number a
  message starts with (a message nobody sets can still be true on one output).
- **A node group given as a number** (62 lines), and the `Attributes` of the boxes and links of a `_flow.led`.
