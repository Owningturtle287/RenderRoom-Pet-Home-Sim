"""PP-42 R20. Run with CadQuery 2.7, NumPy and manifold3d 4.0.

python pet_home_42.py output_directory

All geometry, assemblies, drill coordinates and exported mesh coordinates use mm.
Commercial fasteners are specified in the shop guide and modeled with simplified
thread envelopes in the assembled STL. Individual meshes and STEP contain the fabricated pieces.
"""

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import struct
from xml.sax.saxutils import quoteattr
from zipfile import ZipFile, ZIP_DEFLATED

import cadquery as cq
import numpy as np
from OCP.BRepMesh import BRepMesh_IncrementalMesh

import door_system as track
import door_latches as latch
import fittings as fit
import side_access
from mesh_tools import ASSEMBLY_ANGLE, ASSEMBLY_CHORD, PRINT_ANGLE, PRINT_CHORD, simplify_mesh

INCH = 25.4
WIDTH, DEPTH, BODY_HEIGHT = 42 * INCH, 28 * INCH, 31 * INCH
BOARD = 0.750 * INCH
FOOT_HEIGHT = 0.60 * INCH
SEAM = 0.40
SHELL_R = 25.4
BASE_UNDER_R = 6.35
PROFILE_LAP_WIDTH = 6.00
PROFILE_LAP_RADIAL_CLEARANCE = 0.25
ROOF_LAP_VERTICAL_CLEARANCE = 0.30
ENTRY_LIP_R = 3.175
VENT_LIP_R = 2.0
VENT_LEDGE_LIP_R = 1.0
ROOF_POCKET_LIP_R = 0.75
HANDLE_LIP_R = 1.50
FOOT_GROUND_LIP_R = 1.0
GEOMETRY_TOLERANCE = 1e-5
DOOR_W, DOOR_H, DOOR_R = (dimension * INCH for dimension in (34, 23, 2.8))
DOOR_HEADER_BEVEL = 8.0
VENT_W, VENT_H, VENT_R = (dimension * INCH for dimension in (14, 20, 2.5))
VENT_LEDGE, VENT_REBATE_DEPTH = fit.VENT_LEDGE, fit.VENT_REBATE_DEPTH

PVC_M6, METAL_M6, METAL_M5 = 7.0, 6.6, 5.5
WALL_H = BODY_HEIGHT - 2 * BOARD
SIDE_D = DEPTH - 2 * (BOARD + SEAM)
WALL_Z = FOOT_HEIGHT + BOARD
ROOF_Z = FOOT_HEIGHT + BODY_HEIGHT
ROOF_CENTER = (WIDTH / 2, DEPTH / 2)

# Station values refer to the assembled exterior, measured from left/front/bottom.
CORNER_TENON_STATIONS = (120.0, 290.0, 460.0, 630.0)
WIDE_TENON_END_INSET = 105.0
WIDE_TENON_PITCH = (WIDTH - 2 * WIDE_TENON_END_INSET) / 3
WIDE_TENON_STATIONS = tuple(WIDE_TENON_END_INSET + i * WIDE_TENON_PITCH for i in range(4))
DEPTH_TENON_STATIONS = (78.0, 280.0, DEPTH - 280.0, DEPTH - 78.0)
SIDE_TENON_STATIONS = tuple(y - BOARD - SEAM for y in DEPTH_TENON_STATIONS)
TENON_LENGTH, TENON_WIDTH, TENON_PROJECTION = 60.0, 6.0, 5.5
MORTISE_LENGTH, MORTISE_WIDTH, MORTISE_DEPTH = 61.0, 6.5, 6.0
BASE_WIDE_STATIONS = (155.0, 410.0, WIDTH - 410.0, WIDTH - 155.0)
BASE_DEPTH_STATIONS = (150.0, DEPTH / 2, DEPTH - 150.0)
BASE_SIDE_STATIONS = tuple(v - BOARD - SEAM for v in BASE_DEPTH_STATIONS)
BASE_TAB_LENGTH, BASE_TAB_WIDTH, BASE_TAB_PROJECTION = 64.0, 10.50, 8.0
BASE_TAB_DRAFT, BASE_TAB_ROOT_R = 0.425, 1.25  # width reduction per mm, full width
BASE_SLOT_DEPTH, BASE_SLOT_CLEARANCE = 8.60, 0.35  # clearance per side

L_WIDE_STATIONS = (155.0, WIDTH / 2, WIDTH - 155.0)
L_DEPTH_STATIONS = (125.0, DEPTH - 125.0)
L_SIDE_STATIONS = tuple(v - BOARD - SEAM for v in L_DEPTH_STATIONS)
L_TAB_WIDTH, L_TAB_REACH, L_TAB_SEAT_H = 46.0, 28.0, 8.0
L_TAB_SCREW_OFFSET, L_TAB_LIP_R, L_TAB_ROOT_R = 16.0, .80, 1.5
L_TAB_CROWN_NEAR, L_TAB_CROWN_FAR = 9.0, 23.0
L_TAB_BLEND_INSET, L_TAB_HEEL_H, L_TAB_TOE_H = 5.0, 18.0, 2.0
L_HEAD_COUNTERBORE_D, L_HEAD_RECESS = 12.0, .4
L_HEAD_SEAT_D, L_HEAD_D, L_SCREW_LENGTH = 11.30, 11.20, 30.0
L_UNDERSIDE_BORE_D, L_UNDERSIDE_BORE_DEPTH = 18.50, 4.50
L_WASHER_OD, L_WASHER_ID, L_WASHER_T = 15.0, 5.3, 1.0
L_NUT_AF, L_NUT_H = 8.0, 5.0

ROOF_WIDE_SCREWS = L_WIDE_STATIONS
ROOF_SIDE_SCREWS = L_SIDE_STATIONS
ROOF_FROM_EDGE = 10.75
ROOF_SCREW_LENGTH, ROOF_SCREW_D = 25.0, 5.0
ROOF_HEAD_D, ROOF_HEAD_H = 9.50, 2.75
ROOF_CB_D, ROOF_CB_DEPTH = 11.50, 13.25
ROOF_WASHER_OD, ROOF_WASHER_ID, ROOF_WASHER_T = 10.00, 5.30, 1.0
INSERT_OD, INSERT_LENGTH, INSERT_BORE_D, INSERT_PORT_DEPTH = 8.0, 12.0, 8.20, 14.55
INSERT_EDGE_DEPTH, INSERT_PASSAGE_DEPTH = 14.50, 21.0
INSERT_CENTER_Z = BOARD - ROOF_FROM_EDGE  # panel local Z is measured outward from the inside face

FOOT_W, FOOT_D, FOOT_R = 76.2, 57.15, 9.5
FOOT_M6_DX = (-19.05, 19.05)
FOOT_PLACES = (
    (95.0, 94.0), (WIDTH - 95.0, 94.0),
    (95.0, DEPTH - 94.0), (WIDTH - 95.0, DEPTH - 94.0),
    (WIDTH / 2, 225.0), (WIDTH / 2, DEPTH - 225.0),
)
FLOOR_CB_D, FLOOR_CB_DEPTH = 20.0, 5.1
FOOT_CB_D, FOOT_CB_DEPTH = 18.5, 10.5

FLANGE_W, FLANGE_D, FLANGE_R, FLANGE_T = 282.0, 222.0, 28.0, 5.0
CUP_W, CUP_D, CUP_R, CUP_H = 242.0, 182.0, 23.0, 92.0
WELL_W, WELL_D, WELL_R, WELL_FLOOR_Z = 224.0, 164.0, 16.0, 5.0
ROUTER_FIT = 0.50  # radial clearance per side, with the cutter compensated in CAM
ROOF_POCKET_DEPTH = 5.30
RING_W, RING_D, RING_R, RING_T = 318.0, 258.0, 28.0, 3.175
RING_FIT = 1.0
# The cup-opening corner centers are (98, 68). A 26 mm step along
# each coordinate puts the holes on the shared rounded-corner diagonal.
HANDLE_CORNER_X = CUP_W / 2 - CUP_R + 26.0
HANDLE_CORNER_Y = CUP_D / 2 - CUP_R + 26.0
HANDLE_M6 = tuple((x, y) for x in (-HANDLE_CORNER_X, HANDLE_CORNER_X)
                 for y in (-HANDLE_CORNER_Y, HANDLE_CORNER_Y))
