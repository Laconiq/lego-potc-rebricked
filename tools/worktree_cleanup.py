"""Removes a worktree once its work is on dev, with its branch and its isolated game copy.

From the main folder:
  python tools/worktree_cleanup.py ../lego-potc-12        after delivering that worktree's work to dev
  python tools/worktree_cleanup.py --sweep [--dry-run]    leftovers of earlier sessions (start of /work)

A worktree is removed only if nothing would be lost: every commit of its HEAD is on origin/dev (`git cherry`, so a
rebased commit counts), `git status` is empty and no game runs from it. --sweep also leaves alone a worktree or folder
touched in the last --hours (6), and the print lab worktree. In order:
  1. captures/ of the worktree move to captures/<worktree>/ in the main folder (ignored files die with the worktree);
  2. every junction and symlink inside is removed on its own, so that its target (extracted/, build/ui, .claude/skills)
     is never emptied;
  3. `git worktree remove` (never --force), then what git leaves behind;
  4. the local branch, and the remote one if it is merged too;
  5. the isolated game copy next to it, `<worktree>-game` (hard links: the installed game keeps its files).
--sweep also deletes the `lego-potc-*` folders git no longer knows: an orphan game copy, or a shell left with only
generated files (.agents/). Any other orphan is reported, not deleted.
"""
import argparse
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

MAIN = Path(__file__).resolve().parent.parent
KEEP = {"lego-potc-print-tests"}  # docs/print-lab.md
GENERATED = {".agents", ".codex"}


def git(*args, cwd=MAIN, check=True):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def is_link(p):
    st = os.lstat(p)
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def links_and_newest(root):
    """Junctions/symlinks under root (not followed) and the newest modification time of the rest."""
    links, newest, stack = [], 0.0, [root]
    while stack:
        d = stack.pop()
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        for e in entries:
            try:
                if is_link(e.path):
                    links.append(e.path)
                    continue
                newest = max(newest, e.stat(follow_symlinks=False).st_mtime)
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
            except OSError:
                pass
    return links, newest


def unlink(p):
    if os.path.isdir(p):
        os.rmdir(p)  # removes the junction itself, never its target
    else:
        os.unlink(p)


def running_under(paths):
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Process | ForEach-Object { $_.Path }"],
                         capture_output=True, text=True).stdout
    roots = [norm(p) + os.sep for p in paths]
    return sorted({l.strip() for l in out.splitlines() if l.strip() and any(norm(l.strip()).startswith(r) for r in roots)})


def worktrees():
    """[(path, branch or None)] of the linked worktrees, main folder excluded."""
    result, path, branch = [], None, None
    for line in git("worktree", "list", "--porcelain").splitlines() + [""]:
        if line.startswith("worktree "):
            path, branch = line[9:], None
        elif line.startswith("branch refs/heads/"):
            branch = line[18:]
        elif not line and path:
            if norm(path) != norm(MAIN):
                result.append((Path(path), branch))
            path = None
    return result


def unmerged(ref):
    return [l for l in git("cherry", "origin/dev", ref).splitlines() if l.startswith("+")]


def remove_tree(p, dry):
    links, _ = links_and_newest(p)
    for l in links:
        print(f"    link removed: {l}")
        if not dry:
            unlink(l)
    if not dry:
        shutil.rmtree(p, onerror=lambda f, x, e: (os.chmod(x, stat.S_IWRITE), f(x)))


