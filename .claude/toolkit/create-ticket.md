# create-ticket : spécificités du remaster

## Où chercher

| Sujet | Fichiers |
|---|---|
| Soleil, ombres, occlusion, plastique | `shaders/sun.hlsl`, `ao*.hlsl`, `blur.hlsl`, `SunPass` dans `src/fx.h` |
| Couleurs, anticrénelage, netteté, résolution interne | `shaders/grade.hlsl`, `fxaa.hlsl`, `down.hlsl`, `PostPass` dans `src/fx.h` |
| Eau | `shaders/water*.hlsl`, `WaterPass` dans `src/fx.h` |
| Interface HD | `src/ui.h`, `tools/ui_*.py` |
| Menu du mod | `src/menu.h` |
| Interception du jeu, F9, captures, `remaster.ini` | `src/d3d9.cpp`, `src/dev.h` |
| Archives et textures du jeu | `tools/dat.py`, `tools/lz2k.py` |

## Pour un bug

- **Toujours trancher : mod ou jeu d'origine ?** F9 en mode original, puis sans la DLL si le doute reste. Présent dans les
  deux cas : label `jeu-original`. Pas encore testé : l'écrire dans le ticket plutôt que deviner.
- Noter le niveau (nom interne de `[dev] level`, ex. `Hub_A`), l'endroit, la résolution d'écran, les réglages du mod et les
  lignes `ERREUR` ou `ECHEC` de `remaster/remaster.log`.
- Une note rapide (« note ce bug ») se crée sans question : l'inconnu va sous **Hypothèses**.

## Critères d'acceptation

Un changement visible a toujours : une capture avant / après regardée, et la ligne du patch note à jour.
