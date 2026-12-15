# Adjustable Pipette, 20–200 µl, Twist Button

Hand-held piston pipette for 20 to 200 µl; the push button also sets the volume, and the height of the tip ejector is adjustable.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue and instructions for use; not a replica of, or affiliated with, any manufacturer's product.
Variant of `adjustable_pipette` (#176): another volume range and tip, and another way to set the volume and the ejector.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows rest at frame 1,
an inspection pose at frame 60, and rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (volume display and ejector pad) toward negative Y. The pipette is upright and the origin is the outlet of the fitted tip, so a target point for the tip is a target pose for the root link. It does not stand on its own.
Use a unique URDF parser prefix for each instance.
Size: 272 mm long with the tip, 231 mm without; the tip is 49.6 mm long, holds 200 µl below the cone and has rings at 50, 100 and 150 µl.
Collision uses boxes and cylinders, and rings of boxes for the tip, dial, ejector parts and the bores at both ends of the handle.
Masses/inertias are approximate model parameters (84 g in total, tip 0.3 g), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `twist_button_pipette_button_joint` | prismatic | 0 to 0.01815 | 0.01477 | pushes the piston down; a spring returns it to 0 |
| `twist_button_pipette_volume_dial_joint` | revolute | -56.549 to 0 | -1.57 | sets the volume; 0 is 200 µl |
| `twist_button_pipette_button_cap_joint` | continuous | endless | 0.8 | turns freely, so that the thumb does not change the volume |
| `twist_button_pipette_ejector_joint` | prismatic | 0 to 0.009 | 0.009 | pushes the sleeve down against the tip |
| `twist_button_pipette_height_screw_joint` | revolute | -6.283 to 6.283 | 1.571 | sets the height of the sleeve |
| `twist_button_pipette_ejector_sleeve_joint` | prismatic | -0.002 to 0.002 | 0.0005 | height of the sleeve; positive is up |
| `twist_button_pipette_tip_joint` | prismatic | 0 to 0.03 | 0.016 | slides the disposable tip off the cone |

The dial and its cap move down with the button. The height screw and the sleeve move down with the ejector.

## Pipetting

The piston has a diameter of 4.1 mm, so the button moves 0.07575 mm per microlitre. The dial changes the volume by 20 µl per turn; this ratio is a model parameter. Turning the dial clockwise, seen from above, lowers the volume.

| Quantity | Formula |
| --- | --- |
| Set volume in µl | 200 + dial angle × 20 / 2π |
| First stop: button position for the set volume | 0.00007575 × set volume |
| Second stop: button position that empties the tip | first stop + 0.003 |

The URDF only limits the button to the second stop at 200 µl. A controller has to apply both stops for smaller volumes and return the button to 0. The digits on the display are printed and always read 200. The inspection pose shows 195 µl, with the button at the first stop.

## Ejector height

The sleeve moves 2 mm per turn of the screw. The URDF does not couple the two joints, so a controller sets both: sleeve position = screw angle × 0.002 / 2π.
At height 0 the sleeve ends 0.5 mm above the fitted tip. Keep the height at −0.0004 or more while this tip is fitted; lower settings are for tips that end lower on the cone.

## Ejecting the tip

| Step | Ejector | Tip |
| --- | --- | --- |
| Tip fitted | 0 | 0 |
| Sleeve touches the tip, at height 0 | 0.0005 | 0 |
| Tip clear of the cone | 0.009 | 0.0085 or more |

Keep the tip position at least as far as ejector position − sleeve position − 0.0005, otherwise the sleeve runs into the tip. To drop the tip or fit another one, the consuming application has to detach or attach the tip link.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `twist_button_pipette_handle_grip` | `twist_button_pipette_body` | grasp |
| `twist_button_pipette_finger_hook` | `twist_button_pipette_body` | wall_mount |
| `twist_button_pipette_tip_cone` | `twist_button_pipette_body` | tool_attachment |
| `twist_button_pipette_volume_dial_grip` | `twist_button_pipette_volume_dial` | control |
| `twist_button_pipette_button_top` | `twist_button_pipette_button_cap` | control |
| `twist_button_pipette_ejector_pad` | `twist_button_pipette_ejector` | control |
| `twist_button_pipette_height_screw_grip` | `twist_button_pipette_height_screw` | control |
| `twist_button_pipette_tip_volume` | `twist_button_pipette_tip` | container_volume |
| `twist_button_pipette_tip_outlet` | `twist_button_pipette_tip` | dispense_outlet |

The Z axes of `twist_button_pipette_tip_outlet` and `twist_button_pipette_tip_cone` point down, in the direction of flow. `twist_button_pipette_finger_hook` is the underside of the hook, where the pipette hangs on a holder. `twist_button_pipette_button_top` is on the free cap: push there, and turn the volume at `twist_button_pipette_volume_dial_grip`.

The tips of `pipette_tip_rack` (#177) and `refill_tip_rack` (#178) are too wide for this cone.
The URDF supplies geometry, articulation and frames. It does not model the liquid, the air cushion, the piston and springs inside the handle, the click stops, the grip of the tip on the cone, or calibration.
