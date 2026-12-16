# LEGO Pirates of the Caribbean : remaster des shaders

Proxy `d3d9.dll` (32 bits). Le jeu compile ses ubershaders HLSL au lancement avec `D3DXCompileShader` : la DLL intercepte
l'appel, compile une seconde version enveloppée par `shaders/<entrée>.post.hlsl`, et choisit l'une ou l'autre dans `SetPixelShader`.

- **F9** : original / remaster (`key` dans `remaster.ini`), pour le développement seulement : absent de la version publiée. F2 est pris par le jeu (joueur 2).
- `build.bat` compile ; copier `build/d3d9.dll` et `shaders/` (vers `remaster/shaders/`) dans le dossier du jeu.
- Après un changement de shader : vider `remaster/cache` **et** `%APPDATA%/DisneyInteractiveStudios/LEGOPirates/CachedShaders/*.shader`,
  sinon le jeu recharge son cache et ne recompile rien. Avec une option `[dev]` active, ce second cache est dans
  `remaster/profile/` ; `tools/dev.sh clean` vide les deux.
- Dev : écrire `on`, `off` ou `shot <nom>` dans `remaster/cmd.txt` ; captures dans `remaster/shots`.
- Désinstaller : supprimer `d3d9.dll` et `remaster/`.
- `extracted/`, `captures/` et `backup/` contiennent du contenu du jeu : jamais commités.

## Rendu

`src/fx.h` double les cibles de rendu du jeu et n'utilise les doubles qu'en mode remaster ; en classique tout passe par les originales.

- Rendu interne à 150 % (2560x1440 -> 3840x2160) puis réduction par `down.hlsl` ; `scale=100..200` dans `[remaster]`, au prochain lancement.
- Image en 16 bits flottants, ombres 4096 par cascade (1024 à l'origine), filtrage anisotrope 16x.
- `sun.hlsl` (soleil, ombres, reflets), `ao.hlsl` + `blur.hlsl` + `ao_apply.hlsl` (occlusion), `grade.hlsl` (couleurs), `fxaa.hlsl` (anticrénelage).
- `ps_<empreinte>.hlsl` remplace un shader précompilé du jeu, identifié par l'empreinte FNV-1a de son bytecode.
- **Échelle** : un personnage fait environ 0,3 unité. Une pénombre de quelques centièmes suffit à effacer l'ombre des arbres.

## Développement

Section `[dev]` de `remaster.ini` : `windowed`, `window` (largeur), `level` (ex. `Hub_A`), `pad` (manette virtuelle), `dump`.

- `tools/dev.sh` : build, start, stop, `fx` (recharge les shaders à chaud), shot, log.
- `tools/ab.sh <nom>` : original et remaster à trois images d'écart. `tools/tour.sh <niveau>...` : la même chose sur plusieurs niveaux.

### Sauvegardes séparées

Dès qu'une option de `[dev]` est active (ni vide, ni à 0), le jeu n'utilise plus `%APPDATA%` mais `remaster/profile/`, dans
son propre dossier : sauvegardes, réglages et cache de shaders. `profile=<dossier>` en choisit un autre. Les réglages du
joueur (`pcconfig.txt`, `Mappings.dat`) y sont copiés au premier lancement, pas sa partie. Sans option `[dev]`, le jeu
utilise la sauvegarde normale. La première ligne de `remaster/remaster.log` dit lequel des deux cas s'applique.

Le jeu refuse de démarrer, et `remaster.log` se termine par `REFUS DE DEMARRER`, si la séparation échoue ou si une autre
copie du jeu utilise déjà ce profil. Toute écriture dans le vrai dossier est aussi bloquée.

Jeu fermé (sauf pour `list` et `save`), depuis Git Bash :

```bash
tools/saves.sh list                # sauvegardes nommées, rangées dans backup/saves-dev/
tools/saves.sh save fouille-rapide # range l'état actuel ; -f remplace une sauvegarde du même nom
tools/saves.sh load fouille-rapide # le remet en place ; l'état remplacé est gardé sous le nom _avant
tools/saves.sh load neuve          # aucune partie
```

`JEU=<dossier du jeu>` devant la commande vise une copie isolée au lieu du jeu installé par Steam.
`tools\test_saves.bat` vérifie la séparation et les refus avec un faux jeu et un faux `%APPDATA%`.
