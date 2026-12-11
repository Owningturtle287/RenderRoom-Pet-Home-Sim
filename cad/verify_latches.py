"""Check the snap tabs, keeper engagement and full retracted door travel."""
import numpy as np

import door_latches as latch
from door_mesh import hinge_stations, pull_rail_cad
import door_system as track
import pet_home_42 as cad
from screen_profile import WIDTH as pull_width


def verify():
    parts = cad.make_parts()
    front = next(part for part in parts if part.number == "P01").shape.moved(cad.shell_frames()[0])
    cups = latch.pocket_pair(cad.WIDTH)
    rail = pull_rail_cad()
    x_datum = (cad.WIDTH - pull_width) / 2
    lock_z = track.ORIGINAL_BODY_BOTTOM + latch.RAIL_H
    horizontal = (0, -1, 0)
    rigid_tab = latch.thumb(False)
    soft_tab = latch.thumb()
    bolt = latch.bolt()
    assert all(shape.isValid() and len(shape.Solids()) == 1 for shape in (rail, rigid_tab, soft_tab, bolt, front, *cups))
    assert rigid_tab.intersect(bolt).Volume() < 1e-5
    assert soft_tab.Volume() > rigid_tab.Volume()

    closed_bolts = []
    for step in np.linspace(0, latch.STROKE, 14):
        for x in latch.thumb_centers(cad.WIDTH, step):
            on_rail = cad.placement((x - x_datum, latch.RAIL_H, 0))
            closed = cad.placement((x, track.PATH_Y, lock_z), normal=horizontal)
            for shape in (bolt, rigid_tab):
                assert rail.intersect(shape.moved(on_rail)).Volume() < 1e-5, (x, step)
                assert front.intersect(shape.moved(closed)).Volume() < 1e-5, (x, step)
            if step in (0, latch.STROKE):
                assert rail.intersect(soft_tab.moved(on_rail)).Volume() < 1e-5, (x, step)
            if step == latch.STROKE:
                closed_bolts.append(bolt.moved(closed))
    for bolt_in_pocket in closed_bolts:
        assert front.intersect(bolt_in_pocket.translate((0, 0, 4))).Volume() > 130

    # Measure engagement from the rounded nominal jamb at the bolt centerline.
    # The pocket tool preserves this jamb wall immediately above and below.
    radius = cad.DOOR_R
    corner_x = cad.WIDTH / 2 - cad.DOOR_W / 2 + radius
    corner_z = cad.WALL_Z + (cad.WALL_H - cad.DOOR_H) / 2 + radius
    center_jamb = corner_x - np.sqrt(radius ** 2 - (corner_z - lock_z) ** 2)
    tip = closed_bolts[0].BoundingBox().xmin
    assert center_jamb - tip > 18
    assert tip - cups[0].BoundingBox().xmin >= 5.49
    bounds = cups[0].BoundingBox()
    skin_front, skin_inner = bounds.ymin, cad.BOARD - bounds.ymax
    assert min(skin_front, skin_inner) > 6.46 and abs(skin_front - skin_inner) < .001
    for y in (skin_front - .04, cad.BOARD - skin_inner + .04):
        assert front.isInside((100, y, lock_z))

    # The retracted bolts and tabs remain within the opening while passing
    # through the panel depth. Away from the jamb, check roof and back travel.
    vertices = np.concatenate([cad.mesh_shape(shape, normalize=False)[0] for shape in (bolt, soft_tab)])
    x, height, depth = vertices.T
    moving_mesh = np.column_stack((x, -depth, height + latch.RAIL_H + track.TONGUE_LENGTH))
    pose = track.CurtainPose(moving_mesh, hinge_stations())
    left_x = latch.thumb_centers(cad.WIDTH)[0]
    clearance = float("inf")
    center_z = cad.WALL_Z + cad.WALL_H / 2
    for travel in np.linspace(0, track.TRAVEL, 325):
        x, y, z = pose.at(travel).T
        through_panel = y < cad.BOARD + .001
        dx = np.maximum(abs(x[through_panel] + left_x - cad.WIDTH / 2) - (cad.DOOR_W / 2 - radius), 0)
        dz = np.maximum(abs(z[through_panel] - center_z) - (cad.DOOR_H / 2 - radius), 0)
        if len(dx):
            clearance = min(clearance, (radius - np.hypot(dx, dz)).min())
        assert z.max() < cad.ROOF_Z - cad.BOARD - 30
        assert y.max() < track.TRACK_END - 4
    assert clearance > .5, clearance
    print(f"{latch.STROKE:.0f} mm slide, {center_jamb-tip:.2f} mm engagement at centerline, "
          f"{tip-cups[0].BoundingBox().xmin:.2f} mm to blind stop.", flush=True)
    print(f"Both latches clear the guide and jamb. Retracted latch envelope keeps {clearance:.2f} mm "
          "opening clearance through 325 door positions.", flush=True)
    print(f"Pocket skins are balanced at {skin_front:.3f} mm on both faces.", flush=True)


if __name__ == "__main__":
    verify()
