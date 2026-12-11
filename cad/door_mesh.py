from math import pi

import cadquery as cq
import numpy as np
from cadquery.func import loft

from door_system import DOOR_HEIGHT, DOOR_WIDTH, FIRST_HINGE, FLEX_HALF, RAIL_HEIGHT, TONGUE_LENGTH
from door_latches import guide_pair
from mesh_tools import PRINT_ANGLE, PRINT_CHORD, diamond_outline, manifold, STL_FACET
from screen_profile import WIDTH, grip_outline, holes, outline as cad_outline


SLAT_THICKNESS = 3.8
FLEXURE_THICKNESS = 1.0
HALF_WEB = 2.0
HALF_SHOULDER = 4.1
RAIL_DEPTH = 6.8
PULL_DEPTH = 17.8
REAR_GRIP_WIDTH, REAR_GRIP_PROJECTION = 190.0, 24.0
REAR_GRIP_LIP, REAR_GRIP_ROOT_RIM = 41.5, 34.0
REAR_GRIP_SCOOP_WIDTH, REAR_GRIP_SCOOP_DEPTH = 134.0, 5.0
TONGUE_ROOT = 684.0
TONGUE_TIP = 672.0
TONGUE_ROOT_THICKNESS = 6.8
TONGUE_TIP_THICKNESS = 4.0


def intersection_rows(centers):
    # Include one flexure in the solid end margin adjacent to each end of the grille.
    rows = sorted({y for _, y in centers})
    pitch = rows[1] - rows[0]
    return [FIRST_HINGE, 57.4, rows[0] - pitch, *rows, rows[-1] + pitch, rows[-1] + 2 * pitch, rows[-1] + 3 * pitch]


def hinge_stations():
    return [height + TONGUE_LENGTH for height in intersection_rows(holes()[0])]


def shoulder_profile():
    parameter = np.linspace(0, 1, 17)
    distances = HALF_WEB + (HALF_SHOULDER - HALF_WEB) * parameter
    # A cosine loft meets both thicknesses tangentially.
    heights = FLEXURE_THICKNESS + (SLAT_THICKNESS - FLEXURE_THICKNESS) * (1 - np.cos(pi * parameter)) / 2
    return list(zip(distances, heights))