HANDLE_M5 = ((-84.0, 0.0), (84.0, 0.0))
HANDLE_CS_D = 13.5
POST_D, POST_SEAT_Z = 24.0, 57.0
GRIP_W, GRIP_D, GRIP_H, GRIP_END_R = 206.0, 36.0, 32.0, 5.0
GRIP_M5_CB_D, GRIP_M5_CB_DEPTH = 12.0, 35.5
GRIP_TAP_DRILL_D, GRIP_TAP_DRILL_DEPTH = 4.2, 10.5
GRIP_MESH_TOLERANCE, GRIP_MESH_ANGLE = .006, .032

OUTER_WALL = "#ECE5D7"
BASE = "#302E2D"
FEET = "#252526"
METAL = "#777C7F"
HANDLE = "#B4874F"
SCREEN = "#394646"


@dataclass
class Part:
    number: str
    title: str
    shape: cq.Shape | None
    color: str
    hardware: bool = False
    fitted: cq.Shape | None = None

    @property
    def key(self):
        return f"{self.number}_{self.title}"


@dataclass
class Instance:
    part: Part
    name: str
    location: cq.Location

    @property
    def shape(self):
        return (self.part.fitted or self.part.shape).moved(self.location)


def placement(origin=(0, 0, 0), x=(1, 0, 0), normal=(0, 0, 1)):
    return cq.Plane(origin=origin, xDir=x, normal=normal).location


def rounded_box(length, width, radius, z0, z1, center=(0, 0)):
    profile = cq.Workplane("XY", origin=(*center, z0)).rect(length, width)
    solid = profile.extrude(z1 - z0)
    if radius:
        solid = solid.edges("|Z").fillet(radius)
    return solid.val()


def cylinder(x, y, z, diameter, length, axis=(0, 0, 1)):
    return cq.Solid.makeCylinder(diameter / 2, length, (x, y, z), axis)


def cut_vertical(shape, centers, diameter, z0, z1):
    tools = [cylinder(x, y, z0, diameter, z1 - z0) for x, y in centers]
    return shape.cut(*tools)


def shifted(centers, offset):
    return [(x + offset[0], y + offset[1]) for x, y in centers]


def shell_frames():
    """Place the five wall and roof panels and the floor from their machining datums."""
    return (
        placement((0, BOARD, WALL_Z), (1, 0, 0), (0, -1, 0)),
        placement((WIDTH, DEPTH - BOARD, WALL_Z), (-1, 0, 0), (0, 1, 0)),
        placement((BOARD, DEPTH - BOARD - SEAM, WALL_Z), (0, -1, 0), (-1, 0, 0)),
        placement((WIDTH - BOARD, BOARD + SEAM, WALL_Z), (0, 1, 0), (1, 0, 0)),
        placement((0, 0, ROOF_Z - BOARD)),
        placement((0, 0, FOOT_HEIGHT)),
    )


def on_plane(bounds, axis, coordinate):
    return all(abs(getattr(bounds, axis + side) - coordinate) < GEOMETRY_TOLERANCE
               for side in ("min", "max"))


def round_opening(shape, center, width, depth, face_z, radius):
    x, y = center
    edges = []
    for edge in shape.Edges():
        bounds = edge.BoundingBox()
        if (on_plane(bounds, "z", face_z)
                and bounds.xmin >= x - width / 2 - GEOMETRY_TOLERANCE
                and bounds.xmax <= x + width / 2 + GEOMETRY_TOLERANCE
                and bounds.ymin >= y - depth / 2 - GEOMETRY_TOLERANCE
                and bounds.ymax <= y + depth / 2 + GEOMETRY_TOLERANCE):
            edges.append(edge)
    return shape.fillet(radius, edges)


def relieve_door_header(panel, center):
    # In this machining frame z = 0 is the inside face. Shifting the
    # rounded opening upwards as the tool approaches that face produces
    # a 45° lead-in across the header and into the upper corners.
    x, y = center
    outline = (cq.Sketch().rect(DOOR_W, DOOR_H).vertices().fillet(DOOR_R)
               ._faces.Faces()[0].outerWire())
    reach = DOOR_HEADER_BEVEL + 1
    start = outline.translate((x, y + reach, -1))
    tool = cq.Solid.extrudeLinear(start, [], (0, -reach, reach))
    return panel.cut(tool).clean()


def profiled_shell_blanks():
    # The roof owns the crown to its lower tangent. Front/back returns own the
    # upright corner radii to their side tangents. The side boards are square.
    envelope = rounded_box(WIDTH, DEPTH, 0, WALL_Z, ROOF_Z, ROOF_CENTER)
    crown_and_corners = [edge for edge in envelope.Edges()
                         if edge.Center().z > WALL_Z + GEOMETRY_TOLERANCE]
    envelope = envelope.fillet(SHELL_R, crown_and_corners)
    frames = shell_frames()
    seat_z = ROOF_Z - BOARD
    tangent_z = ROOF_Z - SHELL_R
    lap = PROFILE_LAP_WIDTH
    relief = lap + PROFILE_LAP_RADIAL_CLEARANCE

    def inset_profile(inset, z0, z1):
        return rounded_box(WIDTH - 2 * inset, DEPTH - 2 * inset, SHELL_R - inset, z0, z1, ROOF_CENTER)

    roof_stock = rounded_box(WIDTH, DEPTH, 0, tangent_z, ROOF_Z, ROOF_CENTER)
    roof = roof_stock.cut(inset_profile(lap, tangent_z - 1, seat_z)).intersect(envelope)
    # One continuous rounded profile mates with the inset skirt. Applying
    # the same tool to all four walls eliminates the step at each handoff.
    relief_z = tangent_z - ROOF_LAP_VERTICAL_CLEARANCE
    roof_relief = rounded_box(WIDTH + 2, DEPTH + 2, 0, relief_z, seat_z + 1, ROOF_CENTER)
    roof_relief = roof_relief.cut(inset_profile(relief, relief_z - 1, seat_z + 2))

    front = cq.Solid.makeBox(WIDTH, BOARD, WALL_H, (0, 0, WALL_Z))
    returns = [cq.Solid.makeBox(lap, SHELL_R, WALL_H, (x, 0, WALL_Z)) for x in (0, WIDTH - lap)]
    wide = front.fuse(*returns).clean().intersect(envelope).cut(roof_relief).clean()

    left = cq.Solid.makeBox(BOARD, SIDE_D, WALL_H, (0, BOARD + SEAM, WALL_Z))
    end_depth = SHELL_R + SEAM
    square_end_reliefs = [cq.Solid.makeBox(relief + 1, end_depth + 1, WALL_H + 2,
                         (-1, y, WALL_Z - 1)) for y in (-1, DEPTH - end_depth)]
    side = left.cut(roof_relief, *square_end_reliefs).clean()
    wide = wide.moved(frames[0].inverse)
    side = side.moved(frames[2].inverse)
    roof = roof.moved(frames[4].inverse)
    return wide, side, roof


def roof_screw_centers():
    return [(x, y) for y in (ROOF_FROM_EDGE, DEPTH - ROOF_FROM_EDGE) for x in ROOF_WIDE_SCREWS] + [
        (x, y) for x in (ROOF_FROM_EDGE, WIDTH - ROOF_FROM_EDGE) for y in L_DEPTH_STATIONS
    ]


def floor_screw_centers():
    inset = BOARD + L_TAB_SCREW_OFFSET
    return [(x, y) for y in (inset, DEPTH - inset) for x in L_WIDE_STATIONS] + [
        (x, y) for x in (inset, WIDTH - inset) for y in L_DEPTH_STATIONS
    ]


def top_tenon_frames(stations):
    return [placement((u, WALL_H, BOARD / 2), (1, 0, 0), (0, 1, 0)) for u in stations]


def corner_tenon_frames():
    return [placement((u, v, BOARD / 2), (0, 1, 0), (direction, 0, 0))
            for u, direction in ((0, -1), (SIDE_D, 1)) for v in CORNER_TENON_STATIONS]


def corner_mortise_frames():
    return [placement((u, v, 0), (0, 1, 0), (0, 0, -1))
            for u in (BOARD / 2, WIDTH - BOARD / 2) for v in CORNER_TENON_STATIONS]


