"""Verify the front grille fit, side-door sweep, and dropped-bolt retention."""
from math import cos, radians, sin

import cadquery as cq
import numpy as np

import door_latches as latch
import fittings as fit
import pet_home_42 as cad
import side_access as side
from mesh_tools import manifold


def volume_mesh(vertices, faces):
    mesh = manifold.Mesh64(vertices, faces.astype(np.uint64))
    solid = manifold.Manifold(mesh.merge(.00012))
    assert solid.status() == manifold.Error.NoError
    return solid


def volume(shape):
    return volume_mesh(*cad.mesh_shape(shape, normalize=False, tolerance=.045, angular=.15))


def verify_front(parts):
    front = parts[0].shape
    x, y, z = cad.WIDTH / 2, cad.WALL_H / 2, cad.BOARD / 2
    for dx, dy in ((cad.DOOR_W / 2, 0), (0, cad.DOOR_H / 2)):
        assert not front.isInside((x + dx * .999, y + dy * .999, z))
        assert front.isInside((x + dx * 1.001, y + dy * 1.001, z))
    stations = side.front_fasteners(cad.DOOR_W, cad.DOOR_H, cad.DOOR_R)
    assert len(stations) == 6
    for a, b in stations:
        assert not front.isInside((x+a, y+b, z))
        assert front.isInside((x+a+fit.BOLT_BORE/2+.2, y+b, z))
    assert cad.BOARD - cad.VENT_REBATE_DEPTH + fit.MESH_THICKNESS - fit.BOLT_HEAD_RECESS + fit.NUT_HEIGHT < fit.BOLT_LEN
    for panel, length in zip(parts[:4], [cad.WIDTH, cad.WIDTH, cad.SIDE_D, cad.SIDE_D], strict=True):
        interior = cq.Solid.makeBox(length-70, cad.WALL_H-95, 60, (35, 45, -60.01))
        assert panel.shape.intersect(interior).Volume() < .001, panel.number
    print("Original 34 × 23 in front opening, six through bores, clean inner walls, and full P26/P27 thread reach.")


def verify_swing():
    points, faces = side.door_mesh(cad.VENT_W, cad.VENT_H, cad.VENT_R, "right", cad.mesh_shape)
    blade = latch.bolt().translate((side.BOLT_CENTER, -latch.DROP, 0))
    thumb = latch.thumb().translate((side.BOLT_CENTER, -latch.DROP, 0))
    moving = manifold.Manifold.batch_boolean([volume_mesh(points, faces), volume(blade), volume(thumb)],
                                              manifold.OpType.Add)
    still = manifold.Manifold.batch_boolean([volume(side.keeper()), *(volume(side.wall_knuckle(y + start))
                        for y in side.HINGE_HEIGHTS for start in (-24.5, 11.5))], manifold.OpType.Add)
    for degrees in range(side.HINGE_SWING + 1):
        a = radians(degrees)
        c, s = cos(a), sin(a)
        rotated = moving.transform(((c, 0, s, side.HINGE_X * (1 - c) - side.HINGE_Z * s),
                                    (0, 1, 0, 0),
                                    (-s, 0, c, side.HINGE_Z * (1 - c) + side.HINGE_X * s)))
        assert rotated.bounding_box()[2] > .70, degrees
        collision = rotated ^ still
        assert collision.is_empty() or collision.volume() < .005, (degrees, collision.volume())
    print(f"Checked the mirrored outward swing at each degree from 0° to {side.HINGE_SWING}°.")


def verify_latch():
    housing = latch.guide_at_center(side.BOLT_CENTER).translate((0, -latch.RAIL_H, 0))
    keeper = side.keeper()
    for x, lift in [(0, 0), (0, latch.DROP), *((float(x), latch.DROP) for x in np.linspace(0, latch.STROKE, 9)),
                    (latch.STROKE, 0)]:
        offset = (side.BOLT_CENTER-x, lift-latch.DROP, 0)
        blade = latch.bolt().translate(offset)
        thumb = latch.thumb().translate(offset)
        assert blade.intersect(keeper).Volume() < .01, (x, lift)
        assert thumb.intersect(housing).Volume() < .01, (x, lift)
    locked = latch.thumb().translate((side.BOLT_CENTER-latch.STROKE+3, -latch.DROP, 0))
    assert locked.intersect(housing).Volume() > 3
    reach = side.BOLT_CENTER - latch.STROKE - latch.NOSE_REACH
    assert 18 < side.KEEPER_MOUTH-reach < 30 and reach-side.KEEPER_STOP >= 4
    print(f"Dropped tab blocks retraction. Blade enters keeper {side.KEEPER_MOUTH-reach:.1f} mm and clears the blind end.")


if __name__ == "__main__":
    verify_front(cad.make_parts(hinged=True))
    verify_latch()
    verify_swing()
