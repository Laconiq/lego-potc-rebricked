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

- `tools/dev.sh`, `ab.sh` et `tour.sh` agissent sur le dossier qui les contient : lancés depuis un worktree, ils compilent
  ses sources et rangent les images dans ses `captures/`. `tools/saves.sh` garde exprès une seule bibliothèque de
  sauvegardes, dans le dossier principal : elle survit au retrait du worktree.
- Le jeu installé par Steam est partagé, et `tools/dev.sh build` y copie la DLL et les shaders : avant de l'utiliser ou de
  relancer le jeu, vérifier qu'il ne tourne pas pour une autre session (`Get-Process LEGOPirates`). S'il tourne, demander.
- Dans l'ordre : `tools/dev.sh build`, `start`, puis `tools/ab.sh <nom>` et **ouvrir** `captures/<nom>_ab.jpg`.
  Après un changement de shader seul, `tools/dev.sh fx` recharge à chaud et affiche les erreurs.

## Avant de fermer le ticket

1. `CHANGELOG.md` à jour si le joueur voit une différence (règles dans `AGENTS.md`).
2. `Closes #<n>` dans le message du commit, puis vérifier que l'issue est fermée et retirer le label `en-cours`.