def roof_mortise_frames():
    wide = [placement((x, BOARD / 2, 0)) for x in WIDE_TENON_STATIONS]
    # The back wall uses the same local tab stations, mirrored in assembly X.
    wide.extend(placement((WIDTH - x, DEPTH - BOARD / 2, 0)) for x in WIDE_TENON_STATIONS)
    sides = [placement((x, y, 0), (0, 1, 0)) for x in (BOARD / 2, WIDTH - BOARD / 2)
             for y in DEPTH_TENON_STATIONS]
    return wide + sides


def slot_profiles(frames, length, width, z0, z1):
    slot = cq.Workplane("XY", origin=(0, 0, z0)).slot2D(length, width).extrude(z1 - z0).val()
    return [slot.moved(frame) for frame in frames]


def add_tenons(panel, frames):
    # The roots overlap the stock before fusion so every tab is part of the board.
    tabs = slot_profiles(frames, TENON_LENGTH, TENON_WIDTH, -0.25, TENON_PROJECTION)
    return panel.fuse(*tabs).clean()


def base_tab_frames(stations):
    return [placement((u, 0, BOARD / 2), (1, 0, 0), (0, -1, 0)) for u in stations]


def base_socket_frames():
    wide = [placement((x, y, BOARD), (1, 0, 0), (0, 0, -1))
            for y in (BOARD / 2, DEPTH - BOARD / 2) for x in BASE_WIDE_STATIONS]
    side = [placement((x, y, BOARD), (0, 1, 0), (0, 0, -1))
            for x in (BOARD / 2, WIDTH - BOARD / 2) for y in BASE_DEPTH_STATIONS]
    return wide + side


def tapered_capsule(sections):
    wires = [cq.Workplane("XY", origin=(0, 0, depth)).slot2D(length, width).val()
             for depth, length, width in sections]
    return cq.Solid.makeLoft(wires, ruled=True)


def add_base_tabs(panel, stations):
    extension = BASE_TAB_PROJECTION * BASE_TAB_DRAFT
    # A small overlap fuses the tab into the wall before adding its concave root round.
    tab = tapered_capsule([(-0.40, BASE_TAB_LENGTH + .4 * BASE_TAB_DRAFT,
                            BASE_TAB_WIDTH + .4 * BASE_TAB_DRAFT),
                           (BASE_TAB_PROJECTION, BASE_TAB_LENGTH - extension, BASE_TAB_WIDTH - extension)])
    wall = panel.fuse(*(tab.moved(frame) for frame in base_tab_frames(stations))).clean()
    heel_edges = []
    for edge in wall.Edges():
        bounds = edge.BoundingBox()
        if (on_plane(bounds, "y", 0)
                and abs(bounds.zmin - BOARD / 2) <= BASE_TAB_WIDTH / 2 + GEOMETRY_TOLERANCE
                and abs(bounds.zmax - BOARD / 2) <= BASE_TAB_WIDTH / 2 + GEOMETRY_TOLERANCE
                and any(bounds.xmin >= u - BASE_TAB_LENGTH / 2 - GEOMETRY_TOLERANCE
                        and bounds.xmax <= u + BASE_TAB_LENGTH / 2 + GEOMETRY_TOLERANCE for u in stations)):
            heel_edges.append(edge)
    assert len(heel_edges) == 4 * len(stations)
    return wall.fillet(BASE_TAB_ROOT_R, heel_edges)


def base_socket():
    sections = []
    # The flared mouth clears the root blend. The smaller socket carries the
    # regular bond clearance at the drafted flanks and a glue space at the bottom.
    clearance = 2 * BASE_SLOT_CLEARANCE
    mouth = clearance + 2.80
    for depth, extra in ((-.4, mouth), (0, mouth), (1.65, clearance), (BASE_SLOT_DEPTH, clearance)):
        change = -max(0, depth) * BASE_TAB_DRAFT + extra
        sections.append((depth, BASE_TAB_LENGTH + change, BASE_TAB_WIDTH + change))
    return tapered_capsule(sections)


def floor_l_tab_frames(stations):
    return [placement((u, 0, 0), (1, 0, 0), (0, 1, 0)) for u in stations]


def l_tab_profile():
    reach = L_TAB_REACH
    heel = -L_TAB_BLEND_INSET
    shape = cq.Workplane("YZ").polyline([
        (heel, 0), (reach, 0), (reach, L_TAB_TOE_H), (L_TAB_CROWN_FAR, L_TAB_SEAT_H),
        (L_TAB_CROWN_NEAR, L_TAB_SEAT_H), (heel, L_TAB_HEEL_H),
    ]).close().extrude(L_TAB_WIDTH / 2, both=True).val()
    outline = rounded_box(L_TAB_WIDTH, reach - heel, 7.0, -.5, L_TAB_HEEL_H + 1,
                          (0, (reach + heel) / 2))
    trimmed = shape.intersect(outline).clean()
    rim = [edge for edge in trimmed.Edges() if edge.BoundingBox().zmin > 1.0
           and edge.BoundingBox().ymax > heel + GEOMETRY_TOLERANCE]
    return trimmed.fillet(L_TAB_LIP_R, rim)


def add_integral_l_tabs(panel, stations):
    profile = l_tab_profile()
    y = L_TAB_SCREW_OFFSET
    seat = L_TAB_SEAT_H - L_HEAD_RECESS
    cone_depth = (L_HEAD_SEAT_D - METAL_M5) / 2
    drill = cylinder(0, y, -1, METAL_M5, L_TAB_SEAT_H + 2)
    mouth = cylinder(0, y, seat, L_HEAD_COUNTERBORE_D, L_TAB_SEAT_H + 1 - seat)
    cone = cq.Solid.makeCone(METAL_M5 / 2, L_HEAD_SEAT_D / 2, cone_depth, (0, y, seat - cone_depth))
    profile = profile.cut(drill, mouth, cone)
    frames = floor_l_tab_frames(stations)
    result = panel.fuse(*(profile.moved(frame) for frame in frames)).clean()
    # Blend into the interior wall face. The planar bearing faces sit on the base.
    heels = []
    for edge in result.Edges():
        bounds = edge.BoundingBox()
        if (on_plane(bounds, "z", 0) and bounds.ymin > 11
                and any(bounds.xmin > u - L_TAB_WIDTH / 2 - GEOMETRY_TOLERANCE
                        and bounds.xmax < u + L_TAB_WIDTH / 2 + GEOMETRY_TOLERANCE for u in stations)):
            heels.append(edge)
    assert heels
    return result.fillet(L_TAB_ROOT_R, heels)


def insert_ports(panel, stations):
    holes = []
    for x in stations:
        holes.append(cylinder(x, WALL_H - INSERT_EDGE_DEPTH, -.5, INSERT_BORE_D,
                              INSERT_PORT_DEPTH + .5))
        holes.append(cylinder(x, WALL_H + .5, INSERT_CENTER_Z, METAL_M5,
                              INSERT_PASSAGE_DEPTH + .5, (0, -1, 0)))
    return panel.cut(*holes)


def roof_hardware():
    barrel = cq.Solid.makeCylinder(INSERT_OD / 2, INSERT_LENGTH, (-INSERT_LENGTH / 2, 0, 0), (1, 0, 0))
    slot = cq.Workplane("XY").box(1.5, 1.25, INSERT_OD + 1).translate((-INSERT_LENGTH / 2, 0, 0)).val()
    barrel = barrel.cut(cylinder(0, 0, -INSERT_OD, ROOF_SCREW_D, 2 * INSERT_OD), slot).clean()
    return (barrel, button_screw(ROOF_SCREW_D, ROOF_SCREW_LENGTH, ROOF_HEAD_D, ROOF_HEAD_H, 3, 1.56),
            plain_washer(ROOF_WASHER_OD, ROOF_WASHER_ID, ROOF_WASHER_T))


def hex_socket(flats, lower_z, depth):
    return cq.Workplane("XY", origin=(0, 0, lower_z)).polygon(
        6, flats / np.cos(np.pi / 6)).extrude(depth).val()


def plain_washer(outside, inside, thickness):
    return cq.Workplane("XY").circle(outside / 2).circle(inside / 2).extrude(thickness).val()


