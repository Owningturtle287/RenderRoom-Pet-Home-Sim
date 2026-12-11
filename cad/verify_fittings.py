"""Check seated covers, grille clearances, and the custom mating hardware."""

import numpy as np

import fittings as fit
import pet_home_42 as cad


def by_number(instances, number):
    return [item for item in instances if item.part.number == number]


def verify():
    parts = cad.make_parts()
    instances = cad.assemble(parts)
    top = by_number(instances, 'P05')[0].shape
    cup = by_number(instances, 'P09')[0].shape
    for key, screw, host, quantity in [('P28', 'P13', top, 10), ('P29', 'P22', cup, 4)]:
        covers = by_number(instances, key)
        assert len(covers) == quantity
        for cap, fastener in zip(covers, by_number(instances, screw), strict=True):
            assert cap.shape.intersect(host).Volume() < .0001, cap.name
            assert cap.shape.intersect(fastener.shape).Volume() < .0001, cap.name
    cup_cap = by_number(instances, 'P29')[0]
    assert cup_cap.part.shape.moved(cup_cap.location).intersect(by_number(instances, 'P22')[0].shape).Volume() > .001
    roof_cap = by_number(instances, 'P28')[0]
    assert roof_cap.part.shape.moved(roof_cap.location).intersect(top).Volume() > .01

    build_seat = cad.BOARD - cad.VENT_REBATE_DEPTH
    center = (cad.SIDE_D / 2, cad.WALL_H / 2)
    outside = 2 * (fit.VENT_LEDGE - fit.INSERT_CLEARANCE)
    envelope = cad.rounded_box(cad.VENT_W + outside, cad.VENT_H + outside, cad.VENT_R + outside / 2,
                               build_seat + .001, build_seat + fit.MESH_THICKNESS, center)
    for key in ('P03', 'P04'):
        flank = next(part.shape for part in parts if part.number == key)
        assert flank.intersect(envelope).Volume() < .005, key
        for x, y in fit.vent_corners(cad.VENT_W, cad.VENT_H, cad.VENT_R, center):
            pass_through = cad.cylinder(x, y, -.1, fit.THREAD_MAJOR + .01, cad.BOARD + 1)
            head = cad.cylinder(x, y, build_seat + fit.MESH_THICKNESS - fit.BOLT_HEAD_RECESS, 11.4, 2.43)
            assert flank.intersect(pass_through).Volume() < .0001, (key, x, y)
            assert flank.intersect(head).Volume() < .0001, (key, x, y)
            assert flank.isInside((x + 3.9, y, .05)), (key, x, y)

    assert len(by_number(instances, 'P25')) == 2
    assert len(by_number(instances, 'P26')) == len(by_number(instances, 'P27')) == 8
    stack = build_seat + fit.MESH_THICKNESS - fit.BOLT_HEAD_RECESS
    dd, tt = np.meshgrid(np.linspace(0, fit.NUT_HEIGHT, 140), np.linspace(0, 2*np.pi, 1000, endpoint=False))
    radial_gap = fit.inner_radius(dd, tt, stack) - fit.thread_radius(dd + stack, tt)
    assert radial_gap.min() >= fit.THREAD_RADIAL_CLEARANCE - .0001
    stickout = fit.BOLT_LEN - stack - fit.NUT_HEIGHT
    assert abs(cad.BOARD - (stack + 2.43) - .07) < .001
    assert abs(stickout - 2.35) < .001
    print(f'14 fitted screw covers clear each screw and host. Both printed cap beads engage in the free state.')
    print(f'Two grilles seat {cad.VENT_REBATE_DEPTH - fit.MESH_THICKNESS:.2f} mm below the outside face.')
    print(f'Each grille has four matched bolt bores and inside nuts, with {radial_gap.min():.2f} mm minimum radial thread clearance and {stickout:.2f} mm tip projection.')


if __name__ == '__main__':
    verify()
