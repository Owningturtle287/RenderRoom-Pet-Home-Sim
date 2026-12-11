"""Check the continuous roof skirt and its matching four wall rebates."""
from itertools import combinations
from math import sqrt

import pet_home_42 as cad


def verify():
    seat = cad.ROOF_Z - cad.BOARD
    relief_height = cad.ROOF_Z - cad.SHELL_R - cad.ROOF_LAP_VERTICAL_CLEARANCE
    shoulder = cad.PROFILE_LAP_WIDTH + cad.PROFILE_LAP_RADIAL_CLEARANCE
    outer_end = cad.SHELL_R + cad.SEAM
    side_end = cad.BOARD + cad.SEAM

    solid_parts = {piece.part.number: piece.shape for piece in cad.assemble(cad.make_parts())
                   if piece.part.number in {'P01', 'P02', 'P03', 'P04', 'P05', 'P06'}}
    for first, second in combinations(solid_parts, 2):
        assert solid_parts[first].intersect(solid_parts[second]).Volume() < .0001, (first, second)

    width, depth = cad.WIDTH, cad.DEPTH
    top = solid_parts['P05']
    crown = cad.SHELL_R

    stations = cad.WIDE_TENON_STATIONS
    assert len(stations) == 4 and len(cad.roof_mortise_frames()) == 16
    interval = (stations[-1] - stations[0]) / 3
    assert abs(stations[0] + stations[-1] - width) < .001
    assert all(abs(right - left - interval) < .001 for left, right in zip(stations, stations[1:]))
    for name, y in [('P01', cad.BOARD / 2), ('P02', depth - cad.BOARD / 2)]:
        wall = solid_parts[name]
        tab_section = cad.cq.Solid.makeBox(width, cad.BOARD, .2, (0, y - cad.BOARD / 2, seat + 1))
        assert len(wall.intersect(tab_section).Solids()) == 4
        for x in stations:
            assert wall.isInside((x, y, seat + cad.TENON_PROJECTION - .05))
            assert not top.isInside((x, y, seat + cad.TENON_PROJECTION + .05))
            assert top.isInside((x + cad.MORTISE_LENGTH / 2 + .05, y, seat + 1))
        assert all(abs(x - screw) > (cad.MORTISE_LENGTH + cad.ROOF_CB_D) / 2
                   for x in stations for screw in cad.ROOF_WIDE_SCREWS)
    for x, y in cad.roof_screw_centers():
        assert not top.isInside((x, y, seat + cad.BOARD / 2))

    def profile(y, inset):
        return crown - sqrt((crown - inset)**2 - max(crown - y, 0)**2)

    for far_x in (False, True):
        for far_y in (False, True):
            # Sample through the former notch at the front/side handoff.
            for y in (17, 18.9, 19.0, 19.05, 19.1, 20, 22, 24, 25.4, 28, 35.0):
                for h in (1, 3, 5.5):
                    skirt = profile(y, cad.PROFILE_LAP_WIDTH)
                    z = cad.ROOF_Z - crown + h
                    yy = depth - y if far_y else y
                    outside, inside = skirt - .03, skirt + .03
                    assert top.isInside((width - outside if far_x else outside, yy, z))
                    assert not top.isInside((width - inside if far_x else inside, yy, z))
    for name, far_x in [('P03', False), ('P04', True)]:
        wall = solid_parts[name]

        def sample(x, y, z, far_y):
            return wall.isInside((width - x if far_x else x, depth - y if far_y else y, z))

        for far_y in (False, True):
            # The upright lap stays square below the common rounded roof rebate.
            for y in (side_end + .035, 20.2, 22.5, 24.8, outer_end - .035):
                for z in (cad.WALL_Z + 75, relief_height - .05):
                    assert sample(shoulder + .035, y, z, far_y), (name, y, z)
                    assert not sample(shoulder - .035, y, z, far_y), (name, y, z)
                rounded = profile(y, shoulder)
                for z in (relief_height + .05, seat - .05):
                    assert sample(rounded + .035, y, z, far_y), (name, y, z)
                    assert not sample(rounded - .035, y, z, far_y), (name, y, z)
            for z in (cad.WALL_Z + 75, relief_height - .05):
                assert sample(shoulder - .035, outer_end + .035, z, far_y)
                assert not sample(shoulder - .035, outer_end - .035, z, far_y)
            for y in (outer_end + .1, 32, 43):
                assert sample(shoulder - .035, y, relief_height - .035, far_y)
                assert not sample(shoulder - .035, y, relief_height + .035, far_y)
                assert sample(shoulder + .035, y, seat - .035, far_y)
        for distance in (1, 3, 7):
            assert top.translate((0, 0, distance)).intersect(wall).Volume() < .0001

    for name, direction in [('P01', -1), ('P02', 1)]:
        for distance in (.2, 2.5, 6.5, 10):
            moved = solid_parts[name].translate((0, direction * distance, 0))
            for flank in ('P03', 'P04'):
                assert moved.intersect(solid_parts[flank]).Volume() < .0001, (name, flank, distance)

    radius = cad.SHELL_R
    for rise in (.6, 4, 6.2, 8, 14):
        z = cad.ROOF_Z - radius + rise
        for y in (19.6, 21.5, 24.5, 28.0):
            x = radius - sqrt(radius**2 - rise**2 - max(radius - y, 0)**2)
            for reflected_y in (y, depth - y):
                assert top.isInside((x + .045, reflected_y, z))
                assert top.isInside((width - x - .045, reflected_y, z))
                assert not top.isInside((x - .045, reflected_y, z))
                assert not top.isInside((width - x + .045, reflected_y, z))
    print('Continuous roof skirt and matched upper rebates verified at four corners. Upright laps, front and rear withdrawal, and roof lift pass.')
    print('Four equally spaced front and back roof locators and their mating pockets verified. All ten roof screw bores clear.')


if __name__ == '__main__':
    verify()