def button_screw(diameter, length, head_d, head_h, flats, drive_depth, tap_engagement=0):
    radius = diameter / 2
    # The grip has its real tap-drill modeled. Use the matching minor-diameter
    # envelope on the engaged length to show a seated screw without clashing solids.
    end_radius = GRIP_TAP_DRILL_D / 2 if tap_engagement else radius
    outline = [(0, -length), (end_radius - .35, -length), (end_radius, -length + .35)]
    if tap_engagement:
        outline.extend([(end_radius, -length + tap_engagement), (radius, -length + tap_engagement)])
    outline.extend([(radius, 0), (head_d / 2, 0), (head_d / 2, head_h * .60 / 2.75)])
    profile = cq.Workplane("XZ").polyline(outline)
    head = profile.threePointArc((head_d * 3.85 / 9.5, head_h * 2.15 / 2.75),
                                (head_d * 2.47 / 9.5, head_h)).lineTo(0, head_h)
    screw = head.close().revolve(360, (0, 0), (0, 1)).val()
    return screw.cut(hex_socket(flats, head_h - drive_depth, drive_depth + .5)).clean()


def countersunk_screw(diameter, length, head_d, flats, drive_depth):
    r = diameter / 2
    cone_height = head_d / 2 - r
    profile = cq.Workplane("XZ").polyline([
        (0, -length), (r - .35, -length), (r, -length + .35),
        (r, -cone_height), (head_d / 2, 0), (0, 0),
    ]).close()
    screw = profile.revolve(360, (0, 0), (0, 1)).val()
    return screw.cut(hex_socket(flats, -drive_depth, drive_depth + .5)).clean()


def low_locknut(diameter, flats, height, collar_height):
    hex_height = height - collar_height
    cap = cq.Solid.makeCylinder(flats / 2 - .1, collar_height, (0, 0, hex_height))
    nut = hex_socket(flats, 0, hex_height)
    return nut.fuse(cap).clean().cut(cylinder(0, 0, -1, diameter, height + 2))


def handle_cap_nut():
    dome = cq.Workplane("XZ").moveTo(0, 4.8).lineTo(4.75, 4.8).lineTo(4.75, 7.25).threePointArc(
        (3.3588, 10.6088), (0, 12)).close().revolve(360, (0, 0), (0, 1)).val()
    return hex_socket(10, 0, 5).fuse(dome).clean().cut(cylinder(0, 0, -1, 6, 9.0))


