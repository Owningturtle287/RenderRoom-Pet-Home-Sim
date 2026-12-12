export const steps = [
  ['Dry-fit before bonding', 'Check the wall diagonals, 14 base locators, and ten L-tab hole pairs. The animation shows the assembly order.'],
  ['Fit the latches and load the door', 'Seat the front on the side panels. Fit the latches, retract both bolts and feed the door along the side guides into the sill. Fit the back panel last and check that the open door travels over its support ledge.', 'Remove the back, door and wall panels'],
  ['Attach the six feet', 'Fit the feet from below. Install the M6 screws and wide washers from above, then the plain washers and locknuts underneath.', 'Remove the six feet'],
  ['Seat the shell on the base', 'Apply the specified adhesive to the 14 bottom locators and their concealed shoulders. Lower the cured wall assembly vertically into the base sockets.', 'Lift the shell off the base'],
  ['Fasten the ten L-tabs', 'Seat the M5 countersunk screws from inside. Fit the wide washers and locknuts underneath, snug evenly, and let the bonded floor joint cure.', 'Remove the ten L-tab fasteners'],
  ['Assemble the handle grip', 'Lower the oval grip into the cup onto its two posts. Drive both M5 screws from below through the cup access bores.', 'Remove the carrying grip from the cup'],
  ['Mount the handle in the roof', 'Lower the cup into the recessed opening. Hold the backing ring underneath and fasten the four aligned corner holes.', 'Remove the handle cup and backing ring'],
  ['Fit the ten roof inserts', 'Slide each cross dowel in from the interior. Align its centered thread with the vertical screw bore and verify it stays captive.', 'Remove the ten roof inserts'],
  ['Fit the two side grilles', 'Seat each rigid grille in its outside rebate. Insert four plastic bolts from outside and finger-tighten the four nuts from inside.', 'Remove the side grilles'],
  ['Lower the roof onto its locators', 'Lower the roof straight down onto the 16 locating tabs. Guide the continuous skirt into the matching upper wall rebates. Keep the joint dry.', 'Lift the roof off its locators'],
  ['Fasten the roof', 'Seat the washers and ten M5 screws at the lower L-tab stations. Tighten evenly until the washers seat.', 'Remove the roof screws and washers'],
  ['Press in the screw covers', 'Face each sloped roof cover toward the nearest edge and press it into the recess. Press the four small plugs into the carrying-handle screw drives.', 'Remove the screw covers'],
];
export const finalStep = steps.length - 1;
export const hingedSteps = steps.map((step, index) => {
  if (index === 1) return [
    'Fit the four wall panels', 'Join the two side frames to the front and back panels. Check the corner locators and diagonals.',
    'Separate the four wall panels',
  ];
  if (index === 8) return [
    'Fit the front grille and side doors',
    'Seat the fixed grille with six matched bolts and inside nuts. Align both rear hinges on each side and insert their pins from above. Fit both sliding blades and thumb tabs on each door.',
    'Remove the front grille and side doors',
  ];
  return step;
});
export const flushSteps = hingedSteps.map((step, index) => index === 8 ? [
  'Fit the front grille and flush latches',
  'Seat the fixed grille with six bolts and inside nuts. Align the rear hinges and insert the pins. Seat the bolt and return spring, connect the paddle with its pivot pin, and fit the safety slider.',
  'Remove the front grille, latch hardware, and side doors',
] : step);
export const mix = (a, b, t) => a + (b - a) * t;
export const clamp = (v, min = 0, max = 1) => Math.min(max, Math.max(min, v));

export function smooth(value) {
  const t = clamp(value);
  return t * t * (3 - 2 * t);
}

export function latchTravel(start, startLift, target, progress) {
  if (Math.abs(start - target) < 1e-6) {
    return { position: target, lift: startLift * (1 - smooth(progress)) };
  }
  return {
    position: mix(start, target, smooth((progress - .24) / .52)),
    lift: progress < .24 ? mix(startLift, 1, smooth(progress / .24)) : 1 - smooth((progress - .76) / .24),
  };
}

export const progress = (time, [start, finish]) => smooth((time - start) / (finish - start));

export function sequencePose(part, time) {
  const installed = progress(time, part.window);
  let lift = 0;
  let slide = 0;
  if (part.track === 'wall') lift = .30 * (1 - progress(time, [2.10, 3]));
  if (part.track === 'roof' || part.track === 'cup') lift = .43 * (1 - progress(time, [8.10, 9]));
  if (part.track === 'cup') {
    // Lift the completed handle off the bench, center it over the opening, and
    // lower it. The grip and its screws follow the cup until the roof is installed.
    slide = .82 * (1 - progress(time, [5.25, 5.51]));
    lift += .14 * progress(time, [5.07, 5.24]) * (1 - progress(time, [5.52, 5.67]));
  }
  const start = part.window[0];
  const parking = part.door || start === 0 ? 0 : 1 - progress(time, [part.key === 'P02' ? .81 : start - .3, start]);
  return { amount: 1 - installed, lift, slide, parking };
}
