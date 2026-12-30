# The scripts of the levels and characters (`.scp`)

The game's archives hold 781 `.scp`: text files (CRLF) that say what a character or a level does, as states with
conditions and actions. 761 are in the `ai` folder of a level zone, 19 in `scripts/` (shared by every level) and one
is `levels/hub/hubsets.scp`, which the harbor's level scripts include. `tools/scripts.py` reads them all and lays
them out next to the level tables ([level-files.md](level-files.md)):

    python tools/level_tables.py table extracted/levels    # first: the names are looked up in its tables
    python tools/scripts.py table extracted/levels
    python tools/scripts.py list                           # every .scp and .as: read or not, and why
    python tools/scripts.py show scripts/dog.scp           # one script as it is read

The 308 `.as` files are not scripts: they are the animation sets of the characters, binary, read by
`tools/animset.py` ([audio.md](audio.md#animation-sets-as)). `files.tsv` lists them with the number of actions
`animset.py` reads in each (all 308 are read).

Each `ai/ai.pak` holds the same text again: 780 `.scp` and 76 `script.txt`, byte for byte the loose files. No
script exists only in a pack, and none is compiled.

## Grammar

```
CONST TRUE_RESULT 0.5                 ; outside any state: CONST, INCLUDE
include "..\..\hubsets.scp"

state Base                            ; the first state: `Base` in 696 scripts, `InActive` in 82
{
    Conditions                        ; read from the top: the first line that holds changes the state
    {
        if message DonkeyUp == 1 goto Waitaround
        if intriggerarea "CogArea" == 1 and        ; `and`: the next line must hold too
        if gizmooutput1 "BigCog1" == 1 goto LegIT
    }
    Actions                           ; run in order when the state is entered
    {
        if message "DonkeyUp" == 0
            SetTaggable FALSE
            AddOverHeadIcon Icon=ICON_CARROTPI yoffset=0.15 scale=0.8 LocatorID=1
        else
            SetState Waitaround
        endif
    }
    ReferenceScript                   ; borrow the states of another script, then come back
    {
        Script=AverageAttack Source=Global ReturnState=Attack
        Conditions { if GotOpponent == 0 goto Base }
    }
}
```

- **Lines and words.** One condition or action per line. Words are split by spaces; a quoted word can hold spaces
  (`"#ModHubCharacters #GetScriptType"`). `;` starts a comment, anywhere on a line. Case does not matter (`State`,
  `state`, `SetState`, `setstate`). A brace is on the keyword's line or on the next one.
- **Outside a state** the game's reader knows eight words (its table at `0xe051f8`): `STATE`, `CONST`, `INCLUDE`,
  `REFERENCESCRIPT`, and four the game's own scripts never use: `PARAM`, `CONDITIONMACRO`, `ACTIONMACRO`,
  `DERIVEFROMSCRIPT`. Inside a state it knows `CONDITIONS`, `ACTIONS`, `REFERENCESCRIPT` and `}` (`0xe04c28`).
- **`CONST name value`** (49 files, always `TRUE_RESULT 0.5`): the name then stands for the number in a comparison
  (`if BeenHit > TRUE_RESULT goto ...`).
- **`include "path"`** (the six harbor `level.scp`): a path from the script's own folder; the states of the
  included file are then the script's own.
- **A condition** is `if <condition> [argument] <sign> <value> [and] [goto <state>]`. The sign is `==`, `!=`, `>`,
  `<`, `>=` or `<=` (five lines write a single `=`); the value is a number or a `CONST` name. A line ending with
  `and` (1,129 lines) is joined to the next one; the `goto` of the last line is taken when all of them hold. 111
  lines have neither `and` nor `goto`: they end a group and do nothing by themselves. Four conditions in ten take
  no argument (`Timer > 4`); the others take one name, quoted or not: a message, a gizmo, an area, a locator, a
  character.
- **An action** is `<Action> [arguments]`. An argument is `key=value`, `"key=value"`, `key="value"`, or a word alone
  (a flag such as `walk`, `FALSE`, `allow_blend`, or a number). The order of the arguments does not matter.
- **Tests inside `Actions`**: `if`, `elseif`, `else`, `endif`, and rarely `andif`, `orif` (a second condition on its
  own line), `label` and `gotolabel`. They are actions of the game's list like the others (`If`, `Else`...).
- **`ReferenceScript`** (115 blocks in 99 files) has one line of three arguments and its own `Conditions`: `Script`
  (the other script), `Source` (`Global`: the script is in `scripts/`, 86 blocks; `Local` or `Level`: in the level's
  own `ai` folder, 29), `ReturnState` (the state of this script to come back to). Its conditions are tested while
  the other script runs.
- **Modules.** `CreateModule`, `AddToModule ... EndAddToModule`, `CreateAddOn`, `SendToAddOn`, `SendToModule` take
  words that start with `#` (`#Create=#HubBeach`, `#AddCharacter=CursedPirates`, `#SetCreatureScript=Goon`): the
  module's own commands. Conditions read them back with `Module "#Name #Value"` and `AddOn "#Name #Value"`.
- **Messages** are named numbers shared by the scripts and the gizmo logic of a level and its zones. A script sets
  one with `SetMessage name=X value=1` (also `increment=`, `decrement=`) and reads it with `if message X == 1`.
  `level.X` in a script is the message `X`. The level's text file declares the ones the gizmo logic sees:
  `AIMessage "X" output0 0 output1 1` (359 lines) makes a gizmo named `msg_X` whose output 0 is on when the message
  is 0, and so on; the logic sets a message with the action `SetAIMessage "Name=X" "Val=1"`.
- **Gizmos** are read with `GizmoOutput0 "name" == 1` to `GizmoOutput6` (which output of the gizmo: a plug filled,
  an obstacle at its end, a lever pulled), `GizmoActive`, `BlowupBlownUp`..., and driven with `Interact gizmo=`,
  `GizmoActivate name=`, `PlayGizObstacle name=`, `GoThroughDoor name=`...

What does not follow this is kept and listed in `script_notes.tsv` (30 notes in 18 files): six `Actions` blocks
without their `{`, two states written without the word `state` (`Wait1` and `Wait2` of
`2-3dutchmankey_a/ai/party.scp`), one state that starts inside another, one file that ends inside a state, nine
`ConnectTeleports` lines written before the first state, six comparisons without a sign, two quotes never closed, a
`goto` without a state, one condition line without its `if`, one state written
twice. Whether the game reads those lines is not known.

## Which script runs where

`script_users.tsv` gives, for each script, who asks for it:

| Asked by | Rows | How |
| --- | --- | --- |
| `script.txt` | 776 | the list of script names in each `ai` folder |
| a creature | 579 | `Script Name` of a `CreatureAI` of the level's `_ai.led` (and of a spawner's `Spawnable`) |
| `CreateCreatures` | 264 | `CreateCreatures type=Pig script=pigs locator=...` in another script, mostly `level.scp` |
| the game | 175 | `level` (the level itself), `party` (the party's characters) and `playercontrol` (the player's character) are names of the game's code, as are `GeneralParty` and `HubParty` |
| `ReferenceScript` | 115 | a state of another script |
| `AddToModule` | 113 | `#SetCreatureScript=` and `#SetScriptName=` of a module |
| `include` | 6 | `levels/hub/hubsets.scp` |
| `ChangeScript` | 2 | `ChangeScript character=SyrenaMermaid script=SyrenaAI` |

A script is looked up in the level's `ai` folder, then in `scripts/`. Thirteen scripts are asked for by nobody
(`1-5islademuerta_b/ai/bosun.scp`, `hub_d/ai/testparty.scp`...), and 20 lines ask for a script that does not exist
(`script=mermaid` to `mermaid6` in `4-3whitecap_a`, where the files are `mermaids.scp`...; `fishpirates` in
`2-4islacruces_a`).

## Following a wire

`script_refs.tsv` has one row per name a line gives (15,852), with the kind of thing it names and where the level
has it. To follow the donkey of Port Royal: `donkey.scp`, state `Base`, reads `GizmoOutput0 "GETDONKEY"` (found:
`giz Plug`, the plug of `1-1portroyal_a_tech.giz`), `IntriggerArea "UpperArea"` (`led Area`) and the message
`DonkeyUp` (set by `donkey.scp WakeUp`); `script_users.tsv` says the creature `Donkey` (`DONKEY`) of
`1-1portroyal_a_ai.led` runs it. The other way round, filter `script_refs.tsv` on the name of a gizmo to get every
script line that reads or drives it.

| Kind | Rows | Looked up in | Found, as its kind or another | Names nothing |
| --- | --- | --- | --- | --- |
| state | 5,587 | the states of the same script (and of the one it includes) | 5,546 | 41 |
| message | 2,101 | who sets it and who reads it, in every zone of the level, scripts and logic | 1,727 | 174 never set, 200 never read |
| locator, locator set | 2,015 | `Locator` and `Locator Set` of the level's `.led` | 1,933 | 81 |
| character, character type, group | 1,834 | `CreatureAI` names and groups, the names `CreateCreatures` gives, the character list (`chars/*.txt`) | 1,465 (and 302 words: `player`, `nearest_player`...) | 58 |
| gizmo | 1,125 | the gizmo tables, the logic (`.git`, `_flow.led`), the shared sets of `legosets.txt` | 1,014 | 109 |
| area | 730 | `Area` of the level's `.led` | 704 | 24 |
| script | 496 | the level's `ai` folder, then `scripts/` | 474 | 20 |
| node group, spawner, spline | 157 | walk graph groups, `Spawner`, `Wander` and `Spline` of the `.led` | 133 | 2 |
| item, object, sound | 342 | gizmos and collision names, the sound samples (`extracted/audio`) | 151 | not settled: 191 |
| animation, context, icon, module, cutscene, label | 1,465 | not looked up: the level tables do not hold them | | |

The `status` column says `found`, `other kind` (the name exists in the level as something else: 116 rows, mostly a
`character=` that gives a character type), `word` (a word of the game such as `player`), `not checked`, or
`nothing`, `never set`, `never read`. The last three make `script_unresolved.tsv`: 709 rows in 207 scripts. A shared
script (`scripts/`) has no level:
its names are not looked up (`not checked`).

- **335 names name nothing** in 122 scripts. The gizmo names were checked against the level's files as raw text too: 14
  first counted as missing were scene objects (`SetSpecialAvoid name=Beam10`, now looked up in the collision names),
  and the rest are in no file of the level. Examples: `SetObstacleAvoid name=Net2_Ob` in Port Royal A,
  `Interact gizmo=iSwordLever` in three scripts of two levels, `MoveTo locator=WillLoc` in Tortuga A and C, `goto
  KillQuick` in `1-3pearlvinter_a/ai/baddie.scp` (no such state), `IAm "MKmonkey1"`. A line copied from another zone or level is the
  likely cause; that was not checked name by name.
- **174 reads of a message nobody sets** in the level. The three most frequent are names in the game's code, which
  most likely sets them itself: `Level.StartBoard` (52 rows), `Level.SpyglassOnTarget` (34), `MiniCutPlaying` (21).
  The others look like left-overs (`cannons`, `ShowBoatIcon`).
- **200 messages set and never read**: counters and flags no line tests.
- A message is matched across the zones of a level: `AnamariaCollected` is set in Tortuga B and read in A and C.
  `script_messages.tsv` has one row per message of each of the 22 levels (722): the text file that declares it
  (334), who
  sets it, the logic boxes that hold it and have inputs, who reads it.
- A gizmo of a shared set is the level's own when its `tech/legosets.txt` names the set: `ConnectTeleports
  "From=SlurpFloor_Tele"` resolves in `levels/builder/builder_slurpaccess`.

## The commands

`script_commands.tsv` counts every keyword, condition and action with its arguments, and says whether the game has
that name. The game's lists are in [memory/script-actions.tsv](memory/script-actions.tsv) (715 actions in four
tables) and [memory/script-conditions.tsv](memory/script-conditions.tsv) (424 conditions in three); fifteen more
actions are registered one by one in code (`Follow`, `MoveTo`, `Face`, `Interact`, `SetAIFlags`, `AddEvaluator`,
`SetRandomState`, `Flee`, `Retreat`, `Meander`, `Wander`, `StartSpawner`, `StopSpawner`, `SetZoneAbility`,
`SetExtraAICastLength`). The scripts use 246 action names and 126 condition names.

Nine names used by the scripts are in none of the game's lists, so those lines most likely do nothing:
`dont_tb_update` (4), `SetImmuneToImpacts` (3), `ResetMiniCut` (2), `ResTimer` (2, for `ResetTimer`),
`SetInvulernable` (2, for `SetInvulnerable`), `Ropes_AddLocomoteCable` (1), `PlayerInTriggerArea` written as an
action (1), and the conditions `HasTakeOverObj` (2) and `MonkeyHasBanana` (2).

Keywords: `if` 5,305 (4,772 in `Conditions`, 533 in `Actions`), `state` 3,991, `Actions` 3,898, `Conditions` 3,529,
`endif` 497, `elseif` 234, `ReferenceScript` 115, `else` 62, `CONST` 49, `andif` 12, `include` 6, `label` 2,
`gotolabel` 2, `orif` 1.

The actions used 60 times or more, with their arguments (`key=` or a word alone, with its count; `name` is a word
that names something, `number` a number):

| Action | Uses | Files | Arguments |
| --- | --- | --- | --- |
| `setstate` | 1,808 | 578 | name 1808 |
| `addtomodule` | 1,364 | 19 | #addcharacter= 222, #addcharacterset= 101, #addcreaturetype= 95, #setcreaturescript= 95, #create= 50, #addroomtagid= 50, #numcharacters= 50, #setmaximumcharacters= 50, #endcreate 50, #setwander= 46, #addoffscreenexitpos= 42, #setspawnlocatorset= 38 |
| `setmessage` | 877 | 241 | name= 872, value= 775, increment= 76, decrement= 26, name 5 |
| `contextsetanimation` | 701 | 259 | action= 662, allow_blend 629, wait_until_finished 496, ncycles= 415, infinite 226, anim= 31, allowtagging 9, name= 6, nycles= 2, action==spyglass_idle 1, ncycle= 1, blendnextanim 1 |
| `moveto` | 551 | 200 | locator= 486, walk 89, number 72, range= 71, locator 64, run 60, mintime= 4, idle7 4, swim 4, goalrange= 2, tiptoe 1, barrel1 1 |
| `dontpush` | 489 | 313 | false 86 |
| `overrideanimation` | 483 | 214 | to_action= 136, from_action= 114, allow_blend 56, from= 22, false 3, allow-blend 2, character= 1 |
| `wait` | 470 | 147 | number 480 |
| `setinvulnerable` | 396 | 251 | false 88, true 5, still_do_take_hit_anim 1, exclude= 1, include= 1, except= 1 |
| `resettimer` | 339 | 151 | mintime= 14, maxtime= 14, number 5 |
| `snaptolocator` | 308 | 145 | name= 264, dont_check_terrain 61, setasplayerstart 44, height_only 11, locator= 7, character= 3, mylocator 3, player= 2, setorigin 1, personal 1 |
| `activate` | 298 | 88 | character= 31 |
| `setside` | 298 | 261 | baddy 132, neutral 57, goody 50, baddie 42, goodie 12, goodiebaddie 5 |
| `createcreatures` | 264 | 34 | type= 264, script= 264, groupsize= 251, locator= 247, setlocator_afterspawn= 127, addtoset= 71, groupname= 41, locator_set= 17, creaturename= 9, state= 4 |
| `kill` | 261 | 216 | parts_on 135, debris 10, character= 4, respawn_at_origin 3, respawn 3, explosion 2 |
| `setgizmoavoid` | 241 | 30 | false 241, name= 233, ref= 8 |
| `setcomboblockskill` | 227 | 144 | number 192 |
| `bigjump` | 222 | 80 | toloc= 208, jump_factor= 82, no_land_delay 50, jump_time= 43, myloc 9, number 4, to_camera 2, character= 2, tgt_character= 1, jump_near_radius= 1 |
| `face` | 212 | 87 | player 127, time= 107, locator= 75, hold 69, number 18, turntime= 7, opponent 5, ai= 3, camera 2 |
| `idle` | 203 | 102 | number 185, mintime= 15, maxtime= 15 |
| `setopponent` | 170 | 133 | opponent= 167, nearest_nonplayer= 1 |
| `settaggable` | 161 | 61 | false 105, character= 33, true 31 |
| `follow` | 153 | 103 | player 132, number 124, player2 12, ai= 7, walk 4, run 2, blackbeard 2 |
| `setobstacleavoid` | 143 | 19 | false 142, name= 139, all 4 |
| `addoverheadicon` | 128 | 36 | false 85, scale= 43, icon= 41, character= 24, yoffset= 9, fadeoffdist= 8, locatorid= 6, charicon= 2 |
| `attackopponent` | 125 | 110 | allow_blend 18, opponent= 18, return_when_attack 11, range= 10, goalrange= 6 |
| `setzoneability` | 121 | 84 | clear 53, +a 48, number 37, +b 32, all 28, -a 14, +d 5, +c 4, default 4, -d 3, -b 2, -c 2 |
| `resetcontext` | 112 | 74 | allplayers 2 |
| `setlocator` | 110 | 45 | name= 110, myloc 2 |
| `setgoon` | 99 | 83 |  |
| `additem` | 91 | 53 | item= 91, set_as_default_item= 9, remove 4, character= 2, set_as_default_item 1 |
| `deactivate` | 89 | 18 | character= 50 |
| `setaiflags` | 85 | 62 | avoidance= 53, awareidle= 31, movewhilethinking= 1 |
| `createmodule` | 83 | 19 | name 69, type= 14, name= 14, #barbossagoonsa 4, #barbossagoonsb 4, #barbosa 3, #endlevel 3, #namedgoons 3, #activatebarbossasnamedgoon 3, #namedgoonicons 3, #activatebarbossasnamedgoon2 3, #activatebarbossa 3 |
| `endaddtomodule` | 83 | 19 |  |
| `setuseoneatonce` | 83 | 83 | true 5 |
| `getlocatorfromset` | 80 | 63 | name= 79, random 41, ignore_assigned= 40, next 10, looping 10, ignoreassigned= 5, closest 2, furthest 1, nearest_either_player 1 |
| `putawaycurrentitem` | 80 | 64 | snap 7, scale 4, false 1 |
| `sethitpoints` | 80 | 38 | max_hit_points= 50, default= 45, decrement= 26, number 13, character= 9, dont_set_max 1, min= 1, max= 1 |
| `usetimebasedupdates` | 74 | 62 | false 45, true 5 |
| `gotolocator` | 72 | 48 | goalrange= 53, walk 30, face_opponent 7, run 2, number 1 |
| `cantakeover` | 67 | 44 | false 44, true 3, name= 2 |

All 126 conditions, with their number of uses:

`message` 1205, `iam` 558, `eitherplayerintriggerarea` 311, `timer` 309, `gizmooutput0` 281, `intriggerarea` 231,
`beenhit` 175, `alwaystrue` 138, `beenhitnoflicker` 122, `freeplay` 122, `module` 117, `gotopponent` 113,
`nearestplayerrange` 109, `locatorrange` 103, `incontext` 102, `iaminspecialmove` 95, `playerintriggerarea` 85,
`playerrange` 73, `gizmooutput4` 71, `hitpoints` 63, `opponentrange` 54, `gizmooutput1` 43, `nearestpartyrange` 42,
`playeritembeenpickedup` 41, `bigpartyamiactive` 37, `isonscreen` 33, `eitherplayerwithinrange` 32, `locatorrangey`
31, `takenover` 29, `numaliveingroup` 28, `iswiibuild` 27, `gizmoactive` 26, `gizmooutput2` 25, `iamplayer2` 25,
`supercarryintriggerarea` 24, `iama` 23, `opponentisathreat` 23, `beenhitbythrownitem` 21, `hastakeoverobject` 20,
`isplayer2holdingplayeritem` 20, `isplayerholdingplayeritem` 20, `addon` 19, `playeronefacingangle` 18,
`opponentrangexz` 17, `blowupblownup` 15, `eitherplayerincontext` 15, `locatorrangexz` 15, `nearestrebuildable` 15,
`player2takenover` 14, `playertakenover` 14, `eitherplayerusingtechno` 13, `allpartyintriggerarea` 12,
`beenhitbythrownitemtype` 12, `holdinggun` 12, `isalive` 12, `player2range` 12, `inminicut` 10, `locatoronscreen` 10,
`nearestpartyxzrange` 10, `nearestplayerxzrange` 10, `player1supercarrying` 10, `player2supercarrying` 10,
`anypartyintriggerarea` 9, `beenhitbynamedobj` 9, `eitherplayertakenover` 9, `eitherplayerwithinrangexz` 9,
`gizmooutput6` 9, `helpwithtriggers` 9, `isminion` 9, `opponentcontext` 9, `opponenttoplayerrange` 9, `random` 9,
`usingcustomiser` 9, `beenspawned` 8, `characterrange` 8, `hubgalleonloaded` 8, `playerwithinrange` 8, `scriptparam`
8, `opponentisavehicle` 7, `condition_beenhitbyplayer` 6, `eitherplayeris` 6, `isholdingplayeritem` 6,
`opponentinallowedzone` 6, `playertwofacingangle` 6, `beenhitbyexplosion` 5, `partyundercover` 5, `inwater` 4,
`iscarryingplayeritem` 4, `isonamission` 4, `mylocatorrange` 4, `eitherplayeriscarryingitem` 3, `gotgun` 3,
`injackpanicarea` 3, `isgroupleader` 3, `ismissiontypetarget` 3, `justuseddoor` 3, `nearestbaddierange` 3,
`player2intriggerarea` 3, `characteronledge` 2, `characterrangey` 2, `currentlocatoris` 2, `gizmooutput3` 2,
`hastakeoverobj` 2, `iscontextanimationfinished` 2, `isonlatestmission` 2, `moduleexists` 2, `monkeyhasbanana` 2,
`nearestplayeryrange` 2, `obstacleatend` 2, `ongrapple` 2, `opponentintriggerarea` 2, `opponentinwater` 2,
`playeroneyrange` 2, `playertwoyrange` 2, `bossonright` 1, `eitherplayerismoving` 1, `helpwithcoupledtakeover` 1,
`iamplayercontrolled` 1, `isminiontargetinteractablebyme` 1, `leveractive` 1, `onground` 1, `opponentisplayer1` 1,
`opponentisplayer2` 1, `playerhastakeover` 1, `pullinglever` 1, `takeovercontext` 1

All 246 actions:

`setstate` 1808, `addtomodule` 1364, `setmessage` 877, `contextsetanimation` 701, `moveto` 551, `dontpush` 489,
`overrideanimation` 483, `wait` 470, `setinvulnerable` 396, `resettimer` 339, `snaptolocator` 308, `activate` 298,
`setside` 298, `createcreatures` 264, `kill` 261, `setgizmoavoid` 241, `setcomboblockskill` 227, `bigjump` 222, `face`
212, `idle` 203, `setopponent` 170, `settaggable` 161, `follow` 153, `setobstacleavoid` 143, `addoverheadicon` 128,
`attackopponent` 125, `setzoneability` 121, `resetcontext` 112, `setlocator` 110, `setgoon` 99, `additem` 91,
`deactivate` 89, `setaiflags` 85, `createmodule` 83, `endaddtomodule` 83, `setuseoneatonce` 83, `getlocatorfromset`
80, `putawaycurrentitem` 80, `sethitpoints` 80, `usetimebasedupdates` 74, `gotolocator` 72, `cantakeover` 67,
`setaioverridecontrol` 58, `ignoreastarget` 56, `immunetokillterrain` 55, `sendtoaddon` 49, `getdefaultitemout` 46,
`respawnable` 45, `applygravity` 43, `startspecialmove` 43, `canuseweapon` 42, `takeover` 42, `faceplayer` 40,
`throwitem` 39, `releasetakeover` 37, `interact` 36, `circlelocator` 34, `addevaluator` 32, `dontjumpwhenstuck` 31,
`removeitem` 31, `setrandomstate` 31, `setboss` 28, `setrunspeed` 28, `drawbosshitpoints` 27, `nodegroup` 27,
`createaddon` 26, `endaddon` 26, `hubfollowspline` 26, `averageattack` 25, `engageopponent` 25, `pressspecialbutton`
25, `setlastsafepathpos` 24, `notrebuildable` 23, `setdontmove` 23, `setflickertime` 23, `alwaysdrawbosshitpoints` 22,
`stop` 22, `sethoverheight` 21, `canbedeactivated` 19, `clamptomylocator` 19, `destroyitem` 19, `enableglowlight` 19,
`gizmoactivate` 19, `notakeoverrelease` 18, `playsfx` 18, `setlayer` 18, `setspecialavoid` 18, `autousetriggers` 17,
`dontavoidgameobjects` 17, `facegizmo` 17, `connectteleports` 16, `formup` 16, `pushobstacleinteract` 16,
`setgroupdirection` 16, `dontuseshadowterrain` 15, `followplayer` 15, `gothroughdoor` 15, `destroyaddon` 14,
`facecamera` 14, `noterrain` 14, `cannotbeforcedback` 13, `facelocatordir` 13, `playgizobstacle` 13,
`setcharacterobstacleavoid` 13, `setnocharactercollision` 13, `blockedgegroup` 12, `setlocatorfromset` 12,
`settimebase` 12, `startspawner` 12, `gizmosetvisibility` 11, `gotoorigin` 11, `spellit_registercharacterparts` 11,
`setnoopponentselection` 10, `wander` 10, `cameraroll` 9, `faceopponent` 9, `pickupitem` 9, `setanimspeedmul` 9,
`nodieair` 8, `enableplayerglowlights` 7, `immunetobolts` 7, `juddergamecamera` 7, `registeropponentmanagerattacker`
7, `sendtomodule` 7, `setautorebuilddelay` 7, `setledobjectvisible` 7, `useslirp` 7, `allowopponentmanagerselection`
6, `enabletagging` 6, `followopponent` 6, `forceplayerrecoil` 6, `rebuild` 6, `resetcontextaianimation` 6, `retreat`
6, `shootatopponent` 6, `stopcharacterjumpingtoavoid` 6, `takeovernearest` 6, `canblock` 5, `cannotbepushed` 5,
`couplevehicles` 5, `dontputawayitems` 5, `dropcurrentitem` 5, `dropitem` 5, `followcharacter` 5,
`followgroupformation` 5, `moveawayfromopponent` 5, `playcutscene` 5, `useledge` 5, `alwayssonar` 4, `burstshoot` 4,
`dont_tb_update` 4, `dontpoleclimb` 4, `giveitem` 4, `helpwithtriggers` 4, `ignorebalancebeams` 4,
`processscriptwhendeactivated` 4, `setextraaicastlength` 4, `snaptoorigin` 4, `spellit_hidepieces` 4, `stopspawner` 4,
`tagcharacter` 4, `cannotbeseen` 3, `creaturespecialattach` 3, `ignoreterrainwhenthrowtarget` 3, `leaderinformation`
3, `lockformationdirection` 3, `pressactionbutton` 3, `pressjumpbutton` 3, `removelevelmoonlightarea` 3,
`setformationspacing` 3, `setformationwidth` 3, `setgroupaxiscount` 3, `setgroupformation` 3, `setgroupleader` 3,
`setimmunetoimpacts` 3, `setopponentingroup` 3, `setspellitmoonlightarea` 3, `wakeupphysicsobjects` 3,
`becomeskeletoninmoonlight` 2, `camerarollaxis` 2, `canusesupercarry` 2, `changescript` 2, `disablespecialmove` 2,
`dontavoidgameobject` 2, `drawbossarrows` 2, `faceclosestplayer` 2, `facelocator` 2, `forcedropsupercarryitems` 2,
`ignorerebuildtimer` 2, `ladderunderwaterkiller` 2, `modifypushpriority` 2, `preventkill` 2, `resetminicut` 2,
`resttimer` 2, `setgravity` 2, `setinvulernable` 2, `setvanishthroughdoors` 2, `setvehiclenojump` 2, `setwalkspeed` 2,
`trampolinehighjump` 2, `addbolton` 1, `allowfightinginminicut` 1, `cancollidewithobjects` 1, `capsuleresize` 1,
`circleopponent` 1, `collidedamage` 1, `cyclecharacter` 1, `donttargetothersopponent` 1, `fadecover` 1,
`followcommander` 1, `followspline` 1, `forcearecoil` 1, `gotocommander` 1, `joingroup` 1, `keepweaponout` 1,
`killifinarea` 1, `meander` 1, `minioncleartarget` 1, `miniongototarget` 1, `moveawayfromplayer` 1, `noloscheck` 1,
`playerintriggerarea` 1, `pulllever` 1, `ragdollcollision` 1, `removebolton` 1, `requireslos` 1,
`ropes_addlocomotecable` 1, `setboostmultiplyer` 1, `setcapability` 1, `setcharopponenttoattacker` 1,
`setdisablereleasetakeover` 1, `setdonttakethroughdoors` 1, `setdriverlessai` 1, `sethint` 1, `sethintcomplete` 1,
`setlocatorset` 1, `setrespawnlocator` 1, `setscriptparam` 1, `setspellitalldeadinmoonlightmsg` 1,
`setsupercarryglowlos` 1, `setuphackedtargetgizmo` 1, `startcurrentmission` 1, `triggerblowup` 1, `usegrapple` 1,
`vlocktoposition` 1, `waitforaddonhelpercomplete` 1

## Not done

- What each action does: the list gives names, arguments and counts. The function of each is in
  `docs/memory/script-actions.tsv`, not read here.
- What the game does with a line outside the grammar, with a name it does not know, and with a `ReferenceScript`
  whose `Source` says `Global` when the level has a script of the same name.
- Whether an input of a `msg_X` box of the logic sets the message (`fed_by` in `script_messages.tsv`): one message
  only depends on it (`Level.FlowLoopStopper` in `4-5fountain_a`).
- The gizmo logic itself (`.git`, `_flow.led`) has no table: its boxes are read here only for the gizmos they name
  and the messages they set.
- Items, scene objects that are in no collision file, animations, icons and modules are not looked up.
