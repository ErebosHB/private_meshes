# Disposable Syringe, Luer Slip, 5 ml

Two-part 5 ml syringe with a transparent barrel, a scale up to 6 ml, a Luer slip cone and a sliding plunger.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows the plunger pushed in at frame 1,
drawn to 5 ml at frame 60, and pushed in again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (scale) toward negative Y. The syringe is upright and the origin is the outlet of the Luer cone, so a target point for the outlet is a target pose for the root link. It does not stand on its own.
Use a unique URDF parser prefix for each instance.
Size: 87 mm long with the plunger pushed in, 136 mm with it drawn to 6 ml. The barrel has an outer diameter of 13.7 mm and a bore of 12.45 mm; the finger flange is 25 mm wide.
Collision uses a ring of boxes for the barrel, boxes for the flange and the cross-shaped rod, and cylinders for the rest. The bore of the Luer cone is closed in the collision model.
Masses/inertias are approximate model parameters (barrel 2.1 g, plunger 2.8 g, empty), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `disposable_syringe_plunger_joint` | prismatic | 0 to 0.04929 | 0.04107 | draws liquid in (positive) and pushes it out |

## Dosing

| Quantity | Formula |
| --- | --- |
| Plunger position for a volume | 0.0082143 × volume in ml |
| Volume for a plunger position, in ml | position / 0.0082143 |

The front edge of the plunger head marks the volume on the scale, which has a line every 0.2 ml. The plunger ends at 6 ml, below the retaining ring at the top of the barrel.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `disposable_syringe_barrel_grip` | `disposable_syringe_barrel` | grasp |
| `disposable_syringe_finger_flange` | `disposable_syringe_barrel` | grasp |
| `disposable_syringe_contents_volume` | `disposable_syringe_barrel` | container_volume |
| `disposable_syringe_luer_cone` | `disposable_syringe_barrel` | tool_attachment |
| `disposable_syringe_outlet` | `disposable_syringe_barrel` | dispense_outlet |
| `disposable_syringe_thumb_rest` | `disposable_syringe_plunger` | control |
| `disposable_syringe_plunger_grip` | `disposable_syringe_plunger` | grasp |

The Z axes of `disposable_syringe_luer_cone` and `disposable_syringe_outlet` point down, in the direction of flow. `disposable_syringe_finger_flange` is the underside of the flange, where the fingers pull while the thumb pushes on `disposable_syringe_thumb_rest`. `disposable_syringe_plunger_grip` is the underside of the thumb plate, for drawing the plunger out.

The URDF supplies geometry, articulation and frames. It does not model the liquid, the friction of the plunger, the small volume that stays in the cone, or a needle.
