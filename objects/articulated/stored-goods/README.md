# Stored Goods

Packaged pantry goods whose contents are loose bodies: open the carton and tip it to pour them out.

4 objects. Each folder holds `model.blend`, `model.urdf`, `assets/*.glb`, the model's `README.md` and `NOTICE.md`, and two renders (`renders/rest.webp` closed, `renders/open.webp` mid-pour from the physics check).

The contents are loose bodies, not links of `model.urdf`: `piece.urdf` is one piece and `contents.json` lists the settled pose of every piece in the carton's body frame, so a simulator spawns one `piece.urdf` per pose. `simulate_pour.py` (PyBullet) tips the carton to an angle and counts what pours out; each README lists the measured results. The models are built by `scripts/build_stored_goods/`.

| Closed | Pouring | Object | Size W × D × H (cm) | Moving joints | Interaction frames | Contents |
| --- | --- | --- | --- | --- | --- | --- |
| <img src="./170-cereal_box_tuck_top/renders/rest.webp" width="160"> | <img src="./170-cereal_box_tuck_top/renders/open.webp" width="160"> | **[#170 Cereal Box, Tuck Top](./170-cereal_box_tuck_top/)**<br>Tall breakfast-cereal carton with a tuck-in lid and two dust flaps; 340 cereal pillows inside are loose bodies that pour out of the open top when the box is tipped forward. | 20 × 7 × 29 | 3× hinges | 4 | 340 × cereal pillow |
| <img src="./171-penne_box_pour_flap/renders/rest.webp" width="160"> | <img src="./171-penne_box_pour_flap/renders/open.webp" width="160"> | **[#171 Pasta Box with Pour Flap, Penne](./171-penne_box_pour_flap/)**<br>Short-pasta carton with a glued top and a pour flap over its right end, plus a film window; 287 penne inside are loose bodies that pour through the flap when the box is tipped right. | 16 × 7 × 24 | 1× hinges | 4 | 287 × penne |
| <img src="./172-noodle_nest_box/renders/rest.webp" width="160"> | <img src="./172-noodle_nest_box/renders/open.webp" width="160"> | **[#172 Egg Noodle Nest Box, Tuck Lid](./172-noodle_nest_box/)**<br>Carton of dried egg-noodle nests with a tuck-in lid and a film window; the 8 nests are loose bodies that tumble out when the open box is tipped forward. | 15 × 7 × 14 | 1× hinges | 4 | 8 × egg noodle nest |
| <img src="./173-sugar_cube_box_flip_lid/renders/rest.webp" width="160"> | <img src="./173-sugar_cube_box_flip_lid/renders/open.webp" width="160"> | **[#173 Sugar Cube Box, Flip Lid](./173-sugar_cube_box_flip_lid/)**<br>Small sugar carton with a flip lid whose skirt closes over the front wall; 192 sugar cubes packed in layers are loose bodies that slide out when the open box is tipped forward. | 11 × 7 × 11 | 1× hinges | 4 | 192 × sugar cube |

[← All categories](../)
