# Fruits and vegetables

Produce modelled from its anatomy, with each part a separate link (for example
skin, flesh and pit), so robots can cut, peel and pit them step by step. Each
model is generated from a seed: every seed gives a different but reproducible
specimen, because no two fruits are alike.

| Directory | Model | Parts | Generator |
| --- | --- | --- | --- |
| [`avocado`](avocado/README.md) | Hass-type avocado, halved along its long axis; in MuJoCo the skin peels off wherever it is pulled and the flesh cuts apart anywhere | skin halves (MuJoCo: 708 tiles), flesh halves (MuJoCo: 168 chunks), pit | [`scripts/generate_avocado.py`](../../scripts/generate_avocado.py) |

Copy a complete model folder to reuse it. `model.urdf` refers only to its own
`assets/*.glb`, and `model.xml` (MuJoCo) only to its own `assets/mujoco/`.
Peeling, cutting and pitting in MuJoCo go through `produce_peeling.py`, which is
copied into each model folder. Coordinates are metres with Z up. Generators run
in Blender 4.2 or newer.
