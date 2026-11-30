"""Write URDFs, README, NOTICE, contents.json and the zip for each carton, and the library data entries.

  python package.py files <id>...            -> out/<id>/<id>-<slug>/ complete, zip + base64 in library/models/
  python package.py data <assets.json> <id>... -> library/data/stored-goods.json and collections.json entry
"""
import base64
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path

from specs import ADDED, BY_ID, PIECES, T_COL, T_VIS, build_carton, inertial_from_boxes, piece_inertia
from urdf_gen import carton_urdf, piece_urdf

HERE = Path(__file__).resolve().parent
LIB = HERE / "out" / "library"
KEY = "stored-goods"


def nn_of(spec):
    return f"{[s for s in BY_ID].index(spec['id']) + 1:02d}"


def rest_size(spec):
    links, _, _ = build_carton(spec)
    pts = []
    for link in links:
        o = link.joint["xyz"] if link.joint else (0, 0, 0)
        for c, s, _ in link.vis:
            for k in (-1, 1):
                pts.append([o[i] + c[i] + k * s[i] / 2 for i in range(3)])
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return [round(hi[i] - lo[i], 3) for i in range(3)]


def describe(spec, contents):
    return spec["desc"].format(count=contents["count"])


def joints_frames(spec):
    links, frames, pour = build_carton(spec)
    js = [dict(name=f"{l.name}_joint", type=l.joint["type"], lower=l.joint["lower"], upper=l.joint["upper"],
               inspect=l.joint["inspect"]) for l in links if l.joint]
    fs = [dict(name=n, link=parent, purpose=purpose) for n, parent, _, purpose in frames]
    return links, js, fs, pour


def fmt_q(v):
    return f"{v:g}"


def piece_text(spec):
    p = PIECES[spec["piece"]]
    kind, *dims = p["col"]
    if kind == "box":
        d = " × ".join(f"{v * 1000:g}" for v in dims[0])
        geo = f"box collision {d} mm"
    else:
        geo = f"cylinder collision {dims[0] * 2000:g} mm across, {dims[1] * 1000:g} mm long"
    return f"one {p['label']} ({geo}, {p['mass'] * 1000:g} g)"


