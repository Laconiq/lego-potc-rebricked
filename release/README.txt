LEGO POTC Rebricked
===================

A graphics remaster of the PC game LEGO Pirates of the Caribbean (Steam version): new lighting,
rebuilt water, widescreen support, HD interface and textures. No game file is modified.


Installing with the zip
-----------------------
1. In Steam: right-click the game, Manage, Browse local files. The folder that opens contains
   LEGOPirates.exe.
2. Extract the mod zip into that folder: d3d9.dll must sit next to LEGOPirates.exe.
3. Optional: extract the HD texture pack zip to the same place.
4. Start the game as usual. The mod settings are in Options, Effects settings.

Updating
--------
Extract the new version over the old one and accept to replace the files. Your settings
(remaster\remaster.ini) are kept. For the HD pack, delete the remaster\ui folder first, then
extract the new pack.

Uninstalling
------------
Delete d3d9.dll, the remaster folder, this file and Rebricked-CREDITS.txt. The game is back to the original.
Your saves are never touched, neither by the mod nor by uninstalling it.

ReShade and other mods
----------------------
Rebricked installs as d3d9.dll, like ReShade and other graphics mods: only one of them can
take that place. If a d3d9.dll is already in the game folder, move it aside before installing
Rebricked. The installer refuses to overwrite it.

Steam Deck and Linux (untested)
-------------------------------
With Proton, add to the game's launch options:
    WINEDLLOVERRIDES="d3d9=n,b" %command%
