"""Side-access door hardware in opening-local coordinates.

X points toward the rear on the right panel, Y is up, and Z is outward.
The left panel mirrors X. The wall exterior is Z=0.
"""
import cadquery as cq
import numpy as np

import door_latches as latch
import fittings as fit
from mesh_tools import manifold


HINGE_X = 214.5
HINGE_Z = 13.5
HINGE_HEIGHTS = (-146.0, 146.0)
HINGE_SWING = 100
KEEPER_PROJECTION = 25.0
PIN_D, BORE_D = 4.9, 5.5
DOOR_GAP = 1.0
DOOR_THICKNESS = 6.4
BOLT_CENTER = -108.0
KEEPER_MOUTH = -213.5
KEEPER_STOP = -244.0


def front_fasteners(width, height, radius):
    return [*fit.vent_corners(width, height, radius),
            (0, -height / 2 - 10.0), (0, height / 2 + 10.0)]


def hand_shape(shape, side):
    return shape.mirror("YZ") if side == "left" else shape


def barrel(diameter, y, length):
    return cq.Solid.makeCylinder(diameter / 2, length, (HINGE_X, y, HINGE_Z), (0, 1, 0))


def wall_knuckle(y):
    root = latch.prism(23, 13, 2.4, -.9, HINGE_Z, HINGE_X + 2.5, y + 6.5)
    return root.fuse(barrel(14, y, 13)).cut(barrel(BORE_D, y - .25, 13.5)).clean()


def keeper():
    length = KEEPER_MOUTH - (-251.0)
    housing = latch.eased(latch.prism(length, 26, 4.0, -.9, KEEPER_PROJECTION, KEEPER_MOUTH - length / 2), 1.1)
    # Leave a blind stop and enough height for the bolt to lift out of its catch.
    tunnel = cq.Solid.makeBox(KEEPER_MOUTH - KEEPER_STOP + 3, latch.BOLT_HEIGHT + latch.DROP + 1.1,
                             latch.BOLT_FACE - latch.BOLT_REAR + 1.3,
                             (KEEPER_STOP, -(latch.BOLT_HEIGHT + 1.1) / 2 - latch.DROP,
                              latch.BOLT_REAR - .65))
    # The exterior edge rounds end short of the functional rectangular bore.
    return housing.cut(tunnel).clean()


def wall_fittings(center, board, side):
    pieces = [keeper(), *(wall_knuckle(height + start)
                          for height in HINGE_HEIGHTS for start in (-24.5, 11.5))]
    return [hand_shape(piece, side).translate((*center, board)) for piece in pieces]


def moving_knuckle(y):
    arm = latch.eased(latch.prism(38, 18, 3.1, 3.0, HINGE_Z + 2, HINGE_X - 17, y), .85)
    return arm.fuse(barrel(14, y - 9, 18)).cut(barrel(BORE_D, y - 9.5, 19)).clean()


def pin():
    stem = cq.Solid.makeCylinder(PIN_D / 2, 50, (0, 0, -50))
    head = cq.Solid.makeCylinder(4.4, 2.7, (0, 0, -.30))
    # Two shallow rings keep the pin in its lower knuckle while allowing service.
    bands = [cq.Solid.makeCone(PIN_D / 2, 2.82, 1.3, (0, 0, z)) for z in (-47.8, -45.8)]
    return stem.fuse(head, *bands).clean()


def door_mesh(width, height, radius, side, mesh_shape):
    leaf = fit.vent_solid(width, height, radius, [], DOOR_THICKNESS).translate((0, 0, DOOR_GAP))
    # The sleeve pad joins the perimeter and picks up several lattice struts.
    pad = latch.eased(latch.prism(101, 37, 7, 2.1, 7.8, -141.5), .85)
    sleeve = latch.guide_at_center(BOLT_CENTER).translate((0, -latch.RAIL_H, 0))
    pieces = [pad, sleeve, *(moving_knuckle(y) for y in HINGE_HEIGHTS)]
    details = []
    for part in pieces:
        points, faces = mesh_shape(part, normalize=False, tolerance=.022, angular=.11)
        source = manifold.Mesh64(points, faces.astype(np.uint64))
        details.append(manifold.Manifold(source.merge(.00012)))
        assert details[-1].status() == manifold.Error.NoError
    leaf = manifold.Manifold.batch_boolean([leaf, *details], manifold.OpType.Add).simplify(.008)
    assert len(leaf.decompose()) == 1
    points, faces = fit.arrays(leaf)
    if side == "left":
        return points * (-1, 1, 1), faces[:, [0, 2, 1]]
    return points, faces
