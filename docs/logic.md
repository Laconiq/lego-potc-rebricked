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

Read in `LEGOPirates.exe` ([memory/symbols.tsv](memory/symbols.tsv), `logic.*`), not checked in the running game:

- **A gizmo box fires when every wire that comes in is true** (`0x8893f0`); a box with no wire coming in fires at
  once. It then turns each of its gizmos visible and active, unless it is `OutputOnly`.
- **An output of a gizmo box is true when every gizmo of the box has it** (`0x889480`). The gizmo's class answers
  for its own outputs and gives each a name:

  | Type | Outputs, from 0 |
  | --- | --- |
  | `GizObstacle` | `AtEnd`, `NotAtStart`, `Proximity`, `AtStart`, `PlayingForward`, `Destroyed`, `WithinActiveFrames`, `Interact Complete (Grappled/Whipped)` |
  | `Blowup` | `BlownUp`, `Punched`, `HitCharacter`, `Thrown` |
  | `GizSwitch` | `Down`, `Failing`, `(unused)`, `Pulling`, then `Output 4` to `Output 7` |
  | `GizDig` | `AtEnd`, `NotAtStart`, `AtStart` |
  | `Door` | `Active`, `Was Used`, `Triggered`, `Come out of`, `Goal Level Loaded` |
  | `Plug` | `Plugged`, `ID1` to `ID5`, `NotPlugged` |
  | `Ledge` | `CanUse`, `Occupied`, `MultiOccupied`, `SetOccupied`, `SetMultiOccupied` |
  | `Grapple` | `Active`, `Occupied`, `Occupied By 2` |
  | `Teleport` | `Occupied`, `Not Occupied`, `In`, `Out` |
  | `Techno` | `Active`, `Special Button Down`, `Got Handle` |
  | `SecurityDoor` | `Finished`, `Failed Entry`, `Entry Granted`, `Success Trigger` |
  | `MiniCut` | `Played`, `Playing` |
  | `GizSpellIt` | `Finished`, `Building` |
  | `GizHint` | `Played`, `Active` |
  | `GizTurret` | `destroyed`, `fired`, then `Fired <n> Shots` |
  | `TightRope`, `Zipup` | `Active`, then `Occupied` and `InUse` |
  | `GizItem`, `GizmoPickup`, `GizTimer`, `LightBeam` | `Picked Up`, `Collected`, `Ping`, `Got Beam` |
  | `Ladder`, `Tube`, `Pole` | `Active` |

  The wires use these outputs: `GizObstacle` 0 (2,459 wires), 2 (494), 4 (465), 6 (209), 3 (103), 1 (100), 5 (2);
  `Blowup` 0 (1,733); `MiniCut` 1 (123) and 0 (51); `GizSwitch` 0 (228), 3 (62), 5 (32), 4 (27); `Plug` 0 (227);
  `GizSpellIt` 0 (217); `GizDig` 0 (137); `Grapple` 1 (114). None leaves by an output its type does not have.
  `ComplexGizmo` (outputs 0, 1, 2 in use), `PushBlocks2` (1, 2), `NuSpecial`, `CustomFlowBox` and `GizCutscene`
  have no name here: the tables give the number.
- **A message is a gizmo too** (type `Message`, named `msg_X` for the message `X`, `msg_Level.X` as well). The
  level's text file gives each output a number: `AIMessage "X" output0 0 output1 1`. **Output n is true while the
  message holds the number of `output<n>`** (`0x6c5450`), up to eight outputs; the gizmo must be visible and
  active, or its box `OutputOnly`. The tables show the number (`= 1`).
- **A wire that enters a `msg_X` box does not set the message.** It turns the gizmo on like any other, and the
  class of this gizmo does nothing more with it. A message is set by the action `SetAIMessage "Name=X" "Val=1"`
  (same function as the script action, with `increment=` and `decrement=`) or by a script (`SetMessage`).
- **A level text file can make a gizmo out of others**: `flowbox_start ... flowbox_end` (6 blocks, in three
  levels, all of `type sequence`) declares a `CustomFlowBox` with a `name` and the gizmo outputs it watches. The
  logic and the scripts then name it like any gizmo (`GizmoActive "SQ_Two"`).

## The tables

| Table | Rows | One row per |
| --- | --- | --- |
| `logic_boxes.tsv` | 15,456 | box: kind, name, place on the sheet, what it holds, flags, timer, number of wires in and out |
| `logic_wires.tsv` | 15,184 | wire: the box and output it leaves (with the output's name), the box it enters |
| `logic_gizmos.tsv` | 9,186 | gizmo of a box: `driven` or `watched` (`OutputOnly`), where the level has it, the script lines that name it |
| `logic_actions.tsv` | 6,386 | name an action line gives (6,225; 161 lines give none): its kind, and where the level has it |
| `logic_chains.tsv` | 12,853 | effect, end to end: see below |
| `logic_unresolved.tsv` | 524 | thing that leads nowhere |

`files.tsv` gets the box counts of each `.git` in its `result` column.

### Following a wire

`logic_chains.tsv` has one row per **effect**: a gizmo a box drives, or an action line. `waits_for` lists the gizmo
outputs the effect waits for, found by walking up the wires through the conditions, timers, frames and action
boxes on the way (listed in `via`); `the level's start` stands for a box no wire enters. `scripts` gives the far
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
| gizmos of the boxes | 9,186 | 9,056 | 14 (`NuSpecial`, `CustomFlowBox`) | 116 |
| names in action lines | 6,225 | 5,644 | 341 | 159, and 81 messages nobody reads |

A gizmo is looked up as the scripts' names are: the gizmo tables of the level, its level editor objects, the shared
sets of its `legosets.txt`, the `flowbox_start` blocks of its text files, then the level's `.giz` as raw text. Not
checked: scene objects that are in no collision file (240), cutscenes, music banks, node groups given as a number
(62, most likely a zone of the walk graph). A `sock` (`EnableSock "name=DOCKMAIN_01"`, a camera zone) and a compass
trail are looked up in the `sock_start` and `Trail_Start` blocks of the level's text files; all 65 socks and 112 of
116 trails are there.

`logic_unresolved.tsv`, 524 rows in 63 files:

- **275 names name nothing.** 116 gizmos of boxes: `Blowup` 43 (`ibu_SkelPuzzPaddle1` in Shipwreck Cove B),
  `GizObstacle` 36 (`PillarBeams0_Ob` in Isla de Muerta A), `Message` 22, of which 19 are `msg_FreePlay` (no text
  file declares it; the game has the name `FreePlay` in its code, so it may make that one itself) and 3 are
  `msg_cheat_always_score_multipl`, cut at 30 letters where the harbor's text file declares
  `cheat_always_score_multiply`. 159 names of action lines: `SetGizmoVisibility` 53, `ActivateGizmo` 50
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

- **Conditions.** The six types and their numbers are the game's; what each computes (`Sum 3`, `Loop`, `Exactly 2`,
  `MonitorInputs`), and what the second output of a condition is (13 wires leave by output 1), was not read in the
  code. The firing rule above was read for gizmo boxes only.
- **What turning a gizmo on does**, type by type, and the flags (`Reverse`, `RevInvis`, `FinishedDeactive`): the
  names say it, the code was not read. Nor were the actions' own functions.
- **Output names** of `ComplexGizmo`, `PushBlocks2`, `NuSpecial`: their classes were not found. The names of a
  `GizCutscene`'s outputs are its events, in the `.giz`.
- **Nothing here was checked in the running game.** The rules come from the disassembly, the counts from the files.