def lattice_with_flexures(centers, rx, ry, rows):
    wing = (DOOR_WIDTH - WIDTH) / 2
    height = DOOR_HEIGHT - TONGUE_LENGTH
    # Overlap the shorter pull rail with a narrow central strip. The bearing
    # edges flare smoothly out beyond the bottom two hinges.
    carrier = [(wing + 8, 42.2), (DOOR_WIDTH - wing - 8, 42.2),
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


def rear_cup_outline(width, height, rim, depth):
    """A shallow arch with a straight gripping edge, tangent at both ends."""
    shoulder = ((.43, 0), (.479, 0), (.5, .07), (.5, .22))
    crown = ((.5, .22), (.5, .57), (.27, 1), (0, 1))
    left_crown = tuple((-x, y) for x, y in reversed(crown))
    left_shoulder = tuple((-x, y) for x, y in reversed(shoulder))

    def point(x, y):
        return cq.Vector(WIDTH / 2 + width * x, rim - height * y, depth)

    arch = [cq.Edge.makeBezier([point(x, y) for x, y in section])
            for section in (shoulder, crown, left_crown, left_shoulder)]
    return cq.Wire.assembleEdges([*arch, cq.Edge.makeLine(point(-.43, 0), point(.43, 0))])


def rear_pull_grip():
    """A rounded pull with a shallow scoop on the accessible side of the lip."""
    dome = loft([
        rear_cup_outline(REAR_GRIP_WIDTH, 28, REAR_GRIP_ROOT_RIM, 1),
        rear_cup_outline(REAR_GRIP_WIDTH - 2, 31, 39, -5),
        rear_cup_outline(REAR_GRIP_WIDTH - 18, 30, REAR_GRIP_LIP, -11),
        rear_cup_outline(REAR_GRIP_WIDTH - 46, 24, REAR_GRIP_LIP - 1, -18),
        rear_cup_outline(REAR_GRIP_WIDTH - 88, 16, 37.5, -22),
        rear_cup_outline(REAR_GRIP_WIDTH - 131, 9, 34.5, -23.6),
        cq.Vertex.makeVertex(WIDTH / 2, 30.2, -REAR_GRIP_PROJECTION),
    ], cap=True, compat=False)
    # Open a small elliptical recess into the face behind the lip. The cut
    # stays above the base of the grip and leaves the crown and sides intact.
    scoop_radius = 12.0
    scoop_y = REAR_GRIP_LIP + scoop_radius - REAR_GRIP_SCOOP_DEPTH
    cutter = cq.Solid.makeSphere(1, angleDegrees1=-90, angleDegrees2=90).transformGeometry(cq.Matrix([
        [REAR_GRIP_SCOOP_WIDTH / 2, 0, 0, WIDTH / 2],
        [0, scoop_radius, 0, scoop_y],
        [0, 0, 8.4, -10.6],
        [0, 0, 0, 1],
    ]))
    recessed = dome.cut(cutter)
    scoop_rim = [edge for edge in recessed.Edges()
                 if edge.BoundingBox().ymin > REAR_GRIP_LIP - REAR_GRIP_SCOOP_DEPTH - .4
                 and edge.BoundingBox().zmin > -20 and edge.BoundingBox().zmax < -2]
    return recessed.fillet(.85, scoop_rim).clean()


def pull_rail_cad():
    blank = cq.Solid.extrudeLinear(cad_outline(0), [], (0, 0, RAIL_DEPTH))
    crop = cq.Solid.makeBox(WIDTH + 2, RAIL_HEIGHT + 1, 10, cq.Vector(-1, -1, -1))
    rail = cq.Workplane(obj=blank.intersect(crop)).edges('>Z').fillet(1.3).val()

    # The shallower pull stays clear of the jamb through the closer bend.
    def profile(width, height, radius, center, thickness):
        return grip_outline(width, height * .77, radius * .77, center * .77, thickness)

    housing = cq.Solid.makeLoft([
        profile(178, 55, 15, 28.0, 5.0),
        profile(166, 54, 15, 28.0, 7.8),
        profile(154, 51, 14, 28.0, 12.7),
        profile(149, 49, 13, 28.0, 16.2),
        profile(146, 47, 12, 28.0, PULL_DEPTH),
    ], ruled=True)
    housing = cq.Workplane(obj=housing).edges('>Z').fillet(0.8).val()
    rail = rail.fuse(housing).clean()

    # Keep the undercut shallow enough for the print-bed orientation.
    pocket = cq.Solid.makeLoft([
        profile(100, 17, 7, 29.5, 3.8),
        profile(109, 23, 8, 29.5, 5.0),
        profile(119, 34, 10, 30.8, 7.6),
        profile(123, 38, 11, 30.6, 10.6),
        profile(124, 37, 11, 29.6, 13.6),
        profile(124, 36, 11, 27.4, PULL_DEPTH),
        profile(124, 36, 11, 27.4, PULL_DEPTH + 2.0),
    ], ruled=True)
    rail = rail.cut(pocket).clean()
    middle = WIDTH / 2

    def is_mouth(edge):
        box = edge.BoundingBox()
        return (abs(box.zmin - PULL_DEPTH) < 1e-5 and abs(box.zmax - PULL_DEPTH) < 1e-5
                and middle - 63 <= box.xmin <= box.xmax <= middle + 63
                and 6 <= box.ymin <= box.ymax <= 36)

    mouth = [edge for edge in rail.Edges() if is_mouth(edge)]
    assert len(mouth) == 8, len(mouth)
    rail = rail.fillet(0.85, mouth).clean()
    rail = rail.fuse(rear_pull_grip(), *guide_pair()).clean()
    assert rail.isValid() and len(rail.Solids()) == 1
    assert rail.isInside((middle, 46.8 * .77, 17.3))
    assert not rail.isInside((middle, 46.8 * .77, 11))
    assert rail.isInside((middle, 27.4 * .77, 3.6)) and not rail.isInside((middle, 27.4 * .77, 4.0))
    return rail


def rail_as_mesh():
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = Path(directory) / 'rail.stl'
        assert pull_rail_cad().exportStl(str(path), tolerance=PRINT_CHORD, angularTolerance=PRINT_ANGLE,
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
        (cx - TONGUE_TIP / 2, -TONGUE_LENGTH), (cx + TONGUE_TIP / 2, -TONGUE_LENGTH),
        (cx + TONGUE_ROOT / 2, 0), (cx + TONGUE_ROOT / 2, 2),
        (cx - TONGUE_ROOT / 2, 2), (cx - TONGUE_ROOT / 2, 0),
    ]).offset(-1.35).offset(1.35, manifold.JoinType.Round, quality=72)
    taper = manifold.CrossSection([
        (-TONGUE_LENGTH - 1, 0), (3, 0), (3, TONGUE_ROOT_THICKNESS),
        (0, TONGUE_ROOT_THICKNESS), (-TONGUE_LENGTH, TONGUE_TIP_THICKNESS),
        (-TONGUE_LENGTH - 1, TONGUE_TIP_THICKNESS),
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
    assert len(door.decompose()) == 1 and door.genus() == len(centers) + 4, door.genus() - len(centers)
    flat = door.rotate((90, 0, 0)).translate((0, 0, TONGUE_LENGTH))
    mesh = flat.to_mesh64()
    return mesh.vert_properties[:, :3].copy(), mesh.tri_verts.astype(np.int32)


def animation_mesh(vertices, faces, first_height=0, tolerance=.065):
    """Split triangles at the flex boundaries before applying section motion."""
    display = manifold.Manifold(manifold.Mesh64(vertices, faces.astype(np.uint64)))
    mesh = display.as_original().simplify(tolerance).to_mesh64()
    vertices = mesh.vert_properties[:, :3].copy()
    faces = mesh.tri_verts.astype(np.int32)
    planes = np.array([station + delta for station in hinge_stations() if station >= first_height
                       for delta in (-FLEX_HALF, FLEX_HALF)])
    heights = vertices[:, 2].copy()
    # Snap roundoff near slice planes to avoid creating paper-thin triangles.
    for plane in planes:
        heights[abs(heights - plane) < 0.000075] = plane
    vertices[:, 2] = heights
    points = [tuple(vertex) for vertex in vertices]
    for plane in planes:
        corner_heights = heights[faces]
        crossing = (corner_heights.min(axis=1) < plane) & (corner_heights.max(axis=1) > plane)
        if not crossing.any():
            continue
        intersections = {}
        pieces = []
        for triangle in faces[crossing].tolist():
            below, above = [], []
            for a, b in zip(triangle, triangle[1:] + triangle[:1]):
                za, zb = heights[a], heights[b]
                if za <= plane:
                    below.append(a)
                if za >= plane:
                    above.append(a)
                if min(za, zb) < plane < max(za, zb):
                    edge = (min(a, b), max(a, b))
                    point = intersections.get(edge)
                    if point is None:
                        weight = (plane - za) / (zb - za)
                        point = intersections[edge] = len(points)
                        pa, pb = points[a], points[b]
                        points.append((pa[0] + (pb[0] - pa[0]) * weight, pa[1] + (pb[1] - pa[1]) * weight, plane))
                    below.append(point)
                    above.append(point)
            for polygon in (below, above):
                pieces.extend((polygon[0], polygon[index], polygon[index + 1]) for index in range(1, len(polygon) - 1))
        heights = np.r_[heights, np.full(len(intersections), plane)]
        faces = np.concatenate((faces[~crossing], np.array(pieces, dtype=np.int32)))
    return np.asarray(points), faces
