# Syringe Filter, 25 mm

Rigid 25 mm membrane filter, 0.22 µm, with a Luer lock inlet that fits the disposable syringe and a Luer slip outlet.

Original concept model by Yannick Schröder.
Typology drawn from a public product catalogue; not a replica of, or affiliated with, any manufacturer's product.

`model.blend` is editable in Blender 5.2 or newer. The object has no moving parts.
`model.urdf` loads independently using only local `assets/*.glb` files.
Licensed under BSD-3-Clause (see LICENSE.txt and NOTICE.md); keep both with every copy.

Coordinates are metres, Z up, front (printed label) toward negative Y. The filter is upright, inlet up, and the origin is its outlet. It does not stand on its own.
Use a unique URDF parser prefix for each instance.
Size: 30.6 mm across, 27 mm high, for a membrane of 25 mm.
Collision uses cylinders for the housing and a ring of boxes for the inlet, so a syringe cone can enter it. The flow path through the filter is closed in the collision model.
Masses/inertias are approximate model parameters (4 g), not manufacturer specifications.

## Fitting it to a syringe

The inlet takes the Luer cone of `disposable_syringe` (#181), 6 mm deep. `syringe_filter_syringe_seat` is where the outlet of the fitted syringe sits: place the root link of the syringe at this frame, 0.021 above the origin of the filter. The parts then have 0.02 mm of play and do not touch.
The consuming application has to attach the two. With both fitted, the point to aim at is the outlet of the filter.

## Interaction frames

| Frame | Attached to | Purpose |
| --- | --- | --- |
| `syringe_filter_housing_grip` | `syringe_filter_housing` | grasp |
| `syringe_filter_syringe_seat` | `syringe_filter_housing` | tool_attachment |
| `syringe_filter_outlet` | `syringe_filter_housing` | dispense_outlet |

The Z axis of `syringe_filter_outlet` points down, in the direction of flow.

The URDF supplies geometry and frames. It does not model the liquid, the pressure across the membrane, the grip of the cone, or the turn of a lock connector.
