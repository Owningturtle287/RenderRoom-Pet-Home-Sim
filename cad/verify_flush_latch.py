"""Verify the cam, safety gate, striker and installed side-door swing."""
from math import cos, radians, sin

import numpy as np
import cadquery as cq

import flush_latch as f
import pet_home_42 as cad
import side_access as s
from mesh_tools import manifold
from verify_side_access import volume, volume_mesh, verify_front


def check_mechanism():
    housing, paddle, bolt = f.housing(), f.paddle(), f.bolt()
    safety, pin = f.lock_slider(), f.pivot_pin()
    axis = ((0, 0, f.PIVOT_Z), (0, 1, f.PIVOT_Z))
    for part in (housing, paddle, bolt, safety, pin, f.return_spring()):
        assert part.isValid() and len(part.Solids()) == 1
    for shift in np.linspace(0, f.SAFETY_TRAVEL, 9):
        assert housing.intersect(safety.translate((0, shift, 0))).Volume() < .001
    assert housing.intersect(pin).Volume() < .001 and paddle.intersect(pin).Volume() < .001
    for angle in range(0, int(f.ANGLE) + 1, 2):
        lifted = paddle.rotate(*axis, -angle)
        released = bolt.translate((f.CAM_RADIUS * sin(radians(angle)), 0, 0))
        for a, b in ((lifted, housing), (released, housing), (lifted, released),
                     (lifted, safety.translate((0, f.SAFETY_TRAVEL, 0)))):
            assert a.intersect(b).Volume() < .005, angle
    assert paddle.intersect(safety).Volume() < .001
    assert paddle.rotate(*axis, -4).intersect(safety).Volume() > 7
    overtravel = f.ANGLE + 2
    shifted = bolt.translate((f.CAM_RADIUS * sin(radians(overtravel)), 0, 0))
    assert paddle.rotate(*axis, -overtravel).intersect(shifted).Volume() > .8
    assert f.SPRING_LENGTH - f.STROKE > 8 * .56
    guide = cq.Solid.makeCylinder(f.SPRING_GUIDE_RADIUS, f.SPRING_STOP - f.SPRING_GUIDE_X,
                                  (f.SPRING_GUIDE_X, f.SPRING_Y, f.SPRING_Z), (1, 0, 0))
    assert f.return_spring().translate((f.SPRING_STOP, 0, 0)).intersect(guide).Volume() < .001
    assert f.JAMB_X - f.TIP_X > 12
    assert f.TIP_X + f.STROKE + f.CENTER_X > -cad.VENT_W / 2 - 16.6
    print(f"Paddle cam clears throughout its {f.ANGLE:g}° travel and retracts the bolt {f.STROKE:.2f} mm. "
          f"The engaged safety stops paddle lift. Nominal jamb engagement {f.JAMB_X - f.TIP_X:.1f} mm.")


def check_in_place(parts):
    vertices, faces = s.door_mesh(cad.VENT_W, cad.VENT_H, cad.VENT_R, "right", cad.mesh_shape, flush=True)
    leaf = volume_mesh(vertices, faces)
    datum = (-cad.SIDE_D / 2, -cad.WALL_H / 2, -cad.BOARD)
    walls = [(hand, s.hand_shape(panel.shape.translate(datum), hand))
             for hand, panel in (("right", parts[3]), ("left", parts[2]))]
    origin = (f.CENTER_X, 0, 0)
    axis = ((0, 0, f.PIVOT_Z), (0, 1, f.PIVOT_Z))
    closed_bolt = f.bolt().translate(origin)
    opened_paddle = f.paddle().rotate(*axis, -f.ANGLE).translate(origin)
    opened_bolt = closed_bolt.translate((f.STROKE, 0, 0))
    moving = manifold.Manifold.batch_boolean([leaf, volume(opened_paddle), volume(opened_bolt)], manifold.OpType.Add)
    obstacles = []
    for hand, wall in walls:
        assert wall.intersect(closed_bolt).Volume() < .01, hand
        obstacles.append((hand, volume(wall)))
    angles = [*np.linspace(0, 5, 21, endpoint=False), *range(5, s.HINGE_SWING + 1)]
    for degrees in angles:
        a = radians(degrees)
        c, r = cos(a), sin(a)
        matrix = ((c, 0, r, s.HINGE_X * (1 - c) - s.HINGE_Z * r),
                  (0, 1, 0, 0),
                  (-r, 0, c, s.HINGE_Z * (1 - c) + s.HINGE_X * r))
        rotated = moving.transform(matrix)
        for hand, wall in obstacles:
            hit = rotated ^ wall
            assert hit.is_empty() or hit.volume() < .015, (hand, degrees, hit.volume())
    # If the bolt is still extended, the latch must physically catch the wall.
    # The thin exterior skin catches the bolt during the first fraction
    # of a degree, before the blade could rise above the panel face.
    a = radians(.4)
    c, r = cos(a), sin(a)
    attempted = volume(closed_bolt).transform(((c, 0, r, s.HINGE_X*(1-c)-s.HINGE_Z*r),
        (0, 1, 0, 0), (-r, 0, c, s.HINGE_Z*(1-c)+s.HINGE_X*r)))
    assert all((attempted ^ wall).volume() > 10 for _, wall in obstacles)
    print(f"Flush jambs hold the extended bolt. Both released doors clear at {len(angles)} points through {s.HINGE_SWING}°.")


if __name__ == "__main__":
    check_mechanism()
    parts = cad.make_parts(hinged=True, flush=True)
    verify_front(parts)
    check_in_place(parts)
