# Refill Tip Rack with Reusable Base, 96 Tips

Thin-walled refill insert with 96 loose 1250 µl pipette tips; the insert lifts out of a reusable base and can be swapped.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows the insert seated at frame 1,
lifted at frame 60, and seated again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (label) toward negative Y. Origin at floor level, centre of the footprint.
Use a unique URDF parser prefix for each instance.
Size: 128 × 86 × 96 mm without the tips, 108 mm high with them. The base has the common microplate footprint (127.8 × 85.5 mm).
Collision uses one box per wall, and bars between the holes of the insert, so every hole is open. The openings are 6.6 mm squares, narrower than the round 7.8 mm holes, so that each tip rests on a ledge.
Masses/inertias are approximate model parameters (base 81 g, insert 38 g, all tips 61 g), not manufacturer specifications.

## Contents

The tips are not part of `model.urdf`: every tip is its own free body. `piece.urdf` is one tip, 102 mm long, with the outlet at its origin (0.63 g).
A tip holds 1250 µl up to 88.3 mm above its outlet. Four rings on the tip mark 100, 250, 500 and 1000 µl, at 32.1, 46.1, 60.5 and 80.3 mm.
`contents.json` lists 96 poses (`x y z qx qy qz qw`) in the `refill_tip_rack_base` frame, for a seated insert, and the hole name of each pose under `names`, from A1 to H12.
Place the rack, then spawn one `piece.urdf` per pose, each with its own prefix. In `model.blend` the tips are separate objects in the `refill_tip_rack_contents` collection; they share one mesh and follow the insert.

| Hole | Position in the base frame |
| --- | --- |
| A1 (back left) | x = -0.0495, y = 0.0315, z = 0.0057 |
| Next column (2 to 12) | x + 0.009 |
| Next row (B to H) | y − 0.009 |

## Swapping the insert

`refill.urdf` is the insert alone, as a free body with its own collision and frames. It stands on its skirt, so it can be put down on a table with or without tips.
Its origin is at the bottom of the skirt. For tips in a separate insert, subtract `refill_origin` (0, 0, 0.003) from the poses in `contents.json`.
To seat a separate insert, place its root link at the pose of `refill_tip_rack_insert_seat`. The consuming application first has to remove or detach the `refill_tip_rack_insert` link of `model.urdf`.
The flange can be gripped from below through the notches in the short sides of the base, where it overhangs the skirt by 6 mm.

In MuJoCo the 96 tips stay in place at rest and while the insert is lifted by 100 mm in two seconds. When the rack is tilted by 25° they swing by up to 13° in their holes, stay in the insert and return to their places. The test used a time step of 0.5 ms. The insert is light: a lifting controller that is too stiff for that time step shakes the tips out.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `refill_tip_rack_insert_joint` | prismatic | 0 to 0.1 | 0.055 | lifts the insert out of the base |

The skirt is clear of the base from 0.084 upward.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `refill_tip_rack_base_grip` | `refill_tip_rack_base` | grasp |
| `refill_tip_rack_insert_seat` | `refill_tip_rack_base` | insert_seat |
| `refill_tip_rack_insert_grip` | `refill_tip_rack_insert` | grasp |
| `refill_tip_rack_tips_volume` | `refill_tip_rack_insert` | container_volume |
| `refill_tip_rack_tip_a1` | `refill_tip_rack_insert` | tip_pickup |

`refill_tip_rack_tip_a1` is the pose of the tip in hole A1; the other tips follow from the table above.

The tips are longer than the 1000 µl tips of `pipette_tip_rack` (#177) and are not meant for `adjustable_pipette` (#176); the library has no pipette for them yet.
The URDF supplies geometry, articulation and frames. It does not model the sterile wrapping, the flexing of the thin insert, or the grip of a tip on a pipette.
