"""Rigid vent inserts, their printable threads, and flexible screw covers."""

from math import ceil, cos, pi, sin, sqrt

import cadquery as cq
import numpy as np

from mesh_tools import manifold


VENT_LEDGE = 17.0
VENT_REBATE_DEPTH = 4.60
MESH_THICKNESS = 4.00
INSERT_CLEARANCE = .40
BOLT_BORE = 6.70
BOLT_HEAD_POCKET = 11.90
BOLT_HEAD_RECESS = 1.90
BOLT_LEN = 25.90
NUT_HEIGHT = 7.0
THREAD_PITCH = 1.5
THREAD_MAJOR = 6.16
THREAD_ROOT = 4.80
THREAD_RADIAL_CLEARANCE = .24
ROOF_CAP_FREE = 11.74
ROOF_CAP_SEATED = 11.47
HANDLE_CAP_FREE_AF = 4.12
HANDLE_CAP_SEATED_AF = 3.96


def vent_corners(width, height, radius, center=(0, 0)):
    diagonal = (radius + 9.50) / sqrt(2)
    dx, dy = width / 2 - radius + diagonal, height / 2 - radius + diagonal
    return [(center[0] + x * dx, center[1] + y * dy) for y in (-1, 1) for x in (-1, 1)]


def round_rectangle(width, height, radius):
    corners = ((width / 2 - radius, -height / 2 + radius), (width / 2 - radius, height / 2 - radius),
               (-width / 2 + radius, height / 2 - radius), (-width / 2 + radius, -height / 2 + radius))
    points = []
    for i, center in enumerate(corners):
        angle = np.linspace((i - 1) * pi / 2, i * pi / 2, 65)
        points.extend(np.column_stack([np.cos(angle), np.sin(angle)]) * radius + center)
    return np.array(points)


def vent_solid(width, height, radius, fasteners=None, thickness=MESH_THICKNESS):
    if fasteners is None:
        fasteners = vent_corners(width, height, radius)
    outer = round_rectangle(width + 2 * (VENT_LEDGE - INSERT_CLEARANCE),
                            height + 2 * (VENT_LEDGE - INSERT_CLEARANCE),
                            radius + VENT_LEDGE - INSERT_CLEARANCE)
    half_x, half_y = 9.3, 8.8
    diamond = np.array([(half_x, 0), (.46, -half_y), (-.46, -half_y), (-half_x, 0),
                        (-.46, half_y), (.46, half_y)])
    contours = [outer]
    rows = max(23, ceil(height / 22))
    columns = max(10, ceil(width / 46))
    for row in range(-rows, rows + 1):
        for col in range(-columns, columns + 1):
            loop = diamond + [(col + .5 * (row % 2)) * 23, row * 11]
            x, y = np.abs(loop).T
            corner_x = np.maximum(x - (width / 2 - radius), 0)
            corner_y = np.maximum(y - (height / 2 - radius), 0)
            if np.all(np.hypot(corner_x, corner_y) < radius - 1.2):
                contours.append(loop)
    angle = -np.linspace(0, 2 * pi, 112, endpoint=False)
    bore = np.column_stack([np.cos(angle), np.sin(angle)]) * BOLT_BORE / 2
    contours.extend(bore + center for center in fasteners)
    cross = manifold.CrossSection(contours)
    assert cross.num_contour() == len(contours)
    counterbore = manifold.Manifold.cylinder(BOLT_HEAD_RECESS + .1, BOLT_HEAD_POCKET / 2, quality=112)
    same_height = thickness - BOLT_HEAD_RECESS
    reliefs = [counterbore.translate((x, y, same_height)) for x, y in fasteners]
    model = cross.extrude(thickness)
    if reliefs:
        model -= manifold.Manifold.batch_boolean(reliefs, manifold.OpType.Add)
    assert len(model.decompose()) == 1 and model.genus() == len(contours) - 1
    return model


def vent_mesh(width, height, radius):
    return arrays(vent_solid(width, height, radius))


def arrays(solid):
    assert solid.status() == manifold.Error.NoError
    mesh = solid.to_mesh64()
    return mesh.vert_properties[:, :3].copy(), mesh.tri_verts.astype(np.int32)


def ridge(phase):
    phase = phase % 1
    return np.clip((.39 - np.minimum(phase, 1 - phase)) / .31, 0, 1)


def thread_radius(depth, angle):
    phase = depth / THREAD_PITCH + angle / (2 * pi)
    return THREAD_ROOT / 2 + (THREAD_MAJOR - THREAD_ROOT) / 2 * ridge(phase)


def inner_radius(depth, angle, stack):
    phase = (stack + depth) / THREAD_PITCH + angle / (2 * pi)
    ridge_clear = np.maximum(np.maximum(ridge(phase - .045), ridge(phase + .045)), ridge(phase))
    radius = THREAD_ROOT / 2 + THREAD_RADIAL_CLEARANCE + (THREAD_MAJOR - THREAD_ROOT) / 2 * ridge_clear
    # Lead both faces of the nut so the bolt starts cleanly in either orientation.
    return radius + .52 * np.maximum(0, 1 - np.minimum(depth, NUT_HEIGHT - depth) / .75)


def turn_surface(depths, theta, radius):
    z, angle = np.meshgrid(-depths, theta, indexing='ij')
    return np.column_stack([(radius * np.cos(angle)).ravel(), (radius * np.sin(angle)).ravel(), z.ravel()])


