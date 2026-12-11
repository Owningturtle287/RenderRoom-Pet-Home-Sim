"""Shared machining and animation datums, all in millimetres."""
from math import cos, pi, sin

import cadquery as cq
import numpy as np


DOOR_WIDTH = 1016.0
DOOR_HEIGHT = 612.6  # bottom of tongue to top of curtain
ORIGINAL_BODY_BOTTOM = 117.64
TONGUE_LENGTH = 12.0
PATH_BOTTOM = ORIGINAL_BODY_BOTTOM - TONGUE_LENGTH
PATH_Y = 54.5
PATH_TOP = 701.10
RADIUS = 47.0
PATH_KNEE = PATH_TOP - RADIUS
VERTICAL = PATH_KNEE - PATH_BOTTOM
CURVE_END = VERTICAL + pi * RADIUS / 2
TRACK_END = 686.0
GUIDE_START = 166.0
TRAVEL = CURVE_END + TRACK_END - (PATH_Y + RADIUS) - DOOR_HEIGHT - 1.0
PULL_PIVOT = TONGUE_LENGTH + 57.0
GUIDE_OUTSIDE = (-4.4, 8.0)
GUIDE_CLEAR = (-1.15, 5.2)
GUIDE_WEB_X, GUIDE_TIP_X = 22.85, 35.6
POCKET_MOUTH = 117.12
POCKET_BOTTOM = 101.5


def travel_spec():
    return dict(y=PATH_Y, bottom=PATH_BOTTOM, top=PATH_TOP, radius=RADIUS,
                knee=PATH_KNEE, vertical=VERTICAL, curveEnd=CURVE_END, travel=TRAVEL,
                height=DOOR_HEIGHT, pivot=PULL_PIVOT)


def pose_vertices(vertices, travel=0.0):
    """Flat mesh axes are X across, Y toward the outside, Z from the tongue tip."""
    x, y, height = vertices.T
    station = np.maximum(height, PULL_PIVOT) + travel
    tail = np.minimum(height - PULL_PIVOT, 0)
    angle = np.clip((station - VERTICAL) / RADIUS, 0, pi / 2)
    side, up = np.cos(angle), np.sin(angle)
    depth = PATH_Y + RADIUS * (1 - side) + np.maximum(station - CURVE_END, 0)
    elevation = PATH_KNEE + RADIUS * up + np.minimum(station - VERTICAL, 0)
    return np.column_stack((x, depth + y * side + tail * up,
                            elevation - y * up + tail * side))


def guide_band(x, thickness, near, far, start, end):
    def corner(offset, angle):
        radial = RADIUS + offset
        return PATH_Y + RADIUS - radial * cos(angle), PATH_KNEE + radial * sin(angle)

    return (cq.Workplane("YZ", origin=(x, 0, 0))
            .moveTo(PATH_Y - near, start).lineTo(*corner(near, 0))
            .threePointArc(corner(near, pi / 4), corner(near, pi / 2))
            .lineTo(end, PATH_TOP + near).lineTo(end, PATH_TOP + far)
            .lineTo(*corner(far, pi / 2))
            .threePointArc(corner(far, pi / 4), corner(far, 0))
            .lineTo(PATH_Y - far, start).close().extrude(thickness).val())


def guide_left(board):
    root = board - .70
    outside = guide_band(root, GUIDE_TIP_X - root, *GUIDE_OUTSIDE, GUIDE_START, TRACK_END)
    slot = guide_band(GUIDE_WEB_X, GUIDE_TIP_X - GUIDE_WEB_X + 2, *GUIDE_CLEAR,
                      GUIDE_START - 1, TRACK_END + 2)
    # The open rear mouth flares over 7 mm for bottom-rail-first loading.
    flare = (cq.Workplane("YZ", origin=(GUIDE_WEB_X, 0, 0))
             .moveTo(TRACK_END - 7, PATH_TOP + GUIDE_CLEAR[0])
             .lineTo(TRACK_END + 0.5, PATH_TOP + GUIDE_CLEAR[0] - 1.3)
             .lineTo(TRACK_END + 0.5, PATH_TOP + GUIDE_CLEAR[1] + 1.3)
             .lineTo(TRACK_END - 7, PATH_TOP + GUIDE_CLEAR[1]).close()
             .extrude(GUIDE_TIP_X - GUIDE_WEB_X + 2).val())
    return outside.cut(slot.fuse(flare)).clean()


def sill_receiver(width, board):
    center = width / 2
    outer = cq.Solid.makeBox(706, PATH_Y + 9.5 - board + .85, POCKET_MOUTH - POCKET_BOTTOM,
                             (center - 353, board - .85, POCKET_BOTTOM))

    def rectangle(z, slot_width, front, back):
        front += PATH_Y
        back += PATH_Y
        return (cq.Workplane("XY", origin=(center, (front + back) / 2, z))
                .rect(slot_width, back - front).wire().val())

    # The slot narrows toward the through-bottom outlet. The last 1.4 mm of
    # lift has a wider lead-in, so both tongue corners can find the seat.
    slot = cq.Solid.makeLoft([
        rectangle(POCKET_BOTTOM - 1, 674.4, -5.55, 1.30),
        rectangle(105.2, 675.0, -5.65, 1.30),
        rectangle(115.75, 686.0, -7.90, 1.30),
        rectangle(POCKET_MOUTH + 1, 690.2, -9.05, 2.35),
    ], ruled=True)
    receiver = outer.cut(slot)
    bridges = [cq.Solid.makeBox(10, PATH_Y + 10.3 - board + .85, 3.4,
                                (center + position - 5, board - .85, 99.1))
               for position in (-250, -125, 0, 125, 250)]
    return receiver.fuse(*bridges).clean()
