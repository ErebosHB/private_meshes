# Sugar Cube Box, Flip Lid

Small sugar carton with a flip lid whose skirt closes over the front wall; 192 sugar cubes packed in layers are loose bodies that slide out when the open box is tipped forward.

Original concept model by Yannick Schröder.
Typology drawn from common retail packaging; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 4.0 or newer. Its timeline shows closed/rest at frame 1,
an inspection pose at frame 60, and closed/rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front toward negative Y. Origin at floor level, centre of the footprint.
Use a unique URDF parser prefix for each instance.
Collision uses one 3 mm box per wall, the bottom, the lid and its skirt, with each outer face flush with the board, so the carton is hollow and the contents can leave only through the open top.
Masses/inertias are approximate model parameters (board 0.6 mm at 700 kg/m³: carton 25 g; contents 518 g), not manufacturer specifications.

## Contents

The contents are not part of `model.urdf`: every piece is its own free body. `piece.urdf` is one sugar cube (box collision 15 × 15 × 11 mm, 2.7 g).
`contents.json` lists 192 resting poses (`x y z qx qy qz qw`) in the `sugar_cube_box_flip_lid_body` frame. They come from pouring the pieces into the open carton in PyBullet, letting them settle and closing the lid, so none overlap and all clear the closure.
Place the carton, then spawn one `piece.urdf` per pose, each with its own prefix. In `model.blend` the pieces are separate objects in the `sugar_cube_box_flip_lid_contents` collection, sharing one mesh.
`simulate_pour.py` (PyBullet) loads all of this, opens or closes the carton, tips it to an angle and prints how many pieces poured out.

## Pouring

Measured with `simulate_pour.py` settings: carton held by its body and lifted 7 cm, tipped forward (about +X) about its centre over 1.5 s (2 s when closed), then held for 2.5 s (1.5 s when closed); 480 Hz, friction 0.5.

| Held at | Closure | Poured out |
| --- | --- | --- |
| 180° | closed | 0 of 192 |
| 30° | open | 0 of 192 (0%) |
| 60° | open | 0 of 192 (0%) |
| 90° | open | 0 of 192 (0%) |
| 120° | open | 192 of 192 (100%) |
| 150° | open | 192 of 192 (100%) |

The open render shows the carton mid-pour at 120° from the same simulation, with the lid at its inspection position.

## Moving parts

| Joint | Motion | Inspection position |
| --- | --- | --- |
| `sugar_cube_box_flip_lid_lid_joint` | revolute | 2.2 |

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `sugar_cube_box_flip_lid_contents_volume` | `sugar_cube_box_flip_lid_body` | container_volume |
| `sugar_cube_box_flip_lid_body_grip` | `sugar_cube_box_flip_lid_body` | grasp |
| `sugar_cube_box_flip_lid_lid_grip` | `sugar_cube_box_flip_lid_lid` | grasp |
| `sugar_cube_box_flip_lid_pour_edge` | `sugar_cube_box_flip_lid_body` | pour_edge |

`pour_edge` marks the middle of the edge the contents leave over when the carton is tipped forward.

The URDF supplies geometry, articulation and frames. It does not model board bending, creases or glue, crumbling, sugar dust and moisture, or a catch that holds the lid shut: keep its joint at 0 with a position controller to carry the carton closed.
