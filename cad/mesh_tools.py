"""Planar aperture tessellation shared by the print and RenderRoom exporters."""
from math import acos, atan2, pi, sin, tan

import manifold3d as manifold
import numpy as np

from screen_profile import HOLE_ROUND


STL_FACET = [('normal', '<f4', 3), ('vertices', '<f4', (3, 3)), ('attribute', '<u2')]
PRINT_CHORD = .008
PRINT_ANGLE = .04
ASSEMBLY_CHORD = .015
ASSEMBLY_ANGLE = .065


def simplify_mesh(vertices, faces, tolerance):
    solid = manifold.Manifold(manifold.Mesh64(np.ascontiguousarray(vertices), faces.astype(np.uint64)))
    mesh = solid.as_original().simplify(tolerance).to_mesh64()
    return mesh.vert_properties[:, :3].copy(), mesh.tri_verts.astype(np.int32)


def diamond_outline(x, y, rx, ry):
    corners = np.array([(rx, 0), (0, ry), (-rx, 0), (0, -ry)], dtype=float)
    points = []
    for index, vertex in enumerate(corners):
        prior = corners[index - 1] - vertex
        following = corners[(index + 1) % len(corners)] - vertex
        prior /= np.linalg.norm(prior)
        following /= np.linalg.norm(following)
        half_angle = acos(prior @ following) / 2
        direction = prior + following
        direction /= np.linalg.norm(direction)
        center = vertex + direction * (HOLE_ROUND / sin(half_angle))
        start = vertex + prior * (HOLE_ROUND / tan(half_angle)) - center
        first = atan2(start[1], start[0])
        angles = np.linspace(first, first + pi - 2 * half_angle, 13)
        points.extend(np.column_stack([np.cos(angles), np.sin(angles)]) * HOLE_ROUND + center)
    return np.asarray(points[::-1]) + [x, y]