def make_parts(hinged=False, flush=False):
    wide_blank, side_blank, roof_blank = profiled_shell_blanks()
    front_center = (WIDTH / 2, WALL_H / 2)
    front = wide_blank.cut(rounded_box(DOOR_W, DOOR_H, DOOR_R, -1, BOARD + 1, front_center))
    front = round_opening(front, front_center, DOOR_W, DOOR_H, BOARD, ENTRY_LIP_R)
    front = round_opening(front, front_center, DOOR_W, DOOR_H, 0, ENTRY_LIP_R)
    if hinged:
        front_rebate = rounded_box(DOOR_W + 2 * VENT_LEDGE, DOOR_H + 2 * VENT_LEDGE,
                                   DOOR_R + VENT_LEDGE, BOARD - VENT_REBATE_DEPTH,
                                   BOARD + 1, front_center)
        front = front.cut(front_rebate)
        front = round_opening(front, front_center, DOOR_W + 2 * VENT_LEDGE, DOOR_H + 2 * VENT_LEDGE,
                              BOARD, VENT_LIP_R)
        holes = shifted(side_access.front_fasteners(DOOR_W, DOOR_H, DOOR_R), front_center)
        front = cut_vertical(front, holes, fit.BOLT_BORE, -1, BOARD + 1)
    else:
        front = relieve_door_header(front, front_center)
    upright_mortises = slot_profiles(corner_mortise_frames(), MORTISE_LENGTH, MORTISE_WIDTH,
                                    -MORTISE_DEPTH, 0.5)
    wide_tabs = top_tenon_frames(WIDE_TENON_STATIONS)
    front = add_tenons(front.cut(*upright_mortises), wide_tabs)
    rear = add_tenons(wide_blank.cut(*upright_mortises), wide_tabs)
    front = add_base_tabs(insert_ports(front, ROOF_WIDE_SCREWS), BASE_WIDE_STATIONS)
    rear = add_base_tabs(insert_ports(rear, ROOF_WIDE_SCREWS), BASE_WIDE_STATIONS)
    front = add_integral_l_tabs(front, L_WIDE_STATIONS)
    rear = add_integral_l_tabs(rear, L_WIDE_STATIONS)
    front_frame, rear_frame, left_frame, right_frame, _, _ = shell_frames()
    if not hinged:
        receiver = track.sill_receiver(WIDTH, BOARD).moved(front_frame.inverse)
        pockets = [pocket.moved(front_frame.inverse) for pocket in latch.pocket_pair(WIDTH)]
        front = front.fuse(receiver).cut(*pockets).clean()
        rear = rear.fuse(track.back_ledge(WIDTH, DEPTH, BOARD).moved(rear_frame.inverse)).clean()

    side_center = (SIDE_D / 2, WALL_H / 2)
    rebate_w, rebate_h = VENT_W + 2 * VENT_LEDGE, VENT_H + 2 * VENT_LEDGE
    ledge_z = BOARD - VENT_REBATE_DEPTH
    vent = rounded_box(VENT_W, VENT_H, VENT_R, -1, BOARD + 1, side_center)
    rebate = rounded_box(rebate_w, rebate_h, VENT_R + VENT_LEDGE, ledge_z, BOARD + 1, side_center)
    flank = side_blank.cut(vent) if hinged else side_blank.cut(vent, rebate)
    if not hinged:
        flank = round_opening(flank, side_center, rebate_w, rebate_h, BOARD, VENT_LIP_R)
    flank = round_opening(flank, side_center, VENT_W, VENT_H, 0, VENT_LIP_R)
    if hinged:
        flank = flank.cut(side_access.door_seat(VENT_W, VENT_H, VENT_R, side_center, BOARD))
    else:
        flank = round_opening(flank, side_center, VENT_W, VENT_H, ledge_z, VENT_LEDGE_LIP_R)
        flank = cut_vertical(flank, fit.vent_corners(VENT_W, VENT_H, VENT_R, side_center),
                             fit.BOLT_BORE, -1, BOARD + 1)
    flank = add_tenons(flank, top_tenon_frames(SIDE_TENON_STATIONS) + corner_tenon_frames())
    flank = add_base_tabs(insert_ports(flank, ROOF_SIDE_SCREWS), BASE_SIDE_STATIONS)
    flank = add_integral_l_tabs(flank, L_SIDE_STATIONS)
    if hinged:
        walls = []
        for hand in ("left", "right"):
            cuts = side_access.hinge_reliefs(side_center, BOARD, hand)
            if flush:
                mechanism = side_access.flush_latch
                pocket = mechanism.jamb_pocket().translate((mechanism.CENTER_X, 0, 0))
                cuts.append(side_access.hand_shape(pocket, hand).translate((*side_center, BOARD)))
            walls.append(flank.cut(*cuts).fuse(*side_access.wall_fittings(side_center, BOARD, hand, flush)).clean())
        left, right = walls
    else:
        left_guide = track.guide_left(BOARD)
        right_guide = left_guide.mirror("YZ", (WIDTH / 2, 0, 0))
        left = flank.fuse(left_guide.moved(left_frame.inverse)).clean()
        right = flank.fuse(right_guide.moved(right_frame.inverse)).clean()
    assert all(shape.isValid() and len(shape.Solids()) == 1 for shape in (front, rear, left, right))

    roof_opening = rounded_box(CUP_W + 2 * ROUTER_FIT, CUP_D + 2 * ROUTER_FIT,
                              CUP_R + ROUTER_FIT, -1, BOARD + 1, ROOF_CENTER)
    pocket_w, pocket_d = FLANGE_W + 2 * ROUTER_FIT, FLANGE_D + 2 * ROUTER_FIT
    roof_rebate = rounded_box(pocket_w, pocket_d, FLANGE_R + ROUTER_FIT, BOARD - ROOF_POCKET_DEPTH,
                             BOARD + 1, ROOF_CENTER)
    top = roof_blank.cut(roof_opening, roof_rebate)
    top = round_opening(top, ROOF_CENTER, pocket_w, pocket_d, BOARD, ROOF_POCKET_LIP_R)
    top = cut_vertical(top, shifted(HANDLE_M6, ROOF_CENTER), PVC_M6, -1, BOARD + 1)
    top = top.cut(*slot_profiles(roof_mortise_frames(), MORTISE_LENGTH, MORTISE_WIDTH,
                                 -0.5, MORTISE_DEPTH))
    top = cut_vertical(top, roof_screw_centers(), METAL_M5, -1, BOARD + 1)
    top = cut_vertical(top, roof_screw_centers(), ROOF_CB_D, BOARD - ROOF_CB_DEPTH, BOARD + 1)

    feet_holes = [(x + dx, y) for x, y in FOOT_PLACES for dx in FOOT_M6_DX]
    base_blank = rounded_box(WIDTH, DEPTH, SHELL_R, 0, BOARD, ROOF_CENTER)
    bottom = cq.Workplane(obj=base_blank).edges("<Z").fillet(BASE_UNDER_R).val()
    bottom = cut_vertical(bottom, feet_holes, PVC_M6, -1, BOARD + 1)
    bottom = cut_vertical(bottom, feet_holes, FLOOR_CB_D, BOARD - FLOOR_CB_DEPTH, BOARD + 1)
    socket = base_socket()
    bottom = bottom.cut(*(socket.moved(frame) for frame in base_socket_frames()))
    bottom = cut_vertical(bottom, floor_screw_centers(), METAL_M5, -1, BOARD + 1)
    bottom = cut_vertical(bottom, floor_screw_centers(), L_UNDERSIDE_BORE_D, -1, L_UNDERSIDE_BORE_DEPTH)

    foot_holes = [(FOOT_W / 2 + dx, FOOT_D / 2) for dx in FOOT_M6_DX]
    foot_blank = rounded_box(FOOT_W, FOOT_D, FOOT_R, 0, FOOT_HEIGHT, (FOOT_W / 2, FOOT_D / 2))
    foot = cq.Workplane(obj=foot_blank).edges(">Z").fillet(FOOT_GROUND_LIP_R).val()
    foot = cut_vertical(foot, foot_holes, PVC_M6, -1, FOOT_HEIGHT + 1)
    foot = cut_vertical(foot, foot_holes, FOOT_CB_D, FOOT_HEIGHT - FOOT_CB_DEPTH, FOOT_HEIGHT + 1)

    cup = rounded_box(CUP_W, CUP_D, CUP_R, 0, CUP_H - FLANGE_T)
    cup = cup.fuse(rounded_box(FLANGE_W, FLANGE_D, FLANGE_R, CUP_H - FLANGE_T, CUP_H))
    well = rounded_box(WELL_W, WELL_D, WELL_R, WELL_FLOOR_Z, CUP_H + 1)
    cup = cup.cut(well)
    cup = cq.Workplane(obj=cup).edges(">Z").fillet(HANDLE_LIP_R).val()
    for x, y in HANDLE_M5:
        cup = cup.fuse(cylinder(x, y, WELL_FLOOR_Z - 0.5, POST_D,
                                POST_SEAT_Z - WELL_FLOOR_Z + 0.5))
    cup = cut_vertical(cup, HANDLE_M5, METAL_M5, -1, POST_SEAT_Z + 1)
    cup = cut_vertical(cup, HANDLE_M5, GRIP_M5_CB_D, -1, GRIP_M5_CB_DEPTH)
    cup = cut_vertical(cup, HANDLE_M6, METAL_M6, CUP_H - FLANGE_T - 1, CUP_H + 1)
    sink_depth = (HANDLE_CS_D - METAL_M6) / 2
    for x, y in HANDLE_M6:
        cup = cup.cut(cq.Solid.makeCone(METAL_M6 / 2, HANDLE_CS_D / 2, sink_depth,
                                       (x, y, CUP_H - sink_depth)))
    cup = cup.clean()

    profile = cq.Workplane("YZ", origin=(-GRIP_W / 2, 0, GRIP_H / 2))
    grip = profile.ellipse(GRIP_D / 2, GRIP_H / 2).extrude(GRIP_W).val()
    end_edges = [edge for edge in grip.Edges() if edge.BoundingBox().xlen < GEOMETRY_TOLERANCE]
    grip = grip.fillet(GRIP_END_R, end_edges)
    bearing_pads = [cylinder(x, y, 0, POST_D, 11.0) for x, y in HANDLE_M5]
    grip = grip.fuse(*bearing_pads).clean()
    grip = cut_vertical(grip, HANDLE_M5, GRIP_TAP_DRILL_D, -1, GRIP_TAP_DRILL_DEPTH)

    ring = rounded_box(RING_W, RING_D, RING_R, 0, RING_T)
    ring = ring.cut(rounded_box(CUP_W + 2 * RING_FIT, CUP_D + 2 * RING_FIT,
                               CUP_R + RING_FIT, -1, RING_T + 1))
    ring = cut_vertical(ring, HANDLE_M6, PVC_M6, -1, RING_T + 1)
    insert, roof_screw, roof_washer = roof_hardware()
    floor_screw = countersunk_screw(ROOF_SCREW_D, L_SCREW_LENGTH, L_HEAD_D, 3, 1.8)
    floor_washer = plain_washer(L_WASHER_OD, L_WASHER_ID, L_WASHER_T)
    floor_nut = low_locknut(ROOF_SCREW_D, L_NUT_AF, L_NUT_H, 1.4)

    return [
        Part("P01", "Front", front, OUTER_WALL),
        Part("P02", "Back", rear, OUTER_WALL),
        Part("P03", "Left", left, OUTER_WALL),
        Part("P04", "Right", right, OUTER_WALL),
        Part("P05", "Top", top, OUTER_WALL),
        Part("P06", "Base", bottom, BASE),
        Part("P07", "Foot", foot, FEET),
        Part("P09", "Handle_Cup", cup, HANDLE),
        Part("P10", "Handle_Grip", grip, HANDLE),
        Part("P11", "Handle_Backing", ring, METAL),
        Part("P12", "Roof_Thread_Insert", insert, METAL, hardware=True),
        Part("P13", "Roof_M5x25_Screw", roof_screw, FEET, hardware=True),
        Part("P14", "Roof_M5_Washer", roof_washer, METAL, hardware=True),
        Part("P15", "Floor_M5x30_Countersunk_Screw", floor_screw, FEET, hardware=True),
        Part("P16", "Floor_M5_Wide_Washer", floor_washer, METAL, hardware=True),
        Part("P17", "Floor_M5_Locknut", floor_nut, METAL, hardware=True),
        Part("P18", "Foot_M6x30_Button_Screw", button_screw(6, 30, 10.5, 3.3, 4, 2.08), METAL, hardware=True),
        Part("P19", "Foot_M6_Wide_Washer", plain_washer(18, 6.4, 1.6), METAL, hardware=True),
        Part("P20", "M6_Plain_Washer", plain_washer(12, 6.4, 1.6), METAL, hardware=True),
        Part("P21", "Foot_M6_Locknut", low_locknut(6, 10, 6, 1.6), METAL, hardware=True),
        Part("P22", "Handle_M6x30_Countersunk_Screw", countersunk_screw(6, 30, 13.44, 4, 2.2), METAL, hardware=True),
        Part("P23", "Handle_M6_Cap_Nut", handle_cap_nut(), METAL, hardware=True),
        Part("P24", "Grip_M5x30_Button_Screw", button_screw(5, 30, 9.5, 2.75, 3, 1.56, 8.50), METAL, hardware=True),
        Part("P25", "Side_Vent_Mesh", None, SCREEN),
        Part("P26", "Plastic_Vent_Bolt", None, SCREEN, hardware=True),
        Part("P27", "Plastic_Vent_Nut", None, SCREEN, hardware=True),
        Part("P28", "Soft_Roof_Screw_Cap", fit.roof_cap(SHELL_R, ROOF_FROM_EDGE), OUTER_WALL,
             fitted=fit.roof_cap(SHELL_R, ROOF_FROM_EDGE, fitted=True)),
        Part("P29", "Soft_Handle_Screw_Cap", fit.handle_cap(hex_socket), HANDLE,
             fitted=fit.handle_cap(hex_socket, fitted=True)),
        Part("P30", "Flat_Door_Bolt", latch.bolt(), SCREEN),
        Part("P31", "Door_Bolt_Thumb_Tab", latch.thumb(), HANDLE),
    ]


