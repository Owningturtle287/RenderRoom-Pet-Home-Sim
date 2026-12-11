import { Plane, Vector3 } from 'three';
import { clamp } from './sequence.js';

const axes = {x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1]};
const radians = degrees => degrees * Math.PI / 180;

export function connectSection(ui, applyPlane) {
  const enabled = ui['section-enabled'];
  const axis = ui['section-plane'];
  const slider = ui['section-slide'];
  const field = ui['section-offset'];
  const azimuth = ui['section-azimuth'];
  const tilt = ui['section-tilt'];
  const flip = ui['section-flip'];
  const center = new Vector3();
  const halfSize = new Vector3();
  const normal = new Vector3();
  const plane = new Plane();
  const point = new Vector3();
  let useMillimeters = true;
  let invert = false;
  let offset = 0;

  function update(next = offset) {
    const custom = axis.value === 'custom';
    ui['section-angles'].hidden = !custom;
    if (custom) {
      const heading = radians(clamp(azimuth.valueAsNumber || 0, -180, 180));
      const incline = radians(clamp(tilt.valueAsNumber || 0, -90, 90));
      normal.set(Math.cos(incline) * Math.cos(heading), Math.cos(incline) * Math.sin(heading), Math.sin(incline));
    } else normal.set(...axes[axis.value]);
    const extent = Math.abs(normal.x) * halfSize.x + Math.abs(normal.y) * halfSize.y + Math.abs(normal.z) * halfSize.z;
    const limit = useMillimeters ? Math.round(extent * 10000) / 10 : 100;
    offset = clamp(Number.isFinite(next) ? next : 0, -limit, limit);
    for (const input of [slider, field]) {
      input.min = -limit;
      input.max = limit;
      input.step = useMillimeters ? '.1' : '1';
      input.value = offset;
    }
    flip.setAttribute('aria-pressed', String(invert));
    point.copy(center).addScaledVector(normal, useMillimeters ? offset / 1000 : extent * offset / 100);
    plane.setFromNormalAndCoplanarPoint(normal, point);
    if (invert) plane.negate();
    applyPlane(enabled.checked ? plane : null);
  }

  for (const input of [enabled, axis, azimuth, tilt]) input.addEventListener('change', () => update());
  slider.addEventListener('input', () => update(slider.valueAsNumber));
  field.addEventListener('change', () => update(field.valueAsNumber));
  flip.addEventListener('click', () => { invert = !invert; update(); });
  ui['section-center'].addEventListener('click', () => update(0));
  return (bounds, millimeters) => {
    bounds.getCenter(center);
    bounds.getSize(halfSize).multiplyScalar(.5);
    useMillimeters = millimeters;
    ui['section-unit'].textContent = millimeters ? 'mm' : '%';
    enabled.checked = invert = false;
    axis.value = 'x';
    azimuth.value = tilt.value = '0';
    update(0);
  };
}
