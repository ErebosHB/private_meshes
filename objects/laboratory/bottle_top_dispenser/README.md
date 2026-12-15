# Bottle-Top Dispenser

Hand-operated piston dispenser on a one-litre glass bottle; the head lifts to draw liquid, a slider sets 5 to 50 ml, and the valve block swivels 360 degrees on the bottle.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows closed/rest at frame 1,
an inspection pose at frame 60, and closed/rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (scale and slider) toward negative Y, nozzle toward negative X. Origin at floor level, centre of the bottle.
Use a unique URDF parser prefix for each instance.
Collision uses rings of boxes for the bottle, adapter, glass cylinder and piston head, so the bottle, neck and cylinder bore stay hollow.
Masses/inertias are approximate model parameters (bottle with adapter 547 g, dispenser 364 g, all empty), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `bottle_top_dispenser_valve_block_joint` | continuous | no limits | 0 | swivels the dispenser on the bottle adapter |
| `bottle_top_dispenser_piston_head_joint` | prismatic | 0 to 0.0812 | 0.065 | lifts to draw liquid, pushes down to dispense |
| `bottle_top_dispenser_volume_slider_joint` | prismatic | 0 to 0.0731 | 0.0568 | slides down to set a larger volume |
| `bottle_top_dispenser_recirculation_valve_joint` | revolute | 0 to 1.57 | 1.57 | 0 dispenses, 1.57 returns liquid to the bottle |
| `bottle_top_dispenser_nozzle_joint` | revolute | 0 to 0.7 | 0.45 | tilts the outlet outward |
| `bottle_top_dispenser_nozzle_cap_joint` | revolute | 0 to 2.6 | 2.2 | swings the closure cap off the outlet |

## Dosing

The cylinder bore is 28 mm, so the head rises 1.624 mm per millilitre. The scale marks every millilitre.

| Quantity | Formula |
| --- | --- |
| Set volume in ml | 5 + slider position / 0.001624 |
| Drawn volume in ml | head position / 0.001624 |
| Highest head position for a set volume | slider position + 0.00812 |

On a real dispenser the slider stops the head at the set volume. The URDF joint limits do not depend on each other, so a controller has to keep the head below the highest position in the table; above it the slider tab passes through the stop ring. The inspection pose shows 40 ml set and drawn.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `bottle_top_dispenser_bottle_volume` | `bottle_top_dispenser_body` | container_volume |
| `bottle_top_dispenser_bottle_grip` | `bottle_top_dispenser_body` | grasp |
| `bottle_top_dispenser_neck_adapter` | `bottle_top_dispenser_body` | tool_attachment |
| `bottle_top_dispenser_head_grip` | `bottle_top_dispenser_piston_head` | grasp |
| `bottle_top_dispenser_volume_slider_pad` | `bottle_top_dispenser_volume_slider` | control |
| `bottle_top_dispenser_recirculation_valve_tip` | `bottle_top_dispenser_recirculation_valve` | control |
| `bottle_top_dispenser_dispense_outlet` | `bottle_top_dispenser_nozzle` | dispense_outlet |
| `bottle_top_dispenser_nozzle_cap_tab` | `bottle_top_dispenser_nozzle_cap` | grasp |

The Z axis of `bottle_top_dispenser_dispense_outlet` points in the direction of flow. `bottle_top_dispenser_neck_adapter` marks the 45 mm adapter where the dispenser sits on the bottle.

The URDF supplies geometry, articulation and frames. It does not model the liquid, suction, valve balls, seals or friction, unscrewing the dispenser from the bottle, or extending the telescopic intake tube.