def component_mesh(number, detailed=True):
    if number == "P25":
        return fit.vent_mesh(VENT_W, VENT_H, VENT_R)
    if number == "P26":
        return fit.plastic_bolt(detailed)
    if number == "P27":
        return fit.plastic_nut(BOARD - VENT_REBATE_DEPTH + fit.MESH_THICKNESS - fit.BOLT_HEAD_RECESS, detailed)
    raise ValueError(number)


def assemble(parts, locked=True):
    by_number = {int(part.number[1:]): part for part in parts}

    def instance(part_no, origin, x=(1, 0, 0), normal=(0, 0, 1), suffix=""):
        part = by_number[part_no]
        return Instance(part, part.key + suffix, placement(origin, x, normal))

    frames = shell_frames()
    installed = [Instance(part, part.key, frame) for part, frame in zip(parts[:6], frames, strict=True)]
    for n, (x, y) in enumerate(FOOT_PLACES, 1):
        installed.append(instance(7, (x - FOOT_W / 2, y + FOOT_D / 2, FOOT_HEIGHT),
                                  (1, 0, 0), (0, 0, -1), f"_{n:02}"))

    cup_z = ROOF_Z - ROOF_POCKET_DEPTH + FLANGE_T - CUP_H
    installed.extend([
        instance(9, (*ROOF_CENTER, cup_z)),
        instance(10, (*ROOF_CENTER, cup_z + POST_SEAT_Z)),
        instance(11, (*ROOF_CENTER, ROOF_Z - BOARD - RING_T)),
    ])
    outward_axes = ([(0, -1, 0)] * len(ROOF_WIDE_SCREWS) + [(0, 1, 0)] * len(ROOF_WIDE_SCREWS)
                    + [(-1, 0, 0)] * len(ROOF_SIDE_SCREWS) + [(1, 0, 0)] * len(ROOF_SIDE_SCREWS))
    for n, ((x, y), outward) in enumerate(zip(roof_screw_centers(), outward_axes, strict=True), 1):
        suffix = f"_{n:02}"
        seat_z = ROOF_Z - ROOF_CB_DEPTH
        installed.extend([
            instance(12, (x, y, ROOF_Z - BOARD - INSERT_EDGE_DEPTH), outward, suffix=suffix),
            instance(13, (x, y, seat_z + ROOF_WASHER_T), suffix=suffix),
            instance(14, (x, y, seat_z), suffix=suffix),
        ])
    head_z = WALL_Z + L_TAB_SEAT_H - L_HEAD_RECESS - (L_HEAD_SEAT_D - L_HEAD_D) / 2
    washer_z = FOOT_HEIGHT + L_UNDERSIDE_BORE_DEPTH
    for n, (x, y) in enumerate(floor_screw_centers(), 1):
        suffix = f"_{n:02}"
        installed.extend([
            instance(15, (x, y, head_z), suffix=suffix),
            instance(16, (x, y, washer_z), normal=(0, 0, -1), suffix=suffix),
            instance(17, (x, y, washer_z - L_WASHER_T), normal=(0, 0, -1), suffix=suffix),
        ])
    down = (0, 0, -1)
    m6_washer_t = 1.6
    upper_washer_z = WALL_Z - FLOOR_CB_DEPTH
    for n, (x, y) in enumerate(((x + dx, y) for x, y in FOOT_PLACES for dx in FOOT_M6_DX), 1):
        suffix = f"_Foot_{n:02}"
        installed.extend([
            instance(18, (x, y, upper_washer_z + m6_washer_t), suffix=suffix),
            instance(19, (x, y, upper_washer_z), suffix=suffix),
            instance(20, (x, y, FOOT_CB_DEPTH), normal=down, suffix=suffix),
            instance(21, (x, y, FOOT_CB_DEPTH - m6_washer_t), normal=down, suffix=suffix),
        ])
    handle_head_z = cup_z + CUP_H - (HANDLE_CS_D - 13.44) / 2
    handle_washer_z = ROOF_Z - BOARD - RING_T
    for n, (x, y) in enumerate(shifted(HANDLE_M6, ROOF_CENTER), 1):
        suffix = f"_Handle_{n:02}"
        installed.extend([
            instance(22, (x, y, handle_head_z), suffix=suffix),
            instance(20, (x, y, handle_washer_z), normal=down, suffix=suffix),
            instance(23, (x, y, handle_washer_z - m6_washer_t), normal=down, suffix=suffix),
        ])
    for n, (x, y) in enumerate(shifted(HANDLE_M5, ROOF_CENTER), 1):
        installed.append(instance(24, (x, y, cup_z + GRIP_M5_CB_DEPTH), normal=down, suffix=f"_{n:02}"))
    side_center = (SIDE_D / 2, WALL_H / 2)
    seat = BOARD - VENT_REBATE_DEPTH
    for tag, frame in zip(("Left", "Right"), frames[2:4], strict=True):
        part = by_number[25]
        installed.append(Instance(part, f"{part.key}_{tag}", frame * placement((*side_center, seat))))
        for n, (x, y) in enumerate(fit.vent_corners(VENT_W, VENT_H, VENT_R, side_center), 1):
            for number, z in ((26, seat + fit.MESH_THICKNESS - fit.BOLT_HEAD_RECESS), (27, 0)):
                part = by_number[number]
                installed.append(Instance(part, f"{part.key}_{tag}_{n:02}", frame * placement((x, y, z))))
    cap_directions = [(0, 1, 0)] * 3 + [(0, -1, 0)] * 3 + [(1, 0, 0)] * 2 + [(-1, 0, 0)] * 2
    for n, ((x, y), inward) in enumerate(zip(roof_screw_centers(), cap_directions, strict=True), 1):
        installed.append(instance(28, (x, y, ROOF_Z), x=inward, suffix=f"_{n:02}"))
    for n, (x, y) in enumerate(shifted(HANDLE_M6, ROOF_CENTER), 1):
        installed.append(instance(29, (x, y, cup_z + CUP_H), suffix=f"_{n:02}"))
    extension = latch.STROKE if locked else 0
    latch_z = track.ORIGINAL_BODY_BOTTOM + latch.RAIL_H - latch.DROP
    for side, x in zip(("Left", "Right"), latch.thumb_centers(WIDTH, extension), strict=True):
        for part_no in (30, 31):
            # The bolt is asymmetric in length and symmetric in its height.
            # Flip the right bolt around its depth axis so both use one part.
            facing = (-1, 0, 0) if side == "Right" and part_no == 30 else (1, 0, 0)
            installed.append(instance(part_no, (x, track.PATH_Y, latch_z),
                                      x=facing, normal=(0, -1, 0), suffix=f"_{side}"))
    return installed


def mesh_shape(shape, normalize=True, include_datum=False, tolerance=PRINT_CHORD, angular=PRINT_ANGLE):
    # CadQuery tessellates with relative deflection by default. Apply a fresh
    # absolute millimetre deflection so long panel edges get the same detail.
    meshed = shape.copy(mesh=False)
    BRepMesh_IncrementalMesh(meshed.wrapped, tolerance, False, angular)
    verts, triangles = meshed.tessellate(tolerance, angular)
    array = np.array([vertex.toTuple() for vertex in verts])
    datum = array.min(axis=0) if normalize else np.zeros(3)
    array -= datum
    array = np.round(array, 6)
    unique, lookup = np.unique(array, axis=0, return_inverse=True)
    faces = lookup[np.array(triangles)]
    # A spherical blend can emit triangles with two vertices at the same pole.
    a, b, c = faces.T
    cleaned = faces[(a != b) & (b != c) & (c != a)]
    return (unique, cleaned, datum) if include_datum else (unique, cleaned)


def write_stl(path, meshes, description=""):
    triangle_type = np.dtype([("normal", "<f4", (3,)), ("points", "<f4", (3, 3)), ("flags", "<u2")])
    with path.open("wb") as stream:
        stream.write(f"PP-42 R20 | FULL SCALE | mm{description}".encode("ascii").ljust(80, b" "))
        stream.write(struct.pack("<I", 0))
        total = 0
        for _, vertices, faces, offset in meshes:
            points = (vertices[faces] + np.asarray(offset)).astype('<f4')
            a, b, c = np.moveaxis(points.astype(np.float64), 1, 0)
            normals = np.cross(b - a, c - a)
            length = np.linalg.norm(normals, axis=1)
            assert np.isfinite(points).all() and np.isfinite(length).all()
            valid = length > 0
            output = np.zeros(np.count_nonzero(valid), dtype=triangle_type)
            output["normal"] = normals[valid] / length[valid, None]
            output["points"] = points[valid]
            stream.write(output.tobytes())
            total += len(output)
        stream.seek(80)
        stream.write(struct.pack("<I", total))


