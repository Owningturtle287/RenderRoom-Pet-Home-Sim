"""Check lift-to-slide catches, keeper engagement and retracted door travel."""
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
    slide_z = track.ORIGINAL_BODY_BOTTOM + latch.RAIL_H
    lock_z = slide_z - latch.DROP
    horizontal = (0, -1, 0)
    tab = latch.thumb()
    bolt = latch.bolt()
    assert all(shape.isValid() and len(shape.Solids()) == 1 for shape in (rail, tab, bolt, front, *cups))
    assert tab.intersect(bolt).Volume() < 1e-5
    left_x = latch.thumb_centers(cad.WIDTH)[0]
    sleeve_end = left_x + (latch.SLEEVE_LENGTH - latch.STROKE) / 2
    assert abs(left_x + bolt.BoundingBox().xmax - sleeve_end - latch.TAIL_OVERHANG) < .001

    def clear(x, drop, side):
        bolt_axis = (side, 0, 0)
        for shape, axis in ((bolt, bolt_axis), (tab, (1, 0, 0))):
            on_rail = cad.placement((x - x_datum, latch.RAIL_H - drop, 0), x=axis)
            at_jamb = cad.placement((x, track.PATH_Y, slide_z - drop), x=axis, normal=horizontal)
            assert rail.intersect(shape.moved(on_rail)).Volume() < 1e-5, (x, drop)
            assert front.intersect(shape.moved(at_jamb)).Volume() < 1e-5, (x, drop)

    # The raised bar slides without a collision. Both mirrored assemblies
    # have room to lower the full bar, including the inboard tail.
    for step in np.linspace(0, latch.STROKE, 15):
        for side, x in zip((1, -1), latch.thumb_centers(cad.WIDTH, step), strict=True):
            clear(x, 0, side)
    for step in (0, latch.STROKE):
        for drop in np.linspace(0, latch.DROP, 5)[1:]:
            for side, x in zip((1, -1), latch.thumb_centers(cad.WIDTH, step), strict=True):
                clear(x, drop, side)
        # The rigid stem overlaps the slot land if pushed horizontally
        # toward the other end while seated in either drop leg.
        x = left_x - step + (1 if step else -1)
        dropped_tab = tab.translate((x - x_datum, latch.RAIL_H - latch.DROP, 0))
        assert rail.intersect(dropped_tab).Volume() > 1.3, step

    installed = [piece.shape for piece in cad.assemble(parts) if piece.part.number == "P30"]
    for bolt_in_pocket in installed:
        assert front.intersect(bolt_in_pocket.translate((0, 0, 5))).Volume() > 60

    # Measure engagement from the rounded nominal jamb at the bolt centerline.
    # The pocket tool preserves this jamb wall immediately above and below.
    radius = cad.DOOR_R
    corner_x = cad.WIDTH / 2 - cad.DOOR_W / 2 + radius
    corner_z = cad.WALL_Z + (cad.WALL_H - cad.DOOR_H) / 2 + radius
    center_jamb = corner_x - np.sqrt(radius ** 2 - (corner_z - lock_z) ** 2)
    tip = installed[0].BoundingBox().xmin
    assert center_jamb - tip > 27
    assert tip - cups[0].BoundingBox().xmin >= 7.49
    bounds = cups[0].BoundingBox()
    skin_front, skin_inner = bounds.ymin, cad.BOARD - bounds.ymax
    assert min(skin_front, skin_inner) > 6.46 and abs(skin_front - skin_inner) < .001
    for y in (skin_front - .04, cad.BOARD - skin_inner + .04):
        assert front.isInside((100, y, lock_z))

    # The retracted bolts and tabs remain within the opening while passing
    # through the panel depth. Away from the jamb, check roof and back travel.
    vertices = np.concatenate([cad.mesh_shape(shape, normalize=False)[0] for shape in (bolt, tab)])
    x, height, depth = vertices.T
    moving_mesh = np.column_stack((x, -depth, height + latch.RAIL_H - latch.DROP + track.TONGUE_LENGTH))
    pose = track.CurtainPose(moving_mesh, hinge_stations())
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
    assert clearance > 1.0, clearance
    print(f"{latch.STROKE:.0f} mm slide, {center_jamb-tip:.2f} mm engagement at centerline, "
          f"{tip-cups[0].BoundingBox().xmin:.2f} mm to blind stop.", flush=True)
    print(f"Both latches clear the guide and jamb. Retracted latch envelope keeps {clearance:.2f} mm "
          "opening clearance through 325 door positions.", flush=True)
    print(f"Pocket skins are balanced at {skin_front:.3f} mm on both faces.", flush=True)
    print(f"Each sleeve clears the {latch.TAIL_OVERHANG:.1f} mm inboard overhang and positively stops the dropped tab at both ends.", flush=True)


if __name__ == "__main__":
    verify()