def clean(wt, branch, sweep, hours, dry):
    name = wt.name
    copy = wt.parent / f"{name}-game"
    print(f"{name} ({branch or 'detached'})")
    if name in KEEP:
        return print("  kept: long-lived worktree")
    if not wt.exists():
        print("  folder gone, pruning git's record")
        if not dry:
            git("worktree", "prune")
        return
    head = git("rev-parse", "HEAD", cwd=wt)
    if left := unmerged(head):
        return print(f"  kept: {len(left)} commit(s) not on origin/dev")
    if dirty := git("status", "--porcelain", cwd=wt):
        return print(f"  kept: {len(dirty.splitlines())} uncommitted change(s)")
    if procs := running_under([wt, copy]):
        return print(f"  kept: running from it: {', '.join(procs)}")
    links, newest = links_and_newest(wt)
    if sweep and time.time() - newest < hours * 3600:
        return print(f"  kept: touched {(time.time() - newest) / 3600:.1f} h ago, maybe by another session")

    caps = wt / "captures"
    if caps.is_dir() and any(caps.iterdir()):
        dest = MAIN / "captures" / name
        n = 2
        while dest.exists():
            dest, n = MAIN / "captures" / f"{name}-{n}", n + 1
        print(f"  captures moved to {dest}")
        if not dry:
            shutil.move(str(caps), str(dest))
    for l in links:
        print(f"  link removed: {l}")
        if not dry:
            unlink(l)
    print("  worktree removed")
    if not dry:
        git("worktree", "remove", str(wt))
        if wt.exists():
            remove_tree(wt, dry)
    if branch:
        print(f"  branch {branch} deleted")
        if not dry:
            git("branch", "-D", branch)
        if git("ls-remote", "--heads", "origin", branch):
            git("fetch", "origin", branch, check=False)
            if unmerged(f"origin/{branch}"):
                print(f"  remote branch {branch} kept: it holds commits not on dev")
            else:
                print(f"  remote branch {branch} deleted")
                if not dry:
                    git("push", "origin", "--delete", branch)
    if copy.exists():
        print(f"  isolated copy {copy.name} deleted")
        remove_tree(copy, dry)


def orphans(known, hours, dry):
    for d in sorted(MAIN.parent.glob("lego-potc-*")):
        if not d.is_dir() or norm(d) in known or norm(d) == norm(MAIN) or d.name in KEEP:
            continue
        links, newest = links_and_newest(d)
        top = {e.name for e in d.iterdir()}
        game_copy = d.name.endswith("-game") and (d / "GAME.DAT").exists()
        shell = top <= GENERATED
        if not (game_copy or shell):
            print(f"{d.name}: not a worktree, left alone ({', '.join(sorted(top)[:5])})")
            continue
        if game_copy and norm(d.parent / d.name[:-5]) in known:
            continue  # belongs to a worktree still there
        if time.time() - newest < hours * 3600:
            print(f"{d.name}: kept, touched {(time.time() - newest) / 3600:.1f} h ago")
            continue
        if procs := running_under([d]):
            print(f"{d.name}: kept, running from it: {', '.join(procs)}")
            continue
        print(f"{d.name}: {'orphan game copy' if game_copy else 'empty shell'} deleted")
        remove_tree(d, dry)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("worktrees", nargs="*", help="worktree folders to remove")
    ap.add_argument("--sweep", action="store_true", help="every leftover worktree and folder")
    ap.add_argument("--hours", type=float, default=6, help="--sweep spares what was touched more recently")
    ap.add_argument("--dry-run", action="store_true", help="say what would go, change nothing")
    a = ap.parse_args()
    if not a.worktrees and not a.sweep:
        ap.error("name a worktree or pass --sweep")
    git("fetch", "origin", "dev")
    listed = worktrees()
    known = {norm(p) for p, _ in listed}
    for target in a.worktrees:
        match = [(p, b) for p, b in listed if norm(p) == norm(target)]
        if not match:
            sys.exit(f"{target}: not a worktree of this repository")
        clean(*match[0], sweep=False, hours=a.hours, dry=a.dry_run)
    if a.sweep:
        for p, b in listed:
            if norm(p) not in {norm(t) for t in a.worktrees}:
                clean(p, b, sweep=True, hours=a.hours, dry=a.dry_run)
        orphans({norm(p) for p, _ in worktrees()} if not a.dry_run else known, a.hours, a.dry_run)
    if not a.dry_run:
        git("worktree", "prune")


if __name__ == "__main__":
    main()
