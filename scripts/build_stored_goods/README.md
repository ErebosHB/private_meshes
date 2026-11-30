# Stored goods build

Builds the Stored Goods objects (#170–#173 in `objects/articulated/stored-goods/`): cartons whose
contents are loose bodies that pour out when the open carton is tipped.

`specs.py` defines every carton (board panels, 3 mm collision slabs, joints, frames) and its contents.
Outputs go to `out/` (ignored by Git).

| Step | Command | Result |
| --- | --- | --- |
| Fill | `python sim.py fill <ids>` | `out/<id>/contents.json`: pieces poured into the open carton in PyBullet, settled, carton closed |
| Pour check | `python sim.py pour <ids>` | `out/<id>/pour.json`: closed carton inverted, open carton held at 30–150°, one mid-pour snapshot |
| Model | `python blend_build.py <id>` | `model.blend`, `assets/*.glb`, `renders/rest.webp` and `renders/open.webp` |
| Package | `python package.py files <ids>` | URDFs, README, NOTICE, `contents.json`, `simulate_pour.py` and the zip for the library artifact |
| Install | `python install_repo.py <ids>` | the folders in `objects/articulated/stored-goods/`, their `collection.json` entries and the category README |

Then regenerate `semantics.json` for the installed ids (`scripts/annotate_semantics.py --write-semantics <ids>`).

Requirements: Python 3.11 with `bpy` (5.0), `pybullet`, `numpy` and `pillow`. Rendering uses Cycles and a GPU when one is
available. `python package.py data <assets.json> <ids>` writes the library artifact's data files from uploaded render URLs.