def write_3mf(path, meshes):
    with ZipFile(path, "w", ZIP_DEFLATED) as zf:
        with zf.open("3D/3dmodel.model", "w") as model:
            model.write(b'<?xml version="1.0" encoding="UTF-8"?>\n'
                        b'<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
                        b'unit="millimeter" xml:lang="en-US"><resources>')
            objects = {}
            for index, (name, vertices, faces, _) in enumerate(meshes, 1):
                key = (id(vertices), id(faces))
                if key in objects:
                    continue
                objects[key] = index
                model.write(f'<object id="{index}" type="model" name={quoteattr(name)}><mesh><vertices>'.encode())
                for start in range(0, len(vertices), 8192):
                    rows = vertices[start:start + 8192]
                    model.write("".join(f'<vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in rows).encode())
                model.write(b'</vertices><triangles>')
                for start in range(0, len(faces), 8192):
                    rows = faces[start:start + 8192]
                    model.write("".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in rows).encode())
                model.write(b'</triangles></mesh></object>')
            model.write(b'</resources><build>')
            for name, vertices, faces, (x, y, z) in meshes:
                transform = f"1 0 0 0 1 0 0 0 1 {x:.6f} {y:.6f} {z:.6f}"
                index = objects[id(vertices), id(faces)]
                model.write(f'<item objectid="{index}" partnumber={quoteattr(name)} transform="{transform}"/>'.encode())
            model.write(b'</build></model>')
        zf.writestr("[Content_Types].xml", """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>""")
        zf.writestr("_rels/.rels", """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>""")


def layout_parts(installed, meshes):
    spacing = 25.0
    left = spacing
    column_width = WIDTH + spacing
    layout = []
    y = spacing
    for row in range(0, 6, 2):
        heights = []
        for column in (0, 1):
            instance = installed[row + column]
            vertices, faces = meshes[instance.part.number]
            layout.append((instance.name, vertices, faces, (left + column * column_width, y, 0)))
            heights.append(vertices[:, 1].max())
        y += max(heights) + spacing

    x = left
    height = 0.0
    for instance in installed[6:]:
        vertices, faces = meshes[instance.part.number]
        width, depth = vertices.max(axis=0)[:2]
        if x + width > left + 2 * column_width - spacing:
            x = left
            y += height + spacing
            height = 0.0
        layout.append((instance.name, vertices, faces, (x, y, 0)))
        x += width + spacing
        height = max(height, depth)
    return layout


def write_drill_map(path):
    foot_holes = [(x + dx, y) for x, y in FOOT_PLACES for dx in FOOT_M6_DX]
    patterns = [
        ("P05", "exterior", shifted(HANDLE_M6, ROOF_CENTER), PVC_M6, "THRU", "C, M6 handle flange"),
        ("P05", "exterior", roof_screw_centers(), METAL_M5, "THRU", "E, M5 roof screws"),
        ("P05", "exterior", roof_screw_centers(), ROOF_CB_D, ROOF_CB_DEPTH, "E, flat seat from nominal roof top plane"),
        ("P06", "interior", foot_holes, PVC_M6, "THRU", "B, M6 feet"),
        ("P06", "interior", foot_holes, FLOOR_CB_D, FLOOR_CB_DEPTH, "B, head and washer pocket"),
        ("P06", "floor XY, bore from above", floor_screw_centers(), METAL_M5, "THRU", "F, M5 L-tab fastener passage"),
        ("P06", "floor XY, bore from underside", floor_screw_centers(), L_UNDERSIDE_BORE_D, L_UNDERSIDE_BORE_DEPTH,
         "F, flat-bottom wide washer pocket; retain floor XY orientation when locating"),
        ("P07", "ground", [(FOOT_W / 2 + dx, FOOT_D / 2) for dx in FOOT_M6_DX],
         PVC_M6, "THRU", "B, M6 feet"),
        ("P07", "ground", [(FOOT_W / 2 + dx, FOOT_D / 2) for dx in FOOT_M6_DX],
         FOOT_CB_D, FOOT_CB_DEPTH, "B, washer and locknut pocket"),
        ("P09", "flange top", HANDLE_M6, METAL_M6, "THRU", f"C, M6, Ø{HANDLE_CS_D:.2f} × 90 degree CS on top"),
        ("P09", "cup underside", HANDLE_M5, METAL_M5, "THRU", "D, M5 grip screws"),
        ("P09", "cup underside", HANDLE_M5, GRIP_M5_CB_D, GRIP_M5_CB_DEPTH, "D, head pocket"),
        ("P10", "grip underside", HANDLE_M5, GRIP_TAP_DRILL_D, GRIP_TAP_DRILL_DEPTH,
         "D, tap M5 × 0.8-6H, 9 mm full thread minimum"),
        ("P11", "either face", HANDLE_M6, PVC_M6, "THRU", "C, M6 handle backing"),
    ]
    screen_centers = fit.vent_corners(VENT_W, VENT_H, VENT_R)
    for panel in ("P03", "P04"):
        centers = shifted(screen_centers, (SIDE_D / 2, WALL_H / 2))
        patterns.append((panel, "exterior rebate (U, V)", centers, fit.BOLT_BORE, "THRU", "G, four plastic vent bolts"))
    patterns.append(("P25", "mesh center (U, V)", screen_centers, fit.BOLT_BORE, "THRU", "G, four corner holes"))
    patterns.append(("P25", "outside from mesh center (U, V)", screen_centers, fit.BOLT_HEAD_POCKET,
                     fit.BOLT_HEAD_RECESS, "G, recessed plastic bolt heads"))
    for number, stations in enumerate((ROOF_WIDE_SCREWS, ROOF_WIDE_SCREWS, ROOF_SIDE_SCREWS, ROOF_SIDE_SCREWS), 1):
        part = f"P{number:02}"
        patterns.extend([
            (part, "top edge (U, Z)", [(u, INSERT_CENTER_Z) for u in stations], METAL_M5,
             INSERT_PASSAGE_DEPTH, "E, vertical screw passage. Z from interior face"),
            (part, "interior face (U, V)", [(u, WALL_H - INSERT_EDGE_DEPTH) for u in stations], INSERT_BORE_D,
             INSERT_PORT_DEPTH, "E, flat-bottom blind side bore for P12 centered cross dowel. Keep the exterior skin"),
        ])
    for number, stations in enumerate((L_WIDE_STATIONS, L_WIDE_STATIONS, L_SIDE_STATIONS, L_SIDE_STATIONS), 1):
        part = f"P{number:02}"
        centers = [(u, L_TAB_SCREW_OFFSET) for u in stations]
        face = "L-tab seat (U, inward)"
        patterns.extend([
            (part, face, centers, METAL_M5, "THRU", "F, M5 clearance. Inward from the wall interior face"),
            (part, face, centers, L_HEAD_COUNTERBORE_D, L_HEAD_RECESS, "F, flat top relief from tab plateau"),
            (part, face, centers, L_HEAD_SEAT_D, (L_HEAD_SEAT_D - METAL_M5) / 2,
             "F, 90 degree countersink measured below the shallow relief"),
        ])
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["part_id", "view_or_face", "x_mm", "y_mm", "diameter_mm", "depth_mm", "operation"])
        for part, face, centers, dia, depth, op in sorted(patterns, key=lambda row: row[0]):
            for x, y in sorted(centers):
                writer.writerow([part, face, f"{x:.3f}", f"{y:.3f}", f"{dia:.2f}", depth, op])


