"""Write model.urdf (carton) and piece.urdf (one loose content body) for a stored-goods spec."""
from specs import PIECES, build_carton, inertial_from_boxes, piece_inertia


def f(v):
    return f"{v:.6g}"


def v3(v):
    return " ".join(f(x) for x in v)


def carton_urdf(spec, visuals=True):
    links, frames, _ = build_carton(spec)
    slug = spec["slug"]
    out = ['<?xml version="1.0"?>', f'<robot name="{slug}">']
    for link in links:
        boxes = [b for b in link.vis if b[2] not in ("film",)]
        m, com, I = inertial_from_boxes(boxes)
        out.append(f'  <link name="{link.name}">')
        out.append(f'    <inertial><origin xyz="{v3(com)}" rpy="0 0 0"/><mass value="{f(m)}"/>'
                   f'<inertia ixx="{f(I[0][0])}" ixy="{f(I[0][1])}" ixz="{f(I[0][2])}" '
                   f'iyy="{f(I[1][1])}" iyz="{f(I[1][2])}" izz="{f(I[2][2])}"/></inertial>')
        if visuals:
            out.append(f'    <visual><origin xyz="0 0 0" rpy="0 0 0"/><geometry>'
                       f'<mesh filename="assets/{link.name}.glb"/></geometry></visual>')
        for c, s in link.col:
            out.append(f'    <collision><origin xyz="{v3(c)}" rpy="0 0 0"/><geometry><box size="{v3(s)}"/>'
                       f'</geometry></collision>')
        out.append('  </link>')
        if link.joint:
            j = link.joint
            out.append(f'  <joint name="{link.name}_joint" type="{j["type"]}">')
            out.append(f'    <parent link="{link.parent}"/><child link="{link.name}"/>')
            out.append(f'    <origin xyz="{v3(j["xyz"])}" rpy="0 0 0"/>')
            out.append(f'    <axis xyz="{v3(j["axis"])}"/>')
            out.append(f'    <limit lower="{f(j["lower"])}" upper="{f(j["upper"])}" effort="5.0" velocity="1.0"/>')
            out.append('  </joint>')
    for name, parent, xyz, _ in frames:
        # a negligible inertial keeps loaders such as PyBullet from assigning a default 1 kg to frame links
        out.append(f'  <link name="{name}"><inertial><origin xyz="0 0 0" rpy="0 0 0"/><mass value="1e-06"/>'
                   f'<inertia ixx="1e-12" ixy="0" ixz="0" iyy="1e-12" iyz="0" izz="1e-12"/></inertial></link>')
        out.append(f'  <joint name="{name}_fixed" type="fixed">')
        out.append(f'    <parent link="{parent}"/><child link="{name}"/>')
        out.append(f'    <origin xyz="{v3(xyz)}" rpy="0 0 0"/>')
        out.append('  </joint>')
    out.append('</robot>')
    return "\n".join(out) + "\n"


def piece_urdf(spec, visuals=True):
    p = PIECES[spec["piece"]]
    name = f'{spec["slug"]}_piece'
    ixx, iyy, izz = piece_inertia(p)
    kind, *dims = p["col"]
    geo = (f'<box size="{v3(dims[0])}"/>' if kind == "box"
           else f'<cylinder radius="{f(dims[0])}" length="{f(dims[1])}"/>')
    out = ['<?xml version="1.0"?>', f'<robot name="{name}">', f'  <link name="{name}">',
           f'    <inertial><origin xyz="0 0 0" rpy="0 0 0"/><mass value="{f(p["mass"])}"/>'
           f'<inertia ixx="{f(ixx)}" ixy="0" ixz="0" iyy="{f(iyy)}" iyz="0" izz="{f(izz)}"/></inertial>']
    if visuals:
        out.append(f'    <visual><origin xyz="0 0 0" rpy="0 0 0"/><geometry>'
                   f'<mesh filename="assets/{name}.glb"/></geometry></visual>')
    out.append(f'    <collision><origin xyz="0 0 0" rpy="0 0 0"/><geometry>{geo}</geometry></collision>')
    out += ['  </link>', '</robot>']
    return "\n".join(out) + "\n"
