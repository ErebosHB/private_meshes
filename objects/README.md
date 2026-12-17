# Objects

Independently loadable models live here. Copy the complete model folder,
including its meshes, documentation and notices.

| Collection | Contents | Entry point |
| --- | --- | --- |
| [Articulated objects](articulated/README.md) | 164 furniture, appliance, workshop and storage models, grouped into 12 categories | `<category>/<id>-<slug>/model.urdf` or `model.blend` |
| [Laboratory devices](laboratory/README.md) | 17 devices and consumables: instruments, pipettes and tips, syringes, bottles and cups | `<device>/model.urdf`, for #174–#185 also `model.blend` |
| [Fruits and vegetables](produce/README.md) | Avocado with skin, flesh and pit as separate, painted glTF parts | `<produce>/model.urdf` or `model.blend` |

The [web catalogue](https://sunava.github.io/private_meshes/) covers the
articulated and laboratory collections, with a Laboratory category and an Articulated/Rigid filter.
Most laboratory devices have moving joints; the dual dispenser, scale, tube rack
and syringe filter are rigid. Each device has a rendered preview and a complete
ZIP download. Articulated devices also have an inspection preview. The devices
#158–#162 include URDF and GLB files but no Blender project; #174–#185 also
include `model.blend`.

The centrifuge's simulation manuals are stored with that device in
[`laboratory/centrifuge/manuals/`](laboratory/centrifuge/manuals/).

Whole rooms and prearranged scenes belong in [environments/](../environments/README.md).
Keep asset-specific licence notices with each model; see the repository's
[licence scope](../NOTICE.md).
