# Pipette Tip Rack, 96 Tips

Tray box with a hinged clear lid for 1000 µl pipette tips; 96 tips hang in an 8 × 12 grid as loose bodies.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows closed/rest at frame 1,
an inspection pose at frame 60, and closed/rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (lid tab and label) toward negative Y. Origin at floor level, centre of the footprint.
Use a unique URDF parser prefix for each instance.
Size: 122 × 90 × 79 mm closed, including the lid tab and hinge.
Collision uses one box per wall, and bars between the holes of the tray, so every hole is open. The openings are 6.6 mm squares, narrower than the round 7.8 mm holes, so that each tip rests on a ledge.
Masses/inertias are approximate model parameters (box 55 g, lid 17 g, all tips 54 g), not manufacturer specifications.

## Contents

The tips are not part of `model.urdf`: every tip is its own free body. `piece.urdf` is one tip, 71 mm long, with the outlet at its origin (0.56 g).
A tip holds 1000 µl up to 59.6 mm above its outlet; the pipette cone reaches down to 64 mm. Four rings on the tip mark 100, 250, 500 and 750 µl, at 20.9, 31.0, 42.2 and 51.5 mm.
`contents.json` lists 96 poses (`x y z qx qy qz qw`) in the `pipette_tip_rack_body` frame, and the hole name of each pose under `names`, from A1 to H12.
Place the box, then spawn one `piece.urdf` per pose, each with its own prefix. In `model.blend` the tips are separate objects in the `pipette_tip_rack_contents` collection, sharing one mesh.

| Hole | Position in the body frame |
| --- | --- |
| A1 (back left) | x = -0.0495, y = 0.0315, z = 0.0042 |
| Next column (2 to 12) | x + 0.009 |
| Next row (B to H) | y − 0.009 |

In MuJoCo the 96 tips stay in place at rest, stay in the tray when the box is tilted by 25°, and a single tip lifts out freely. Contacts between parts this small need a short time step; the test used 0.5 ms.

## Using it with the pipette

The tip is the one fitted to `adjustable_pipette` (#176), and that model has its origin at the tip outlet. Moving the root link of the pipette to the pose of a tip therefore puts the cone into that tip. The consuming application then has to attach the tip to the pipette, and must start with a pipette whose own `tip` link is removed or hidden.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `pipette_tip_rack_lid_joint` | revolute | 0 to 1.92 | 1.75 | opens the lid to the back |

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `pipette_tip_rack_box_grip` | `pipette_tip_rack_body` | grasp |
| `pipette_tip_rack_tips_volume` | `pipette_tip_rack_body` | container_volume |
| `pipette_tip_rack_tip_a1` | `pipette_tip_rack_body` | tip_pickup |
| `pipette_tip_rack_lid_tab` | `pipette_tip_rack_lid` | grasp |
| `pipette_tip_rack_lid_top` | `pipette_tip_rack_lid` | place_surface |

`pipette_tip_rack_tip_a1` is the pose of the tip in hole A1; the other tips follow from the table above.

The URDF supplies geometry, articulation and frames. It does not model the snap of the lid, the grip of a tip on the pipette cone, or sterility.
