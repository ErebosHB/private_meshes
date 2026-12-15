# Bench Meter with Electrode Arm

Two-channel pH and conductivity bench meter with a screen and eight touch keys, an electrode arm that keeps its holder level, and three probes that lift out, with all their cables.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows the probes in the measuring
position at frame 1, the arm raised and swung out with the pH electrode lifted at frame 60, and the measuring position again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front toward negative Y, origin at the centre of the housing on the support surface. The electrode arm stands on the right side.
Use a unique URDF parser prefix for each instance.
Size: the housing is 160 mm wide, 231 mm deep and 94 mm high. With the arm, the probes, the cables and the power adapter the meter is 226 mm wide, 379 mm deep and 304 mm high at zero joint positions.
Collision uses boxes and cylinders; the openings of the probe holder are free, so the probes can be lifted out. The recess under the housing is partly open. The rear connectors, the plugs and the cables along the arm have no collision shapes; the cables behind the housing and the loops above the probes have them.
Masses/inertias are approximate model parameters (housing with arm bracket, power adapter and rear cables 1.49 kg, arm, probes and their cables 0.22 kg), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `bench_meter_arm_base_joint` | revolute | -1.571 to 1.571 | 1.2 | swings the arm: positive outward, away from the housing |
| `bench_meter_lower_arm_joint` | revolute | -0.436 to 0.611 | 0.2 | leans the lower arm: positive toward the front |
| `bench_meter_elbow_bracket_joint` | revolute | -0.611 to 0.436 | -0.2 | follows `lower_arm` × −1 |
| `bench_meter_upper_arm_joint` | revolute | -0.175 to 1.047 | 0.8 | raises (positive) or lowers the probe holder |
| `bench_meter_probe_holder_joint` | revolute | -1.047 to 0.175 | -0.8 | follows `upper_arm` × −1 |
| `bench_meter_ph_probe_joint` | prismatic | 0 to 0.14 | 0.14 | lifts the pH electrode out of the holder |
| `bench_meter_ec_probe_joint` | prismatic | 0 to 0.14 | 0 | lifts the conductivity probe out |
| `bench_meter_temperature_probe_joint` | prismatic | 0 to 0.14 | 0 | lifts the temperature probe out |
| `bench_meter_ph_cable_loop_joint` | prismatic | 0 to 0.07 | 0.07 | follows `ph_probe` × 0.5 |
| `bench_meter_ec_cable_loop_joint` | prismatic | 0 to 0.07 | 0 | follows `ec_probe` × 0.5 |
| `bench_meter_temperature_cable_loop_joint` | prismatic | 0 to 0.07 | 0 | follows `temperature_probe` × 0.5 |

## The level probe holder

Two parallelograms in the arm keep the probe holder level, so the probes hang upright in every position. Of the arm joints only three are free: `bench_meter_arm_base_joint`, `bench_meter_lower_arm_joint` and `bench_meter_upper_arm_joint`.
The elbow bracket and the probe holder follow them through `<mimic>` elements in the URDF. A loader that ignores `<mimic>` must set both to the negative value of the joint they follow. The second bar of each parallelogram is hidden in the arm and is not a separate link.

With a = lower arm, b = upper arm and s = arm base (radians), the middle between the pH electrode and the conductivity probe is at:

| Quantity | Formula |
| --- | --- |
| Distance r from the arm axis | 0.054 + 0.19 × cos(b − 0.6981) − 0.2 × sin(0.1745 − a) |
| Height of the probe tips | 0.2 × cos(0.1745 − a) + 0.19 × sin(b − 0.6981) − 0.056 |
| Position X | 0.12 + r × sin(s) |
| Position Y | 0.0875 − r × cos(s) |

At zero the tips are 19 mm above the support surface, the measuring position in a beaker. Raise the holder before moving it sideways out of a beaker.
Not every combination is free: with low arm positions the tips reach below the support surface, and an inward swing (negative) hits the housing. The inward swing is clear with the lower arm at 0.175 and the upper arm at 1.0.

## Cables

Each probe has its own cable to its connector on the rear: pH electrode to `bench_meter_ph_input`, conductivity probe to `bench_meter_ec_input`, temperature probe to `bench_meter_temperature_input`. A fourth cable connects `bench_meter_power_input` with the power adapter, which lies on the table behind the housing and belongs to the `bench_meter_body` link.
The cables are rigid parts of the links, laid so that they stay connected in every pose. They cross each pivot of the arm exactly on its axis, inside a dark cable guide, and lie in one turn around the column, where the arm swings.
The loop above each probe is a link of its own (`bench_meter_ph_cable_loop`, `bench_meter_ec_cable_loop`, `bench_meter_temperature_cable_loop`). It rises by half the lift of its probe through a `<mimic>` element, so the cable keeps its length while one side of the loop gets shorter and the other longer. A loader that ignores `<mimic>` must set these joints to half the position of the probe joint.
A cable therefore limits its probe to the 0.14 of its joint. To take a probe away from the meter, the consuming application has to detach the probe and hide or detach its cable loop.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `bench_meter_soft_key_1` | `bench_meter_body` | control |
| `bench_meter_soft_key_2` | `bench_meter_body` | control |
| `bench_meter_soft_key_3` | `bench_meter_body` | control |
| `bench_meter_soft_key_4` | `bench_meter_body` | control |
| `bench_meter_cal_key` | `bench_meter_body` | control |
| `bench_meter_mode_key` | `bench_meter_body` | control |
| `bench_meter_setup_key` | `bench_meter_body` | control |
| `bench_meter_help_key` | `bench_meter_body` | control |
| `bench_meter_ph_input` | `bench_meter_body` | tool_attachment |
| `bench_meter_reference_input` | `bench_meter_body` | tool_attachment |
| `bench_meter_ec_input` | `bench_meter_body` | tool_attachment |
| `bench_meter_temperature_input` | `bench_meter_body` | tool_attachment |
| `bench_meter_power_input` | `bench_meter_body` | tool_attachment |
| `bench_meter_holder_grip` | `bench_meter_probe_holder` | grasp |
| `bench_meter_ph_probe_grip` | `bench_meter_ph_probe` | grasp |
| `bench_meter_ec_probe_grip` | `bench_meter_ec_probe` | grasp |
| `bench_meter_temperature_probe_grip` | `bench_meter_temperature_probe` | grasp |
| `bench_meter_ph_probe_tip` | `bench_meter_ph_probe` | sensor_tip |
| `bench_meter_ec_probe_tip` | `bench_meter_ec_probe` | sensor_tip |
| `bench_meter_temperature_probe_tip` | `bench_meter_temperature_probe` | sensor_tip |

The Z axes of the key frames point out of the sloped face, so a finger presses against them. The keys are touch keys and do not move; the four soft keys have their meaning on the screen above them. The connector frames are where the plugs sit; their Z axes point out of the rear, those of the probe tips point down. `bench_meter_holder_grip` is the front edge of the probe holder, for guiding the arm.

The screen shows a fixed picture. The shapes of the arm, the probes and the rear connectors are generic, and their dimensions are estimates.
The URDF supplies geometry, articulation and frames. It does not model the flexing of the cables, the springs and the friction that hold the arm in place, the measurement, or the behaviour of the keys.
