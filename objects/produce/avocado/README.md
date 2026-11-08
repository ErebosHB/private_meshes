# Avocado

Hass-type avocado built from its anatomy: pebbled skin, flesh and a loose pit.
Skin and flesh are each split in two halves along the long axis, the way an
avocado is cut around its pit, so a robot can open the fruit, lift out the pit
and scoop the flesh as separate steps. In MuJoCo the skin can also be peeled off
and the flesh cut into slices.

| Loader | File | Skin | Flesh |
| --- | --- | --- | --- |
| URDF (e.g. `semantic_digital_twin`) | `model.urdf` | two rigid halves | two rigid halves |
| MuJoCo | `model.xml` | 16 strips of 20 tiles that tear off when pulled | 2 × 4 slices that can be cut apart |

Original model by Yannick Schröder, generated procedurally by
[`scripts/generate_avocado.py`](../../../scripts/generate_avocado.py). The files
here are seed 0. Edit the generator, not the exported files.

| Rest | Open (pit stays in one half) |
| --- | --- |
| ![Whole avocado](renders/rest.webp) | ![Halved avocado with pit](renders/open.webp) |

## Parts

| Link | Part | Seed 0 mass |
| --- | --- | --- |
| `avocado` | root frame, no geometry | — |
| `avocado_skin_left`, `avocado_skin_right` | skin halves, 1.2–2 mm thick | 17.6 g, 17.5 g |
| `avocado_flesh_left`, `avocado_flesh_right` | flesh halves, with the pit cavity carved out | 96.5 g, 89.9 g |
| `avocado_pit` | whole pit, seated in the cavity | 32.3 g |

Every part hangs off `avocado` on a fixed joint at the identity pose; separating
the parts is up to the consuming application (re-parenting or detaching links).
The pit cavity in the flesh is carved from the same pit mesh, so pit and flesh
touch without gaps or overlap.

Coordinates are metres, Z up along the fruit's long axis, stem end up. The
origin is the bottom of the fruit on its axis. The halving plane is x = 0:
`left` is the −x half, `right` the +x half.

Flesh colour is stored per vertex (glTF `COLOR_0`): pale butter yellow at the
pit, yellow-green through the flesh and dark green under the skin. The cut faces
are finely gridded, so the colour runs smoothly across them. Masses and inertias come from the closed meshes with
approximate densities (skin 1050, flesh 960, pit 1150 kg/m³). Collision uses the
visual triangle meshes, which are concave; decompose them if your simulator needs
convex shapes.

`model.blend` shows the whole fruit at frame 1, the opened halves at frame 60 and
the whole fruit again at frame 120.

## Peeling, cutting, pitting and slicing in MuJoCo

| Peeling a strip | Cut, upper half set aside | Pit removed, stem slice cut off |
| --- | --- | --- |
| ![Skin strip peeled back](renders/mujoco_peel.webp) | ![Halves with the pit](renders/mujoco_cut.webp) | ![Pitted and sliced half](renders/mujoco_sliced.webp) |

`model.xml` splits the skin into 16 strips from stem to base (8 per half),
each of 20 tiles. Neighbouring tiles of a strip are linked by two springy
hinges, one bending the strip away from the fruit and one twisting it, so a
peeled strip curls and turns. The tiles are only used for collision and are hidden
(geom group 3). What you see is one continuous MuJoCo skin per strip
(`assets/mujoco/*.skn`): each of its vertices follows the two nearest tiles,
blended along the strip, so a strip comes off as one smooth curve with no visible
tiles. Each tile is held to its flesh slice by an equality
constraint at its centre of mass. MuJoCo has no breakable constraints, so
[`produce_peeling.py`](produce_peeling.py) releases a tile once it stays pulled
1.5 mm off its seat or dragged 3 mm along it for 5 steps in a row; a momentary
jolt passed through the constraints tears nothing. Pull a tile and the load passes
through the hinge to its neighbour, so the strip tears off tile by tile while
the other strips stay on. A distance is used rather than a force because
MuJoCo scales constraint forces with body mass: a 0.2 g tile never reaches a
newton-sized force. Pressing on the skin, or the fruit resting on it, never
releases a tile.

Each flesh half is cut across its length into 4 slices of 5 tile rows each, every
slice a body of its own. Welds hold neighbouring slices together and each slice
to its partner across the halving cut. Where a skin strip crosses from one slice
into the next, its tile has three slide joints and a roll hinge, locked by
equality constraints. Slicing releases the welds and those locks together, so a
slice comes away with its own piece of skin, as it would under a knife, and every
skin strip is drawn as one MuJoCo skin per slice. The flesh is drawn with a
texture that runs from pale yellow at the pit to dark green under the skin
(`assets/mujoco/avocado_flesh.png`, mapped by the texture coordinates of the
`*.obj` meshes), with sharp edges where the flesh was cut.