def readme(spec, contents, pour):
    slug = spec["slug"]
    links, js, fs, pr = joints_frames(spec)
    body_boxes = [b for l in links for b in l.vis if b[2] != "film"]
    carton_mass = sum(inertial_from_boxes([b for b in l.vis if b[2] != "film"])[0] for l in links)
    n = contents["count"]
    piece = PIECES[spec["piece"]]
    closure = {"tuck_lid_dust_flaps": "the lid, its tuck tongue and each dust flap",
               "tuck_lid": "the lid and its " + ("skirt" if spec.get("skirt") else "tuck tongue"),
               "pour_flap": "the glued top panel and the pour flap"}[spec["closure"]]
    opening = {"pour_flap": "pour flap", "tuck_lid_dust_flaps": "open top", "tuck_lid": "open top"}[spec["closure"]]
    direction = "right (about +Y)" if pr["axis"] == (0, 1, 0) else "forward (about +X)"
    lid_word = "flap" if spec["closure"] == "pour_flap" else "lid"
    L = []
    L += [f"# {spec['name']}", "", describe(spec, contents), ""]
    L += ["Original <OWNER> concept model. Principal author and design direction: <AUTHOR>.",
          "Typology drawn from common retail packaging; not a replica of, or affiliated with, any manufacturer's product.", ""]
    L += ["`model.blend` is editable in Blender 4.0 or newer. Its timeline shows closed/rest at frame 1,",
          "an inspection pose at frame 60, and closed/rest again at frame 120.",
          "`model.urdf` loads independently using only local `assets/*.glb` files.",
          "Copy this entire folder, including its notices, for an authorized reuse.", ""]
    L += ["Coordinates are metres, Z up, front toward negative Y. Origin at floor level, centre of the footprint.",
          "Use a unique URDF parser prefix for each instance.",
          f"Collision uses one {T_COL * 1000:g} mm box per wall, the bottom, {closure}, with each outer face flush with the board, "
          f"so the carton is hollow and the contents can leave only through the {opening}.",
          f"Masses/inertias are approximate model parameters (board {T_VIS * 1000:g} mm at 700 kg/m³: carton {carton_mass * 1000:.0f} g; "
          f"contents {contents['mass_total'] * 1000:.0f} g), not manufacturer specifications.", ""]
    L += ["## Contents", "",
          f"The contents are not part of `model.urdf`: every piece is its own free body. `piece.urdf` is {piece_text(spec)}.",
          f"`contents.json` lists {n} resting poses (`x y z qx qy qz qw`) in the `{slug}_body` frame. They come from pouring the pieces "
          f"into the open carton in PyBullet, letting them settle and closing the {lid_word}, so none overlap and all clear the closure.",
          f"Place the carton, then spawn one `piece.urdf` per pose, each with its own prefix. In `model.blend` the pieces are separate objects "
          f"in the `{slug}_contents` collection, sharing one mesh.",
          "`simulate_pour.py` (PyBullet) loads all of this, opens or closes the carton, tips it to an angle and prints how many pieces poured out.", ""]
    L += ["## Pouring", "",
          f"Measured with `simulate_pour.py` settings: carton held by its body and lifted {pour['lift'] * 100:g} cm, tipped {direction} about its centre over 1.5 s "
          f"(2 s when closed), then held for 2.5 s (1.5 s when closed); 480 Hz, friction 0.5.", "",
          "| Held at | Closure | Poured out |", "| --- | --- | --- |",
          f"| 180° | closed | {pour['closed_inverted_out']} of {n} |"]
    for r in pour["open"]:
        L.append(f"| {r['angle']}° | open | {r['out']} of {n} ({r['fraction'] * 100:.0f}%) |")
    L += ["", f"The open render shows the carton mid-pour at {pour['snapshot']['angle']}° from the same simulation, "
          f"with the {lid_word} at its inspection position.", ""]
    L += ["## Moving parts", "", "| Joint | Motion | Inspection position |", "| --- | --- | --- |"]
    for j in js:
        L.append(f"| `{j['name']}` | {j['type']} | {fmt_q(j['inspect'])} |")
    L += ["", "## Interaction frames", "", "| Frame | Attached to | Purpose |", "| --- | --- | --- |"]
    for f in fs:
        L.append(f"| `{f['name']}` | `{f['link']}` | {f['purpose']} |")
    L += ["", f"`pour_edge` marks the middle of the edge the contents leave over when the carton is tipped {direction.split(' ')[0]}.", ""]
    extra = {"cereal_pillow": "the liner bag, crumbs and dust", "penne": "breakage, starch dust and the hollow bore of each penne",
             "noodle_nest": "nests breaking apart or tangling", "sugar_cube": "crumbling, sugar dust and moisture"}[spec["piece"]]
    L += [f"The URDF supplies geometry, articulation and frames. It does not model board bending, creases or glue, {extra}, "
          f"or a catch that holds the {lid_word} shut: keep its joint at 0 with a position controller to carry the carton closed."]
    return "\n".join(L) + "\n"


def notice(spec):
    return (f"# Notice: {spec['name']}\n\n"
            "Original <OWNER> concept model. Principal author and design direction: <AUTHOR>.\n\n"
            "Typology drawn from common retail packaging; no catalogue or product was copied.\n"
            "This model is not a replica of, or affiliated with, any manufacturer's or retailer's product,\n"
            "and carries no brand names, logos or product graphics.\n\n"
            "Copy this entire folder, including this notice, for an authorized reuse.\n")


