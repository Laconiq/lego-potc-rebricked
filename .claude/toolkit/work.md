# work : spécificités du remaster

## Où travailler

Le dossier principal reste sur `dev` et sert souvent à plusieurs sessions : on n'y change jamais de branche. S'il contient
des changements qu'on ne reconnaît pas, travailler dans un worktree :

```bash
git fetch origin
git worktree add ../lego-potc-<id> -b <branche> origin/dev
```

Pour livrer depuis ce worktree, sans PR : `git fetch origin && git rebase origin/dev`, revérifier, puis
`git push origin HEAD:dev`. Retirer ensuite le worktree et la branche. Le dossier principal rattrape avec
`git merge --ff-only origin/dev` ; si git refuse à cause de changements en cours, ne pas forcer et le signaler.

## Compiler et voir

- `tools/dev.sh` et `tools/ab.sh` contiennent le chemin du dossier principal : lancés depuis un worktree, ils compilent et
  installent le dossier principal. Dans un worktree, lancer son propre `build.bat`.
- Le jeu installé par Steam est partagé : avant d'y copier une DLL ou de le relancer, vérifier qu'il ne tourne pas pour une
  autre session (`Get-Process LEGOPirates`). S'il tourne, demander.
- Dossier principal : `tools/dev.sh build`, `start`, puis `tools/ab.sh <nom>` et **ouvrir** `captures/<nom>_ab.jpg`.
  Après un changement de shader seul, `tools/dev.sh fx` recharge à chaud et affiche les erreurs.

## Avant de fermer le ticket

1. `CHANGELOG.md` à jour si le joueur voit une différence (règles dans `AGENTS.md`).
2. `Closes #<n>` dans le message du commit, puis vérifier que l'issue est fermée et retirer le label `en-cours`.
