"""Exercise the installed curtain at 2 mm travel intervals through its real path."""
from pathlib import Path

import numpy as np

import door_system as track
import pet_home_42 as cad


def rounded_clearance(x, z):
    center_z = cad.WALL_Z + cad.WALL_H / 2
    corner_x = np.maximum(abs(x - cad.WIDTH / 2) - (cad.DOOR_W / 2 - cad.DOOR_R), 0)
    corner_z = np.maximum(abs(z - center_z) - (cad.DOOR_H / 2 - cad.DOOR_R), 0)
    return cad.DOOR_R - np.hypot(corner_x, corner_z)


def verify(vertices, faces):
    cap_z = cad.ROOF_Z - cad.ROOF_POCKET_DEPTH + cad.FLANGE_T - cad.CUP_H
    rx, ry = cad.ROOF_CENTER
    door_x = (cad.WIDTH - track.DOOR_WIDTH) / 2
    # Restrict extra triangle probes to areas which can enter the lip or the handle envelope.
    edge = vertices[(vertices[:, 0] <= 12.0) | (vertices[:, 0] >= track.DOOR_WIDTH - 12)]
    tip = vertices[vertices[:, 2] <= track.PULL_PIVOT + 10]
    high = vertices[(abs(vertices[:, 0] + door_x - rx) <= cad.CUP_W / 2 + 4)
                    & (vertices[:, 2] > track.PULL_PIVOT)]
    cup_mesh = vertices[faces[np.all(vertices[faces, 2] <= track.PULL_PIVOT + 10, axis=1)]].mean(axis=1)
    samples = np.vstack([edge, tip, high, cup_mesh])
    gap_handle = float('inf')
    gap_front = float('inf')
    gap_channel = float('inf')
    max_y = 0.0

    for travel in np.linspace(0, track.TRAVEL, 308):
        x, y, z = track.pose_vertices(samples, travel).T
        x += door_x
        reaches_cup = (abs(x - rx) <= cad.CUP_W / 2) & (abs(y - ry) <= cad.CUP_D / 2)
        if reaches_cup.any():
            gap_handle = min(gap_handle, cap_z - z[reaches_cup].max())
        in_face = y <= cad.BOARD
        if in_face.any():
            gap_front = min(gap_front, rounded_clearance(x[in_face], z[in_face]).min())
        max_y = max(max_y, y.max())

        captured = ((x < track.GUIDE_TIP_X) | (x > cad.WIDTH - track.GUIDE_TIP_X)) & (z >= track.GUIDE_START + 0.02)
        if captured.any():
            yy, zz = y[captured], z[captured]
            offset = np.where(zz <= track.PATH_KNEE, track.PATH_Y - yy,
                              np.where(yy >= track.PATH_Y + track.RADIUS, zz - track.PATH_TOP,
                                       np.hypot(track.PATH_Y + track.RADIUS - yy, zz - track.PATH_KNEE) - track.RADIUS))
            gap_channel = min(gap_channel, offset.min() - track.GUIDE_CLEAR[0], track.GUIDE_CLEAR[1] - offset.max())

    assert gap_handle >= 5.3, gap_handle
    assert gap_front >= 1.0, gap_front
    assert gap_channel > 1.0, gap_channel
    assert max_y < track.TRACK_END - .7, max_y

    parts = cad.make_parts()
    installed = cad.assemble(parts)
    assembly = {piece.part.number: piece.shape for piece in installed if not piece.part.hardware}
    assert abs(assembly['P09'].BoundingBox().zmin - cap_z) < .001
    # The published guide web clears the adjacent roof, front, rear, and opposite guide.
    for number in ('P01', 'P03', 'P04'):
        for other in ('P02', 'P05', 'P06'):
            assert assembly[number].intersect(assembly[other]).Volume() < .01, (number, other)
    receiver = track.sill_receiver(cad.WIDTH, cad.BOARD)
    for travel in (0, 1, 3, 5, 8, 10, 11.9):
        tongue = track.pose_vertices(vertices[vertices[:, 2] <= 12.01], travel)
        for point in tongue[(tongue[:, 2] <= track.POCKET_MOUTH)][::2]:
            assert not receiver.isInside((point[0] + door_x, point[1], point[2])), point

    shut = track.pose_vertices(vertices)
    opened = track.pose_vertices(vertices, track.TRAVEL)
    opening_top = cad.WALL_Z + (cad.WALL_H + cad.DOOR_H) / 2
    assert shut[:, 2].max() > opening_top
    assert opened[:, 2].min() >= opening_top - .02
    assert shut[:, 2].min() < track.POCKET_MOUTH < shut[:, 2].min() + 12
    print(f"308 travel positions checked. Minimum mesh-to-handle gap {gap_handle:.2f} mm; "
          f"opening lip {gap_front:.2f} mm; guide surface {gap_channel:.2f} mm; "
          f"rear stop clearance {track.TRACK_END - max_y:.2f} mm.")
    print(f"Handle bottom {cap_z:.2f} mm. Open curtain lowest Z {opened[:, 2].min():.2f} mm, opening top {opening_top:.2f} mm.")


if __name__ == '__main__':
    from door_mesh import shape_mesh
    path = Path(__file__).with_name('mesh_cache.npz')
    if path.exists():
        with np.load(path) as stored:
            verify(stored['v'], stored['f'])
    else:
        verify(*shape_mesh())
