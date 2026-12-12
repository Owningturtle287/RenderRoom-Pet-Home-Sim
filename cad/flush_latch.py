"""Recessed paddle, spring latch and safety gate for a mirrored PP42 side door.

Coordinates are relative to the paddle axis in X and centered on the door in Y.
Z = 0 is the door exterior. Negative X points toward the front jamb.
"""
from math import radians, sin

import cadquery as cq

from door_latches import eased, prism


CENTER_X = -151.0
PIVOT_Z = -3.4
ANGLE = 54.0
CAM_RADIUS = 19.0
STROKE = CAM_RADIUS * sin(radians(ANGLE))
SAFETY_TRAVEL = 8.0
TIP_X = -56.6
JAMB_X = -44.3
SPRING_STOP = 35.0
SPRING_LENGTH = 29.0
SPRING_Y, SPRING_Z = -9.0, -8.1
SPRING_GUIDE_X = 15.0
SPRING_GUIDE_RADIUS = .8


def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, (x0, y0, z0))


def along_y(radius, length, x, y, z):
    return cq.Solid.makeCylinder(radius, length, (x, y, z), (0, 1, 0))


def cavity():
    """Blank the grille where the molded cup and front bolt guide sit."""
    return prism(86, 79, 7, -7.1, .5, .2)


def housing():
    bezel = prism(87, 80, 7.5, -7.04, 0, .2)
    backing = prism(66, 70, 4, -27.5, -4.5, 8.5)
    # The deep cup starts inside the airflow opening. The leading lip is
    # shallow enough to sit over the original door rebate.
    well = prism(61, 64, 3, -26, 1, 8.5)
    finger = prism(73, 65, 5, -5.95, 1, 2.5)
    throat = box(-44, -19.8, -13.5, -4.5, -6.25, -1.65)
    transition = box(-26.25, -19.8, -13.5, -4.5, -11.0, -6.2)
    slide_way = box(10.4, 20.55, 16, 35.15, -5.25, 1)
    body = bezel.fuse(backing).cut(well, finger, throat, transition, slide_way).clean()
    # Preserve the narrow shallow tunnel at the leading edge across X <= -26.
    roof = box(-43.1, -24.2, -14.6, -3.5, -1.6, -.3)
    body = body.fuse(roof).clean()

    # Fixed pivot supports extend into the cup from both sides. The pin can
    # be inserted through the upper rim when the door is on the bench.
    ears = [prism(8, 18, 1.4, -8.7, -.35, 0, sign*24.5) for sign in (-1, 1)]
    pivot_bore = along_y(1.95, 82, 0, -41, PIVOT_Z)

    # Slide ledges overhang the gate tongue. The exposed pad stays below Z=0.
    rails = [box(x, x+2.4, 19.5, 36.5, -3.6, -.42) for x in (9.0, 19.2)]
    rail_feet = [box(x, x+2.4, 35.1, 37.5, -8.8, -3.55) for x in (9.0, 19.2)]
    rail_top = box(9.0, 21.6, 35.5, 37, -5.1, -.44)
    spring_seat = box(SPRING_STOP, 39.2, -12.1, -5.9, -12.5, -5.4)
    spring_guide = cq.Solid.makeCylinder(SPRING_GUIDE_RADIUS, SPRING_STOP - SPRING_GUIDE_X + .6,
                                         (SPRING_GUIDE_X, SPRING_Y, SPRING_Z), (1, 0, 0))
    return body.fuse(*ears, *rails, *rail_feet, rail_top, spring_seat, spring_guide).cut(pivot_bore).clean()


def jamb_pocket():
    # A blind socket opens from the existing rebate wall. The exterior
    # skin, at least 1.65 mm thick, hides the closed latch bolt.
    return box(-62.5, -43.15, -13.6, -4.4, -6.25, -1.65)


def paddle():
    face = eased(prism(32.4, 29, 3.5, -3.2, -.45, 13.8), .68)
    # A downset ear is intercepted by the slider before the paddle can lift.
    ear = box(11, 17.5, 13, 19, -6.8, -4.9)
    bridge = box(11, 17.5, 10.5, 14, -6.8, -2.65)
    hinge = along_y(2.6, 28, 0, -14, PIVOT_Z)
    bore = along_y(1.95, 32, 0, -16, PIVOT_Z)
    arm = prism(4.6, 3.2, .85, PIVOT_Z-CAM_RADIUS-.9, PIVOT_Z+.4, 0, -2.6)
    roller = along_y(1.3, 9.1, 0, -10.7, PIVOT_Z-CAM_RADIUS)
    return face.fuse(ear, bridge, hinge, arm, roller).cut(bore).clean()


def bolt():
    # Low at the tip to clear the hidden pocket, with the return spring
    # and vertical cam slot farther inboard.
    outline = [(TIP_X+1.4, -5.68), (-25.8, -5.68), (-20.0, -10.15), (6.0, -10.15),
               (6.0, -6.1), (-19.0, -6.1), (-25.0, -2.1), (TIP_X, -2.1)]
    strip = cq.Workplane('XZ', origin=(0, -5.35, 0)).polyline(outline).close().extrude(7.3).val()
    yoke = box(-3.6, 3.6, -10.25, -6.2, -25.05, -9.5)
    slot = box(-1.65, 1.65, -10.7, -5.9, -24.0, -13.0)
    guide_bore = cq.Solid.makeCylinder(1.06, 13.2, (-7, SPRING_Y, SPRING_Z), (1, 0, 0))
    return strip.fuse(yoke).cut(slot, guide_bore).clean()


def lock_slider():
    pad = eased(prism(7, 6.5, 1.6, -2.85, -.38, 15.3, 23.4), .4)
    carriage = box(10.8, 19.9, 20, 26.9, -4.65, -3.88)
    neck = box(12.3, 18.3, 21.5, 25.4, -4.1, -2.55)
    dog = box(11.8, 17.5, 16.35, 22.3, -4.65, -3.0)
    return pad.fuse(neck, carriage, dog).clean()


def pivot_pin():
    return along_y(1.75, 79, 0, -39.5, PIVOT_Z)


def return_spring():
    # Mesh is anchored at the fixed rear spring seat. Its free length in
    # the closed latch is 29 mm; the rest of the mechanism compresses it.
    path = cq.Wire.makeHelix(SPRING_LENGTH / 8, SPRING_LENGTH, 1.46, lefthand=False)
    spring = (cq.Workplane("XZ", origin=(1.46, 0, 0)).circle(.28)
              .sweep(path, isFrenet=True).val())
    return spring.rotate((0, 0, 0), (0, 1, 0), -90).translate((0, SPRING_Y, SPRING_Z))
