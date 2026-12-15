# Gantry Autosampler

Bench-top sampling robot: a three-axis gantry with a syringe, needle guide and plunger drive, a stack of three drawers with two 54-position trays and loose vials, a wash station, an injection valve, a hand terminal and the external cables.

Original concept model by Yannick Schröder.
Typology drawn from a public user manual and photographs of one instrument; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows the home position
at frame 1, the arm moved out with the slide lowered and the top drawer open at frame 60, and the home position again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front toward negative Y. The origin is on the support surface, below the middle of the beam in X; the needle hangs at y = −0.015 in the home position.
Use a unique URDF parser prefix for each instance.
Size: the beam is 828 mm long and the injection unit reaches 648 mm above the support surface, on supports of 215 mm. From the front of the injection unit to the rear end of the arm the gantry is 385 mm deep. With all attachments, the cables, the power supply and the hand terminal in front of it the object is 864 mm wide, 792 mm deep and 648 mm high at zero joint positions.
Collision uses boxes, cylinders and rings of boxes. The tray positions, the wash ports, the valve port and the drawer openings are free. The cables have collision shapes; capillaries, solvent tubes, plugs and small fittings have none.
Masses/inertias are approximate model parameters (17.2 kg in total with all attachments, modelled as solid parts), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `gantry_autosampler_x_carriage_joint` | prismatic | -0.34 to 0.34 | 0.05 | moves the arm along the beam: positive to the right |
| `gantry_autosampler_y_arm_joint` | prismatic | 0 to 0.24 | 0.1 | moves the injection unit to the front |
| `gantry_autosampler_z_slide_joint` | prismatic | 0 to 0.17 | 0.09 | lowers the syringe and the needle guide |
| `gantry_autosampler_needle_guide_joint` | prismatic | 0 to 0.043 | 0 | passive: is pushed up relative to the slide when it stands on a vial or a port |
| `gantry_autosampler_plunger_holder_joint` | prismatic | 0 to 0.06 | 0.03 | draws liquid into the syringe (positive) and pushes it out |
| `gantry_autosampler_cover_joint` | prismatic | 0 to 0.19 | 0.19 | pushes the clear cover up, to reach the syringe |
| `gantry_autosampler_drawer_bottom_joint` | prismatic | 0 to 0.24 | 0 | pulls the bottom drawer out |
| `gantry_autosampler_drawer_middle_joint` | prismatic | 0 to 0.24 | 0 | pulls the middle drawer out |
| `gantry_autosampler_drawer_top_joint` | prismatic | 0 to 0.24 | 0.24 | pulls the top drawer out |
| `gantry_autosampler_tray_front_joint` | prismatic | 0 to 0.06 | 0 | lifts the front tray out of the open top drawer |
| `gantry_autosampler_tray_rear_joint` | prismatic | 0 to 0.06 | 0 | lifts the rear tray out of the open top drawer |
| `gantry_autosampler_terminal_joint` | prismatic | 0 to 0.1 | 0 | lifts the hand terminal off the table |
| `gantry_autosampler_terminal_cable_joint` | revolute | 0 to 0.3402 | 0 | follows `terminal` × 3.402, so that the coiled cable rises with it |
| `gantry_autosampler_jog_wheel_joint` | continuous | endless | 0.8 | turns without end |
| `gantry_autosampler_select_button_joint` | prismatic | 0 to 0.0015 | 0 | presses the button in the middle of the wheel |

The function keys of the terminal are fixed shapes with `control` frames. The terminal lies loosely on the table.

## Cables

| Cable | From | To |
| --- | --- | --- |
| Terminal cable, partly coiled | front of the terminal | rear of the beam, left end |
| Valve cable | rear of the valve drive | rear of the beam |
| Wash station cable | both solenoid valves of the wash station | rear of the beam, right end |
| Supply cable | power supply on the table | rear of the beam, middle |
| Mains lead | power supply | mains plug, lying on the table |

The cables are rigid and belong to the `gantry_autosampler_base` link, except for the coiled part, which is the link `gantry_autosampler_terminal_cable`. It turns about its far end on the table when the terminal is lifted, through a `<mimic>` element with the factor 3.402, and ends inside the cable boot of the terminal in every position (height error below 2 mm). A loader that ignores `<mimic>` must set this joint itself.
The cable therefore limits the terminal to the 0.1 of its joint. To carry the terminal further away, the consuming application has to detach it and hide or detach `gantry_autosampler_terminal_cable`.
The wiring of the moving axes runs inside the housings and is not modelled.

## Moving the needle

The needle always points down, so its position follows directly from three joints:

| Quantity | Formula |
| --- | --- |
| Needle tip X | x_carriage |
| Needle tip Y | −0.015 − y_arm |
| Needle tip Z | 0.186 − z_slide |
| Underside of the needle guide | 0.184 − z_slide + needle_guide |

| Target | x_carriage | y_arm | z_slide with the guide on the target |
| --- | --- | --- | --- |
| Front tray, position n | −0.206 + 0.014 × column | 0.0972 + 0.014 × row | 0.0171 (on a vial) |
| Rear tray, position n | −0.206 + 0.014 × column | 0.0087 + 0.014 × row | 0.0171 (on a vial) |
| `gantry_autosampler_wash_port_1` | 0.19 | 0.045 | 0.049 |
| `gantry_autosampler_wash_port_2` | 0.19 | 0.075 | 0.049 |
| `gantry_autosampler_waste_port` | 0.19 | 0.105 | 0.049 |
| `gantry_autosampler_injection_port` | −0.285 | 0.01 | 0.0215 |

