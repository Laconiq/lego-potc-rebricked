# LEGO Pirates of the Caribbean : remaster des shaders

Proxy `d3d9.dll` (32 bits). Le jeu compile ses ubershaders HLSL au lancement avec `D3DXCompileShader` : la DLL intercepte
l'appel, compile une seconde version enveloppée par `shaders/<entrée>.post.hlsl`, et choisit l'une ou l'autre dans `SetPixelShader`.

- **F9** : original / remaster (`key` dans `remaster.ini`), pour le développement seulement : absent de la version publiée. F2 est pris par le jeu (joueur 2).
- `build.bat` compile ; copier `build/d3d9.dll` et `shaders/` (vers `remaster/shaders/`) dans le dossier du jeu.
- Nom et version affichés au menu principal : `src/version.h`. `VERSION` s'y change à la main, à chaque sortie ; le numéro de
  build est le nombre de commits (0 si git est absent). `build.bat release` compile une version affichée sans ce numéro.
- Après un changement de shader : vider `remaster/cache` **et** `%APPDATA%/DisneyInteractiveStudios/LEGOPirates/CachedShaders/*.shader`,
  sinon le jeu recharge son cache et ne recompile rien. Avec une option `[dev]` active, ce second cache est dans
  `remaster/profile/` ; `tools/dev.sh clean` vide les deux.
- Dev : écrire `on`, `off` ou `shot <nom>` dans `remaster/cmd.txt` ; captures dans `remaster/shots`.
- Désinstaller : supprimer `d3d9.dll` et `remaster/`.
- `extracted/`, `captures/` et `backup/` contiennent du contenu du jeu : jamais commités.

## Écrans larges et fenêtre (`src/wide.h`)

- Le jeu calcule tout avec un seul ratio. La caméra reçoit le vrai ratio de l'image ; l'interface reçoit au plus 16/9, puis
  est recentrée au dessin. Les fonctions du jeu sont reprises en mémoire, après vérification de leur code.
- Réglages : catégorie « Écran » du menu, soit `window`, `format` et `cinematics` dans `[remaster]`. `size` y retient la
  dernière taille de la fenêtre.
- Si la fenêtre a moins de 720 lignes, l'image est calculée en 720 lignes, puis réduite.
- En développement, `size <largeur> <hauteur>` dans `remaster/cmd.txt` change la taille de la fenêtre.
- HUD et messages d'aide : réduits et poussés vers les bords au dessin, en mode remaster seulement. En développement,
  `hud <taille> <marge>` essaie d'autres valeurs, en % (`hud 80 4` : 80 % de la taille d'origine, marge de 4 % de la hauteur).
  Le joueur règle la taille dans la catégorie « HUD » (`hudsize` dans `[remaster]`, 80 par défaut). Les messages d'aide
  s'arrêtent à 110 % pour ne pas toucher les bords.
