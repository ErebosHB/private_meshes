# Autosampler Syringe, 25 µl

Gas-tight 25 µl glass syringe for autosamplers with a fixed blunt needle, a 60 mm scale and a sliding plunger.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows the plunger pushed in at frame 1,
drawn to 20 µl at frame 60, and pushed in again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (scale) toward negative Y. The syringe is upright and the origin is the tip of the needle, so a target point for the needle is a target pose for the root link. It does not stand on its own.
Use a unique URDF parser prefix for each instance.
Size: 143.5 mm long with the plunger pushed in, 203.5 mm with it drawn to 25 µl. The barrel has an outer diameter of 7.7 mm and a bore of 0.728 mm, which gives 25 µl over the scale length of 60 mm. The needle is 51 mm long and 0.72 mm thick (gauge 22S) with a blunt, square tip.
Collision uses cylinders for the needle and the lower end, rings of boxes for the barrel and the collar, and cylinders for the plunger. The bore of the needle is closed in the collision model.
Masses/inertias are approximate model parameters (barrel 12.8 g, plunger 2.5 g, empty), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `autosampler_syringe_plunger_joint` | prismatic | 0 to 0.06 | 0.048 | draws liquid in (positive) and pushes it out |

## Dosing

| Quantity | Formula |
| --- | --- |
| Plunger position for a volume | 0.0024 × volume in µl |
| Volume for a plunger position, in µl | position / 0.0024 |

The lower edge of the plunger tip marks the volume on the scale, which has a line every 1 µl and a number every 5 µl.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `autosampler_syringe_barrel_grip` | `autosampler_syringe_barrel` | grasp |
| `autosampler_syringe_collar_seat` | `autosampler_syringe_barrel` | tool_attachment |
| `autosampler_syringe_contents_volume` | `autosampler_syringe_barrel` | container_volume |
| `autosampler_syringe_needle_tip` | `autosampler_syringe_barrel` | dispense_outlet |
| `autosampler_syringe_plunger_button` | `autosampler_syringe_plunger` | control |

The Z axis of `autosampler_syringe_needle_tip` points down, in the direction of flow. `autosampler_syringe_collar_seat` is the underside of the metal collar, by which a holder carries the syringe. `autosampler_syringe_plunger_button` is the middle of the spool-shaped button; the groove between its two discs is where a plunger holder grips. `autosampler_syringe_barrel_grip` is for picking the syringe up by hand or with a gripper.

The collar and the button are generic shapes. Their dimensions are estimates, so check them against the holder of a real instrument before relying on the fit.
The URDF supplies geometry, articulation and frames. It does not model the liquid, the friction of the plunger, the small volume in the needle, or the bending of the needle and the plunger rod.
