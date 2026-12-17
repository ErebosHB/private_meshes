# private_meshes: credits and licence

- **Author and design direction:** Vanessa Hassouna (33067562+sunava@users.noreply.github.com)
- **Developed for:** AICOR Solutions
- **Copyright:** Copyright (c) 2026, Vanessa Hassouna; Copyright (c) 2026, Yannick Schröder for the
  laboratory devices #174–#185 and the produce models
- **Licence:** BSD 3-Clause License, see [LICENSE.txt](LICENSE.txt) (SPDX: `BSD-3-Clause`), for the content
  listed under "Covered" and "Contribution by Yannick Schröder"

## Covered

- `environments/aicor_medical_lab/` and `objects/laboratory/` (including the centrifuge manuals): the AICOR laboratory
  assets and the manuals of the simulated centrifuge, except the devices #174–#185 named below.
- `objects/articulated/`: objects #151 and later, and the entries and rows that describe
  them in `collection.json` and the catalogue READMEs.
- The repository's top-level `README.md`, `NOTICE.md` and `rights.json`.

## Contribution by Yannick Schröder: laboratory devices #174–#185 and the produce models

Copyright (c) 2026, Yannick Schröder, licensed under the BSD 3-Clause License, see
[LICENSE.txt](LICENSE.txt) (SPDX: `BSD-3-Clause`):

- in `objects/laboratory/`: `bottle_top_dispenser/`, `laboratory_bottle/`, `adjustable_pipette/`,
  `pipette_tip_rack/`, `refill_tip_rack/`, `twist_button_pipette/`, `sample_cup/`,
  `disposable_syringe/`, `syringe_filter/`, `autosampler_syringe/`, `bench_meter/` and
  `gantry_autosampler/`. Each folder carries its own `LICENSE.txt` and names him in its
  `NOTICE.md` and `README.md`;
- their entries in `objects/laboratory/collection.json` and the lines that describe them in the READMEs;
- the scripts that build them: `scripts/laboratory_model.py` and the `scripts/build_<folder>.py` of each;
- the produce models in `objects/produce/`. Each model folder carries its own `LICENSE.txt` and
  names him in its `NOTICE.md` and `README.md`.

## Licence pending: contribution by Yannick Schroeder

Objects #001-#150 in `objects/articulated/`, together with `PROMPT.md`, `collection.json`,
`objects/articulated/README.md` and the category `README.md` files in the form he added
them, were contributed by Yannick Schroeder (commit c9cb1b3, pull request #1, 2026-10-19).
Their licence is not settled yet: the BSD-3-Clause licence of this repository does not cover
them until he agrees. Their `NOTICE.md` and `README.md` files keep the placeholders
`<OWNER>` and `<AUTHOR>` until then.

## Not covered

Not covered by the licence, and keeping their own rights and terms: the AICOR name and the
AICOR logo artwork in the visual models (no trademark or logo permission is granted), font
artwork, the separately obtained PR2 model, and the CRAM/CRAMERA software. Typology references named in object notices (manufacturer or retailer catalogues)
were used only for the kind of object and its size class; no material from them is included.

## History

Licence history: the laboratory assets were first described as GPL-3.0-only, then from
2026-09-25 as permission-only (`LicenseRef-AICOR-Laboratory-Assets`). On 2026-10-21 the
copyright holder relicensed them under BSD-3-Clause. Permissions validly granted earlier are
not withdrawn.
