# LEGO Pirates of the Caribbean : remaster des shaders

Proxy `d3d9.dll` (32 bits). Le jeu compile ses ubershaders HLSL au lancement avec `D3DXCompileShader` : la DLL intercepte
l'appel, compile une seconde version enveloppée par `shaders/<entrée>.post.hlsl`, et choisit l'une ou l'autre dans `SetPixelShader`.

- **F9** : original / remaster (`key` dans `remaster.ini`). F2 est pris par le jeu (joueur 2).
- `build.bat` compile ; copier `build/d3d9.dll` et `shaders/` (vers `remaster/shaders/`) dans le dossier du jeu.
- Après un changement de shader : vider `remaster/cache` **et** `%APPDATA%/DisneyInteractiveStudios/LEGOPirates/CachedShaders/*.shader`,
  sinon le jeu recharge son cache et ne recompile rien.
- Dev : écrire `on`, `off` ou `shot <nom>` dans `remaster/cmd.txt` ; captures dans `remaster/shots`.
- Désinstaller : supprimer `d3d9.dll` et `remaster/`.
- `extracted/`, `captures/` et `backup/` contiennent du contenu du jeu : jamais commités.
