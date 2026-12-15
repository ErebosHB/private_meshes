# Adjustable Pipette, Single Channel

Hand-held piston pipette for 100 to 1000 µl with a push button, a volume setting ring, a tip ejector and a fitted disposable tip.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue and instructions for use; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows rest at frame 1,
an inspection pose at frame 60, and rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (volume display and ejector pad) toward negative Y. The pipette is upright and the origin is the outlet of the fitted tip, so a target point for the tip is a target pose for the root link. It does not stand on its own.
Use a unique URDF parser prefix for each instance.
Size: 300 mm long with the tip, 237 mm without; the tip is 71 mm long, holds 1000 µl below the cone and has rings at 100, 250, 500 and 750 µl.
Collision uses boxes and cylinders for the handle, cone and button, and rings of boxes for the tip, ejector sleeve and volume ring.
Masses/inertias are approximate model parameters (89 g in total, tip 0.6 g), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `adjustable_pipette_button_joint` | prismatic | 0 to 0.01804 | 0.01429 | pushes the piston down; a spring returns it to 0 |
| `adjustable_pipette_volume_ring_joint` | revolute | -28.274 to 0 | -1.57 | sets the volume; 0 is 1000 µl |
| `adjustable_pipette_ejector_joint` | prismatic | 0 to 0.009 | 0.009 | pushes the sleeve down against the tip |
| `adjustable_pipette_tip_joint` | prismatic | 0 to 0.03 | 0.016 | slides the disposable tip off the cone |

## Pipetting

The piston has a diameter of 9.2 mm, so the button moves 0.01504 mm per microlitre. The volume ring changes the volume by 200 µl per turn; this ratio is a model parameter.

| Quantity | Formula |
| --- | --- |
| Set volume in µl | 1000 + ring angle × 200 / 2π |
| First stop: button position for the set volume | 0.00001504 × set volume |
| Second stop: button position that empties the tip | first stop + 0.003 |

The URDF only limits the button to the second stop at 1000 µl. A controller has to apply both stops for smaller volumes and return the button to 0. The digits on the display are printed and always read 1000. The inspection pose shows 950 µl, with the button at the first stop.

## Ejecting the tip

| Step | Ejector | Tip |
| --- | --- | --- |
| Tip fitted | 0 | 0 |
| Sleeve touches the tip | 0.0005 | 0 |
| Tip clear of the cone | 0.009 | 0.0085 or more |

Keep the tip position at least as far as the ejector position minus 0.0005, otherwise the sleeve runs into the tip. To drop the tip or fit another one, the consuming application has to detach or attach the tip link.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `adjustable_pipette_handle_grip` | `adjustable_pipette_body` | grasp |
| `adjustable_pipette_finger_hook` | `adjustable_pipette_body` | wall_mount |
| `adjustable_pipette_tip_cone` | `adjustable_pipette_body` | tool_attachment |
| `adjustable_pipette_button_top` | `adjustable_pipette_button` | control |
| `adjustable_pipette_volume_ring_grip` | `adjustable_pipette_volume_ring` | control |
| `adjustable_pipette_ejector_pad` | `adjustable_pipette_ejector` | control |
| `adjustable_pipette_tip_volume` | `adjustable_pipette_tip` | container_volume |
| `adjustable_pipette_tip_outlet` | `adjustable_pipette_tip` | dispense_outlet |

The Z axes of `adjustable_pipette_tip_outlet` and `adjustable_pipette_tip_cone` point down, in the direction of flow. `adjustable_pipette_finger_hook` is the underside of the hook, where the pipette hangs on a holder.

The URDF supplies geometry, articulation and frames. It does not model the liquid, the air cushion, the piston and springs inside the handle, the grip of the tip on the cone, or calibration.
