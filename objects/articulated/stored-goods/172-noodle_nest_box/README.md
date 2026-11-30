# Egg Noodle Nest Box, Tuck Lid

Carton of dried egg-noodle nests with a tuck-in lid and a film window; the 8 nests are loose bodies that tumble out when the open box is tipped forward.

Original concept model by Yannick Schröder.
Typology drawn from common retail packaging; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 4.0 or newer. Its timeline shows closed/rest at frame 1,
an inspection pose at frame 60, and closed/rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front toward negative Y. Origin at floor level, centre of the footprint.
Use a unique URDF parser prefix for each instance.
Collision uses one 3 mm box per wall, the bottom, the lid and its tuck tongue, with each outer face flush with the board, so the carton is hollow and the contents can leave only through the open top.
Masses/inertias are approximate model parameters (board 0.6 mm at 700 kg/m³: carton 34 g; contents 248 g), not manufacturer specifications.

## Contents

The contents are not part of `model.urdf`: every piece is its own free body. `piece.urdf` is one egg noodle nest (cylinder collision 61 mm across, 26 mm long, 31 g).
`contents.json` lists 8 resting poses (`x y z qx qy qz qw`) in the `noodle_nest_box_body` frame. They come from pouring the pieces into the open carton in PyBullet, letting them settle and closing the lid, so none overlap and all clear the closure.
Place the carton, then spawn one `piece.urdf` per pose, each with its own prefix. In `model.blend` the pieces are separate objects in the `noodle_nest_box_contents` collection, sharing one mesh.
`simulate_pour.py` (PyBullet) loads all of this, opens or closes the carton, tips it to an angle and prints how many pieces poured out.

## Pouring

Measured with `simulate_pour.py` settings: carton held by its body and lifted 7 cm, tipped forward (about +X) about its centre over 1.5 s (2 s when closed), then held for 2.5 s (1.5 s when closed); 480 Hz, friction 0.5.

| Held at | Closure | Poured out |
| --- | --- | --- |
| 180° | closed | 0 of 8 |
| 30° | open | 0 of 8 (0%) |
| 60° | open | 0 of 8 (0%) |
| 90° | open | 0 of 8 (0%) |
| 120° | open | 3 of 8 (38%) |
| 150° | open | 7 of 8 (88%) |

The open render shows the carton mid-pour at 120° from the same simulation, with the lid at its inspection position.

## Moving parts

| Joint | Motion | Inspection position |
| --- | --- | --- |
| `noodle_nest_box_lid_joint` | revolute | 2.2 |

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `noodle_nest_box_contents_volume` | `noodle_nest_box_body` | container_volume |
| `noodle_nest_box_body_grip` | `noodle_nest_box_body` | grasp |
| `noodle_nest_box_lid_grip` | `noodle_nest_box_lid` | grasp |
| `noodle_nest_box_pour_edge` | `noodle_nest_box_body` | pour_edge |

`pour_edge` marks the middle of the edge the contents leave over when the carton is tipped forward.

The URDF supplies geometry, articulation and frames. It does not model board bending, creases or glue, nests breaking apart or tangling, or a catch that holds the lid shut: keep its joint at 0 with a position controller to carry the carton closed.
