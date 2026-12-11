from math import pi

import cadquery as cq
import numpy as np

from door_system import DOOR_HEIGHT, DOOR_WIDTH, TONGUE_LENGTH
from mesh_tools import diamond_outline, manifold, STL_FACET
from screen_profile import RAIL_HEIGHT, WIDTH, grip_outline, holes, outline as cad_outline


SLAT_THICKNESS = 3.8
FLEXURE_THICKNESS = 1.0
HALF_WEB = 2.0
HALF_SHOULDER = 4.1
RAIL_DEPTH = 6.8
PULL_DEPTH = 27.2
TONGUE_PROJECTION = 12.0
TONGUE_ROOT = 684.0
TONGUE_TIP = 672.0
TONGUE_ROOT_THICKNESS = 6.8
TONGUE_TIP_THICKNESS = 4.0


def intersection_rows(centers):
    # Include one flexure in the solid end margin adjacent to each end of the grille.
    rows = sorted({y for _, y in centers})
    pitch = rows[1] - rows[0]
    return [rows[0] - pitch, *rows, rows[-1] + pitch, rows[-1] + 2 * pitch, rows[-1] + 3 * pitch]


def shoulder_profile():
    parameter = np.linspace(0, 1, 9)
    distances = HALF_WEB + (HALF_SHOULDER - HALF_WEB) * parameter
    # A cosine loft meets both thicknesses tangentially.
    heights = FLEXURE_THICKNESS + (SLAT_THICKNESS - FLEXURE_THICKNESS) * (1 - np.cos(pi * parameter)) / 2
    return list(zip(distances, heights))


def lattice_with_flexures(centers, rx, ry, rows):
    wing = (DOOR_WIDTH - WIDTH) / 2
    height = DOOR_HEIGHT - TONGUE_LENGTH
    carrier = [(wing + 4, 54.8), (DOOR_WIDTH - wing - 4, 54.8),
               (DOOR_WIDTH - wing - 2, 61), (DOOR_WIDTH, 78), (DOOR_WIDTH, height),
               (0, height), (0, 78), (wing + 2, 61)]
    aperture_loops = [diamond_outline(x + wing, y, rx, ry) for x, y in centers]
    field = manifold.CrossSection([np.array(carrier), *aperture_loops])
    assert field.num_contour() == len(centers) + 1
    lattice = field.extrude(SLAT_THICKNESS)

    shoulder = shoulder_profile()
    front_profile = [(-ds, z) for ds, z in reversed(shoulder)] + shoulder
    # Local (u, v, w) maps to (door height, depth, width), with a positive determinant.
    cutter_section = manifold.CrossSection([*front_profile, (HALF_SHOULDER, 4.2), (-HALF_SHOULDER, 4.2)])
    die = cutter_section.extrude(DOOR_WIDTH + 4).transform(((0, 0, 1, -2), (1, 0, 0, 0), (0, 1, 0, 0)))
    dies = [die.translate((0, y, 0)) for y in rows]
    grooves = manifold.Manifold.batch_boolean(dies, manifold.OpType.Add)
    lattice -= grooves
    assert lattice.status() == manifold.Error.NoError
    assert lattice.genus() == len(centers)
    return lattice


