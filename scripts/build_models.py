"""Export exact R03 bodies and nominal ISO/DIN fastener models for the browser."""
import argparse
import json
import sys
from collections import Counter
from math import cos, pi
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cad"))
import pet_home_42 as cad


def fastener_models():
    def screw(diameter, head, height, key, countersunk=False):
        radius = diameter / 2
        if countersunk:
            outline = [(0, -30), (radius - .35, -30), (radius, -29.65),
                       (radius, -height), (head / 2, 0), (0, 0)]
            top = 0
        else:
            outline = [(0, -30), (radius - .35, -30), (radius, -29.65), (radius, 0),
                       (head / 2, 0), (head / 2, height * .25)]
            top = height
        profile = cq.Workplane("XZ").polyline(outline)
        if not countersunk:
            profile = profile.threePointArc((head * .41, height * .80), (head * .26, height)).lineTo(0, height)
        screw_solid = profile.close().revolve(360, (0, 0), (0, 1)).val()
        socket = cq.Workplane("XY", origin=(0, 0, top - (2.2 if diameter == 6 else 1.6))).polygon(
            6, key / cos(pi / 6)).extrude(3).val()
        return screw_solid.cut(socket).clean()

    def washer(outside):
        return cq.Workplane("XY").circle(outside / 2).circle(3.2).extrude(1.6).val()

    def nut(cap):
        body = cq.Workplane("XY").polygon(6, 10 / cos(pi / 6)).extrude(5 if cap else 6).val()
        if cap:
            dome = cq.Workplane("XZ").moveTo(0, 4.8).lineTo(4.75, 4.8).lineTo(4.75, 7.25).threePointArc(
                (3.3588, 10.6088), (0, 12)).close().revolve(360, (0, 0), (0, 1)).val()
            body = body.fuse(dome).clean()
        return body.cut(cad.cylinder(0, 0, -.1, 6, 8.1)).clean()

    return {
        "m6-button": screw(6, 10.5, 3.3, 4),
        "m5-button": screw(5, 9.5, 2.75, 3),
        "m6-flat": screw(6, 13.44, 3.72, 4, countersunk=True),
        "m6-wide": washer(18),
        "m6-washer": washer(12),
        "m6-cap": nut(True),
        "m6-lock": nut(False),
    }


SPEC = {
    "m6-button": ["M6 × 30 button screw", "ISO 7380-1 · M6 × 1.0 × 30 mm", "https://normtorial.com/dl/iso7380/m6x30/normtorial-iso7380-m6x30.step"],
    "m5-button": ["M5 × 30 button screw", "ISO 7380-1 · M5 × 0.8 × 30 mm", "https://normtorial.com/dl/iso7380/m5x30/normtorial-iso7380-m5x30.step"],
    "m6-flat": ["M6 × 30 countersunk screw", "ISO 10642 · M6 × 1.0 × 30 mm · 90°", "https://normtorial.com/dl/iso10642/m6x30/normtorial-iso10642-m6x30.step"],
    "m6-wide": ["M6 wide washer", "ISO 7093-1 · Ø6.4 × Ø18 × 1.6 mm", "https://normtorial.com/dl/iso7093/m6/normtorial-iso7093-m6.step"],
    "m6-washer": ["M6 plain washer", "ISO 7089 · Ø6.4 × Ø12 × 1.6 mm", "https://normtorial.com/dl/iso7089/m6/normtorial-iso7089-m6.step"],
    "m6-cap": ["M6 cap nut", "DIN 1587 · 10 mm across flats · 12 mm high", "https://eshop.boellhoff.de/out/media/pdf/DIN_1587_Messing___en.pdf"],
    "m6-lock": ["M6 low locknut", "DIN 985 · 10 mm across flats · 6 mm high", "https://www.tme.eu/Document/9a8e6c7f2c2698cc4119716d93b537bd/B6_BN161.pdf"],
}


