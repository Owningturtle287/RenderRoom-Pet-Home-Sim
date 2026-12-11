"""Captive flat tambour bolts and matching rounded jamb pockets, in mm."""
from functools import lru_cache

import cadquery as cq

import door_system as track
from screen_profile import WIDTH as PULL_WIDTH


STROKE = 52.0
THUMB_OFFSET = 310.9  # retracted thumb centers measured from the door midline
RAIL_H = 25.0  # above the bottom of the pull rail
BOLT_LENGTH, BOLT_HEIGHT = 148.0, 12.0
PANEL_THICKNESS = 19.05
POCKET_CENTER = PANEL_THICKNESS / 2
POCKET_DEPTH, POCKET_HEIGHT = 6.10, 14.0
SHIFT = track.PATH_Y - POCKET_CENTER - 13.40
# These depths are positive forward from the curtain's neutral back plane.
BOLT_REAR, BOLT_FACE = 11.0 + SHIFT, 15.8 + SHIFT
GUIDE_FACE = 22.85
RUNNING_GAP = .35
THUMB_REAR, THUMB_FACE = GUIDE_FACE + .27, 25.58
POCKET_STOP = 91.0


def prism(length, height, corner, start, end, x=0, y=0):
    return (cq.Workplane("XY", origin=(x, y, start)).rect(length, height)
            .extrude(end - start).edges("|Z").fillet(corner).val())


def eased(shape, radius):
    return cq.Workplane(obj=shape).edges("not |Z").fillet(radius).val()


def thumb_centers(width, extension=0):
    left = width / 2 - THUMB_OFFSET - extension
    return left, width - left


def thumb_port():
    # The narrower front throat holds the split tab. A rounded rear relief
    # gives the two hooks space to open without running on the sleeve.
    throat = prism(10.25, 7.50, 1.5, BOLT_REAR - .5, BOLT_FACE + .5)
    relief = prism(10.25, 8.65, 1.5, BOLT_REAR - .5, 12.25 + SHIFT)
    return throat.fuse(relief).clean()


@lru_cache(maxsize=1)
def bolt():
    bar = eased(prism(BOLT_LENGTH, BOLT_HEIGHT, 3.1, BOLT_REAR, BOLT_FACE), 1.15)
    return bar.cut(thumb_port()).clean()


def detent(x, height):
    return cq.Solid.makeSphere(1.35, (x, height + 6.05, THUMB_REAR + .90),
                               angleDegrees1=-90, angleDegrees2=90)


@lru_cache(maxsize=2)
def thumb(with_detent=True):
    pad = eased(prism(26, 15.5, 6.8, THUMB_REAR, THUMB_FACE), 1.15)
    collar = prism(10, 7.1, 1.65, 15.45 + SHIFT, THUMB_REAR + .45)
    hooks = []
    for sign in (-1, 1):
        # Viewed from the end, each hook has a lead taper and a retaining shoulder.
        profile = [(sign * h, t + SHIFT) for h, t in
                   [(1.45, 15.75), (3.20, 15.75), (3.20, 12.18),
                    (4.10, 12.18), (4.10, 11.94), (3.20, 11.32), (1.45, 11.32)]]
        hooks.append(cq.Workplane("YZ", origin=(-3.25, 0, 0)).polyline(profile).close().extrude(6.5).val())
    tab = pad.fuse(collar, *hooks).clean()
    return tab.fuse(detent(0, 0)).clean() if with_detent else tab


def guide_at_center(center):
    sleeve_center = center - STROKE / 2
    # Shorten the sleeve at both ends to clear the rounded upper doorway
    # when the pull rail turns. The inset slot still provides full travel.
    sleeve = eased(prism(80, 25, 6, 5.15, GUIDE_FACE, sleeve_center, RAIL_H), .85)
    tunnel = (cq.Workplane("YZ", origin=(sleeve_center - 53, 0, 0))
              .center(RAIL_H, (BOLT_REAR + BOLT_FACE) / 2)
              .rect(BOLT_HEIGHT + 2 * RUNNING_GAP, BOLT_FACE - BOLT_REAR + 2 * RUNNING_GAP)
              .extrude(106).edges("|X").fillet(1.05).val())
    slot = prism(STROKE + 10.24, 7.6, 1.65, BOLT_FACE - .1, GUIDE_FACE + 1, sleeve_center, RAIL_H)
    dimples = [cq.Solid.makeSphere(1.65, (x, RAIL_H + 6.05, GUIDE_FACE + 1.0),
                                   angleDegrees1=-90, angleDegrees2=90)
               for x in (center, center - STROKE)]
    return sleeve.cut(tunnel, slot, *dimples).clean()


def guide_pair():
    left = guide_at_center(PULL_WIDTH / 2 - THUMB_OFFSET)
    return left, left.mirror("YZ", (PULL_WIDTH / 2, 0, 0))


def pocket_pair(width):
    height = track.ORIGINAL_BODY_BOTTOM + RAIL_H
    # Round the cross-section and the blind end. The tool enters through the
    # existing doorway, so the rounded tunnel leaves both panel faces intact.
    cut = (cq.Workplane("YZ", origin=(POCKET_STOP, 0, 0))
           .center(POCKET_CENTER, height)
           .rect(POCKET_DEPTH, POCKET_HEIGHT).extrude(55)
           .edges("|X").fillet(1.45).edges("<X").fillet(.8).val())
    return cut, cut.mirror("YZ", (width / 2, 0, 0))
