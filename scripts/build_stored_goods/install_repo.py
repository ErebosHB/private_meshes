"""Copy built stored-goods models into objects/articulated/stored-goods/ in the repository form.

  python install_repo.py 170 171 172 173

Reads out/<id>/<id>-<slug>/ (from sim.py, blend_build.py and `package.py files`) and writes
objects/articulated/stored-goods/<id>-<slug>/ with the credited README.md and NOTICE.md and a
LICENSE.txt, adds or replaces the entries in objects/articulated/collection.json and rewrites
the category README. Afterwards regenerate semantics.json:
  annotate_semantics.py --write-semantics <ids>
"""
import json
import shutil
import sys
from pathlib import Path

from package import joints_frames, rest_size
from specs import ADDED, BY_ID, PIECES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARTICULATED = ROOT / "objects" / "articulated"
KEY = "stored-goods"
AUTHOR = "Yannick Schröder"
CATEGORY = dict(
    key=KEY, code="SG", title="Stored Goods", group="Kitchen & Appliances",
    blurb="Packaged pantry goods whose contents are loose bodies: open the carton and tip it to pour them out.",
    added=ADDED)
LICENSE = f"""BSD 3-Clause License

Copyright (c) 2026, {AUTHOR}
All rights reserved.
"""
SKIP = {"model.blend1"}

LIBRARY_CREDIT = "Original <OWNER> concept model. Principal author and design direction: <AUTHOR>."
LIBRARY_REUSE = "Copy this entire folder, including its notices, for an authorized reuse."
REPO_CREDIT = f"Original concept model by {AUTHOR}."
REPO_REUSE = "Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy."


def license_text():
    # same wording as the other folders that carry this author's licence
    ref = ARTICULATED / "containers-boxes" / "139-attached_lid_container" / "LICENSE.txt"
    return ref.read_text(encoding="utf-8") if ref.is_file() else LICENSE


def notice(spec):
    return (f"# Notice: {spec['name']}\n\n"
            f"{REPO_CREDIT}\n\n"
            "Typology drawn from common retail packaging; no catalogue or product was copied.\n"
            "This model is not a replica of, or affiliated with, any manufacturer's or retailer's product,\n"
            "and carries no brand names, logos or product graphics.\n\n"
            f"Copyright (c) 2026, {AUTHOR}. Licensed under the BSD 3-Clause License (SPDX: BSD-3-Clause), see\n"
            "LICENSE.txt in this folder. Keep this NOTICE.md and LICENSE.txt with every copy.\n")


def install(sid):
    spec = BY_ID[sid]
    name = f"{sid}-{spec['slug']}"
    src = HERE / "out" / sid / name
    dst = ARTICULATED / KEY / name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for f in sorted(src.rglob("*")):
        if f.is_file() and f.name not in SKIP:
            (dst / f.relative_to(src)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst / f.relative_to(src))
    readme = (src / "README.md").read_text(encoding="utf-8")
    assert LIBRARY_CREDIT in readme and LIBRARY_REUSE in readme, f"{name}: unexpected README credit lines"
    (dst / "README.md").write_text(readme.replace(LIBRARY_CREDIT, REPO_CREDIT).replace(LIBRARY_REUSE, REPO_REUSE),
                                   encoding="utf-8")
    (dst / "NOTICE.md").write_text(notice(spec), encoding="utf-8")
    (dst / "LICENSE.txt").write_text(license_text(), encoding="utf-8")
    contents = json.loads((src / "contents.json").read_text())
    links, js, fs, _ = joints_frames(spec)
    counts = {}
    for j in js:
        counts[j["type"]] = counts.get(j["type"], 0) + 1
    size = rest_size(spec)
    return dict(
        slug=spec["slug"], name=spec["name"], desc=spec["desc"].format(count=contents["count"]), size=size,
        joints=js, frames=fs, id=sid, category=KEY, added=ADDED,
        fingerprint=dict(type=spec["type"], joints=counts, size_m=size), variant_of=None,
        folder=f"{KEY}/{name}",
        contents=dict(piece=PIECES[spec["piece"]]["label"], count=contents["count"],
                      piece_model="piece.urdf", poses="contents.json", mass_total_kg=contents["mass_total"]))


def motion_text(joints):
    words = {"prismatic": "slides", "revolute": "hinges", "continuous": "spins"}
    counts = {}
    for j in joints:
        counts[j["type"]] = counts.get(j["type"], 0) + 1
    return ", ".join(f"{n}× {words[t]}" for t, n in counts.items()) or "none"


def category_readme(objects):
    rows = []
    for o in objects:
        w, d, h = (round(v * 100) for v in o["size"])
        folder = o["folder"].split("/", 1)[1]
        rows.append(f'| <img src="./{folder}/renders/rest.webp" width="160"> | <img src="./{folder}/renders/open.webp" width="160"> '
                    f'| **[#{o["id"]} {o["name"]}](./{folder}/)**<br>{o["desc"]} | {w} × {d} × {h} | {motion_text(o["joints"])} '
                    f'| {len(o["frames"])} | {o["contents"]["count"]} × {o["contents"]["piece"]} |')
    return "\n".join([
        f"# {CATEGORY['title']}", "", CATEGORY["blurb"], "",
        f"{len(objects)} objects. Each folder holds `model.blend`, `model.urdf`, `assets/*.glb`, the model's `README.md` and "
        "`NOTICE.md`, and two renders (`renders/rest.webp` closed, `renders/open.webp` mid-pour from the physics check).", "",
        "The contents are loose bodies, not links of `model.urdf`: `piece.urdf` is one piece and `contents.json` lists the "
        "settled pose of every piece in the carton's body frame, so a simulator spawns one `piece.urdf` per pose. "
        "`simulate_pour.py` (PyBullet) tips the carton to an angle and counts what pours out; each README lists the measured "
        "results. The models are built by `scripts/build_stored_goods/`.", "",
        "| Closed | Pouring | Object | Size W × D × H (cm) | Moving joints | Interaction frames | Contents |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        *rows, "", "[← All categories](../)", ""])


def main(ids):
    objects = [install(i) for i in ids]
    path = ARTICULATED / "collection.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["objects"] = [o for o in data["objects"] if o["id"] not in ids] + objects
    data["objects"].sort(key=lambda o: int(o["id"]))
    mine = [o for o in data["objects"] if o["category"] == KEY]
    data["categories"] = [c for c in data["categories"] if c["key"] != KEY] + [dict(CATEGORY, count=len(mine))]
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (ARTICULATED / KEY / "README.md").write_text(category_readme(mine), encoding="utf-8")
    print(f"installed {', '.join(ids)}; {KEY} has {len(mine)} objects; collection has {len(data['objects'])}")


if __name__ == "__main__":
    main(sys.argv[1:])