def build(destination):
    destination.mkdir(parents=True, exist_ok=True)
    parts = cad.make_parts()
    components = cad.assemble(parts)
    hardware = fastener_models()
    assert all(shape.isValid() and len(shape.Solids()) == 1 for shape in hardware.values())
    for key, expected in {
        "m6-button": (10.5, 10.5, 33.3), "m5-button": (9.5, 9.5, 32.75),
        "m6-flat": (13.44, 13.44, 30), "m6-wide": (18, 18, 1.6), "m6-washer": (12, 12, 1.6),
    }.items():
        box = hardware[key].BoundingBox()
        assert all(abs(a - b) < 1e-4 for a, b in zip(expected, (box.xlen, box.ylen, box.zlen)))

    def export(key, shape, color):
        cq.Assembly(shape, name=key, color=cq.Color(color)).export(
            str(destination / f"{key}.glb"), "GLB", tolerance=.12, angularTolerance=.34)
    for part in parts:
        export(part.number, part.shape, part.color)
    for key, shape in hardware.items():
        export(key, shape, "#879298" if "screw" in SPEC[key][0] else "#777F86")

    records = []
    origin = (cad.WIDTH / 2, cad.DEPTH / 2)
    roof_bottom = cad.ROOF_Z - cad.BOARD
    counts = Counter()

    def add(label, key, p, *, x=None, z=None, spread, window, group, track=None, **extra):
        counts[key] += 1
        records.append({
            "id": f"{key}-{counts[key]}", "key": key, "label": label, "p": p,
            "x": x, "z": z, "spread": spread, "window": window, "group": group,
            "track": track, **extra,
        })

    wall_setup = {
        "P01": ("Front panel", (0, -245, 0), (2.46, 2.97)),
        "P02": ("Back panel", (0, 245, 0), (2.48, 2.99)),
        "P03": ("Left panel", (-270, 0, 0), (2, 2.47)),
        "P04": ("Right panel", (270, 0, 0), (2, 2.47)),
    }
    for item in components:
        key = item.part.number
        m = item.location.wrapped.Transformation()
        p = tuple(m.Value(i, 4) for i in range(1, 4))
        axes = dict(x=tuple(m.Value(i, 1) for i in range(1, 4)), z=tuple(m.Value(i, 3) for i in range(1, 4)))
        if key in wall_setup:
            label, spread, window = wall_setup[key]
            add(label, key, p, **axes, spread=spread, window=window, group="Panels", track="wall")
        elif key == "P05":
            add("Roof panel", key, p, **axes, spread=(0, 0, 320), window=(5, 5.26), group="Panels", track="roof")
        elif key == "P06":
            add("Base panel", key, p, **axes, spread=(0, 0, -110), window=(0, .35), group="Panels")
        elif key == "P07":
            sx = (p[0] - origin[0]) * .16
            sy = (p[1] - origin[1]) * .20
            add(f"Foot {counts[key] + 1}", key, p, **axes, spread=(sx, sy, -205), window=(.19, .62), group="Feet")
        elif key == "P08":
            side = item.name.split("_")[4]
            add(f"{side} floor bracket {item.name.split('_')[-1]}", key, p, **axes,
                spread=(0, 0, 125), window=(1, 1.47), group="Floor brackets")
        else:
            label, spread, window = {
                "P09": ("Handle cup", (0, 0, 460), (4, 4.28)),
                "P10": ("Oval hand grip", (0, 0, 620), (4.20, 4.62)),
                "P11": ("Handle backing ring", (0, 0, -95), (5.32, 5.67)),
            }[key]
            add(label, key, p, **axes, spread=spread, window=window, group="Handle",
                track="roof" if key == "P11" else "cup")

    def model(key, where, point, out, span, length, group, track=None, spread_base=(0, 0, 0), show_route=False):
        spread = tuple(length * a + b for a, b in zip(out, spread_base))
        name, spec, source = SPEC[key]
        add(f"{where} · {name}", key, point, z=out, spread=spread, window=span,
            group=group, track=track, spec=spec, source=source, route=show_route)

    def translated(p, axis, d):
        return tuple(a + d * b for a, b in zip(p, axis))

    up, down = (0, 0, 1), (0, 0, -1)
    wide_foot, _, _ = cad.cabinet_patterns()
    for number, (x, y) in enumerate(wide_foot, 1):
        stem = f"Floor angle {number}, base"
        point = (x, y, cad.FOOT_HEIGHT)
        group = "A · Base angle hardware"
        model("m6-wide", stem, point, down, (1.48, 1.85), 31, group)
        model("m6-button", stem, translated(point, down, 1.6), down, (1.61, 1.99), 92, group, show_route=True)
        model("m6-cap", stem, (x, y, cad.WALL_Z + cad.ANGLE_T), up, (1.65, 2), 66, group)

    walls = [
        ("Front", cad.WIDE_STATIONS, -1, "y"),
        ("Back", cad.WIDE_STATIONS, 1, "y"),
        ("Left", cad.DEPTH_STATIONS, -1, "x"),
        ("Right", cad.DEPTH_STATIONS, 1, "x"),
    ]
    for side, stations, sign, axis in walls:
        width = cad.DEPTH if axis == "y" else cad.WIDTH
        o = (0, sign, 0) if axis == "y" else (sign, 0, 0)
        for n, s in enumerate(stations, 1):
            edge = width if sign > 0 else 0
            p = (s, edge, cad.WALL_Z + cad.ANGLE_OFFSET) if axis == "y" else (edge, s, cad.WALL_Z + cad.ANGLE_OFFSET)
            stem = f"{side} wall {n}"
            group = "A · Wall bracket hardware"
            model("m6-wide", stem, p, o, (3.52, 3.86), 42, group)
            model("m6-button", stem, translated(p, o, 1.6), o, (3.65, 4), 112, group, show_route=True)
            model("m6-cap", stem, translated(p, o, -cad.BOARD - cad.ANGLE_T),
                  tuple(-a for a in o), (3.72, 4), 71, group)

    for n, (x, y) in enumerate(cad.FOOT_PLACES, 1):
        for letter, dx in zip(("left", "right"), cad.FOOT_M6_DX):
            stem = f"Foot {n}, {letter}"
            group = "B · Foot hardware"
            above = (x + dx, y, cad.WALL_Z - cad.FLOOR_CB_DEPTH)
            below = (x + dx, y, cad.FOOT_CB_DEPTH)
            model("m6-wide", stem, above, up, (.59, .82), 28, group)
            model("m6-button", stem, translated(above, up, 1.6), up, (.67, 1), 95, group, show_route=True)
            model("m6-washer", stem, below, down, (.57, .87), 40, group)
            model("m6-lock", stem, translated(below, down, 1.6), down, (.67, 1), 92, group)

    cup_base = cad.ROOF_Z - cad.ROOF_POCKET_DEPTH + cad.FLANGE_T - cad.CUP_H
    for n, (x, y) in enumerate(cad.shifted(cad.HANDLE_M5, origin), 1):
        model("m5-button", f"Grip post {n}", (x, y, cup_base + cad.GRIP_M5_CB_DEPTH),
              down, (4.63, 5), 123, "D · Grip hardware", "cup", show_route=True)
    roof_seat = cad.ROOF_Z - .33
    for n, (x, y) in enumerate(cad.shifted(cad.HANDLE_M6, origin), 1):
        stem = f"Flange hole {n}"
        group = "C · Handle flange hardware"
        below = (x, y, roof_bottom - cad.RING_T)
        model("m6-flat", stem, (x, y, roof_seat), up, (5.63, 6), 165, group, "roof", show_route=True)
        model("m6-washer", stem, below, down, (5.65, 5.89), 51, group, "roof")
        model("m6-cap", stem, translated(below, down, 1.6), down, (5.73, 6), 89, group, "roof")

    assert len(components) == 25 and len(records) == 147
    assert sum(r.get("route", False) for r in records) == 38
    manifest = {"size": [cad.WIDTH, cad.DEPTH, cad.ROOF_Z], "parts": records}
    (destination / "assembly.json").write_text(json.dumps(manifest, separators=(",", ":"), ensure_ascii=False))
    print(f"{len(components)} CAD parts, {len(records) - len(components)} hardware pieces, {len(parts) + len(hardware)} shared meshes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
