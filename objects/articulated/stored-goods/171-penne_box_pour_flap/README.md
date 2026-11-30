# Pasta Box with Pour Flap, Penne

Short-pasta carton with a glued top and a pour flap over its right end, plus a film window; 287 penne inside are loose bodies that pour through the flap when the box is tipped right.

Original concept model by Yannick Schröder.
Typology drawn from common retail packaging; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 4.0 or newer. Its timeline shows closed/rest at frame 1,
an inspection pose at frame 60, and closed/rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front toward negative Y. Origin at floor level, centre of the footprint.
Use a unique URDF parser prefix for each instance.
Collision uses one 3 mm box per wall, the bottom, the glued top panel and the pour flap, with each outer face flush with the board, so the carton is hollow and the contents can leave only through the pour flap.
Masses/inertias are approximate model parameters (board 0.6 mm at 700 kg/m³: carton 56 g; contents 316 g), not manufacturer specifications.

## Contents

The contents are not part of `model.urdf`: every piece is its own free body. `piece.urdf` is one penne (cylinder collision 9.6 mm across, 36 mm long, 1.1 g).
`contents.json` lists 287 resting poses (`x y z qx qy qz qw`) in the `penne_box_pour_flap_body` frame. They come from pouring the pieces into the open carton in PyBullet, letting them settle and closing the flap, so none overlap and all clear the closure.
Place the carton, then spawn one `piece.urdf` per pose, each with its own prefix. In `model.blend` the pieces are separate objects in the `penne_box_pour_flap_contents` collection, sharing one mesh.
`simulate_pour.py` (PyBullet) loads all of this, opens or closes the carton, tips it to an angle and prints how many pieces poured out.

## Pouring

Measured with `simulate_pour.py` settings: carton held by its body and lifted 10 cm, tipped right (about +Y) about its centre over 1.5 s (2 s when closed), then held for 2.5 s (1.5 s when closed); 480 Hz, friction 0.5.

| Held at | Closure | Poured out |
| --- | --- | --- |
| 180° | closed | 0 of 287 |
| 30° | open | 0 of 287 (0%) |
| 60° | open | 0 of 287 (0%) |
| 90° | open | 3 of 287 (1%) |
| 120° | open | 223 of 287 (78%) |
| 150° | open | 157 of 287 (55%) |

The open render shows the carton mid-pour at 120° from the same simulation, with the flap at its inspection position.

## Moving parts

| Joint | Motion | Inspection position |
| --- | --- | --- |
| `penne_box_pour_flap_pour_flap_joint` | revolute | 1.4 |

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `penne_box_pour_flap_contents_volume` | `penne_box_pour_flap_body` | container_volume |
| `penne_box_pour_flap_body_grip` | `penne_box_pour_flap_body` | grasp |
| `penne_box_pour_flap_pour_flap_grip` | `penne_box_pour_flap_pour_flap` | grasp |
| `penne_box_pour_flap_pour_edge` | `penne_box_pour_flap_body` | pour_edge |

`pour_edge` marks the middle of the edge the contents leave over when the carton is tipped right.

The URDF supplies geometry, articulation and frames. It does not model board bending, creases or glue, breakage, starch dust and the hollow bore of each penne, or a catch that holds the flap shut: keep its joint at 0 with a position controller to carry the carton closed.
