import { Box3, Sphere } from 'three';

export function curtainFrame({y, top, radius, knee, vertical, curveEnd}, station, target) {
  if (station <= vertical) return Object.assign(target, {y, z: knee + station - vertical, c: 1, s: 0});
  if (station >= curveEnd) {
    return Object.assign(target, {y: y + radius + station - curveEnd, z: top, c: 0, s: 1});
  }
  const angle = (station - vertical) / radius;
  const c = Math.cos(angle), s = Math.sin(angle);
  return Object.assign(target, {y: y + radius * (1 - c), z: knee + radius * s, c, s});
}

export function doorMetres(dimensions) {
  return Object.fromEntries(Object.entries(dimensions).filter(([name]) => name !== 'hinges')
    .map(([name, value]) => [name, value / 1000]));
}

export function mountCurtain(mesh, dimensions) {
  const path = doorMetres(dimensions);
  const {pivot, height, flex} = path;
  const hinges = dimensions.hinges.map(value => value / 1000);
  const centers = [pivot];
  for (let i = 1; i < hinges.length; i++) centers.push((hinges[i - 1] + hinges[i]) / 2);
  centers.push((hinges.at(-1) + height) / 2);

  const geometry = mesh.geometry;
  const position = geometry.getAttribute('position');
  const normal = geometry.getAttribute('normal');
  const points = position.array;
  const directions = normal?.array;
  const rest = points.slice();
  const restDirections = directions?.slice();
  const box = geometry.boundingBox = new Box3();
  const sphere = geometry.boundingSphere = new Sphere();
  const frame = centers.map(() => ({y: 0, z: 0, c: 1, s: 0}));
  const bands = new Uint8Array(position.count);
  const blend = new Float32Array(position.count);
  const leftArm = new Float32Array(position.count);
  const rightArm = new Float32Array(position.count);
  let maxX = 0;
  let previous = NaN;

  for (let vertex = 0, i = 0; i < rest.length; vertex++, i += 3) {
    const z = rest[i + 2];
    let band = hinges.findIndex(plane => z <= plane + flex);
    if (band === -1) band = hinges.length;
    const t = band < hinges.length ? Math.max(0, Math.min(1, (z - hinges[band] + flex) / (2 * flex))) : 0;
    bands[vertex] = band;
    blend[vertex] = t * t * (3 - 2 * t);
    leftArm[vertex] = z - centers[band];
    rightArm[vertex] = z - centers[Math.min(band + 1, hinges.length)];
    maxX = Math.max(maxX, rest[i]);
  }

  return (travel) => {
    if (travel === previous) return;
    previous = travel;
    for (let i = 0; i < centers.length; i++) curtainFrame(path, centers[i] + travel, frame[i]);
    let minY = Infinity, minZ = Infinity, maxY = -Infinity, maxZ = -Infinity;
    for (let vertex = 0, i = 0; i < points.length; vertex++, i += 3) {
      const band = bands[vertex];
      const left = frame[band];
      const depth = rest[i + 1], arm = leftArm[vertex];
      let yy = left.y + depth * left.c + arm * left.s;
      let zz = left.z - depth * left.s + arm * left.c;
      let c = left.c, s = left.s;
      const t = blend[vertex];
      if (t > 0 && band < hinges.length) {
        const right = frame[band + 1];
        const nextArm = rightArm[vertex];
        yy += (right.y + depth * right.c + nextArm * right.s - yy) * t;
        zz += (right.z - depth * right.s + nextArm * right.c - zz) * t;
        c += (right.c - c) * t;
        s += (right.s - s) * t;
      }
      points[i + 1] = yy;
      points[i + 2] = zz;
      if (directions) {
        directions[i + 1] = restDirections[i + 1] * c + restDirections[i + 2] * s;
        directions[i + 2] = -restDirections[i + 1] * s + restDirections[i + 2] * c;
      }
      minY = Math.min(minY, yy); maxY = Math.max(maxY, yy);
      minZ = Math.min(minZ, zz); maxZ = Math.max(maxZ, zz);
    }
    box.min.set(0, minY, minZ);
    box.max.set(maxX, maxY, maxZ);
    box.getBoundingSphere(sphere);
    position.needsUpdate = true;
    if (normal) normal.needsUpdate = true;
  };
}
