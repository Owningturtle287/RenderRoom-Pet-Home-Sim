"""Check the door, sill and integral rear shelf throughout travel."""
from pathlib import Path

import numpy as np

import door_system as track
from door_mesh import (
    REAR_GRIP_LIP, REAR_GRIP_PROJECTION, REAR_GRIP_ROOT_RIM, REAR_GRIP_WIDTH,
    animation_mesh, hinge_stations, rear_pull_grip, shape_mesh,
)
from screen_profile import WIDTH as PULL_WIDTH
import pet_home_42 as cad


def rounded_clearance(x, z):
    center_z = cad.WALL_Z + cad.WALL_H / 2
    corner_x = np.maximum(abs(x - cad.WIDTH / 2) - (cad.DOOR_W / 2 - cad.DOOR_R), 0)
    corner_z = np.maximum(abs(z - center_z) - (cad.DOOR_H / 2 - cad.DOOR_R), 0)
    return cad.DOOR_R - np.hypot(corner_x, corner_z)


def verify_header_bevel():
    center = (cad.WIDTH / 2, cad.WALL_H / 2)
    x, y = center
    header = y + cad.DOOR_H / 2
    depth = cad.DOOR_HEADER_BEVEL
    blank, *_ = cad.profiled_shell_blanks()
    opening = cad.rounded_box(cad.DOOR_W, cad.DOOR_H, cad.DOOR_R, -1, cad.BOARD + 1, center)
    original = blank.cut(opening)
    for face in (cad.BOARD, 0):
        original = cad.round_opening(original, center, cad.DOOR_W, cad.DOOR_H, face, cad.ENTRY_LIP_R)
    relieved = cad.relieve_door_header(original, center)
    removed = original.cut(relieved)
    bounds = removed.BoundingBox()
    assert 20_000 < removed.Volume() < 30_000
    assert bounds.zmax <= depth + .001 and bounds.ymin >= header - cad.DOOR_R - .001
    for z in (.02, 2, 4, 6, 7.9):
        edge = header + depth - z
        assert not relieved.isInside((x, edge - .04, z))
        assert relieved.isInside((x, edge + .04, z))
    print(f"Inside header bevel verified at {depth:g} mm × 45°. The cut ends {cad.BOARD - depth:.2f} mm from the exterior face.")


