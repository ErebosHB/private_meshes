# Avocado

Hass-type avocado built from its anatomy: pebbled skin, flesh and a loose pit.
Skin and flesh are each split in two halves along the long axis, the way an
avocado is cut around its pit, so a robot can open the fruit, lift out the pit
and scoop the flesh as separate steps. In MuJoCo the skin peels off wherever it is
pulled, and the flesh can be cut anywhere along the fruit and lengthwise through
its axis.

| Loader | File | Skin | Flesh |
| --- | --- | --- | --- |
| URDF (e.g. `semantic_digital_twin`) | `model.urdf` | two rigid halves | two rigid halves |
| MuJoCo | `model.xml` | 708 tiles that peel off wherever they are pulled | 168 chunks that a knife plane cuts apart |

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

## Handling, peeling, cutting and pitting in MuJoCo

| Gripped and lifted | Peeling a strip | Halved, pit in place | Pit removed, slice cut off |
| --- | --- | --- | --- |
| ![Avocado lifted by a parallel gripper](renders/mujoco_grasp.webp) | ![Skin strip peeled back](renders/mujoco_peel.webp) | ![Halves with the pit](renders/mujoco_cut.webp) | ![Pitted and sliced half](renders/mujoco_sliced.webp) |

In `model.xml` every part is a free body, and equality constraints hold the parts
together:

- **Flesh**: 14 slabs across the long axis, each split into 12 wedges around it,
  make 168 chunks. Each chunk is welded to its neighbours. The slab boundaries
  are 7–8 mm apart in the middle of the fruit and closer toward the ends.
- **Skin**: 32 rows from stem to base with 24 tiles each (12 in the rows near
  the stem and the base) make 708 tiles, each welded to the chunk under it.
  Every tile is a mesh of its own with pebbled outside, smooth inside and cut
  sides. Together they look like one surface.
- **Links**: neighbouring tiles are joined by a hinge along their shared edge (a
  point connection at each end). A link switches on once one of its two tiles
  has come off.
- **Pit**: welded into its seat, and collides with the flesh all along.

[`produce_peeling.py`](produce_peeling.py) switches these constraints, since
MuJoCo has none that break. Call `Peeler.step()` after every `mj_step`:

- **Peeling.** A tile comes off when its weld is loaded past the skin's hold on
  the flesh for 5 steps in a row. That is when it is pulled outward at an edge
  with more than 5 kPa times its area (about 0.2 N in the middle of the fruit),
  or dragged along the flesh with more than 1 MPa times it. Grab any tile and
  pull it out and back, and the peel starts there. Pressing on the skin, gripping
  the fruit or setting it down never releases a tile.
- **Tearing.** A link tears when its load exceeds 10 N/m times its edge length
  and its toughness. Links between neighbouring columns have toughness 1, links
  along a column 4, each varied by ±25 % per seed. The skin therefore holds
  better along a column than across it, and a peel runs from stem to base in a
  strip one or two tiles wide, as on a real avocado. A strip pulled flat along
  the fruit, rather than peeled back, snaps instead.
- **Cutting.** `cut(point, normal)` releases every flesh weld and skin link
  between chunks on opposite sides of a knife plane. The cut lands on the slab
  or wedge boundary nearest the plane, and the skin goes with the flesh it is
  on. `slice(height)` cuts across the fruit at any height. `halve(angle)` cuts
  lengthwise through the axis at any angle, landing on the nearest multiple of
  30°; the default is x = 0, the cut the URDF halves are made with. Give
  `body=` (any chunk, tile or the pit) to place the plane in the fruit frame as
  that piece carries it, and to cut only that piece. `pieces()` lists the
  separate pieces of flesh.

```python
import mujoco
from produce_peeling import Peeler  # in this folder

model = mujoco.MjModel.from_xml_path("objects/produce/avocado/model.xml")
data = mujoco.MjData(model)
peeler = Peeler(model, data, "objects/produce/avocado/mujoco_peel.json")
while running:
    mujoco.mj_step(model, data)
    peeler.step()                      # peels tiles and tears links that are pulled
peeler.halve()                         # the halves come apart
peeler.remove_pit()                    # the pit is free to leave its cavity
peeler.slice(0.04, body=peeler.pit_flesh)  # cut the pit half 40 mm above the base
peeler.peeled_with("avocado_skin_19_19")   # the strip that came off with this tile
```

The criteria are forces, not distances. In equilibrium a force is what the robot
applies, whatever the masses of the parts. How far a part gives under a force,
on the other hand, scales with force over mass in MuJoCo, and a tile weighs
0.05 g. The force is read from the constraint force of the tile's weld or of the
link. Friction on the skin counts toward dragging.

