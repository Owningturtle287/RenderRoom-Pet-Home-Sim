"""Fixed opening and diamond aperture geometry for the PP42 curtain."""
from math import hypot

import cadquery as cq


OPENING_WIDTH, OPENING_HEIGHT, OPENING_RADIUS = 863.6, 584.2, 71.12
PER_SIDE_CLEARANCE = 0.8
WIDTH = OPENING_WIDTH - 2 * PER_SIDE_CLEARANCE
HEIGHT = OPENING_HEIGHT - 2 * PER_SIDE_CLEARANCE
CORNER = OPENING_RADIUS - PER_SIDE_CLEARANCE
TOP_TRIM = 8.0
SIDE_TRIM = 7.5
RAIL_HEIGHT = 57.0
PITCH_X, PITCH_Y = 24.0, 20.0
WEB = 3.1
HOLE_ROUND = 0.9


def rounded_outline(width, height, radius, x, y, z):
    return (cq.Sketch().rect(width, height).vertices().fillet(radius)
            ._faces.Faces()[0].outerWire().translate((x, y, z)))


def outline(z):
    return rounded_outline(WIDTH, HEIGHT, CORNER, WIDTH / 2, HEIGHT / 2, z)


def holes():
    cell_x, cell_y = PITCH_X / 2, PITCH_Y / 2
    offset = hypot(cell_x, cell_y) * WEB / 2
    rx, ry = cell_x - offset / cell_y, cell_y - offset / cell_x

    def inside(x, y):
        corner_x = max(abs(x - WIDTH / 2) - (WIDTH / 2 - CORNER), 0)
        corner_y = max(abs(y - HEIGHT / 2) - (HEIGHT / 2 - CORNER), 0)
        return (
            RAIL_HEIGHT + 5.0 <= y <= HEIGHT - TOP_TRIM
            and hypot(corner_x, corner_y) <= CORNER - SIDE_TRIM
        )

    # Keep whole diamonds at the rounded ends and mirror the pattern about center.
    field_center = (RAIL_HEIGHT + 5.0 + HEIGHT - TOP_TRIM) / 2
    centers = []
    for row in range(-30, 31):
        y = field_center + row * cell_y
        for column in range(-37, 38):
            x = WIDTH / 2 + (column + 0.5 * (row % 2)) * PITCH_X
            if all(inside(x + dx, y + dy) for dx, dy in ((rx, 0), (0, ry), (-rx, 0), (0, -ry))):
                centers.append((x, y))
    return centers, rx, ry


def grip_outline(width, height, radius, y, z):
    return rounded_outline(width, height, radius, WIDTH / 2, y, z)