Column = (n − 1) modulo 9 and row = (n − 1) divided by 9, rounded down. The tray rows hold for a fully open top drawer (0.24).
To put the needle into a target, lower z_slide further and raise needle_guide by the same amount, so that the guide stays where it is. In a simulation with contacts the guide can be left without a drive; it then yields by itself. In a vial, z_slide 0.048 puts the tip about 2 mm above the glass bottom; more than that hits the bottom.
Move x_carriage and y_arm only with z_slide at 0. The injection unit then clears the open top drawer with its vials, the wash station and the valve.

The syringe is the 25 µl syringe `autosampler_syringe` (#183), with the same scale: the plunger moves 2.4 mm per µl.

## Trays and vials

The top drawer holds two trays with 54 positions each, numbered from the rear left in rows of nine. The other two drawers are empty. Each drawer takes two plates or trays with the common footprint of 127.8 × 85.5 mm, at its `front_plate` and `rear_plate` frames.

The four vials are not part of `model.urdf`: every vial is its own free body. `contents.json` lists their poses (`x y z qx qy qz qw`) in the `gantry_autosampler_base` frame for a closed drawer, with the position in the tray under `names` (front tray, positions 1, 2, 10 and 11).
`piece.urdf` is one closed 2 ml vial, 11.6 mm across and 32.5 mm high (2.6 g, empty), as a single rigid body.
`vial.urdf` is the same vial with a cap that turns (`gantry_autosampler_vial_cap_joint`) and lifts off (`gantry_autosampler_vial_cap_lift_joint`, 0 to 0.05). Both files have their origin at the bottom of the vial, so the same poses apply.
The vial is closed in the collision model of `piece.urdf`. To let the needle go through the septum, switch off contacts between the vials and the `gantry_autosampler_z_slide` link.

In MuJoCo the vials stay in their positions, within 0.4 mm, while the drawer opens in two seconds, the needle guide stands on a vial, and the drawer closes again.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `gantry_autosampler_needle_tip` | `gantry_autosampler_z_slide` | dispense_outlet |
| `gantry_autosampler_needle_guide_face` | `gantry_autosampler_needle_guide` | tool_attachment |
| `gantry_autosampler_syringe_adapter_grip` | `gantry_autosampler_z_slide` | grasp |
| `gantry_autosampler_plunger_screw` | `gantry_autosampler_plunger_holder` | control |
| `gantry_autosampler_cover_grip` | `gantry_autosampler_cover` | grasp |
| `gantry_autosampler_injection_port` | `gantry_autosampler_base` | tool_attachment |
| `gantry_autosampler_solvent_bottle` | `gantry_autosampler_base` | container_volume |
| `gantry_autosampler_wash_port_1` | `gantry_autosampler_base` | tool_attachment |
| `gantry_autosampler_wash_port_2` | `gantry_autosampler_base` | tool_attachment |
| `gantry_autosampler_waste_port` | `gantry_autosampler_base` | tool_attachment |
| `gantry_autosampler_drawer_bottom_grip` | `gantry_autosampler_drawer_bottom` | grasp |
| `gantry_autosampler_drawer_bottom_front_plate` | `gantry_autosampler_drawer_bottom` | place_surface |
| `gantry_autosampler_drawer_bottom_rear_plate` | `gantry_autosampler_drawer_bottom` | place_surface |
| `gantry_autosampler_drawer_middle_grip` | `gantry_autosampler_drawer_middle` | grasp |
| `gantry_autosampler_drawer_middle_front_plate` | `gantry_autosampler_drawer_middle` | place_surface |
| `gantry_autosampler_drawer_middle_rear_plate` | `gantry_autosampler_drawer_middle` | place_surface |
| `gantry_autosampler_drawer_top_grip` | `gantry_autosampler_drawer_top` | grasp |
| `gantry_autosampler_drawer_top_front_plate` | `gantry_autosampler_drawer_top` | place_surface |
| `gantry_autosampler_drawer_top_rear_plate` | `gantry_autosampler_drawer_top` | place_surface |
| `gantry_autosampler_tray_front_grip` | `gantry_autosampler_tray_front` | grasp |
| `gantry_autosampler_tray_rear_grip` | `gantry_autosampler_tray_rear` | grasp |
| `gantry_autosampler_tray_front_position_1` | `gantry_autosampler_tray_front` | sample_holder |
| `gantry_autosampler_tray_rear_position_1` | `gantry_autosampler_tray_rear` | sample_holder |
| `gantry_autosampler_terminal_grip` | `gantry_autosampler_terminal` | grasp |
| `gantry_autosampler_f1_key` | `gantry_autosampler_terminal` | control |
| `gantry_autosampler_f2_key` | `gantry_autosampler_terminal` | control |
| `gantry_autosampler_f3_key` | `gantry_autosampler_terminal` | control |
| `gantry_autosampler_f4_key` | `gantry_autosampler_terminal` | control |
| `gantry_autosampler_esc_key` | `gantry_autosampler_terminal` | control |
| `gantry_autosampler_stop_key` | `gantry_autosampler_terminal` | control |
| `gantry_autosampler_jog_wheel_rim` | `gantry_autosampler_jog_wheel` | control |
| `gantry_autosampler_select_button_top` | `gantry_autosampler_select_button` | control |

The Z axes of `gantry_autosampler_needle_tip` and `gantry_autosampler_needle_guide_face` point down. Those of the ports point up, out of the port; those of the grip frames on the drawers, the cover and the syringe adapter point to the front.

The arrangement follows one particular instrument. The overall dimensions and the supports come from a public user manual; the dimensions of the attachments, the travel of the axes and the position of every port are estimates from photographs. On a real gantry the attachments are clamped where they are needed, so measure these positions before using them on an instrument.
The URDF supplies geometry, articulation and frames. It does not model the drives, the liquid, the valve switching, the wash pumps, the flexing of the cables, or the way the instrument opens its drawers.