def pull_rail_cad():
    blank = cq.Solid.extrudeLinear(cad_outline(0), [], (0, 0, RAIL_DEPTH))
    crop = cq.Solid.makeBox(WIDTH + 2, RAIL_HEIGHT + 1, 10, cq.Vector(-1, -1, -1))
    rail = cq.Workplane(obj=blank.intersect(crop)).edges('>Z').fillet(1.3).val()

    # Raise the palm-side cup so the entire rear face can lie directly on the print bed.
    housing = cq.Solid.makeLoft([
        grip_outline(178, 55, 15, 28.0, 5.0),
        grip_outline(166, 54, 15, 28.0, 8.0),
        grip_outline(154, 51, 14, 28.0, 19.0),
        grip_outline(149, 49, 13, 28.0, 25.5),
        grip_outline(146, 47, 12, 28.0, PULL_DEPTH),
    ], ruled=True)
    housing = cq.Workplane(obj=housing).edges('>Z').fillet(0.8).val()
    rail = rail.fuse(housing).clean()

    # The upper wall moves inward by 4.2 mm over 10.2 mm of build height.
    pocket = cq.Solid.makeLoft([
        grip_outline(100, 17, 7, 29.5, 6.4),
        grip_outline(109, 23, 8, 29.5, 8.0),
        grip_outline(119, 34, 10, 30.8, 12.0),
        grip_outline(123, 38, 11, 30.6, 17.0),
        grip_outline(124, 37, 11, 29.6, 21.0),
        grip_outline(124, 36, 11, 27.4, PULL_DEPTH),
        grip_outline(124, 36, 11, 27.4, PULL_DEPTH + 2.0),
    ], ruled=True)
    rail = rail.cut(pocket).clean()
    middle = WIDTH / 2

    def is_mouth(edge):
        box = edge.BoundingBox()
        return (abs(box.zmin - PULL_DEPTH) < 1e-5 and abs(box.zmax - PULL_DEPTH) < 1e-5
                and middle - 63 <= box.xmin <= box.xmax <= middle + 63
                and 8 <= box.ymin <= box.ymax <= 47)

    mouth = [edge for edge in rail.Edges() if is_mouth(edge)]
    assert len(mouth) == 8, len(mouth)
    rail = rail.fillet(0.85, mouth).clean()
    assert rail.isValid() and len(rail.Solids()) == 1
    assert rail.isInside((middle, 46.8, 26))
    assert not rail.isInside((middle, 46.8, 17.5))
    assert rail.isInside((middle, 27.4, 6.2)) and not rail.isInside((middle, 27.4, 6.6))
    return rail


def rail_as_mesh():
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = Path(directory) / 'rail.stl'
        assert pull_rail_cad().exportStl(str(path), tolerance=0.045, angularTolerance=0.135,
                                       relative=False, parallel=False)
        triangles = np.fromfile(path, dtype=STL_FACET, offset=84)['vertices']
    vertices, faces = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    mesh = manifold.Mesh64(vertices.astype('float64'), faces.reshape(-1, 3).astype('uint64'))
    result = manifold.Manifold(mesh.merge(0.00012))
    assert result.status() == manifold.Error.NoError
    return result


def tapered_tongue():
    cx = WIDTH / 2
    tongue_in_plan = manifold.CrossSection([
        (cx - TONGUE_TIP / 2, -TONGUE_PROJECTION), (cx + TONGUE_TIP / 2, -TONGUE_PROJECTION),
        (cx + TONGUE_ROOT / 2, 0), (cx + TONGUE_ROOT / 2, 2),
        (cx - TONGUE_ROOT / 2, 2), (cx - TONGUE_ROOT / 2, 0),
    ]).offset(-1.35).offset(1.35, manifold.JoinType.Round, quality=24)
    taper = manifold.CrossSection([
        (-TONGUE_PROJECTION - 1, 0), (3, 0), (3, TONGUE_ROOT_THICKNESS),
        (0, TONGUE_ROOT_THICKNESS), (-TONGUE_PROJECTION, TONGUE_TIP_THICKNESS),
        (-TONGUE_PROJECTION - 1, TONGUE_TIP_THICKNESS),
    ]).extrude(WIDTH).transform(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0)))
    result = tongue_in_plan.extrude(TONGUE_ROOT_THICKNESS) ^ taper
    assert len(result.decompose()) == 1
    return result


def shape_mesh():
    centers, rx, ry = holes()
    lattice = lattice_with_flexures(centers, rx, ry, intersection_rows(centers))
    wing = (DOOR_WIDTH - WIDTH) / 2
    rail = (rail_as_mesh() + tapered_tongue()).translate((wing, 0, 0))
    door = (rail + lattice).as_original().simplify(0.002).remove_degenerates()
    assert door.status() == manifold.Error.NoError
    assert len(door.decompose()) == 1 and door.genus() == len(centers)
    flat = door.rotate((90, 0, 0)).translate((0, 0, TONGUE_LENGTH))
    mesh = flat.to_mesh64()
    return mesh.vert_properties[:, :3].copy(), mesh.tri_verts.astype(np.int32)
