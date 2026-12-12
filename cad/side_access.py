"""Side-access door hardware in opening-local coordinates.

X points toward the rear on the right panel, Y is up, and Z is outward.
The left panel mirrors X. The wall exterior is Z=0.
"""
import cadquery as cq
import numpy as np

import door_latches as latch
import fittings as fit
import flush_latch
from mesh_tools import manifold


HINGE_X = 214.5
HINGE_Z = 5.4
HINGE_DIAMETER = 11.6
HINGE_HEIGHTS = (-146.0, 146.0)
HINGE_SWING = 100
PIN_D, BORE_D = 4.9, 5.5
PIN_HEAD_RADIUS, PIN_HEAD_HEIGHT = 4.4, 2.7
PIN_SEAT = 24.5
DOOR_THICKNESS = 6.4
SEAT_DEPTH = 7.2
SEAT_CLEARANCE = .90
SEAT_BORDER = fit.VENT_LEDGE - fit.INSERT_CLEARANCE + SEAT_CLEARANCE
BOLT_CENTER = -108.0
BOLT_STATIONS = (("lower", -192.0), ("upper", 192.0))
BOLT_Z = -14.3
KEEPER_PROJECTION = 25.0 + BOLT_Z
KEEPER_MOUTH = -200.0
KEEPER_STOP = -250.0
KEEPER_BACK = -257.0


def front_fasteners(width, height, radius):
    return [*fit.vent_corners(width, height, radius),
            (0, -height / 2 - 10.0), (0, height / 2 + 10.0)]


def hand_shape(shape, side):
    return shape.mirror("YZ") if side == "left" else shape


def door_seat(width, height, radius, center, board):
    return latch.prism(width + 2 * SEAT_BORDER, height + 2 * SEAT_BORDER, radius + SEAT_BORDER,
                       board - SEAT_DEPTH, board + .8, *center)


def hinge_reliefs(center, board, side):
    # The inset links cross the rear rebate edge as they turn around the pin.
    pockets = [latch.prism(39, 21.4, 2.2, -4.9, 10, HINGE_X - 5, y)
               for y in HINGE_HEIGHTS]
    return [hand_shape(pocket, side).translate((*center, board)) for pocket in pockets]


def barrel(diameter, y, length):
    return cq.Solid.makeCylinder(diameter / 2, length, (HINGE_X, y, HINGE_Z), (0, 1, 0))


def wall_knuckle(y):
    root = latch.prism(21, 13, 2.4, -3.5, HINGE_Z, HINGE_X + 2.5, y + 6.5)
    return root.fuse(barrel(HINGE_DIAMETER, y, 13)).cut(barrel(BORE_D, y - .25, 13.5)).clean()


def keeper():
    length = KEEPER_MOUTH - KEEPER_BACK
    housing = latch.eased(latch.prism(length, 26, 4.0, -1.0, KEEPER_PROJECTION, KEEPER_MOUTH - length / 2), 1.1)
    # Leave a blind stop and enough height for the bolt to lift out of its catch.
    tunnel = cq.Solid.makeBox(KEEPER_MOUTH - KEEPER_STOP + 3, latch.BOLT_HEIGHT + latch.DROP + 1.1,
                             latch.BOLT_FACE - latch.BOLT_REAR + 1.3,
                             (KEEPER_STOP, -(latch.BOLT_HEIGHT + 1.1) / 2 - latch.DROP,
                              latch.BOLT_REAR + BOLT_Z - .65))
    # The exterior edge rounds end short of the functional rectangular bore.
    return housing.cut(tunnel).clean()


def wall_fittings(center, board, side, flush=False):
    pieces = []
    if not flush:
        body = keeper()
        pieces.extend(body.translate((0, height, 0)) for _, height in BOLT_STATIONS)
    pieces.extend(wall_knuckle(height + start)
                  for height in HINGE_HEIGHTS for start in (-24.5, 11.5))
    return [hand_shape(piece, side).translate((*center, board)) for piece in pieces]


def moving_knuckle(y):
    arm = latch.eased(latch.prism(38, 18, 3.1, -3.8, HINGE_Z + 1.4, HINGE_X - 17, y), .85)
    return arm.fuse(barrel(HINGE_DIAMETER, y - 9, 18)).cut(barrel(BORE_D, y - 9.5, 19)).clean()


def bolt_sleeve():
    return latch.guide_at_center(BOLT_CENTER).translate((0, -latch.RAIL_H, BOLT_Z))


def pin():
    stem = cq.Solid.makeCylinder(PIN_D / 2, 50.5, (0, 0, -50))
    head = cq.Solid.makeCylinder(PIN_HEAD_RADIUS, PIN_HEAD_HEIGHT)
    # Two shallow rings keep the pin in its lower knuckle while allowing service.
    bands = [cq.Solid.makeCone(PIN_D / 2, 2.82, 1.3, (0, 0, z)) for z in (-47.8, -45.8)]
    return stem.fuse(head, *bands).clean()


def door_mesh(width, height, radius, side, mesh_shape, flush=False):
    leaf = fit.vent_solid(width, height, radius, [], DOOR_THICKNESS).translate((0, 0, -DOOR_THICKNESS))
    if flush:
        origin = (flush_latch.CENTER_X, 0, 0)
        pieces = [flush_latch.housing().translate(origin)]
    else:
        # The pads tie the sleeves into the perimeter and several lattice struts.
        pad = latch.eased(latch.prism(101, 37, 7, -6.1, -.35, -141.5), .85)
        sleeve = bolt_sleeve()
        pieces = [shape.translate((0, y, 0)) for _, y in BOLT_STATIONS for shape in (pad, sleeve)]
    pieces.extend(moving_knuckle(y) for y in HINGE_HEIGHTS)

    def solid(shape):
        points, faces = mesh_shape(shape, normalize=False, tolerance=.022, angular=.11)
        source = manifold.Mesh64(points, faces.astype(np.uint64))
        mesh = manifold.Manifold(source.merge(.00012))
        assert mesh.status() == manifold.Error.NoError
        return mesh

    if flush:
        leaf -= solid(flush_latch.cavity().translate(origin))
    details = [solid(piece) for piece in pieces]
    leaf = manifold.Manifold.batch_boolean([leaf, *details], manifold.OpType.Add).simplify(.008)
    assert len(leaf.decompose()) == 1
    points, faces = fit.arrays(leaf)
    if side == "left":
        return points * (-1, 1, 1), faces[:, [0, 2, 1]]
    return points, faces
