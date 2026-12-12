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


def verify_swing(right_wall, left_wall):
    points, faces = side.door_mesh(cad.VENT_W, cad.VENT_H, cad.VENT_R, "right", cad.mesh_shape)
    grille = points[np.abs(points[:, 0]) < 75]
    assert np.isclose(grille[:, 2].max(), 0, atol=.01)
    assert np.isclose(grille[:, 2].min(), -side.DOOR_THICKNESS, atol=.01)
    assert 0 < side.SEAT_DEPTH - side.DOOR_THICKNESS < 1.0
    hinge = points[(points[:, 0] > 197) & (np.abs(points[:, 1]) > 100)]
    assert np.isclose(hinge[:, 2].max(), side.HINGE_Z + side.HINGE_DIAMETER / 2, atol=.04)
    fittings = [volume(part.translate((side.BOLT_CENTER, y - latch.DROP, side.BOLT_Z)))
                for _, y in side.BOLT_STATIONS for part in (latch.bolt(), latch.thumb())]
    moving = manifold.Manifold.batch_boolean([volume_mesh(points, faces), *fittings], manifold.OpType.Add)
    datum = (-cad.SIDE_D / 2, -cad.WALL_H / 2, -cad.BOARD)
    walls = [(hand, side.hand_shape(panel.shape.translate(datum), hand))
             for hand, panel in (("right", right_wall), ("left", left_wall))]
    heads = [side.barrel(2 * side.PIN_HEAD_RADIUS, y + side.PIN_SEAT, side.PIN_HEAD_HEIGHT)
             for y in side.HINGE_HEIGHTS]
    clearance = side.HINGE_Z - side.PIN_HEAD_RADIUS
    assert clearance >= .95
    for head in heads:
        for hand, wall in walls:
            assert head.intersect(wall).Volume() < .001, hand
    head_meshes = [volume(head) for head in heads]
    obstacles = [(hand, manifold.Manifold.batch_boolean([volume(wall), *head_meshes], manifold.OpType.Add))
                 for hand, wall in walls]
    # Check the initial departure more closely while the grille is in the rebate.
    angles = [*np.linspace(0, 5, 21, endpoint=False), *range(5, side.HINGE_SWING + 1)]
    for degrees in angles:
        a = radians(degrees)
        c, s = cos(a), sin(a)
        rotated = moving.transform(((c, 0, s, side.HINGE_X * (1 - c) - side.HINGE_Z * s),
                                    (0, 1, 0, 0),
                                    (-s, 0, c, side.HINGE_Z * (1 - c) + side.HINGE_X * s)))
        for hand, wall in obstacles:
            collision = rotated ^ wall
            assert collision.is_empty() or collision.volume() < .005, (hand, degrees, collision.volume())
    print(f"Grille face flush, hinge projection {hinge[:, 2].max():.2f} mm. "
          f"Each pin head clears the wall by {clearance:.2f} mm. "
          f"Both seated walls checked at {len(angles)} positions through {side.HINGE_SWING}°.")


def verify_latch():
    housing = side.bolt_sleeve()
    keeper = side.keeper()
    assert latch.BOLT_REAR + side.BOLT_Z > .8
    for x, lift in [(0, 0), (0, latch.DROP), *((float(x), latch.DROP) for x in np.linspace(0, latch.STROKE, 9)),
                    (latch.STROKE, 0)]:
        offset = (side.BOLT_CENTER-x, lift-latch.DROP, side.BOLT_Z)
        blade = latch.bolt().translate(offset)
        thumb = latch.thumb().translate(offset)
        assert blade.intersect(keeper).Volume() < .01, (x, lift)
        assert thumb.intersect(housing).Volume() < .01, (x, lift)
    locked = latch.thumb().translate((side.BOLT_CENTER-latch.STROKE+3, -latch.DROP, side.BOLT_Z))
    assert locked.intersect(housing).Volume() > 3
    reach = side.BOLT_CENTER - latch.STROKE - latch.NOSE_REACH
    assert side.KEEPER_MOUTH-reach >= 38 and reach-side.KEEPER_STOP >= 4
    print(f"Dropped tab blocks retraction. Blade enters keeper {side.KEEPER_MOUTH-reach:.1f} mm and clears the blind end.")


if __name__ == "__main__":
    parts = cad.make_parts(hinged=True)
    verify_front(parts)
    verify_latch()
    verify_swing(parts[3], parts[2])