def verify(vertices, faces):
    hinges = hinge_stations()
    sampled = vertices[faces]
    min_z, max_z = sampled[:, :, 2].min(axis=1), sampled[:, :, 2].max(axis=1)
    for hinge in hinges:
        for cut in (hinge - track.FLEX_HALF, hinge + track.FLEX_HALF):
            assert not np.any((min_z < cut - 1e-7) & (max_z > cut + 1e-7)), cut
    # Each rendered face is tested where curvature matters, including long border
    # faces and the grip. Collect triangle centroids and vertices at these areas.
    door_x = (cad.WIDTH - track.DOOR_WIDTH) / 2
    global_center_x, cup_center_y = cad.ROOF_CENTER
    outer_limit = cad.BOARD + track.LEDGE_PROJECTION
    rear_ledge = track.back_ledge(cad.WIDTH, cad.DEPTH, cad.BOARD)
    rear_bounds = rear_ledge.BoundingBox()
    closed_pose = track.CurtainPose(vertices, hinges)
    shut, opened = closed_pose.at(), closed_pose.at(track.TRAVEL)
    is_edge = (sampled[:, :, 0] + door_x <= outer_limit + .1) | (sampled[:, :, 0] >= track.DOOR_WIDTH + door_x - outer_limit - .1)
    is_cup_span = abs(sampled[:, :, 0] + door_x - global_center_x) <= cad.CUP_W / 2 + 4
    grip = (min_z < track.PULL_PIVOT + 2)
    reaches_rear = (opened[faces, 1] >= rear_bounds.ymin - 1.0).any(axis=1)
    mask = is_edge.any(axis=1) | is_cup_span.any(axis=1) | grip | reaches_rear
    subset = np.unique(faces[mask])
    # Posed samples are also interpolated from the animated triangle surfaces below.
    pose = track.CurtainPose(vertices[subset], hinges)
    by_triangle = np.searchsorted(subset, faces[mask])
    cap_z = cad.ROOF_Z - cad.ROOF_POCKET_DEPTH + cad.FLANGE_T - cad.CUP_H
    handle_gap, face_gap, ledge_gap, shelf_gap, rear_gap = [float('inf')] * 5
    highest_rear = -float('inf')

    for travel in np.linspace(0, track.TRAVEL, 325):
        posed = pose.at(travel)
        surface = posed[by_triangle].mean(axis=1)
        for points in (posed, surface):
            x, y, z = points.T
            x = x + door_x
            near_cup = (abs(x - global_center_x) <= cad.CUP_W / 2) & (abs(y - cup_center_y) <= cad.CUP_D / 2)
            if near_cup.any():
                handle_gap = min(handle_gap, cap_z - z[near_cup].max())
            outside_opening = rounded_clearance(x, z) <= 0
            if outside_opening.any():
                face_gap = min(face_gap, y[outside_opening].min() - cad.BOARD)
            supported = ((x <= outer_limit) | (x >= cad.WIDTH - outer_limit)) & (z >= track.GUIDE_START) & (y <= track.TRACK_END)
            yy, zz = y[supported], z[supported]
            if len(yy):
                radial = np.where(zz <= track.PATH_KNEE, track.PATH_Y - yy,
                                  np.where(yy >= track.PATH_Y + track.RADIUS, zz - track.PATH_TOP,
                                           np.hypot(track.PATH_Y + track.RADIUS - yy, zz - track.PATH_KNEE) - track.RADIUS))
                ledge_gap = min(ledge_gap, radial.min() - track.LEDGE_FACE)
            at_sill = (abs(x - global_center_x) <= 353) & (y >= cad.BOARD) & (y <= track.PATH_Y + 9.5) & (z <= track.POCKET_MOUTH)
            if at_sill.any() and travel > track.TONGUE_LENGTH:
                shelf_gap = min(shelf_gap, z[at_sill].min() - track.POCKET_MOUTH)
            at_rear_ledge = ((x >= rear_bounds.xmin) & (x <= rear_bounds.xmax)
                             & (y >= rear_bounds.ymin) & (y <= rear_bounds.ymax))
            if at_rear_ledge.any():
                rear_gap = min(rear_gap, z[at_rear_ledge].min() - rear_bounds.zmax)
            highest_rear = max(highest_rear, y.max())

    assert handle_gap >= 5.3, handle_gap
    assert face_gap >= 0.6, face_gap
    assert ledge_gap >= 0.03, ledge_gap
    assert shelf_gap >= 0.0, shelf_gap
    assert .10 <= rear_gap <= .20, rear_gap
    assert highest_rear < track.TRACK_END - .5, highest_rear
    rear_overlap = opened[:, 1].max() - rear_bounds.ymin
    assert rear_overlap > 30.0, rear_overlap
    assert shut[:, 1].max() < rear_bounds.ymin
    entry_top = cad.WALL_Z + (cad.WALL_H + cad.DOOR_H) / 2
    # Ignore sub-tolerance vertices introduced by the display mesh simplifier.
    rear_grip = vertices[:, 1] > .1
    assert shut[:, 2].max() >= entry_top and opened[~rear_grip, 2].min() >= entry_top - .02
    assert opened[rear_grip, 1].min() > cad.BOARD + 50
    assert abs(track.PATH_TOP - opened[rear_grip, 2].min() - REAR_GRIP_PROJECTION) < .065
    assert REAR_GRIP_WIDTH - 2 < np.ptp(vertices[rear_grip, 0]) < REAR_GRIP_WIDTH + 2
    cup = rear_pull_grip()
    assert cup.isValid() and len(cup.Solids()) == 1
    for x in (PULL_WIDTH / 2 - 55, PULL_WIDTH / 2, PULL_WIDTH / 2 + 55):
        # Across the wide lip, the upper side admits fingertips and the
        # outward-facing surface gives them a ledge to pull against.
        at_hook = REAR_GRIP_ROOT_RIM + 4
        assert not cup.isInside((x, at_hook, -1.5))
        assert cup.isInside((x, at_hook, -10))
        assert not cup.isInside((x, REAR_GRIP_LIP + 1, -10))
    assert abs((track.PATH_Y - 3.8) - cad.BOARD - 5.15) < .01
    ledge = track.guide_left(cad.BOARD)
    assert ledge.isValid() and len(ledge.Solids()) == 1
    assert abs(ledge.BoundingBox().xmax - cad.BOARD - track.LEDGE_PROJECTION) < .001
    ledge_top = track.PATH_TOP + track.LEDGE_FACE
    end_gap = rear_bounds.xmin - ledge.BoundingBox().xmax
    assert abs(end_gap - track.BACK_LEDGE_END_GAP) < .001
    assert abs(rear_bounds.zmax - ledge_top) < .001
    assert abs(cad.DEPTH - cad.BOARD - rear_bounds.ymin - track.BACK_LEDGE_PROJECTION) < .001
    at_ledge = (cad.BOARD + 24, 290)
    assert ledge.isInside((*at_ledge, ledge_top - track.LEDGE_THICKNESS + .05))
    assert not ledge.isInside((*at_ledge, ledge_top + .02))

    parts = cad.make_parts()
    objects = {piece.part.number: piece.shape for piece in cad.assemble(parts)
               if not piece.part.hardware and piece.part.shape is not None}
    assert abs(objects['P09'].BoundingBox().zmin - cap_z) < .001
    cup_to_ledge = rear_bounds.ymin - objects['P09'].BoundingBox().ymax
    assert cup_to_ledge > 185.0
    back = objects['P02']
    assert len(back.Solids()) == 1 and back.isValid()
    assert back.isInside((cad.WIDTH / 2, rear_bounds.ymin + 2, ledge_top - 2))
    for panel in ('P01', 'P03', 'P04'):
        for other in ('P02', 'P05', 'P06'):
            assert objects[panel].intersect(objects[other]).Volume() < .01, (panel, other)
    receiver = track.sill_receiver(cad.WIDTH, cad.BOARD)
    tongue = track.CurtainPose(vertices[vertices[:, 2] <= track.TONGUE_LENGTH + .01], hinges)
    for travel in np.arange(0, track.TONGUE_LENGTH, .75):
        placed = tongue.at(travel)
        for x, y, z in placed[placed[:, 2] <= track.POCKET_MOUTH][::2]:
            assert not receiver.isInside((x + door_x, y, z)), (x, y, z, travel)
    print(f'325 positions checked. Cup clearance {handle_gap:.2f} mm; moving frame clearance {face_gap:.2f} mm; ledge relief {ledge_gap:.3f} mm.')
    print(f'Integral rear ledge: {end_gap:.2f} mm to the side guides, {cup_to_ledge:.2f} mm to the handle flange, and '
          f'{rear_gap:.2f} mm running clearance. Stowed door overlaps it by {rear_overlap:.2f} mm.')
    # The browser tessellation can omit the lowest point of the tapered
    # fillet by a few microns. Check the seating and the print datum separately.
    assert abs(shut[:, 2].min() - track.PATH_BOTTOM) < .015
    print(f'Tongue engaged {track.POCKET_MOUTH - track.PATH_BOTTOM:.2f} mm. The outlet extends {track.PATH_BOTTOM - track.POCKET_BOTTOM:.2f} mm below the tip.')
    print(f'Open curtain clearance Z {opened[~rear_grip, 2].min():.2f} mm. The {REAR_GRIP_WIDTH:g} × {REAR_GRIP_PROJECTION:g} mm cup pull parks {opened[rear_grip, 1].min() - cad.BOARD:.2f} mm behind the jamb.')


if __name__ == '__main__':
    verify_header_bevel()
    cache = Path(__file__).with_name('mesh_cache.npz')
    if cache.exists():
        with np.load(cache) as saved:
            verify(saved['a'], saved['b'])
    else:
        vertices, faces = shape_mesh()
        assert abs(vertices[:, 2].min()) < .001
        verify(*animation_mesh(vertices, faces))