def write_joinery_map(path):
    operations = {
        part: [("integral tenon", "top edge", top_tenon_frames(WIDE_TENON_STATIONS)),
               ("blind mortise", "interior face", corner_mortise_frames())]
        for part in ("P01", "P02")
    }
    operations.update({
        part: [("integral tenon", "top edge", top_tenon_frames(SIDE_TENON_STATIONS)),
               ("integral tenon", "vertical end edges", corner_tenon_frames())]
        for part in ("P03", "P04")
    })
    operations["P05"] = [("blind mortise", "underside", roof_mortise_frames())]
    for part in ("P01", "P02", "P03", "P04"):
        wide = part in ("P01", "P02")
        stations = BASE_WIDE_STATIONS if wide else BASE_SIDE_STATIONS
        flange_stations = L_WIDE_STATIONS if wide else L_SIDE_STATIONS
        flange_frames = [placement((u, 0, 0), (1, 0, 0), (0, 0, -1)) for u in flange_stations]
        operations[part].extend([("drafted base tab", "bottom edge", base_tab_frames(stations)),
                                 ("integral L screw tab", "inside bottom edge", flange_frames)])
    operations["P06"] = [("drafted base socket", "floor face", base_socket_frames())]
    dimensions = {
        "integral tenon": (TENON_LENGTH, TENON_WIDTH, TENON_PROJECTION, ""),
        "blind mortise": (MORTISE_LENGTH, MORTISE_WIDTH, MORTISE_DEPTH, ""),
        "drafted base tab": (BASE_TAB_LENGTH, BASE_TAB_WIDTH, BASE_TAB_PROJECTION,
                             "Nominal drafted shank at shoulder before R1.25 root blend. Tip 60.60 x 7.10"),
        "drafted base socket": (BASE_TAB_LENGTH + 3.50, BASE_TAB_WIDTH + 3.50, BASE_SLOT_DEPTH,
                                "Flared mouth size. Match STEP 3D profile. Regular clearance 0.35 per side"),
        "integral L screw tab": (L_TAB_WIDTH, "", L_TAB_REACH,
                                 "Inward reach. 8 mm seat high; blend to wall R1.5. Use the solid profile"),
    }
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["part_id", "feature", "face", "center_x_mm", "center_y_mm", "center_z_mm",
                         "length_axis", "outward_face_normal", "length_mm", "width_mm",
                         "projection_or_depth_mm", "profile_note"])
        for part, features in operations.items():
            for feature, face, frames in features:
                for frame in frames:
                    transform = frame.wrapped.Transformation()
                    coordinates = [f"{transform.Value(i, 4):.3f}" for i in range(1, 4)]
                    axial = "XYZ"[max(range(3), key=lambda i: abs(transform.Value(i + 1, 1)))]
                    normal_index = max(range(3), key=lambda i: abs(transform.Value(i + 1, 3)))
                    outward = transform.Value(normal_index + 1, 3)
                    if face in ("underside", "floor face"):
                        outward *= -1
                    normal = ("+" if outward > 0 else "-") + "XYZ"[normal_index]
                    writer.writerow([part, feature, face, *coordinates, axial, normal, *dimensions[feature]])


def build(directory):
    from door_mesh import animation_mesh, hinge_stations, shape_mesh

    directory.mkdir(parents=True, exist_ok=True)
    stl_dir = directory / "STL"
    mf_dir = directory / "3MF"
    stl_dir.mkdir(exist_ok=True)
    mf_dir.mkdir(exist_ok=True)
    parts = make_parts()
    installed = assemble(parts)
    meshes = {}
    plate_meshes = {}
    assembly_meshes = {}
    fabricated = [item for item in installed if not item.part.hardware]
    custom_hardware = {"P26", "P27"}
    panel_count = len(shell_frames())
    for index, part in enumerate(parts):
        if part.shape is None:
            reference = component_mesh(part.number, detailed=part.number not in custom_hardware)
            assembly_meshes[part.number] = reference
            vertices, faces = component_mesh(part.number) if part.number in custom_hardware else reference
            plate_vertices, plate_faces = simplify_mesh(vertices, faces, .017) if part.hardware else reference
        else:
            if part.hardware:
                assembly_meshes[part.number] = mesh_shape(part.shape, normalize=False,
                                                          tolerance=ASSEMBLY_CHORD, angular=ASSEMBLY_ANGLE)
                continue
            tolerance, angular = ((GRIP_MESH_TOLERANCE, GRIP_MESH_ANGLE) if part.number == "P10"
                                  else (PRINT_CHORD, PRINT_ANGLE))
            vertices, faces, datum = mesh_shape(part.shape, normalize=index >= panel_count, include_datum=True,
                                                tolerance=tolerance, angular=angular)
            # Reduce redundant triangles from the fine surface mesh. Keeping the
            # same skin in the plate avoids cracks from coarse direct meshing.
            plate_vertices, plate_faces = simplify_mesh(vertices, faces, .010)
            assembly_meshes[part.number] = (mesh_shape(part.fitted, normalize=False)
                                            if part.fitted else (plate_vertices + datum, plate_faces))
        # The individual boards retain their stock datums for the drill map.
        # The combined layout uses each part's actual lower bounding corner.
        if part.number in ("P26", "P31"):
            vertices = vertices * (1, -1, -1)
            plate_vertices = plate_vertices * (1, -1, -1)
        meshes[part.number] = vertices - vertices.min(axis=0), faces
        plate_meshes[part.number] = plate_vertices - plate_vertices.min(axis=0), plate_faces
        printable = vertices - vertices.min(axis=0) if part.shape is None or part.number == "P31" else vertices
        single = [(part.key, printable, faces, (0, 0, 0))]
        write_stl(stl_dir / f"{part.key}.stl", single)
        write_3mf(mf_dir / f"{part.key}.3mf", single)
    layout = layout_parts(fabricated + [item for item in installed if item.part.number in custom_hardware], meshes)
    door_vertices, door_faces = shape_mesh()
    # The fabrication mesh lies rear-face-down. The installed mesh follows the bent track.
    flat = door_vertices[:, [0, 2, 1]] * (1, 1, -1)
    p08 = ("P08_Segmented_Door", flat, door_faces, (0, 0, 0))
    write_stl(stl_dir / "P08_Segmented_Door.stl", [p08])
    write_3mf(mf_dir / "P08_Segmented_Door.3mf", [p08])
    layout_top = max(vertices[:, 1].max() + offset[1] for _, vertices, _, offset in layout)
    layout.append((p08[0], flat, door_faces, (25.0, layout_top + 25.0, 0)))
    # Keep the full placement in both formats. Use a lighter tessellation in
    # the consolidated STL so it opens on systems with smaller mesh budgets.
    plate_meshes["P08"] = simplify_mesh(flat, door_faces, .020)
    compact_layout = [(name, *plate_meshes[name[:3]], offset) for name, _, _, offset in layout]
    write_stl(stl_dir / "All_Components_Flat.stl", compact_layout, f" | {len(layout)} PRINTED PARTS - FLAT")
    write_3mf(mf_dir / "All_Components_Flat.3mf", layout)
    assembly = cq.Assembly(name="PP_42_R20_Rigid_CAD_Parts")
    for item in fabricated:
        if item.part.shape is not None:
            assembly.add(item.part.fitted or item.part.shape, loc=item.location, name=item.name,
                         color=cq.Color(item.part.color))
    installed_meshes = []
    for item in installed:
        transform = item.location.wrapped.Transformation()
        rotation = np.array([[transform.Value(i, j) for j in range(1, 4)] for i in range(1, 4)])
        translation = tuple(transform.Value(i, 4) for i in range(1, 4))
        vertices, faces = assembly_meshes[item.part.number]
        installed_meshes.append((item.name, vertices @ rotation.T, faces, translation))
    assembly.export(str(directory / "PP42_Assembly.step"), "STEP")
    door_placing = ((WIDTH - track.DOOR_WIDTH) / 2, 0, 0)
    # In the closed pose only the upper curtain reaches the curve. Keep
    # the full print model separately and split just that portion here.
    anim_vertices, anim_faces = animation_mesh(door_vertices, door_faces, first_height=track.VERTICAL - 14,
                                               tolerance=.020)
    posed_door = track.CurtainPose(anim_vertices, hinge_stations()).at()
    installed_meshes.append((p08[0], posed_door, anim_faces, door_placing))
    write_stl(directory / "PP42_Assembly_R20.stl", installed_meshes, " | CLOSED AND LATCHED WITH HARDWARE")
    write_drill_map(directory / "Drill_Map_mm.csv")
    write_joinery_map(directory / "Joinery_Map_mm.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    build(parser.parse_args().output_directory)