def lateral_faces(rows, columns, start=0, inward=False):
    faces = []
    for row in range(rows - 1):
        for col in range(columns):
            a = start + row * columns + col
            b = start + row * columns + (col + 1) % columns
            c, d = b + columns, a + columns
            faces.extend(((a, b, c), (a, c, d)) if inward else ((a, d, c), (a, c, b)))
    return faces


def threaded_shank():
    theta = np.linspace(0, 2*pi, 96, endpoint=False)
    depths = np.linspace(-.08, BOLT_LEN, 361)
    dd, aa = np.meshgrid(depths, theta, indexing='ij')
    fade = np.clip((dd - 3.2) / 1.6, 0, 1) * np.clip((BOLT_LEN - dd) / 1.1, 0, 1)
    collar = 3.0 - .6 * np.clip((dd - 2.6) / .6, 0, 1)
    radius = collar + (thread_radius(dd, aa) - THREAD_ROOT / 2) * fade
    radius -= .30 * np.clip((dd - (BOLT_LEN - .8)) / .8, 0, 1)
    vertices = turn_surface(depths, theta, radius)
    faces = lateral_faces(len(depths), len(theta))
    centers = len(vertices)
    vertices = np.vstack([vertices, (0, 0, -depths[0]), (0, 0, -depths[-1])])
    last = (len(depths) - 1) * len(theta)
    for i in range(len(theta)):
        j = (i + 1) % len(theta)
        faces.extend(((centers, i, j), (centers + 1, last + j, last + i)))
    return manifold.Manifold(manifold.Mesh64(vertices, np.asarray(faces, dtype=np.uint64)))


def plastic_bolt(detailed=True):
    primitive = manifold.Manifold
    head = (primitive.cylinder(1.95, 5.70, quality=112)
            + primitive.cylinder(.50, 5.70, 5.20, quality=112).translate((0, 0, 1.93)))
    slot = primitive.cube((8, 1.72, 1.6)).translate((-4, -.86, 1.14))
    shank = (threaded_shank() if detailed else
             primitive.cylinder(BOLT_LEN + .08, 2.95, quality=80).translate((0, 0, -BOLT_LEN)))
    return arrays((head - slot) + shank)


def plastic_nut(stack, detailed=True):
    theta = np.linspace(0, 2*pi, 120, endpoint=False)
    depths = np.linspace(0, NUT_HEIGHT, 113) if detailed else np.array([0, .7, NUT_HEIGHT - .7, NUT_HEIGHT])
    dd, aa = np.meshgrid(depths, theta, indexing='ij')
    inside = (inner_radius(dd, aa, stack) if detailed else
              np.full(dd.shape, 3.08) + .33 * np.maximum(0, 1 - np.minimum(dd, NUT_HEIGHT - dd) / .7))
    inner = turn_surface(depths, theta, inside)
    outer_depths = np.array([0, .65, NUT_HEIGHT - .65, NUT_HEIGHT])
    # Polar hex boundary with chamfered ends. Angles include all six vertices.
    sector = (theta + pi / 6) % (pi / 3) - pi / 6
    across_flats = np.array([11.3, 12.4, 12.4, 11.3]) / 2
    outer = turn_surface(outer_depths, theta, across_flats[:, None] / np.cos(sector)[None, :])
    offset, count = len(inner), len(theta)
    faces = lateral_faces(len(depths), count, inward=True) + lateral_faces(len(outer_depths), count, offset)
    bottom_inner, bottom_outer = offset - count, len(inner) + len(outer) - count
    for i in range(count):
        j = (i + 1) % count
        faces.extend(((offset + i, offset + j, j), (offset + i, j, i),
                      (bottom_outer+i, bottom_inner+j, bottom_outer+j),
                      (bottom_outer+i, bottom_inner+i, bottom_inner+j)))
    solid = manifold.Manifold(manifold.Mesh64(np.vstack((inner, outer)), np.asarray(faces, dtype=np.uint64)))
    assert solid.genus() == 1
    return arrays(solid)


def roof_cap(radius, edge, fitted=False):
    def crown(rise):
        return cq.Solid.makeCylinder(radius, 16, (radius - edge, -8, -radius + rise), (0, 1, 0))

    lid = cq.Solid.makeCylinder(6.45, 15, (0, 0, -13)).intersect(crown(1.47)).cut(crown(.25))
    # Thin continuous skirt with a short, tapered retaining bead below the roof lip.
    outer = cq.Solid.makeCylinder(5.63, 13, (0, 0, -11.46))
    bead_r = (ROOF_CAP_SEATED if fitted else ROOF_CAP_FREE) / 2
    outer = outer.fuse(cq.Solid.makeCone(5.62, bead_r, .44, (0, 0, -11.40)),
                       cq.Solid.makeCone(bead_r, 5.62, .44, (0, 0, -10.96)))
    skirt = outer.intersect(crown(.48)).cut(cq.Solid.makeCylinder(4.94, 15, (0, 0, -12)))
    result = lid.fuse(skirt).clean()
    assert result.isValid() and len(result.Solids()) == 1
    return result


def handle_cap(hex_socket, fitted=False):
    disk = (cq.Workplane('XY').circle(7.10).extrude(1.05).edges('>Z').fillet(.35).val()
            .translate((0, 0, .08)))
    stem = hex_socket(HANDLE_CAP_SEATED_AF if fitted else HANDLE_CAP_FREE_AF, -1.66, 1.78)
    result = disk.fuse(stem).clean()
    assert result.isValid() and len(result.Solids()) == 1
    return result
