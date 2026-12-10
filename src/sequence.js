export const steps = [
  ['Ready to assemble', 'Use Assemble to play the build, or move the slider to inspect a step.'],
  ['Fit the feet', 'Bolt the six feet to the base. Wide washers sit inside the base; plain washers and locknuts sit in the foot recesses.'],
  ['Mount the floor brackets', 'Fasten the ten aluminum angles to the base with M6 button screws, wide washers, and cap nuts.'],
  ['Join the four walls', 'Bring the front and back panels onto the side-panel tabs. The tabs seat in blind pockets.'],
  ['Lower the walls onto the base', 'After the corner joints cure, lower the wall assembly and bolt the walls to the floor brackets.'],
  ['Build the recessed grip', 'Fasten the oval grip to the cup from below through the two post access bores.'],
  ['Install the handle in the roof', 'Seat the cup, fit the backing ring from below, and install the four countersunk fasteners.'],
  ['Seat the roof', 'Lower the roof onto the wall tabs and clamp the bonded joints through cure.'],
];
export const mix = (a, b, t) => a + (b - a) * t;
export const clamp = (v, min = 0, max = 1) => Math.min(max, Math.max(min, v));
export function smooth(value) {
  const t = clamp(value);
  return t * t * (3 - 2 * t);
}
export const progress = (time, [start, finish]) => smooth((time - start) / (finish - start));
export function sequencePose(part, time) {
  const installed = progress(time, part.window);
  let lift = 0;
  let slide = 0;
  if (part.track === 'wall') lift = .28 * (1 - progress(time, [3, 3.52]));
  if (part.track === 'roof' || part.track === 'cup') lift = .40 * (1 - progress(time, [6, 7]));
  if (part.track === 'cup') slide = .78 * (1 - progress(time, [5.25, 5.65]));
  return { amount: 1 - installed, lift, slide, visible: time >= part.window[0] - .03 };
}