def files(sid):
    spec = BY_ID[sid]
    d = HERE / "out" / sid
    folder = d / f"{sid}-{spec['slug']}"
    contents = json.loads((d / "contents.json").read_text())
    pour = json.loads((d / "pour.json").read_text())
    links, js, fs, pr = joints_frames(spec)
    (folder / "model.urdf").write_text(carton_urdf(spec))
    (folder / "piece.urdf").write_text(piece_urdf(spec))
    contents = dict(contents)
    poses = contents.pop("poses")
    contents.update(width=spec["W"], depth=spec["D"], height=spec["H"], lift=pour["lift"], pour_axis=list(pr["axis"]),
                    open_joints={j["name"]: j["inspect"] for j in js}, poses=poses)
    (folder / "contents.json").write_text(json.dumps(contents, indent=1).replace("\n   ", " ").replace("\n  ]", "]"))
    shutil.copy(HERE / "simulate_pour.py", folder / "simulate_pour.py")
    (folder / "README.md").write_text(readme(spec, contents, pour))
    (folder / "NOTICE.md").write_text(notice(spec))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file() and "renders" not in f.parts and f.suffix != ".blend1":
                z.write(f, f"{folder.name}/{f.relative_to(folder)}")
    zname = f"{sid}-{spec['slug']}.zip"
    (d / zname).write_bytes(buf.getvalue())
    mdir = LIB / "models" / KEY
    mdir.mkdir(parents=True, exist_ok=True)
    (mdir / f"{nn_of(spec)}-{spec['slug']}.zip.b64.txt").write_text(base64.b64encode(buf.getvalue()).decode())
    print(f"{sid}: zip {len(buf.getvalue()) / 1024:.0f} KB, {contents['count']} pieces")


def data(assets_path, ids):
    assets = json.loads(Path(assets_path).read_text())
    items = []
    for sid in ids:
        spec = BY_ID[sid]
        d = HERE / "out" / sid
        folder = d / f"{sid}-{spec['slug']}"
        contents = json.loads((folder / "contents.json").read_text())
        links, js, fs, pr = joints_frames(spec)
        counts = {}
        for j in js:
            counts[j["type"]] = counts.get(j["type"], 0) + 1
        size = rest_size(spec)
        nn = nn_of(spec)
        items.append(dict(
            nn=nn, slug=spec["slug"], name=spec["name"], desc=describe(spec, contents), size=size, joints=js, frames=fs,
            readme=(folder / "README.md").read_text(), zipName=f"{sid}-{spec['slug']}.zip",
            zipPath=f"models/{KEY}/{nn}-{spec['slug']}.zip.b64.txt", id=sid, category=KEY, added=ADDED,
            fingerprint=dict(type=spec["type"], joints=counts, size_m=size), variant_of=None,
            contents=dict(piece=PIECES[spec["piece"]]["label"], count=contents["count"], urdf="piece.urdf",
                          poses="contents.json", mass_total=contents["mass_total"]),
            rest=assets[sid]["rest"], open=assets[sid]["open"]))
    (LIB / "data" / f"{KEY}.json").write_text(json.dumps(dict(key=KEY, items=items), indent=1, ensure_ascii=False))
    cpath = LIB / "data" / "collections.json"
    cols = json.loads(cpath.read_text())
    cols["collections"] = [c for c in cols["collections"] if c["key"] != KEY]
    cols["collections"].append(dict(
        key=KEY, code="SG", title="Stored Goods",
        blurb="Packaged pantry goods whose contents are loose bodies: open the carton and tip it to pour them out.",
        added=ADDED, data=f"data/{KEY}.json"))
    cpath.write_text(json.dumps(cols, indent=1, ensure_ascii=False))
    print(f"{len(items)} items written; {len(cols['collections'])} collections")


if __name__ == "__main__":
    if sys.argv[1] == "files":
        for i in sys.argv[2:]:
            files(i)
    else:
        data(sys.argv[2], sys.argv[3:])
