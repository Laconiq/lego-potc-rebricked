# LEGO Pirates of the Caribbean : remaster

Règles des agents qui travaillent dans ce dépôt : Claude Code les lit par `CLAUDE.md`, ChatGPT (Codex) directement.

Mod graphique du jeu PC : un proxy `d3d9.dll` qui remplace les shaders, les cibles de rendu et les textures d'interface.
Fonctionnement, compilation et outils : `README.md`. Le mod n'est pas encore publié.

## Configuration des agents

La source est ce fichier et `.claude/` ; `CLAUDE.md` ne fait qu'importer ce fichier. Une règle du projet s'écrit ici, un
skill du projet dans `.claude/skills/<nom>/SKILL.md`. ChatGPT y accède par `python tools/agent-config/sync.py`, à lancer
une fois par clone ou worktree, puis après tout changement de `.claude/agents/`, des hooks ou de `.mcp.json`, et à la
création du premier skill (`--check` dit ce qui n'est plus à jour). `.agents/` et `.codex/` sont générés : jamais modifiés
à la main, jamais commités.

## Branches

- `dev` : la branche de travail. Les commits y vont directement, sans PR.
- `main` : vide jusqu'à la première version. Elle n'avance que sur demande, pour publier.
- Conventional Commits en français, comme l'historique.

## Tickets

Le backlog est la liste des issues de `Laconiq/lego-potc-remaster`. Pas de liste parallèle dans un fichier.

- **Noter** : le skill `create-ticket` du plugin `workflow`, ou `gh issue create` en français avec un label de type et un
  label de domaine. Tout ce qu'on remarque et laisse pour plus tard y va : bug vu en passant, niveau non testé, valeur à
  régler à l'œil.
- **Traiter** : le skill `work` du même plugin (`/work 12`). Configuration : `.claude/toolkit.json` et
  `.claude/toolkit/work.md`.
- **Fermer** : `Closes #12` dans le message de commit ; l'issue se ferme quand le commit arrive sur `dev`.
- Un défaut visible aussi dans le jeu sans le mod porte en plus le label `jeu-original`.
- « Qu'est-ce qu'il reste à faire ? » : répondre depuis `gh issue list`.

## Patch note : à tenir à chaque changement

`CHANGELOG.md` servira de patch note à la sortie. **Toute tâche qui change ce que le joueur voit, entend ou peut faire
le met à jour avant d'être déclarée finie, dans le même commit que le code.**

- **Le point de comparaison est le jeu d'origine**, pas la version d'hier. Corriger un défaut introduit par le mod et
  jamais publié n'ajoute pas de ligne : au besoin, corriger celle de l'effet concerné.
- **Une ligne par effet, toujours à jour.** Si un effet change, modifier sa ligne ; s'il est retiré, la supprimer.
- **« Bugs du jeu d'origine corrigés »** est réservé aux défauts constatés dans le jeu sans le mod (F9 en mode original,
  ou mieux, sans la DLL) : ce sont les tickets `jeu-original` fermés.
- **« En cours »** reçoit ce qui est codé mais pas vérifié en jeu. Monter l'entrée dans « Non publié » après avoir
  regardé une capture avant / après (`tools/ab.sh`).
- **Écrire pour un joueur** : ce qu'il voit d'abord, un chiffre vérifié dans le code si utile. Pas de nom de fichier
  source, de fonction, de shader ni de numéro de ticket.
- **Ne rien y mettre** pour un refactor, un outil de développement ou de la documentation.

À la sortie d'une version, et seulement sur demande : renommer « Non publié » en `## 1.0.0 (AAAA-MM-JJ)`, y résumer sous
« Limites connues » les bugs encore ouverts, et rouvrir une section « Non publié » vide au-dessus. Dès lors, le point de
comparaison devient la dernière version publiée.

## Livraison

- **Un zip et un installateur `.exe`, au même contenu** : le zip pour ceux qui se méfient d'un `.exe`, l'installateur
  pour la facilité. Le pack de textures HD est séparé du mod de base. Les textures sont fournies, pas générées chez le joueur.
