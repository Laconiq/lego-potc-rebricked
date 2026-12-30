"""Everything the Blender importer reads, as FBX files: characters, animations, models and scenes. Guide: docs/blender-editor.md.

    python -B tools/extract_fbx.py plan                      what would be written, by kind
    python -B tools/extract_fbx.py run [--only <regex>] [--kind characters,animations,models,scenes,cutscenes] [--jobs 6]

One Blender per file (tools/blender_editor.py import ... --fbx), several at once. Written under extracted/fbx/, the
archive path kept:

- characters/<definition>.fbx   a character as its definition (.cd) dresses it, with the clips of its own packs;
- animations/<pack>.fbx         a pack shared by several characters (chars/*/sharedanims), once, on the first
                                character that lists it: the bones have the same names on every character of that
                                skeleton, so its actions play on the others;
- models/<model>.fbx            a character file (.ghg) no readable definition uses, bare, with the packs beside it;
- scenes/<scene>.fbx            a scene (.gsc): the levels, the props, the hats;
- cutscenes/<cutscene>.fbx      a cutscene (.cu2) as one animation: its actors, its props and its cameras, without
                                the set (a scene of its own, named in extracted/cutscenes/cutscenes.tsv) nor the cuts.

A file already there is kept (delete it to make it again). report.tsv lists every file with its result and the last
line Blender printed when it failed.
"""
import guard; guard.limit(gb=80, space=80, minutes=720)  # noqa: E702 (the whole game is some tens of GB of FBX)

import argparse
import concurrent.futures
import pathlib
import re
import subprocess
import sys
import time

import an3
import chardef
import dat
import nu20

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "extracted" / "fbx"
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"


def shared(pac):
    return "/sharedanims/" in pac


def plan():
    """[(kind, output path under OUT, what to import, [packs])]"""
    dat.load("chars/creatures/lego_horse/lego_horse.cd")
    paths = sorted(dat.A)
    pacs = [p for p in paths if p.endswith(".pac")]
    by_name = {}
    for p in pacs:
        by_name.setdefault(p.rsplit("/", 1)[-1][:-4], []).append(p)
    jobs, used_models, used_packs, owner = [], set(), set(), {}
    for cd in (p for p in paths if p.endswith(".cd")):
        try:
            d = chardef.Definition(dat.load(cd))
        except ValueError:
            continue
        model = chardef.archive_path(d.model, "_nxg.ghg")
        if model not in dat.A:
            continue
        used_models.add(model)
        # two families share a pack name (Common_Shared of the minifigs, 114 joints, and of the small characters,
        # 87): a shared set is the pack of the character's own family (chars/<family>/sharedanims) when it has one
        family = "/".join(cd.split("/")[:2]) + "/sharedanims/"
        named = [by_name.get(s.lower(), []) for s in d.anim_sets]
        sets = [p for packs in named for p in ([q for q in packs if q.startswith(family)] or packs)]
        own = [p for p in sets if not shared(p)]
        used_packs.update(own)
        for p in sets:
            if shared(p):
                owner.setdefault(p, cd)
        jobs.append(("characters", cd[:-3], cd, own))
    joints = {}

    def joint_count(model):
        if model not in joints:
            s = nu20.skeletons(dat.load(model))
            joints[model] = len(s[0]["joints"]) if s else 0
        return joints[model]

    for pac in (p for p in pacs if shared(p)):
        clips = an3.clips(dat.load(pac))
        if not clips:
            continue
        need = an3.Clip(an3.inflate(next(iter(clips.values())))).joints
        model_of = lambda c: chardef.archive_path(chardef.Definition(dat.load(c)).model, "_nxg.ghg")  # noqa: E731
        cd = owner.get(pac)
        if cd is None:  # listed by no definition: a character that plays its neighbours, if the skeleton fits
            top = pac.split("/sharedanims/")[0] + "/"
            cd = next((c for q, c in sorted(owner.items()) if q.startswith(top) and joint_count(model_of(c)) == need),
                      None)
        if cd is None or joint_count(chardef.archive_path(chardef.Definition(dat.load(cd)).model, "_nxg.ghg")) != need:
            jobs.append(("animations", pac[:-4], None, [pac]))  # no character to play it on: reported
            continue
        jobs.append(("animations", pac[:-4], cd, [pac]))
    for model in (p for p in paths if p.endswith("_nxg.ghg") and p not in used_models):
        folder = model.rsplit("/", 1)[0] + "/"
        beside = [p for p in pacs if p.startswith(folder) and p not in used_packs and an3.clips(dat.load(p))]
        jobs.append(("models", model[:-8], model, beside))
    for scene in (p for p in paths if p.endswith("_nxg.gsc")):
        jobs.append(("scenes", scene[:-8], scene, []))
    # the standard-graphics copy (_lr.gsc) of a scene that has no other: 15 hats and hair (docs/nu20.md)
    for scene in (p for p in paths if p.endswith("_lr.gsc") and p[:-7] + "_nxg.gsc" not in dat.A):
        jobs.append(("scenes", scene[:-7], scene, []))
    for take in (p for p in paths if p.endswith("_pc.cu2")):
        jobs.append(("cutscenes", take[4:-7], take, []))
    return jobs


