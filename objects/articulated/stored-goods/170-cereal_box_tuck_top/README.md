# Cereal Box, Tuck Top

Tall breakfast-cereal carton with a tuck-in lid and two dust flaps; 340 cereal pillows inside are loose bodies that pour out of the open top when the box is tipped forward.

Original concept model by Yannick Schröder.
Typology drawn from common retail packaging; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 4.0 or newer. Its timeline shows closed/rest at frame 1,
an inspection pose at frame 60, and closed/rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front toward negative Y. Origin at floor level, centre of the footprint.
Use a unique URDF parser prefix for each instance.
Collision uses one 3 mm box per wall, the bottom, the lid, its tuck tongue and each dust flap, with each outer face flush with the board, so the carton is hollow and the contents can leave only through the open top.
Masses/inertias are approximate model parameters (board 0.6 mm at 700 kg/m³: carton 85 g; contents 374 g), not manufacturer specifications.

## Contents

The contents are not part of `model.urdf`: every piece is its own free body. `piece.urdf` is one cereal pillow (box collision 22 × 18 × 9 mm, 1.1 g).
`contents.json` lists 340 resting poses (`x y z qx qy qz qw`) in the `cereal_box_tuck_top_body` frame. They come from pouring the pieces into the open carton in PyBullet, letting them settle and closing the lid, so none overlap and all clear the closure.
Place the carton, then spawn one `piece.urdf` per pose, each with its own prefix. In `model.blend` the pieces are separate objects in the `cereal_box_tuck_top_contents` collection, sharing one mesh.
`simulate_pour.py` (PyBullet) loads all of this, opens or closes the carton, tips it to an angle and prints how many pieces poured out.

## Pouring

Measured with `simulate_pour.py` settings: carton held by its body and lifted 10 cm, tipped forward (about +X) about its centre over 1.5 s (2 s when closed), then held for 2.5 s (1.5 s when closed); 480 Hz, friction 0.5.

| Held at | Closure | Poured out |
| --- | --- | --- |
| 180° | closed | 0 of 340 |
| 30° | open | 0 of 340 (0%) |
| 60° | open | 0 of 340 (0%) |
| 90° | open | 0 of 340 (0%) |
| 120° | open | 340 of 340 (100%) |
| 150° | open | 340 of 340 (100%) |

The open render shows the carton mid-pour at 120° from the same simulation, with the lid at its inspection position.

## Moving parts

| Joint | Motion | Inspection position |
| --- | --- | --- |
| `cereal_box_tuck_top_lid_joint` | revolute | 2.2 |
| `cereal_box_tuck_top_left_dust_flap_joint` | revolute | 1.4 |
| `cereal_box_tuck_top_right_dust_flap_joint` | revolute | 1.4 |

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `cereal_box_tuck_top_contents_volume` | `cereal_box_tuck_top_body` | container_volume |
| `cereal_box_tuck_top_body_grip` | `cereal_box_tuck_top_body` | grasp |
| `cereal_box_tuck_top_lid_grip` | `cereal_box_tuck_top_lid` | grasp |
| `cereal_box_tuck_top_pour_edge` | `cereal_box_tuck_top_body` | pour_edge |

`pour_edge` marks the middle of the edge the contents leave over when the carton is tipped forward.

The URDF supplies geometry, articulation and frames. It does not model board bending, creases or glue, the liner bag, crumbs and dust, or a catch that holds the lid shut: keep its joint at 0 with a position controller to carry the carton closed.
