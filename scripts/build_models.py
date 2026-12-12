"""Export RenderRoom's tambour and hinged-side PP42 models."""
import argparse
import json
import struct
from collections import Counter
from pathlib import Path
import sys

import cadquery as cq
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cad"))
import pet_home_42 as cad
import fittings as fit
import flush_latch as paddle
import side_access as side
from door_mesh import animation_mesh, hinge_stations, shape_mesh
from door_latches import DROP, STROKE, THUMB_FACE
from door_system import BACK_LEDGE_PROJECTION, DOOR_WIDTH, travel_spec


REVISION = "R20"
HINGED_REVISION = "R23"
FLUSH_REVISION = "R24"
ISO_7380 = "https://www.aspenfasteners.com/content/pdf/Metric_ISO_7380_spec.pdf"
ISO_10642 = "https://eshop.boellhoff.de/out/media/pdf/ISO_10642_Stahl_10.9___en.pdf"
ISO_7089 = "https://www.fasten.it/en/norms/norm/din_en_iso_7089"
ISO_7093 = "https://marketplacemedia.witglobal.net/source/marketplace/stmedia/wuerth/documents/documents/std.lang.all/29208071.pdf"
DIN_985 = "https://www.tme.eu/Document/9a8e6c7f2c2698cc4119716d93b537bd/B6_BN161.pdf"

# Mounting windows are measured along the timeline. 0–1 is the first action.
PANEL_MOTION = {
    "P01": ("Front panel and door sill", "Panels", (0, -245, 0), (.25, .43), "wall"),
    "P02": ("Back panel with support ledge", "Panels", (0, 245, 0), (.89, 1.0), "wall"),
    "P03": ("Left panel and guide", "Panels", (-250, 0, 0), (0, .27), "wall"),
    "P04": ("Right panel and guide", "Panels", (250, 0, 0), (.04, .30), "wall"),
    "P05": ("Roof panel", "Panels", (0, 0, 320), (5.0, 5.21), "roof"),
    "P06": ("Base panel", "Panels", (0, 0, -100), (1.0, 1.27), None),
    "P07": ("Foot", "Feet", (0, 0, -210), (1.24, 1.58), None),
    "P09": ("Handle cup", "Handle", (0, 0, 455), (4.0, 4.27), "cup"),
    "P10": ("Oval grip", "Handle", (0, 0, 590), (4.24, 4.64), "cup"),
    "P11": ("Handle backing ring", "Handle", (0, 0, -145), (5.50, 5.69), "roof"),
}

# Each purchased part uses the same assembly transform as the STL.
HARDWARE = {
    "P12": ("M5 cross dowel", "E · Roof hardware", "M5 × 0.8 center thread · Ø8 × 12 mm",
            "https://www.theinsertcompany.com/cross_dowels.php", (6.12, 6.99), 95, "wall", "insert"),
    "P13": ("M5 button screw", "E · Roof hardware", "ISO 7380-1 · M5 × 0.8 × 25 mm",
            ISO_7380, (9.29, 9.99), 150, "roof", "screw"),
    "P14": ("M5 plain washer", "E · Roof hardware", "ISO 7089 · Ø5.3 × Ø10 × 1 mm",
            ISO_7089, (9.05, 9.46), 68, "roof", None),
    "P15": ("M5 countersunk screw", "F · L-tab hardware", "ISO 10642 · M5 × 0.8 × 30 mm",
            ISO_10642, (3.12, 3.75), 130, None, "screw"),
    "P16": ("M5 wide washer", "F · L-tab hardware", "ISO 7093-1 · Ø5.3 × Ø15 × 1 mm",
            ISO_7093, (3.42, 3.85), 50, None, None),
    "P17": ("M5 locknut", "F · L-tab hardware", "DIN 985 · M5 × 0.8 · 8 mm across flats",
            DIN_985, (3.62, 4.0), 104, None, None),
    "P18": ("M6 button screw", "B · Foot hardware", "ISO 7380-1 · M6 × 1.0 × 30 mm",
            ISO_7380, (1.60, 1.97), 96, None, "screw"),
    "P19": ("M6 wide washer", "B · Foot hardware", "ISO 7093-1 · Ø6.4 × Ø18 × 1.6 mm",
            ISO_7093, (1.48, 1.78), 43, None, None),
    "P20": ("M6 plain washer", "B · Foot hardware", "ISO 7089 · Ø6.4 × Ø12 × 1.6 mm",
            ISO_7089, (1.55, 1.81), 56, None, None),
    "P21": ("M6 locknut", "B · Foot hardware", "DIN 985 · M6 × 1.0 · 10 mm across flats",
            DIN_985, (1.70, 2.0), 114, None, None),
    "P22": ("M6 countersunk screw", "C · Flange hardware", "ISO 10642 · M6 × 1.0 × 30 mm",
            ISO_10642, (5.67, 5.95), 165, "roof", "screw"),
    "P23": ("M6 domed cap nut", "C · Flange hardware", "DIN 1587 · M6 × 1.0 · 10 mm across flats",
            "https://eshop.boellhoff.de/out/media/pdf/DIN_1587_Messing___en.pdf",
            (5.78, 6.0), 98, "roof", None),
    "P24": ("M5 button screw", "D · Grip hardware", "ISO 7380-1 · M5 × 0.8 × 30 mm",
            ISO_7380, (4.63, 5.0), 126, "cup", "screw"),
}


