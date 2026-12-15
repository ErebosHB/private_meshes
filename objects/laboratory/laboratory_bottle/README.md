# Laboratory Bottle, Screw Cap

One-litre borosilicate glass laboratory bottle with a 45 mm neck thread, a ribbed screw cap that turns and lifts off, and a removable pouring ring.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows closed/rest at frame 1,
an inspection pose at frame 60, and closed/rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (write-on field) toward negative Y. Origin at floor level, centre of the bottle.
Use a unique URDF parser prefix for each instance.
Size: 101 mm across, 230 mm high with the cap on, 225 mm to the glass rim.
Collision uses rings of boxes for the bottle, neck, pouring ring and cap, so the open bottle can be filled, poured and reached into.
Masses/inertias are approximate model parameters (bottle 524 g, cap 15 g, pouring ring 1.4 g, empty), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `laboratory_bottle_pouring_ring_joint` | prismatic | 0 to 0.03 | 0.016 | pulls the pouring ring off the rim, once the cap is off |
| `laboratory_bottle_cap_carriage_joint` | prismatic | 0 to 0.06 | 0.05 | lifts the cap off the neck |
| `laboratory_bottle_cap_joint` | continuous | no limits | 0 | turns the cap; positive unscrews |

## Opening the cap

The thread has a pitch of 4 mm. URDF has no screw joint, so turning and lifting are two joints that a controller has to couple: while the cap is on the thread, the carriage position is 0.004 × turn angle / 2π. After about two and a quarter turns the cap is free and only the carriage moves.

| Step | Cap carriage | Pouring ring |
| --- | --- | --- |
| Closed | 0 | 0 |
| Cap free of the thread | 0.009 | 0 |
| Cap clear above the pouring ring | 0.024 or more | 0 |
| Pouring ring off the rim | 0.030 or more | 0.006 or more |

Keep the pouring ring position at or below the carriage position, otherwise the ring runs into the cap. Both parts stay above the neck; to set the cap down elsewhere, the consuming application has to detach it.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `laboratory_bottle_contents_volume` | `laboratory_bottle_body` | container_volume |
| `laboratory_bottle_bottle_grip` | `laboratory_bottle_body` | grasp |
| `laboratory_bottle_neck_thread` | `laboratory_bottle_body` | tool_attachment |
| `laboratory_bottle_cap_grip` | `laboratory_bottle_cap` | grasp |
| `laboratory_bottle_pouring_ring_grip` | `laboratory_bottle_pouring_ring` | grasp |
| `laboratory_bottle_pour_edge` | `laboratory_bottle_pouring_ring` | pour_edge |

`laboratory_bottle_pour_edge` marks the front of the drip lip, where liquid leaves when the bottle is tipped forward. `laboratory_bottle_neck_thread` is the centre of the glass rim.

The scale marks every 100 ml up to 900 ml, at the height the volume reaches in the straight part of the bottle.

The URDF supplies geometry, articulation and frames. It does not model the liquid, thread friction, the seal between cap and pouring ring, or glass breakage.
