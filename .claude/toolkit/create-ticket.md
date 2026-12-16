# create-ticket: Rebricked specifics

## Where to look

| Topic | Files |
|---|---|
| Sun, shadows, occlusion, plastic | `shaders/sun.hlsl`, `ao*.hlsl`, `blur.hlsl`, `SunPass` in `src/fx.h` |
| Colors, anti-aliasing, sharpness, internal resolution | `shaders/grade.hlsl`, `fxaa.hlsl`, `down.hlsl`, `PostPass` in `src/fx.h` |
| Water | `shaders/water*.hlsl`, `WaterPass` in `src/fx.h` |
| HD interface | `src/ui.h`, `tools/ui_*.py` |
| Mod menu | `src/menu.h` |
| Game interception, F9, captures, `remaster.ini` | `src/d3d9.cpp`, `src/dev.h` |
| Game archives and textures | `tools/dat.py`, `tools/lz2k.py` |

## For a bug

- **Always settle it: mod or original game?** F9 in original mode, then without the DLL if doubt remains. Present in both
  cases: label `original-game`. Not tested yet: say so in the issue rather than guess.
- Note the level (internal name from `[dev] level`, e.g. `Hub_A`), the place, the screen resolution, the mod settings and
  the `ERREUR` or `ECHEC` lines of `remaster/remaster.log`.
- A quick note ("note this bug") is created without questions: the unknowns go under **Assumptions**.

## Acceptance criteria

A visible change always has: a before / after capture that was looked at, and its patch note line up to date.
