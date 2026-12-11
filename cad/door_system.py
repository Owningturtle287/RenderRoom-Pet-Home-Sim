"""Shared machining and animation datums, all in millimetres."""
from math import cos, pi, sin

import cadquery as cq
import numpy as np


DOOR_WIDTH = 1016.0
TONGUE_LENGTH = 18.0
DOOR_HEIGHT = 600.6 + TONGUE_LENGTH  # bottom of tongue to top of curtain
ORIGINAL_BODY_BOTTOM = 117.64
PATH_BOTTOM = ORIGINAL_BODY_BOTTOM - TONGUE_LENGTH
PATH_Y = 28.0
PATH_TOP = 701.10
RADIUS = 60.0
PATH_KNEE = PATH_TOP - RADIUS
VERTICAL = PATH_KNEE - PATH_BOTTOM
CURVE_END = VERTICAL + pi * RADIUS / 2
TRACK_END = 686.0
GUIDE_START = 166.0
TRAVEL = CURVE_END + TRACK_END - (PATH_Y + RADIUS) - DOOR_HEIGHT - 1.0
RAIL_HEIGHT = 44.0
FIRST_HINGE = 46.5
PULL_PIVOT = TONGUE_LENGTH + FIRST_HINGE
FLEX_HALF = 2.0
LEDGE_PROJECTION = 25.4
LEDGE_THICKNESS = 12.7
# The 0.15 relief is relative to the carrier's neutral back plane.
LEDGE_FACE = -.15
BACK_LEDGE_PROJECTION = 38.1
BACK_LEDGE_END_GAP = 6.35
BACK_LEDGE_ROOT_THICKNESS = 19.05
POCKET_MOUTH = 117.12
POCKET_BOTTOM = 95.5


def travel_spec(hinges=()):
    return dict(y=PATH_Y, bottom=PATH_BOTTOM, top=PATH_TOP, radius=RADIUS,
                knee=PATH_KNEE, vertical=VERTICAL, curveEnd=CURVE_END, travel=TRAVEL,
                height=DOOR_HEIGHT, pivot=PULL_PIVOT, hinges=list(hinges), flex=FLEX_HALF)


def frames(station):
    angle = np.clip((station - VERTICAL) / RADIUS, 0, pi / 2)
    c, s = np.cos(angle), np.sin(angle)
    y = PATH_Y + RADIUS * (1 - c) + np.maximum(station - CURVE_END, 0)
    z = PATH_KNEE + RADIUS * s + np.minimum(station - VERTICAL, 0)
    return y, z, c, s


class CurtainPose:
    """Rigid section frames blended only over each 4 mm living hinge web."""

    def __init__(self, vertices, hinges):
        self.x, self.depth, height = vertices.T
        hinges = np.asarray(hinges)
        self.centers = np.r_[PULL_PIVOT, (hinges[:-1] + hinges[1:]) / 2, (hinges[-1] + DOOR_HEIGHT) / 2]
        nominal = np.searchsorted(hinges, height)
        self.left = np.where((nominal > 0) & (height < hinges[np.maximum(nominal - 1, 0)] + FLEX_HALF),
                             nominal - 1, nominal)
        self.right = np.minimum(self.left + 1, len(hinges))
        transition = hinges[np.minimum(self.left, len(hinges) - 1)]
        fraction = np.clip((height - transition + FLEX_HALF) / (2 * FLEX_HALF), 0, 1)
        self.blend = fraction * fraction * (3 - 2 * fraction)
        self.left_arm = height - self.centers[self.left]
        self.right_arm = height - self.centers[self.right]

    def at(self, travel=0.0):
        y, z, c, s = frames(self.centers + travel)

        def apply(index, arm):
            return y[index] + self.depth * c[index] + arm * s[index], z[index] - self.depth * s[index] + arm * c[index]

        left_y, left_z = apply(self.left, self.left_arm)
        right_y, right_z = apply(self.right, self.right_arm)
        return np.column_stack((self.x, left_y + (right_y - left_y) * self.blend,
                                left_z + (right_z - left_z) * self.blend))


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
    return guide_band(root, board + LEDGE_PROJECTION - root, LEDGE_FACE - LEDGE_THICKNESS,
                      LEDGE_FACE, GUIDE_START, TRACK_END)


def back_ledge(width, depth, board):
    """Integral rear bearing shelf, in the enclosure coordinate system."""
    inner_face = depth - board
    front = inner_face - BACK_LEDGE_PROJECTION
    end = board + LEDGE_PROJECTION + BACK_LEDGE_END_GAP
    top = PATH_TOP + LEDGE_FACE
    # Match the side bearing plane. Ease the entering edge and taper the
    # underside to a thicker root, which overlaps the rear panel for fusion.
    lead_in = 1.0
    section = [
        (front, top - lead_in),
        (front + lead_in, top),
        (inner_face + 1, top),
        (inner_face + 1, top - BACK_LEDGE_ROOT_THICKNESS),
        (inner_face - 4, top - BACK_LEDGE_ROOT_THICKNESS),
        (inner_face - 14, top - LEDGE_THICKNESS),
        (front + lead_in, top - LEDGE_THICKNESS),
        (front, top - LEDGE_THICKNESS + lead_in),
    ]
    return (cq.Workplane("YZ", origin=(end, 0, 0)).polyline(section).close()
            .extrude(width - 2 * end).val())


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
        rectangle(POCKET_BOTTOM + 3.7, 675.0, -5.65, 1.30),
        rectangle(115.75, 686.0, -7.90, 1.30),
        rectangle(POCKET_MOUTH + 1, 690.2, -8.35, 2.35),
    ], ruled=True)
    receiver = outer.cut(slot)
    bridges = [cq.Solid.makeBox(10, PATH_Y + 10.3 - board + .85, 3.4,
                                (center + position - 5, board - .85, POCKET_BOTTOM - 2.4))
               for position in (-250, -125, 0, 125, 250)]
    return receiver.fuse(*bridges).clean()
