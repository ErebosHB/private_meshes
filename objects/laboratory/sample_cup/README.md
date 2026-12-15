# Sample Cup, Screw Cap, 120 ml

Translucent 120 ml sample cup with graduation and write-on field; the ribbed screw cap turns and lifts off.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. Its timeline shows closed/rest at frame 1,
an inspection pose at frame 60, and closed/rest again at frame 120.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (write-on field) toward negative Y. Origin at floor level, centre of the cup.
Use a unique URDF parser prefix for each instance.
Size: 62.5 mm across the cap, 71.8 mm high with the cap on, 69.8 mm to the rim of the cup. The cup is 52 mm wide at the bottom.
Collision uses rings of boxes for the cup and the cap, so the open cup can be filled, poured and reached into.
Masses/inertias are approximate model parameters (cup 16 g, cap 8 g, empty), not manufacturer specifications.

## Moving parts

| Joint | Motion | Range | Inspection position | Function |
| --- | --- | --- | --- | --- |
| `sample_cup_cap_carriage_joint` | prismatic | 0 to 0.04 | 0.03 | lifts the cap off the cup |
| `sample_cup_cap_joint` | continuous | no limits | 0 | turns the cap; positive unscrews |

## Opening the cap

The thread has a pitch of 4.5 mm. URDF has no screw joint, so turning and lifting are two joints that a controller has to couple: while the cap is on the thread, the carriage position is 0.0045 × turn angle / 2π.

| Step | Cap carriage |
| --- | --- |
| Closed | 0 |
| Cap free of the thread, after one and a quarter turns | 0.0056 |
| Cap clear above the rim | 0.013 or more |

The cap stays above the cup; to set it down elsewhere, the consuming application has to detach it.

## Volume

The cup holds 138 ml up to the rim. The scale marks every 10 ml up to 100 ml, at the height the volume reaches in the model.

| Volume in ml | Liquid level above the floor in mm |
| --- | --- |
| 50 | 27.7 |
| 100 | 51.9 |
| 120 | 61.2 |

In MuJoCo, 40 balls of 9 mm diameter stay in the open cup, and in the closed cup when it is turned upside down within two seconds. Contents that hit the thin cap at about 1 m/s pass through it with MuJoCo's default contacts; a `solref` time constant of 0.004 s and a time step of 0.25 ms keep them in.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `sample_cup_contents_volume` | `sample_cup_body` | container_volume |
| `sample_cup_cup_grip` | `sample_cup_body` | grasp |
| `sample_cup_pour_edge` | `sample_cup_body` | pour_edge |
| `sample_cup_cap_seat` | `sample_cup_body` | tool_attachment |
| `sample_cup_cap_grip` | `sample_cup_cap` | grasp |

`sample_cup_pour_edge` is the front of the rim, where liquid leaves when the cup is tipped forward. `sample_cup_cap_seat` is the pose of the closed cap.

The URDF supplies geometry, articulation and frames. It does not model the liquid, thread friction, the seal of the cap, or sterility.