def wall_station(number):
    if number <= 3:
        return f"Front {number}"
    if number <= 6:
        return f"Back {number - 3}"
    if number <= 8:
        return f"Left {number - 6}"
    return f"Right {number - 8}"


def instance_record(item):
    key = item.part.number
    transform = item.location.wrapped.Transformation()
    origin = [transform.Value(i, 4) for i in (1, 2, 3)]
    x_axis = [transform.Value(i, 1) for i in (1, 2, 3)]
    z_axis = [transform.Value(i, 3) for i in (1, 2, 3)]
    return dict(id=item.name, key=key, p=origin, x=x_axis, z=z_axis, hardware=item.part.hardware)


def component_record(item):
    record = instance_record(item)
    key, origin, x_axis, z_axis = (record[name] for name in ("key", "p", "x", "z"))
    suffix = item.name.removeprefix(item.part.key).strip("_")
    tail = suffix.split("_")[-1]
    number = int(tail) if tail.isdigit() else 0
    if key in ("P30", "P31"):
        side = suffix
        outward = -1 if side == "Left" else 1
        tab = key == "P31"
        spread = (0, -55, 55) if tab else (outward * 115, 0, 0)
        window = (.39, .455) if tab else (.28, .39)
        return record | dict(label=f"{side} {'thumb tab' if tab else 'flat sliding bolt'}", group="Door latches",
                             spec="Snap-in lift tab · 3.175 mm rise" if tab else "Flat lift-to-slide bolt · 52 mm travel",
                             latch=outward * STROKE, latchLift=DROP, spread=spread, approach=spread, window=window, track="wall")
    if key in ("P25", "P26", "P27", "P28", "P29"):
        direction = z_axis if key != "P27" else [-x for x in z_axis]
        if key == "P25":
            label, group = f"{suffix} rigid mesh grille", "Side vents"
            step, distance, spec, route = (7.05, 7.32), 168, "4 mm rigid grille · 0.4 mm rebate fit per edge", None
        elif key in ("P26", "P27"):
            side = suffix.split("_")[0]
            label = f"{side} vent {number} · {'plastic bolt' if key == 'P26' else 'inside plastic nut'}"
            group, spec, route = "G · Vent hardware", "Printable plastic · Ø6.16 × 1.50 mm custom thread", "screw"
            step, distance = ((7.34, 7.74), 115) if key == "P26" else ((7.63, 7.99), 90)
        else:
            label = f"{'Roof' if key == 'P28' else 'Handle flange'} {number} · soft screw cover"
            group, spec, route = "Soft caps", "TPU 95A · removable press fit", None
            step, distance = ((10.12, 10.70), 78) if key == "P28" else ((10.48, 11), 58)
        approach = [component * distance for component in direction]
        return record | dict(label=label, group=group, spec=spec, spread=approach, approach=approach,
                             window=step, track=None, route=route, routeAxis=direction if route else None)
    if not item.part.hardware:
        label, group, spread, window, track = PANEL_MOTION[key]
        approach = spread
        if key == "P07":
            label = f"Foot {number}"
            spread = ((origin[0] - cad.WIDTH / 2) * .18, (origin[1] - cad.DEPTH / 2) * .2, -210)
            approach = (0, 0, -145)
        if key in ("P09", "P10"):
            approach = (0, 0, 130 if key == "P09" else 176)
        if key == "P05":
            approach = (0, 0, 150)
        if key == "P01":
            record["spec"] = f"{cad.DOOR_HEADER_BEVEL:g} mm × 45° inside doorway-header bevel"
        if key == "P02":
            record["spec"] = f"{BACK_LEDGE_PROJECTION:g} mm integral support ledge for the stowed door"
        return record | dict(label=label, spread=spread, approach=approach, window=window, group=group, track=track)

    name, group, spec, source, window, distance, track, route = HARDWARE[key]
    if key == "P20" and suffix.startswith("Handle"):
        group, window, distance, track = "C · Flange hardware", (5.63, 5.86), 54, "roof"
    if group.startswith(("E", "F")):
        station = wall_station(number)
    elif group.startswith("B"):
        station = f"Foot {(number + 1) // 2}, {'left' if number % 2 else 'right'}"
    elif group.startswith("C"):
        station = f"Flange corner {number}"
    else:
        station = f"Grip post {number}"
    axis = [-a for a in x_axis] if route == "insert" else z_axis
    approach = [axis_value * distance for axis_value in axis]
    return record | dict(label=f"{station} · {name}", group=group, spec=spec, source=source,
                         spread=approach, approach=approach, window=window, track=track, route=route,
                         routeAxis=axis if route else None)