- Même catégorie : `hudopacity` (30 à 100), `hudhide` (1 : panneau masqué 5 s après le dernier changement de vie, de pièces ou
  de personnage) et `hudedges` (1 : panneaux aux bords de l'image au-delà de 16/9). Opacité et masquage passent par la
  fonction du jeu qui donne l'opacité de chaque panneau (`src/join.h`). Objets de la boussole et messages d'aide n'en dépendent pas.

## Fondu, éclairage et densité des particules

Dans `1-3PearlvInter_A`, activer `SoftParticles` dans le profil d’essai n’a pas changé
les shaders des particules. Le remaster traite directement la fumée et le feu des deux
premières planches, indépendamment du pack HD. Il laisse les embruns et l’écume intacts.

`src/particles.h` reconnaît les deux shaders du jeu et la planche d’origine. Le fondu utilise
la profondeur de la scène en lecture seule et la distance des particules à la caméra.
Sans texture de profondeur INTZ à la bonne taille, le jeu conserve son rendu.

La fumée reprend la couleur du soleil et reçoit les ombres du décor à sa propre
distance de la caméra. La carte d’ombres ne sert que pour la vue qui l’a produite.
En son absence, le fondu reste actif. Les flammes gardent leur éclat d’origine.

Sur la première planche, une seconde passe additive dessine une petite braise près de
chaque éclat incandescent reconnu par ses coordonnées de texture. Elle commence au-delà
de huit sprites par lot et atteint sa pleine intensité à vingt. Elle réutilise les sommets
du jeu sans relire leur contenu sur le processeur ni modifier les émetteurs.

## Pack de textures HD dans le jeu

**F9** bascule aussi les textures du pack. Pour ne garder que les effets
du remaster, définir `ui=0` dans la section `[remaster]` de `remaster.ini` et
relancer. En développement, envoyer `ui off` ou `ui on` dans `remaster/cmd.txt`
pour activer ou désactiver le pack sans changer les shaders.

1. Générer les PNG selon la procédure ci-dessous. Pour inclure les décors,
   lancer aussi `python -B tools/decors.py` depuis la racine.
2. Exécuter `tools\test_ui.bat` depuis la racine. Le script compile le proxy,
   prépare `build/ui/` et lance le test Direct3D 9 dans `build/ui-test/`.
   Il vérifie chaque texture, les bascules, une réinitialisation du périphérique,
   un PNG absent et une empreinte inconnue. Pour préparer le pack seul, utiliser
   `python -B tools/ui_pack.py` avec éventuellement le même `--model` que pour la génération.
3. Jeu fermé, copier `build/d3d9.dll` à côté de `LEGOPirates.exe` et le contenu
   de `build/ui/` dans `remaster/ui/` avec son fichier `index.txt` et, pour les
   décors, `decors.txt` et les fichiers `decor-*.dds`.

Le proxy compare la taille, le format DXT et le SHA-256 du premier niveau de
texture au premier affichage. Il charge uniquement les PNG ou DDS correspondants.
Les textures identiques partagent une entrée et les textures vides sont ignorées.
Sans pack, ou en cas d’échec de chargement, le jeu conserve les originaux.
Le journal `remaster/remaster.log` indique les remplacements effectués.

### Hanches et jambes des figurines

Le lot local `extracted/ui/costumes/` est facultatif. `tools/ui_pack.py` le valide et le copie dans
`build/ui/costumes/`. Conserver ce sous-dossier en installant le pack. Les deux PNG de chaque tenue
sont livrés avec le pack, sans génération chez le joueur.

Chaque ligne de son `index.txt` contient trois champs obligatoires et un quatrième facultatif, séparés par des espaces.

1. Identifiant unique de la tenue.
2. Couleur du pantalon dans `figurines-leg_<couleur>.png`.
3. Empreinte SHA-256 du premier niveau DXT1 de l'aplat 8 × 8 des hanches, hors en-tête DDS.
4. Nom du torse dans `figurines-body_<nom>.png`. Par défaut, la DLL utilise `<identifiant>_front`.

Un même torse peut servir à plusieurs tenues si la couleur du pantalon change. Le pack refuse les doublons
d'identifiant ou de paire torse et couleur.

Les impressions `<identifiant>-leg.png` et `<identifiant>-hips.png` sont en RGBA, larges de 512 ou 1 024 pixels,
respectivement carrées et au format 2:1. Pour retoucher une tenue, modifier uniquement sa paire dans le lot local.
Conserver les trois formes du bas du pantalon. La couleur des hanches peut différer de celle des jambes.

La DLL associe les jambes au torse dessiné avec la même matrice dans la même passe. Les hanches ont leur
propre pivot. En cas de chevauchement ambigu, elles gardent leur aplat. Deux figurines qui partagent les
trois mêmes pièces portent le même motif. Les textures supplémentaires sont libérées après 300 images sans
utilisation. Le test `tools/test_costumes.cpp` vérifie les associations indépendamment du jeu.

### Décors du pack HD

`tools/decors.py` sélectionne 76 surfaces avec leur relief. Les scènes qui utilisent
les mêmes textures en profitent automatiquement. Les tissages et les découpes
transparentes restent d’origine. La génération emploie les mêmes dépendances que
les PNG, avec un encodeur DDS DXT1 et DXT5 (testé avec Pillow 12.1.1).

Seul le niveau le plus détaillé est ajouté, en résolution double. Les niveaux
suivants reprennent les blocs compressés du jeu à l’identique. Le modèle photo
affine les couleurs avec une marge de 16 pixels prise sur les bords opposés.
Les reliefs sont interpolés séparément. Le test Direct3D vérifie aussi le format,
le nombre de niveaux et les blocs originaux du premier niveau réduit.

### Génération locale des textures

`python -B tools/ui_hd.py` lit les archives du jeu à l’emplacement défini dans
`tools/dat.py`. Il décompresse les blocs LZ2K, extrait les textures DDS de
l’interface, des figurines, des ciels et des particules, puis lance Real-ESRGAN ×4 via Vulkan. Le jeu et la DLL restent inchangés.

Ouvrir `extracted/ui/index.html` dans un navigateur pour comparer les PNG sur
fond sombre, clair ou quadrillé. Les originaux sont dans `original/` et les
résultats dans le dossier du modèle, sous `extracted/ui/`. Une nouvelle exécution
réécrit les résultats de ce modèle et la galerie. Le fichier `manifest.json`
conserve les chemins, les décalages dans les fichiers décompressés et les empreintes
SHA-256 du niveau DDS principal. Les entrées entièrement transparentes sont
signalées par `empty` et masquées dans la galerie.

### Où trouver les textures du pack

| Éléments | Fichiers dans les archives | Traitement |
|---|---|---|
| Portraits et variantes | `stuff/icons/*.tex` et `stuff/icons/*_nxg.gsc` | ×4 |
| Boussole et pictogrammes | `levels/compassicons/*_nxg.gsc` et `commonobjects/cut_hudbits_nxg.gsc` | ×4 |
| Cœurs, anneaux, ombre, marqueurs et pièces | `stuff/things_nxg.gsc` | ×4 sur 118 DDS sélectionnés |
| Menus, commandes, polices | `framework-data/gui/`, `gui/textures/controller_*` et `gui/font/` | ×4 |
| Logos localisés, dont `lego_potc_fra.nut` | `levels/titles/titles_*_nxg.gsc` | ×4, 10 variantes régionales pour 9 logos distincts |
| Illustrations des chargements et de la sélection de chapitre | `levels/loading/`, `levels/loadingnight/`, `stuff/loading_nxg.gsc` | ×2 dès 1024 pixels sur le grand côté, ×4 en dessous |
| Décors des écrans de progression | `stuff/status_screen/`, `levels/statusscreen/` | ×2 dès 1024 pixels sur le grand côté, ×4 en dessous |
| Ciels et couches de nuages | Scènes de `levels/` listées dans `tools/skies.py` | ×4 jusqu’à 1024 × 512 inclus, ×2 au-delà |
| Flammes | `levels/vfx/vfx_fire/vfx_fire_nxg.gsc` | 32 images de 128 × 128 agrandies à 512 × 512 |
| Fumée et projections d’eau | `stuff/particle_nxg.tex`, `stuff/particle_02_nxg.tex`, `stuff/particle_03_nxg.tex` | ×4 sur 21 cases, couleur et opacité séparées |
| Figurines | `chars/minifigs/`, `chars/creatures/` et les doublures recensées dans `tools/figurines.py` | 531 dessins en ×4 et 10 en ×2 |

Les impressions des vêtements, des têtes et des accessoires sont partagées entre les variantes
jouables et les cinématiques. Les 16 capes gardent le tissage d’origine dans toutes les couleurs.
Le pack garde les aplats de couleur, les cartes de relief et de
reflets ainsi que la barbe de Jocard déjà en 2 048 × 2 048 dans leur format d’origine.
Les expressions animées par le maillage restent intactes. Les images de 512 pixels de côté sont
ramenées à 1 024 après traitement pour limiter la mémoire occupée par les figurines à l’écran.

Les trois planches de particules contiennent aussi des pictogrammes et des débris.
`tools/particles.py` isole les cases sélectionnées avant le traitement et conserve
le filtrage bilinéaire des autres. L’opacité est équilibrée par case pour garder
la densité des gouttes et des volutes de fumée.

Par défaut, le pack utilise le modèle photo `realesrgan-x4plus` pour les ciels et
les particules et le modèle anime pour l’interface. Les panoramas reçoivent une marge de
32 pixels du bord opposé à gauche et à droite. Les images carrées et les
quatre fonds du coucher de soleil gardent leurs bords indépendants.
Ouvrir `extracted/ui/index.html#ciels` pour comparer les résultats.

Après génération, `python -B tools/audit_skies.py` relit les scènes des niveaux
et écrit `extracted/ui/ciels.csv`. Ce contrôle facultatif décompresse plusieurs
gigaoctets. Il associe chaque candidat à un PNG par empreinte ou indique le
motif de conservation. Les variantes LR distinctes restent d’origine. Les
captures PC ont confirmé les textures NXG. Les cartes de réflexion sont exclues.

Pour les dessins des chargements et du choix de chapitre, le traitement compare
la version HD ramenée à la taille d’origine avec la texture du jeu. Il rétablit
les variations fines de luminosité du papier et les hachures perdues, en
atténuant la correction sur les contours très contrastés.

Les deux textures de mer des bilans servent aussi à l’écran titre. Une marge
de 32 pixels prélevée sur le côté opposé avant agrandissement est retirée
ensuite pour préserver les raccords. Les normales et les cartes de réflexion
restent inchangées. Sur le bilan de Pelegosto, le journal confirme le chargement
des deux mers et de la lueur du trésor. Les quatorze autres images de progression
du pack sont vérifiées dans le test Direct3D uniquement.

Dans `stuff/things_nxg.gsc`, la table META associe les noms internes aux DDS
dans leur ordre de stockage. Les cœurs utilisent `heart_full`, `heart_silver`
et `heart_water`. Le jeu colore `icon_greyscale` pour les anneaux. Les séries
`stud_pickup_*` contiennent 32 images chacune en argent, bleu et violet.
La sélection exclut les normales, les masques de scène et les cubemaps.
Les écrans légaux et de démo restent également inchangés.

Après la génération, `python -B tools/ui_inventory.py` produit
`extracted/ui/inventaire-gsc.csv` pour les scènes listées hors boussole.
Il indique le nom interne, la position du DDS, les dimensions, le format et
le PNG associé lorsqu’il existe. La galerie accepte aussi les noms internes
de `stuff/things_nxg.gsc` dans son champ de recherche.

### Installation sur une autre machine Windows

Utiliser Python avec Pillow, NumPy et OpenCV, ainsi qu’un pilote Vulkan.
Décompresser les [binaires Windows de Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.5.0)
dans `build/realesrgan/` pour y placer directement `realesrgan-ncnn-vulkan.exe` et
`models/`. Depuis la racine du dépôt, ces commandes préparent les dépendances.

```powershell
python -m pip install pillow numpy opencv-python
New-Item -ItemType Directory -Force build | Out-Null
Invoke-WebRequest https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip -OutFile build/realesrgan.zip
if ((Get-FileHash build/realesrgan.zip).Hash -ne 'ABC02804E17982A3BE33675E4D471E91EA374E65B70167ABC09E31ACB412802D') { throw 'Archive inattendue' }
Expand-Archive build/realesrgan.zip -DestinationPath build/realesrgan
```

Le traitement fonctionne ensuite hors ligne. Le modèle par défaut est
`realesrgan-x4plus-anime`. Les options `--model realesrgan-x4plus` et
`--model realesr-animevideov3` permettent de comparer les variantes.
`--gpu 0` sélectionne ici la RX 6900 XT. Vérifier le numéro sur une autre
machine dans le fichier `inference.log` du modèle.

## Manettes Xbox et PlayStation

Le remaster privilégie la manette que le jeu voit déjà via XInput 1.3, y compris
avec Steam Input. À défaut, il essaie XInput 1.4 puis SDL 3. Les commandes sont
traduites par position, par exemple Croix correspond à A et Options à Menu.
Le jeu ne demande que les boutons, les axes et les capacités de la manette.
Les gâchettes adaptatives et les effets haptiques DualSense ne sont pas gérés.

1. Sous PowerShell, exécuter `./tools/setup_pads.ps1`. Le script vérifie le
   SHA-256 du SDK SDL officiel puis extrait la version x86 dans `build/`.
2. Lancer `tools\test_pads.bat` pour tester des périphériques virtuels dans le
   processus de test. Les vraies manettes branchées sont ignorées.
3. Copier `build/SDL3.dll` et `build/SDL3-LICENSE.txt` dans le dossier
   `remaster/` du jeu et installer la DLL du mod comme indiqué plus haut.
   Aucun pilote Windows à installer. Sans SDL, XInput reste disponible.

Dans `remaster/remaster.ini`, section `[remaster]`, le réglage `pads` est lu au démarrage.

| Réglage | Fonction |
|---|---|
| `pads=1` | Détection automatique par défaut. Une seule source pour éviter les doubles entrées. |
| `pads=2` | SDL pour tous les joueurs, utile pour associer une Xbox et une DualSense en coop locale. Désactiver Steam Input pour ce jeu en cas de doublon. |
| `pads=0` | Entrées d'origine. |

Dans **Paramètres Effets → Manette → Icônes de manette**, choisir Auto
(`dualsense=2`, par défaut), Xbox (`0`) ou DualSense (`1`). Le choix est commun
aux deux joueurs. Auto suit la première manette détectée. Si Steam Input
présente une DualSense comme une Xbox, choisir DualSense manuellement.
En mode automatique, la manette de test `[dev] pad=1` ne prend la main
qu'en l'absence de manette détectée.

### Barre lumineuse de la DualSense

Bleue pour le joueur 1, verte pour le joueur 2, rouge au dernier cœur. Réglage
**Paramètres Effets → Manette → Lumière de la DualSense**, ou `lightbar=0`.

- Le premier qui appuie devient le joueur 1, quelle que soit sa manette : la couleur suit
  la table du jeu (`Lights` dans `src/menu.h`), pas l'ordre de branchement.
- Steam Input cache la DualSense à SDL par la variable `SDL_GAMECONTROLLER_IGNORE_DEVICES`.
  Avec `pads=1`, le mod l'en retire. Si XInput voit déjà la manette, SDL ne sert qu'à la
  lumière. S'il voit aussi une autre manette, la lumière n'est pas touchée : rien ne dit
  laquelle est la DualSense.
- À la fermeture du jeu, la manette reprend sa lumière habituelle. Si le jeu est tué ou
  plante, elle garde la dernière couleur jusqu'à ce qu'on la débranche.
- Rien avec `pads=0` ou sans SDL.

### Régénérer les touches et les guides

Après l'extraction HD, exécuter `./tools/setup_controls.ps1` sous PowerShell.
Le script récupère [l’illustration du ponton sans texte](https://images.launchbox-app.com/fbf80bf3-4855-4467-b196-b4c6759522a7.jpg)
depuis [LaunchBox](https://gamesdb.launchbox-app.com/games/images/2456-lego-pirates-of-the-caribbean-the-video-game),
vérifie son empreinte et l’agrandit localement si Real-ESRGAN est installé.
Il télécharge aussi les pictogrammes [Kenney Input Prompts](https://kenney.nl/assets/input-prompts)
(CC0), vérifie l'empreinte de l'archive et en extrait les SVG Xbox Series et PlayStation.
Tout reste dans `build/`. Le cadrage reprend celui de l’aide d’origine.
Avec Node.js et Chrome installés, exécuter ensuite
`npm install --prefix build playwright-core` puis `python -B tools/controls.py`.
Le script lit les coordonnées des touches dans les fichiers FT2 du jeu,
produit les PNG ×4 et rafraîchit la galerie. Les guides sont stockés en
4096 × 4096 et prévisualisés en 16:9. Les illustrations et leurs consignes
de génération sont dans `assets/controls/`. La Wii conserve son agrandissement.

Ouvrir `extracted/ui/index.html#commandes` pour comparer les manettes et
les langues. `python -B tools/ui_pack.py` prépare automatiquement les deux
guides dans les 16 variantes de `stuff/text/text.csv` (13 langues, dont
trois ont une seconde variante régionale). Les traductions de cette aide
sont dans `tools/guides.json`. Les archives PC ne fournissent que les images
anglaises. Pour un pack monolingue, ajouter par exemple `--language fr` ou
`--language en` et utiliser un dossier de destination vide pour la distribution.

Copier le pack selon la procédure HD, y compris `guides.txt` et les fichiers
`guide-*.png`. Au lancement, le mod lit la valeur de registre 32 bits
`LanguageVal` du jeu, sans la modifier. Le journal indique le code sélectionné.
Une langue inconnue ou une image absente utilise l’image de base, en anglais
dans le pack multilingue. Seul le guide demandé est chargé en mémoire.

## Rendu

`src/fx.h` double les cibles de rendu du jeu et n'utilise les doubles qu'en mode remaster ; en classique tout passe par les originales.

- Rendu interne à 150 % (2560x1440 -> 3840x2160) puis réduction par `down.hlsl` ; `scale=100..200` dans `[remaster]`, au prochain lancement.
- Exposition automatique : le jeu compte les pixels lumineux au centre de l'image. Le mod ramène ce compte à 150 %, l'échelle pour
  laquelle `grade.hlsl` est réglé : la luminosité ne dépend pas de `scale`.
- Écran partagé : le jeu calcule chaque vue en entier, puis la compose avec un maillage qui couvre sa part de l'écran. Les passes
  du mod sont refaites pour chaque vue et dessinent la composition avec ce maillage.
- Image en 16 bits flottants, ombres 4096 par cascade (1024 à l'origine), filtrage anisotrope 16x.
- `sun.hlsl` (soleil, ombres, reflets), `ao.hlsl` + `blur.hlsl` + `ao_apply.hlsl` (occlusion), `bloom_down.hlsl` + `bloom_up.hlsl` (halo : pyramide HDR
  sur l'image finale, seuil à 2 en lumière linéaire, en remplacement de celui du jeu), `grade.hlsl` (couleurs), `fxaa.hlsl` (anticrénelage).
- `ps_<empreinte>.hlsl` remplace un shader précompilé du jeu, identifié par l'empreinte FNV-1a de son bytecode.
- **Échelle** : un personnage fait environ 0,3 unité. Une pénombre de quelques centièmes suffit à effacer l'ombre des arbres.

## Copies automatiques de la sauvegarde

À chaque lancement, si la partie a changé depuis la dernière copie, le mod la copie dans
`%APPDATA%\DisneyInteractiveStudios\LEGOPirates Backups\<date>_<heure>\`. Les 10 dernières copies sont gardées
(« Copies de la sauvegarde » dans le menu, `backups` dans `[remaster]`, 0 pour désactiver). Elles restent en place après
une désinstallation. Un dossier renommé, par exemple `avant le boss`, n'est jamais effacé.

Pour restaurer une copie :

1. Fermer le jeu.
2. Faire Windows + R et ouvrir `%APPDATA%\DisneyInteractiveStudios`.
3. Par précaution, copier ailleurs le dossier `LEGOPirates\SavedGames`.
4. Ouvrir la copie voulue dans `LEGOPirates Backups`, puis copier son contenu (`Slot1`, etc.) dans `LEGOPirates\SavedGames`
   en remplaçant les fichiers.
5. Relancer le jeu. Si Steam signale un conflit de sauvegarde, garder les fichiers de cet ordinateur.

Si la copie échoue (disque plein, dossier protégé), le jeu démarre quand même et `remaster/remaster.log` le dit. Avec une
option `[dev]`, c'est le profil séparé qui est copié, à côté de lui (`src/backup.h`).

## Développement

Le jeu lancé normalement lit `remaster/remaster.ini`, les réglages du joueur : ne jamais y mettre de section `[dev]` dans le
jeu installé par Steam. Lancé par `tools/dev.sh start`, il lit `remaster/dev.ini` à la place (variable `REMASTER_INI`) :
un essai ne change donc ni le mode de jeu, ni les réglages, ni la sauvegarde du joueur.

Section `[dev]` : `windowed`, `window` (largeur), `level` (ex. `Hub_A`), `pad` (manette virtuelle), `dump`. Elle se règle au
lancement, `tools/dev.sh start level=Hub_B window=1280`, ou avec `tools/dev.sh set pad=1`. Les valeurs sont gardées d'un
lancement à l'autre ; supprimer `dev.ini` les remet à zéro.

Quand le joueur est en partie, `dev.sh` et `tour.sh` refusent d'agir (code 3) au lieu de fermer son jeu.

- `tools/dev.sh` : build, start (jeu muet ; `start son` pour l'entendre), stop, `fx` (recharge les shaders à chaud), shot, log.
- Avec `pad=1`, `pad <boutons> <gx> <gy> <dx> <dy> <images>` dans `remaster/cmd.txt` agit sur la manette virtuelle. `pad2 <boutons> <images>`
  en branche une seconde, pour le joueur 2, et `pad2 off` la débranche. Tenir un bouton 25 images : un appui plus bref peut se perdre.
- `tools/ab.sh <nom>` : original et remaster à trois images d'écart. `tools/tour.sh <niveau>...` : la même chose sur plusieurs niveaux.

### Rendu Vulkan (essai) et mesures

- `tools/dev.sh start vulkan=1` (option `[dev]` de `dev.ini`) fait passer le jeu par [DXVK](https://github.com/doitsujin/dxvk) : copier `x32/d3d9.dll` de l'archive
  officielle dans `remaster/dxvk/`. Sans cette DLL ou sans carte Vulkan 1.3, le jeu démarre en Direct3D 9 ; `remaster.log` dit lequel sert.
  Bilan du 16/12/2026 : on garde Direct3D 9 (plus lent ou égal avec DXVK à 150 %, environ 200 Mo d'adresses en plus) ; chiffres dans le ticket #53.
- `bench <nom> <secondes>` dans `remaster/cmd.txt` mesure images par seconde, saccades, temps de la carte graphique et mémoire.
  Le résultat est dans `remaster.log`, chaque image dans `remaster/bench_<nom>.csv`. Fermer les autres jeux avant de mesurer.
- Mémoire : l'exe est en 32 bits et dispose de 2 Go d'adresses. Sa protection Steam refuse un exe modifié : l'option
  « grandes adresses » (4 Go) le fait quitter au lancement (ticket #50). `remaster.log` note, toutes les 600 images, les
  adresses prises et le plus grand trou libre. Quand ce trou ne suffit plus, le jeu plante (`0xc0000005` dans l'exe).
  `tools/dev.sh start reserve=600` occupe 600 Mo dès le lancement pour reproduire ce manque.

### Sauvegardes séparées

Lancé par les outils, ou dès qu'une option de `[dev]` est active (ni vide, ni à 0), le jeu n'utilise plus `%APPDATA%` mais `remaster/profile/`, dans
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
`tools\test_saves.bat` vérifie la séparation, les refus et la copie automatique avec un faux jeu et un faux `%APPDATA%`.