**Firm to the touch.** While a tile is on, the fruit collides through a copy of
the tile's shape (`*_shell`) on the flesh chunk under it. A chunk weighs 20–40
times as much as a tile, so contacts on the skin stay firm. The tile's own
collision shape switches on when it comes off. Collision shapes follow the
smooth skin, not its pebbles. Welds and contacts are stiff (time constant 4 ms,
impedance 0.99–0.999), and `solmix="1000"` makes the fruit's contact parameters
win over the defaults of whatever touches it. In the demo, two 50 g fingers
squeezing with 10 N sink 0.24 mm into the skin and lift the fruit without a
tile coming off. The previous version of this model, whose tiles hung on springy
hinges, gave way 3 mm under the same kind of grip, and 12 mm at 20 N with
MuJoCo's default friction cones.

**Grasping.** Use elliptic friction cones with `impratio="10"`, as `model.xml`
does. With the default pyramidal cones a held fruit creeps out of the fingers.
A scene the fruit is attached to keeps its own options, so set them there.
Grab a tile with a dynamic body, such as a robot finger or the demo's 50 g hand
that a soft weld drags after a mocap target. Do not weld a mocap body straight
to a tile: a kinematic body and the tile's stiff links fight over a 0.05 g tile,
and the simulation becomes unstable.

**Peeled skin.** A peeled tile that still hangs on links gets an armature (2 g,
2·10⁻⁸ kg m²) on its free joint: inertia without weight. Without it, a tile
carrying a peel force of a few tenths of a newton is thrown far within one time
step whenever a neighbouring link tears. The armature makes a hanging strip
swing more slowly; how it hangs and every force stay the same. Tiles that have
torn free lose it again, and collide softly.

`mujoco_peel.json` lists the tiles (body, shell, weld, chunk, row and column),
the links (their two connections, kind and toughness), the flesh chunks (slab,
sector, side and collision pieces), the welds between chunks, the slab heights,
the pit and the contact bits. The Peeler changes the model as the fruit comes
apart: contact bits, and armature on peeled tiles. After `mj_resetData`, call
`Peeler.reset()`.

Place the fruit in a scene with `MjSpec.attach`, with any prefix, and pass the
same `prefix` to `Peeler`. The fruit is made of free bodies, so attach it to a
frame, not a body.
[`scripts/avocado_mujoco_demo.py`](../../../scripts/avocado_mujoco_demo.py) does
exactly that. It lays the fruit with the pit half down, grips it with a parallel
gripper, lifts it 3 cm and sets it down. Then it grabs a random tile on top and
peels a strip toward the stem or the base, halves the fruit and lays the upper
half on its cut face. It lifts the pit out, slices the lower half at a random
height and carries the stem-side piece away. `--seed` picks the tile, the
direction and the height. The demo checks every stage, including that no skin
comes off except with the peeled strip. `tests/test_produce_mujoco.py` runs it
for two seeds whenever MuJoCo is installed, and checks cuts at random spots.

Contacts are set up so that parts held together do not collide with each other:

| Part | Collides with |
| --- | --- |
| Skin, while on (shells on the flesh) | the world, robots (bit 1) and other pieces of flesh |
| Peeled tiles | the world, robots and all flesh |
| Flesh chunks | the world, robots, the pit and other pieces of flesh; collision is 177 convex pieces, 0.5 mm under the skin, with 0.3 mm gaps between chunks |
| Pit | the world, robots and the flesh, all along; the flesh's collision pieces keep 1.5 mm from it, so it has room in its seat but cannot pass through the flesh |

Before any cut the whole fruit is one piece. Each cut gives every separate
piece of flesh a contact bit of its own (24 are available; beyond that, pieces
share bits and those do not collide with each other). MuJoCo filters contacts by
the bits of whole bodies before it looks at single geoms, so the Peeler updates
`body_contype` and `body_conaffinity` too.

The model is tested with MuJoCo 3.11 and 4.0 at a 2 ms time step with the
`implicitfast` integrator. With about 5300 degrees of freedom it simulates at
roughly a quarter of real time on a desktop CPU, about as fast as the previous
version with 320 tiles. Most of each step is MuJoCo's constraint solver;
`Peeler.step()` adds about 1 ms. Bodies are listed with the flesh before the skin
on purpose: MuJoCo factorises from the last degree of freedom back, and a tile,
coupled to its chunk only, is cheap to eliminate first. The pit's MuJoCo mesh is
a decimated copy (`assets/mujoco/avocado_pit.stl`). Masses and inertias come
from the full-resolution meshes.

## Random variants

No two avocados are alike, so every seed gives a different, reproducible fruit:

```bash
blender -b --python scripts/generate_avocado.py -- --seed 7 --out /tmp/avocado_7
```

Add `--no-render` to skip the two preview renders. A run then takes about half a
minute, most of it cutting the MuJoCo flesh chunks; with the renders, about a
minute and a quarter.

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
coat. Flesh does not deform, so scooping it needs your own model. Cuts land on the
boundaries between flesh chunks: a plane at a slant to the axis, or lengthwise
off the axis, comes out as a staircase along them. Skin tears only along tile
edges, and comes off only by peeling, not by shearing. The URDF supplies geometry and mass only; there, the skin halves are rigid
and separating parts is up to the consuming application.