def build(destination):
    destination = destination / REVISION.lower()
    destination.mkdir(parents=True, exist_ok=True)
    parts = cad.make_parts()
    installed = cad.assemble(parts, locked=False)
    records = [component_record(item) for item in installed]
    assert len(installed) == len({entry["id"] for entry in records}) == 173
    assert all(part.shape.isValid() for part in parts if part.shape is not None)
    assert sum(not part.part.hardware for part in installed) == 35
    assert Counter(record["route"] for record in records if record.get("route")) == {"screw": 54, "insert": 10}
    for part in parts:
        path = destination / f"{part.number}.glb"
        if part.shape is None:
            export_indexed(path, *cad.component_mesh(part.number, detailed=part.number != "P25"))
        else:
            tolerance, angle = ((cad.GRIP_MESH_TOLERANCE, cad.GRIP_MESH_ANGLE) if part.number == "P10" else (.04, .14))
            cq.Assembly(part.fitted or part.shape, name=part.number, color=cq.Color(part.color)).export(
                str(path), "GLB", tolerance=tolerance, angularTolerance=angle)
    export_indexed(destination / "P08.glb", *animation_mesh(*shape_mesh()))
    records.append(dict(id="P08_Segmented_Door", key="P08", p=[(cad.WIDTH - DOOR_WIDTH) / 2, 0, 0],
                        x=[1, 0, 0], z=[0, 0, 1], hardware=False, label="Segmented diamond-mesh door",
                        door=True, group="Door", spread=[0, -285, 0], approach=[0, 0, 0],
                        window=[.46, .81], track="wall",
                        spec="Flexible curtain · front cup and rounded inner grip with shallow finger scoop · tapered sill tongue"))
    capped_height = cad.ROOF_Z + cad.FLANGE_T - cad.ROOF_POCKET_DEPTH + 1.13
    manifest = dict(revision=REVISION, size=[cad.WIDTH, cad.DEPTH, capped_height], parts=records,
                    door=travel_spec(hinge_stations()))
    (destination / "assembly.json").write_text(json.dumps(manifest, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{REVISION}: 36 fabricated components, 138 hardware pieces, {len(parts) + 1} shared meshes")


def build_hinged(destination, flush=False):
    hinged_folder = f"hinged-{HINGED_REVISION.lower()}"
    revision = FLUSH_REVISION if flush else HINGED_REVISION
    destination = destination / (f"flush-{revision.lower()}" if flush else hinged_folder)
    destination.mkdir(parents=True, exist_ok=True)
    parts = cad.make_parts(hinged=True, flush=flush)
    by_key = {part.number: part for part in parts}
    replaced = {"P25", "P26", "P27", "P30", "P31"}
    records = [component_record(item) for item in cad.assemble(parts, locked=False)
               if item.part.number not in replaced]
    for record in records[:4]:
        record["label"] = {
            "P01": "Front panel and grille seat", "P02": "Back panel",
            "P03": "Left panel with hinge mounts and keeper", "P04": "Right panel with hinge mounts and keeper",
        }[record["key"]]
        record.pop("spec", None)
    for part in (parts[2:4] if flush else parts[:4]):
        assert part.shape.isValid() and len(part.shape.Solids()) == 1
        cq.Assembly(part.shape, name=part.number, color=cq.Color(part.color)).export(
            str(destination / f"{part.number}.glb"), "GLB", tolerance=.04, angularTolerance=.14)

    def add(part, frame, suffix, label, group, approach, window, **attributes):
        record = instance_record(cad.Instance(part, part.key + suffix, frame))
        records.append(record | dict(label=label, group=group, spread=approach, approach=approach,
                                     window=window, **attributes))

    front_frame, _, left_frame, right_frame, _, _ = cad.shell_frames()
    panel_center = (cad.WIDTH / 2, cad.WALL_H / 2)
    seat = cad.BOARD - cad.VENT_REBATE_DEPTH
    front_grille = cad.Part("P32", "Fixed_Front_Grille", None, cad.SCREEN)
    fasteners = side.front_fasteners(cad.DOOR_W, cad.DOOR_H, cad.DOOR_R)
    if not flush:
        export_indexed(destination / "P32.glb", *fit.arrays(
            fit.vent_solid(cad.DOOR_W, cad.DOOR_H, cad.DOOR_R, fasteners)))
    add(front_grille, front_frame * cad.placement((*panel_center, seat)), "",
        "Fixed front diamond-mesh grille", "Front grille", (0, -175, 0), (7.02, 7.29),
        spec="34 × 23 in clear opening · six matched P26 bolts and P27 inside nuts")
    for index, (x, y) in enumerate(cad.shifted(fasteners, panel_center), 1):
        for key, z, name, normal, travel, window in [
            ("P26", seat + fit.MESH_THICKNESS - fit.BOLT_HEAD_RECESS, "plastic bolt", (0,-1,0), 122, (7.37, 7.75)),
            ("P27", 0, "inside plastic nut", (0,1,0), 84, (7.62, 7.98)),
        ]:
            add(by_key[key], front_frame * cad.placement((x,y,z)), f"_Front_{index}",
                f"Front grille {index} · {name}", "Front grille fasteners",
                tuple(axis * travel for axis in normal), window, route="screw" if key == "P26" else None,
                routeAxis=normal, spec="Matched printable coarse thread · Ø6.16 × 1.50 mm")

    hinge_pin = cad.Part("P35", "Side_Hinge_Pin", side.pin(), cad.METAL)
    if not flush:
        cq.Assembly(hinge_pin.shape, name="P35", color=cq.Color(hinge_pin.color)).export(
            str(destination / "P35.glb"), "GLB", tolerance=.025, angularTolerance=.12)
    flush_parts = []
    if flush:
        flush_parts = [
            (cad.Part("P36", "Paddle", paddle.paddle().translate((0, 0, -paddle.PIVOT_Z)), "#8E9EA2"),
             "paddle", (0, 0, paddle.PIVOT_Z), (7.64, 7.76), "Flush paddle · 54° cam travel"),
            (cad.Part("P37", "Spring_Bolt", paddle.bolt(), cad.METAL),
             "bolt", (0, 0, 0), (7.51, 7.64), "Side-entry bolt · 12.3 mm nominal engagement"),
            (cad.Part("P38", "Safety_Slider", paddle.lock_slider(), cad.HANDLE),
             "safety", (0, paddle.SAFETY_TRAVEL, 0), (7.88, 7.99), "8 mm safety slide · blocks the paddle when locked"),
            (cad.Part("P39", "Paddle_Pin", paddle.pivot_pin(), cad.METAL),
             "pin", (0, 0, 0), (7.76, 7.88), "Ø3.5 mm paddle pivot pin"),
            (cad.Part("P40", "Return_Spring", paddle.return_spring(), cad.METAL),
             "spring", (paddle.SPRING_STOP, 0, 0), (7.43, 7.51), "Compression spring · returns the bolt and paddle"),
        ]
    pivots = []
    center = (cad.SIDE_D / 2, cad.WALL_H / 2)
    for index, (hand, frame) in enumerate((("left", left_frame), ("right", right_frame))):
        direction = -1 if hand == "left" else 1
        pivot_frame = frame * cad.placement((*center, cad.BOARD))
        door = cad.Part(f"P{33+index}", f"{hand.title()}_Hinged_Door", None, cad.SCREEN)
        export_indexed(destination / f"{door.number}.glb", *side.door_mesh(
            cad.VENT_W, cad.VENT_H, cad.VENT_R, hand, cad.mesh_shape, flush=flush))
        add(door, pivot_frame, "", f"{hand.title()} hinged mesh door", "Side doors",
            (direction*200, 0, 0), (7.03, 7.30), swingSide=index,
            spec="Flush 6.4 mm diamond grille · recessed rear hinges · 100° outward swing")
        pin_x = direction * side.HINGE_X
        pivots.append((pivot_frame * cad.placement((pin_x, 0, side.HINGE_Z))).toTuple()[0])
        for number, y in enumerate(side.HINGE_HEIGHTS, 1):
            world = (pivot_frame * cad.placement((pin_x, y + side.PIN_SEAT, side.HINGE_Z))).toTuple()[0]
            add(hinge_pin, cad.placement(world), f"_{hand}_{number}",
                f"{hand.title()} {'lower' if number == 1 else 'upper'} hinge pin", "Side door fittings",
                (0, 0, 106), (7.32, 7.53), spec="Ø4.9 mm serviceable pin · retaining rings at the lower knuckle")
        if flush:
            for part, motion, (x, y, z), window, spec in flush_parts:
                asset = part.number + "-" + hand
                cq.Assembly(side.hand_shape(part.shape, hand), name=asset, color=cq.Color(part.color)).export(
                    str(destination / f"{asset}.glb"), "GLB", tolerance=.025, angularTolerance=.12)
                frame = pivot_frame * cad.placement((direction * (paddle.CENTER_X + x), y, z))
                approach = (0, 0, 100) if motion == "pin" else (direction*110, 0, 0)
                add(part, frame, "_" + hand, f"{hand.title()} {part.title.replace('_', ' ').lower()}",
                    "Flush latches", approach, window, asset=asset, swingSide=index, flushPart=motion, spec=spec)
        for station, height in (() if flush else side.BOLT_STATIONS):
            bolt_frame = pivot_frame * cad.placement(
                (direction * side.BOLT_CENTER, height - DROP, side.BOLT_Z), (direction, 0, 0))
            for key, name, approach, window in [
                ("P30", "sliding blade", (0, 112, 0), (7.50, 7.73)),
                ("P31", "lift-to-slide thumb tab", (direction*92, 0, 0), (7.75, 7.99)),
            ]:
                add(by_key[key], bolt_frame, f"_{hand}_{station}", f"{hand.title()} {station} {name}",
                    "Side door fittings", approach, window, swingSide=index, sideBolt=True,
                    spec="Lift 3.175 mm, slide 52 mm, and drop into the retaining slot")
    assert len({row["id"] for row in records}) == len(records)
    local = {"P01", "P02", "P03", "P04", "P32", "P33", "P34", "P35"} | {part.number for part, *_ in flush_parts}
    shared = sorted({r["key"] for r in records} - local)
    width = cad.WIDTH + 2 * max(side.HINGE_Z + side.HINGE_DIAMETER / 2,
                               side.KEEPER_PROJECTION, THUMB_FACE + side.BOLT_Z)
    manifest = dict(revision=revision, size=[width, cad.DEPTH, cad.ROOF_Z + cad.FLANGE_T - cad.ROOF_POCKET_DEPTH + 1.13],
                    parts=records, sharedParts=shared, title="Pet home · Flush latches" if flush else "Pet home · Hinged sides",
                    hinges=dict(pivots=pivots, angle=side.HINGE_SWING, stroke=STROKE, lift=DROP))
    if flush:
        manifest["assetFolders"] = {key: hinged_folder for key in ("P01", "P02", "P32", "P35")}
        manifest["hinges"]["flush"] = dict(angle=paddle.ANGLE, radius=paddle.CAM_RADIUS,
                                          safetyTravel=paddle.SAFETY_TRAVEL, springLength=paddle.SPRING_LENGTH)
    (destination / "assembly.json").write_text(json.dumps(manifest, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{revision}: {len(records)} instances, six front fasteners and two rear-hinged doors")


def export_indexed(path, vertices, faces):
    # Export in glTF's Y-up convention. The loader restores CAD coordinates.
    position = (vertices[:, [0, 2, 1]] * (1, 1, -1)).astype('<f4')
    indices = faces.astype('<u4')
    triangles = position[indices]
    vectors = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    normals = np.zeros_like(position)
    for corner in range(3):
        np.add.at(normals, indices[:, corner], vectors)
    lengths = np.linalg.norm(normals, axis=1)[:, None]
    normals /= np.maximum(lengths, 1e-12)
    buffers = [position.tobytes(), normals.tobytes(), indices.tobytes()]
    views = []
    offset = 0
    for data, target in zip(buffers, [34962, 34962, 34963], strict=True):
        views.append(dict(buffer=0, byteOffset=offset, byteLength=len(data), target=target))
        offset += len(data)
    spec = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
                meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1), indices=2, material=0)])],
                materials=[dict(pbrMetallicRoughness=dict(baseColorFactor=[.064, .083, .086, 1],
                                                          metallicFactor=0, roughnessFactor=.45))],
                buffers=[dict(byteLength=offset)], bufferViews=views,
                accessors=[dict(bufferView=0, componentType=5126, count=len(position), type="VEC3",
                                min=position.min(axis=0).tolist(), max=position.max(axis=0).tolist()),
                           dict(bufferView=1, componentType=5126, count=len(normals), type="VEC3"),
                           dict(bufferView=2, componentType=5125, count=indices.size, type="SCALAR")])
    doc = json.dumps(spec, separators=(',', ':')).encode()
    doc += b' ' * (-len(doc) % 4)
    with path.open('wb') as stream:
        stream.write(struct.pack('<4sII', b'glTF', 2, 28 + len(doc) + offset))
        stream.write(struct.pack('<I4s', len(doc), b'JSON'))
        stream.write(doc)
        stream.write(struct.pack('<I4s', offset, b'BIN\0'))
        stream.writelines(buffers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--only", choices=("tambour", "hinged", "flush"))
    args = parser.parse_args()
    if args.only in (None, "tambour"):
        build(args.destination)
    if args.only in (None, "hinged"):
        build_hinged(args.destination)
    if args.only in (None, "flush"):
        build_hinged(args.destination, flush=True)
