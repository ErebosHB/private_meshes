# AICOR laboratory devices

**Author:** Vanessa Hassouna · developed for AICOR Solutions · licence: [BSD-3-Clause](LICENSE.txt).
The devices #174–#185 are by Yannick Schröder, under the same licence with their own notices.
Every device folder includes `LICENSE.txt`, `NOTICE.md` and `rights.json`; keep them
with every copy, as the licence requires. Third-party rights are preserved.

Each subdirectory is a self-contained device model. To reuse a device, copy
the entire device folder: `model.urdf` refers only to relative files under
`assets/`, and the GLB files embed their material images. Coordinates are metres with Z up.

## Devices of the AICOR laboratory

| ID | Directory | Model | Root frame |
| --- | --- | --- | --- |
| 158 | `centrifuge` | Housing, articulated lid, continuous rotor and four open sample sleeves | Base centre at the support surface |
| 159 | `dual_dispenser` | Dual reservoirs, nozzles, display and receiving cradle | Platform centre at the support surface |
| 161 | `scale` | Housing, weighing pan and open sample support collisions | Centre of the weighing pan |
| 162 | `tube_rack` | Two rows of three open positions | Base centre at the support surface |
| 160 | `refrigerator` | Compact cabinet, articulated glass door and six sample holders | Base centre at floor level |

These models retain the laboratory's link names, contact geometry and
joint limits. `metadata.json` records each original placement in the assembled
laboratory. The room, workbench and robot are not included.

## Further devices and consumables

| ID | Directory | Model | Root frame |
| --- | --- | --- | --- |
| 174 | `bottle_top_dispenser` | Piston dispenser on a one-litre bottle: lifting head, volume slider, recirculation valve, tilting nozzle and closure cap | Bottle centre at the support surface |
| 175 | `laboratory_bottle` | One-litre glass bottle with a screw cap that turns and lifts off, and a removable pouring ring | Bottle centre at the support surface |
| 176 | `adjustable_pipette` | Hand-held 100–1000 µl pipette: push button, volume ring, tip ejector and disposable tip | Outlet of the fitted tip, pipette upright |
| 177 | `pipette_tip_rack` | Box with a hinged lid and 96 loose 1000 µl tips that fit #176 | Base centre at the support surface |
| 178 | `refill_tip_rack` | Reusable base with a swappable insert and 96 loose 1250 µl tips | Base centre at the support surface |
| 179 | `twist_button_pipette` | Hand-held 20–200 µl pipette: push button with volume dial and free cap, height-adjustable tip ejector and disposable tip | Outlet of the fitted tip, pipette upright |
| 180 | `sample_cup` | Translucent 120 ml cup with a scale and a screw cap that turns and lifts off | Cup centre at the support surface |
| 181 | `disposable_syringe` | Two-part 5 ml syringe with a Luer slip cone and a sliding plunger | Outlet of the Luer cone, syringe upright |
| 182 | `syringe_filter` | Rigid 25 mm membrane filter whose inlet fits #181 | Outlet, filter upright |
| 183 | `autosampler_syringe` | Gas-tight 25 µl glass syringe with a fixed blunt needle and a sliding plunger | Tip of the needle, syringe upright |
| 184 | `bench_meter` | pH and conductivity meter with touch keys, an arm with a level probe holder, three probes that lift out, and their cables | Housing centre at the support surface |
| 185 | `gantry_autosampler` | Three-axis sampling gantry with the syringe #183, three drawers, two trays, four loose vials, a wash station, an injection valve, a hand terminal and the cables | Support surface below the middle of the beam |

These devices are not placed in the assembled laboratory, so their `metadata.json`
has no placement. The README in each folder describes its joints, frames and limits.

- **Loose parts:** `contents.json` in #177, #178 and #185 lists the poses of tips or
  vials that are not part of `model.urdf`. Spawn one `piece.urdf` per pose. The insert
  of #178 is also available alone as `refill.urdf`, and a vial of #185 with a
  removable cap as `vial.urdf`.
- **Coupled joints:** #184 and #185 use URDF `<mimic>` joints, which keep the probe
  holder level and let the cables follow. A loader that ignores `<mimic>` has to set
  these joints itself.

## Catalogue and previews

All 17 devices are in the web catalogue's
[Laboratory category](https://sunava.github.io/private_meshes/#laboratory), and their
descriptions live in `collection.json`. The Articulated/Rigid filter separates the
four rigid models #159, #161, #162 and #182 from the others.
Each folder includes `renders/rest.webp`; the articulated devices also include
`renders/open.webp`. From the repository root, regenerate

- the previews of #158–#162 with `scripts/render_laboratory.py` in Blender;
- the models and previews of #174–#185 with
  `blender --background --factory-startup --python scripts/build_<directory>.py`.
  Their shared code is in `scripts/laboratory_model.py`.

## Loading a device

```python
from pathlib import Path

from cramera.laboratory_devices import LaboratoryDevice, LaboratoryDeviceResource
from semantic_digital_twin.adapters.urdf import URDFParser
from semantic_digital_twin.spatial_types import Pose

model = LaboratoryDeviceResource(LaboratoryDevice.CENTRIFUGE)
device_world = URDFParser.from_file(str(model.urdf), prefix="centrifuge_one_").parse()

# Merge into an existing CRAM semantic world at any desired placement.
world.merge_world_at_pose(
    device_world,
    Pose.from_xyz_quaternion(0.3, 0.0, 0.9, 0.0, 0.0, 0.0, 1.0).to_homogeneous_matrix(),
)

# Copy the model to another machine or project.
model.copy_to(Path("my_devices"))
```

Choose a different parser prefix for each instance to avoid duplicate body and
joint names. Load every device of the AICOR laboratory by iterating over
`LaboratoryDevice`. The devices #174–#185 are not in that list. Load them by path, here
with the `semantic_digital_twin` API since 2026-11-26:

```python
world = URDFParser.from_file(
    file_path="objects/laboratory/bench_meter/model.urdf", prefix="bench_meter_one_"
).create_world()
```

These URDFs supply appearance, articulation and collision geometry. Instrument
controllers, weighing measurements, dispensing liquid, centrifuge interlocks,
simulated refrigeration temperatures and
the existing browser controls are implemented by the laboratory simulation; a
generic URDF loader does not execute those behaviors automatically. Collision
apertures use the same compound approximations as the assembled laboratory.

The centrifuge operating manuals are in [`centrifuge/manuals/`](centrifuge/manuals/).

Older CRAMERA versions resolve `resources/laboratory_devices/`. Update their
resource base to `resources/objects/laboratory/`, or use the optional
[legacy path helper](../../MIGRATION.md) before running the examples or exporter.

Regenerate the folders #158–#162 after authoring asset changes:

```sh
.venv/bin/python cramera/tools/laboratory/device_resources.py --prepare-rack
```

The preparation step separates the rack from older room assets, adds its carry
handle and hollow lower sample guides, and clears the drawer floor. It preserves
the embedded materials and can be repeated after regenerating the laboratory
URDF without rendering the room again.