def run_one(job):
    kind, name, source, packs = job
    out = OUT / kind / (name + ".fbx")
    if out.exists() and out.stat().st_size:
        return job, "kept", ""
    if source is None:
        return job, "skipped", "no character lists this pack with a skeleton of its size"
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part.fbx")
    cmd = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
           str(ROOT / "tools" / "blender_editor.py"), "--", "import", source, "--fbx", str(part)]
    for p in packs:
        cmd += ["--anims", p]
    if kind == "cutscenes":
        cmd.append("--no-set")
    start = time.time()
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, errors="replace", timeout=3600)
    except subprocess.TimeoutExpired:
        return job, "failed", "more than an hour"
    if r.returncode or not part.exists():
        lines = [x for x in (r.stdout + r.stderr).splitlines() if x.strip() and not x.startswith(("Blender ", "Error: script"))]
        errors = [x for x in lines if re.search(r"Error|error:", x)]
        part.unlink(missing_ok=True)
        return job, "failed", (errors or lines or ["?"])[-1].strip()[:200]
    part.replace(out)
    return job, "written", f"{out.stat().st_size / 2**20:.1f} MB in {time.time() - start:.0f} s"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=("plan", "run"))
    p.add_argument("--only", help="a regular expression on the output path")
    p.add_argument("--kind", default="characters,animations,models,scenes,cutscenes")
    p.add_argument("--jobs", type=int, default=6)
    p.add_argument("--out", help="the folder to write under (default: extracted/fbx of this repository)")
    a = p.parse_args()
    global OUT
    OUT = pathlib.Path(a.out).resolve() if a.out else OUT
    jobs = [j for j in plan() if j[0] in a.kind.split(",") and (not a.only or re.search(a.only, f"{j[0]}/{j[1]}", re.I))]
    if a.cmd == "plan":
        for kind in a.kind.split(","):
            mine = [j for j in jobs if j[0] == kind]
            print(kind, len(mine), "files,", sum(len(j[3]) for j in mine), "packs;", sum(j[2] is None for j in mine),
                  "without a source")
            for j in mine[:3]:
                print("   ", j[1], "<-", j[2], j[3][:3])
        return
    OUT.mkdir(parents=True, exist_ok=True)
    counts, rows, start = {}, [], time.time()
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for n, (job, result, note) in enumerate(pool.map(run_one, jobs), 1):
            counts[result] = counts.get(result, 0) + 1
            rows.append(f"{job[0]}\t{job[1]}\t{result}\t{note}")
            if result == "failed" or n % 25 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} {counts} {time.time() - start:.0f} s", "|", job[1], result, note, flush=True)
    report = OUT / "report.tsv"
    old = {tuple(x.split("\t")[:2]): x for x in report.read_text(encoding="utf-8").splitlines()} if report.exists() else {}
    old.update({tuple(x.split("\t")[:2]): x for x in rows})
    report.write_text("\n".join(old[k] for k in sorted(old)) + "\n", encoding="utf-8")
    print("report", report, counts)


if __name__ == "__main__":
    main()