- **Ne pas modifier les fichiers du jeu tant qu'une autre solution existe.** Dans l'ordre : remplacer en mémoire par la
  DLL ; sinon, faire lire au jeu un fichier placé dans `remaster/` ; en dernier recours et avec l'accord de Bastien, un
  patcheur qui vérifie la version, sauvegarde l'original et sait le restaurer. Le zip devrait alors contenir ce patcheur.

## Mode classique : pour nous, jamais pour le joueur

- **La version publiée n'a qu'un mode : le remaster.** Qui veut le jeu d'origine désinstalle le mod.
- La bascule original / remaster (F9) sert au développement : comparer, trancher « mod ou jeu d'origine ? », et faire les
  captures avant / après qui montrent ce que le mod apporte. La garder en état de marche dans la version de développement.
- Dans la version publiée, rien ne permet d'y accéder : ni touche, ni ligne de menu, ni réglage de `remaster.ini`.
- Ne pas la présenter comme une fonction du mod : pas dans le patch note, ni sur les pages de publication.

## Lancer le jeu

- **Jamais par Steam** (`steam://…`) : si une copie du jeu tourne déjà, Steam n'en lance pas d'autre et ne dit rien.
  `tools/dev.sh start` lance l'exe en direct avec `SteamAppId=311770`, et plusieurs copies peuvent tourner ensemble.
- **Toujours sans le son** : Bastien ne doit pas entendre chaque essai. `tools/dev.sh start` coupe le son du jeu, et de lui
  seul. Pour une copie isolée, passer par `tools/play_muted.ps1 <exe>` (avec `SteamAppId=311770`), jamais par l'exe nu.
  `tools/dev.sh start son` seulement si l'essai porte sur le son, ou si Bastien demande à l'entendre.
- Une session qui a besoin de son propre jeu travaille dans un worktree et une copie isolée, avec un exe renommé, pour
  que `tools/dev.sh stop` ne ferme que le sien.
- Un réglage du joueur est une ligne de la table `g_opts` (`src/menu.h`) : elle est affichée, lue et sauvegardée.

## À savoir

- **Un essai ne doit jamais pouvoir remplir le disque** (290 Go écrits par erreur le 16/12/2026). Tout script d'essai Python
  commence par `import garde; garde.limite()` ; toute autre commande d'essai qui écrit des fichiers, même jetable, se lance par
  `python tools/garde.py <commande>`. Au-delà de 2 Go écrits, de 10 Go perdus sur le disque ou de 10 minutes, tout est arrêté.
  Relever une limite seulement si l'essai en a besoin. Fichier géant factice : `fsutil file seteof` sur un fichier creux, jamais
  `truncate()`, qui écrit vraiment les zéros.
- Plusieurs sessions travaillent souvent dans ce dossier en même temps. Relire un fichier juste avant de le modifier, ne
  committer que ses propres changements (`git commit -- <fichiers>`), ne jamais annuler ceux qu'on ne reconnaît pas, ne
  jamais changer la branche du dossier principal.
- `extracted/`, `captures/`, `backup/` et `build/` contiennent du contenu du jeu ou en dérivent : ne jamais les committer.
- **Le jeu installé reste jouable normalement par Bastien.** Ne jamais mettre de section `[dev]` dans son `remaster.ini` :
  lancer les essais par `tools/dev.sh start [clé=valeur...]`, qui utilise `remaster/dev.ini`. Si l'outil répond « le joueur
  est en partie », attendre ou utiliser une copie isolée du jeu, ne pas fermer son jeu.
- **La sauvegarde du joueur (partie à 100 %) est intouchable.** Elle est dans
  `%APPDATA%/DisneyInteractiveStudios/LEGOPirates/SavedGames`, partagée par toutes les copies du jeu sans
  option `[dev]`. Avec une option `[dev]`, le jeu utilise `remaster/profile/` et `tools/saves.sh` range et restaure des
  états nommés (`README.md`). Avant de sauvegarder pendant un essai, vérifier que `remaster.log` commence par
  `sauvegardes separees` : une DLL plus ancienne écrit encore dans la vraie partie. Copies de secours à ne jamais modifier : `backup/saves/2026-12-16_100pourcent/` et
  `Documents/Sauvegardes LEGO Pirates/`.