```python
import mujoco
from produce_peeling import Peeler  # in this folder

model = mujoco.MjModel.from_xml_path("objects/produce/avocado/model.xml")
data = mujoco.MjData(model)
peeler = Peeler(model, data, "objects/produce/avocado/mujoco_peel.json")
while running:
    mujoco.mj_step(model, data)
    peeler.step()      # releases tiles pulled off the flesh
peeler.cut()           # the halves come apart
peeler.remove_pit()    # the pit is free to leave its cavity
peeler.slice("right")  # cut the right half into its 4 slices
peeler.slice("left", 0)  # or cut only the stem slice off the left half
```

`mujoco_peel.json` lists the slices of each half (`flesh`, stem to base), the
welds between them (`constraints.slices`), the joint locks of the skin
(`skinJoins`) and the half holding the pit (`constraints.pit.side`).

Place the fruit in a scene with `MjSpec.attach` and no prefix. MuJoCo 3.x does
not prefix the bodies a skin follows, so a prefixed fruit fails to compile there;
its names already start with `avocado_`. If you do use a prefix with MuJoCo 4,
pass the same `prefix` to `Peeler`. The fruit is made of free bodies (eight flesh
slices, the pit, and the first tile of every strip), so attach it to a frame,
not a body. [`scripts/avocado_mujoco_demo.py`](../../../scripts/avocado_mujoco_demo.py)
does exactly that. It lays the fruit with the pit half down and holds the upper
half. It peels the upper half's strip that faces up most, cuts the fruit and parts
the halves along the cut. Then it lays the upper half on its cut face, lifts the
pit out and cuts off and carries away the stem slice of the lower half. It checks
every stage, including that no skin other than the pulled strip comes off.
`tests/test_produce_mujoco.py` runs it whenever MuJoCo is installed.

Contacts are set up so that attached parts don't collide with the flesh they sit on:

| Part | Collides with |
| --- | --- |
| Skin tiles | the world, robots (bit 1) and the flesh of their own half, so the peel front cannot sink into the fruit; once torn off, all flesh |
| Flesh slices | the world, robots, the skin, the pit and the neighbouring slices and other half; collision is 90-odd nearly convex pieces around the pit cavity, inset 1.2 mm under the skin, with 0.3 mm gaps between welded pieces |
| Pit | the world, robots and the flesh, all along; the flesh's collision cavity is cut from the pit grown by 1.5 mm, so the convex pieces leave it room in its seat but it cannot pass through the flesh |

The model is tested with MuJoCo 3.11 and 4.0 at a 2 ms time step with the
`implicitfast` integrator, which is what `model.xml` sets. With roughly 800
degrees of freedom it simulates at about a third of real time on a desktop CPU;
about half of each step is collision detection between the tiles and the
flesh. Skin and flesh
contacts are stiffer than MuJoCo's default; otherwise the hinges press the
light tiles into the flesh. The MuJoCo meshes
for the pit is a decimated copy (`assets/mujoco/*.stl`), and each tile collides as
its convex hull. Masses and inertias come from the
full-resolution meshes.

## Random variants

No two avocados are alike, so every seed gives a different, reproducible fruit:

```bash
blender -b --python scripts/generate_avocado.py -- --seed 7 --out /tmp/avocado_7
```

Add `--no-render` to skip the two preview renders. With them a run takes about
1.5 minutes, most of it cutting the MuJoCo skin tiles and flesh pieces.

| What varies | Range |
| --- | --- |
| Pit width | 30–44 mm |
| Pit length | 1.0–1.3 × its width |
| Pit shape | from round to egg-shaped, slightly flattened cross-section, low surface lumps |
| Pit position | centre at 30–45 % of the fruit's length, up to ±3 mm off-axis |
| Pit orientation | tilt up to ±8° about x and y, any rotation about its axis |
| Fruit size | 90–115 mm long, 58–70 mm wide (roughly 180–300 g) |
| Fruit outline | widest point and neck taper, 1–3 % irregular bulges |
| Skin | thickness 1.2–2 mm, pebble size 2.2–3.2 mm and depth 0.4–0.7 mm |

The pit is sampled until it leaves at least 7 mm of flesh on every side, so it
never breaks through the skin. `metadata.json` records the seed, every sampled
parameter, and each part's mass and volume.

## Not modelled

Ripeness (skin colour and flesh softness), browning, the stem and the papery seed
coat. Flesh does not deform, so scooping it needs your own model. The halving cut
and the slices are pre-made along fixed planes, and skin only tears along the
tile edges. The URDF supplies geometry and mass only; there, the skin halves are rigid
and separating parts is up to the consuming application.
