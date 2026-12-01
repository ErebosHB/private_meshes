# Avocado

Hass-type avocado of three solid parts: the skin, the flesh with the pit's cavity, and
the pit. Each part is a closed surface in a glTF binary file (`.glb`) that carries its
own painting, so the parts fit into each other without gaps or overlap and look like a
real avocado in any glTF viewer, Blender or Isaac Sim.

| Rest: the whole fruit on its base | Open: halved round the pit, cut faces up |
| --- | --- |
| ![Whole avocado with its dark green, pebbled skin](renders/rest.webp) | ![Two avocado halves; the pit stays in one, the other shows the empty cavity](renders/open.webp) |

The previews are rendered with Blender's Cycles from the `.glb` files, lit by three area
lights and a dim white world, on a floor that only catches shadows over a white
background. The colours are the paintings' own: dark green skin, flesh that turns from
green under the skin to pale yellow at the pit, and a brown, veined pit.

Original model by Yannick Schröder. It is the solid avocado of the CRAM avocado demos
(`coraplex/resources/objects/solid_avocado` in cram2's cognitive_robot_abstract_machine),
which was rebuilt from the procedural avocado this folder held before, and is painted by
the demos' `appearance.py` with seed 0 at the middle of the ripe stage. The folder holds
the whole fruit only; the halves in the open render were cut with the demos' cutting code
for the preview.

## Parts

| Link | Part | Mass |
| --- | --- | --- |
| `avocado` | root frame, no geometry | — |
| `avocado_skin` | skin, about 1.5 mm thick, closed shell round the flesh | 34.6 g |
| `avocado_flesh` | flesh, with the pit's cavity carved out | 190.6 g |
| `avocado_pit` | pit, about 4 cm long, seated in the cavity | 32.3 g |
| | whole fruit, 111 mm long and 68 mm across | 257.6 g |

Every part hangs off `avocado` on a fixed joint at the identity pose; separating the
parts is up to the consuming application. Masses, centres of mass and inertias come from
the closed meshes with the densities of skin (1050 kg/m³), flesh (960 kg/m³) and pit
(1150 kg/m³); `metadata.json` lists them with each part's volume.

Coordinates are metres, Z up along the fruit's long axis, stem end up. The origin is the
bottom of the fruit on its axis. The `.glb` files are Y up, as glTF prescribes, and the
URDF turns them into this frame with `rpy="1.5707963 0 0"` on every visual and collision.

## Look

Each `.glb` embeds its painting as the base colour of a glTF PBR material (metallic 0):

- **Skin** (1024 × 768 pixels): pebbled, dark green turning purple-black as it ripens,
  painted here at the middle of the ripe stage, with a normal map for the pebbles;
  roughness 0.65.
- **Flesh** (256 × 512): bright green just under the skin, turning yellow-green and then
  pale yellow towards the pit, with fibres from the stem to the base; roughness 0.35.
- **Pit** (512 × 256): brown, with lighter patches and darker veins; roughness 0.45.

Where a point lies in its painting follows from where it lies in the fruit, so the
paintings line up across the parts. Vertices are split where the painting or a sharp
edge needs it; merge them by position to get watertight meshes.

`model.blend` holds the three parts under an empty `avocado`, with the camera, lights,
world and render settings of the rest preview (Cycles, Standard view transform,
1200 × 960). Rendering it gives that preview without the floor's shadow.

## Loading

```python
from semantic_digital_twin.adapters.urdf import URDFParser

world = URDFParser.from_file(file_path="model.urdf", prefix="avocado_one_").create_world()
```

`semantic_digital_twin` resolves the URDF's relative mesh paths against the working
directory, so run this from this folder.

Collision uses the visual meshes. The skin and the flesh are concave (the skin is a
shell, the flesh has the cavity), so decompose them if your simulator needs convex
shapes; the pit is nearly convex.

## Not here

Simulating the avocado (cutting, peeling, slicing and scooping, and how it gives way as
it ripens) belongs to the CRAM avocado demos (`coraplex/demos/coraplex_solid_avocado_demo`
in cram2's cognitive_robot_abstract_machine), not to this folder. The stem and the
papery seed coat are not modelled.
