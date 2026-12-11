import { Box3, Sphere, Vector3 } from 'three';

export function mountCurtain(mesh, dimensions) {
  const {y, top, radius, knee, vertical, curveEnd, pivot} = Object.fromEntries(
    Object.entries(dimensions).map(([key, value]) => [key, value / 1000]),
  );
  const geometry = mesh.geometry;
  const position = geometry.getAttribute('position');
  const normal = geometry.getAttribute('normal');
  const points = position.array;
  const directions = normal.array;
  const rest = points.slice();
  const restDirections = directions.slice();
  const box = geometry.boundingBox = new Box3();
  const sphere = geometry.boundingSphere = new Sphere();
  const minX = 0, maxX = geometry.attributes.position.array.reduce((maximum, value, i) =>
    i % 3 === 0 ? Math.max(maximum, value) : maximum, 0);
  const rail = new Vector3();
  let previous = NaN;

  function section(station, target) {
    if (station <= vertical) return target.set(y, knee + station - vertical, 0);
    if (station >= curveEnd) return target.set(y + radius + station - curveEnd, top, Math.PI / 2);
    const angle = (station - vertical) / radius;
    return target.set(y + radius * (1 - Math.cos(angle)), knee + radius * Math.sin(angle), angle);
  }

  return (travel) => {
    if (travel === previous) return;
    previous = travel;
    let minY = Infinity, minZ = Infinity, maxY = -Infinity, maxZ = -Infinity;
    section(travel + pivot, rail);
    const railCos = Math.cos(rail.z), railSin = Math.sin(rail.z);
    for (let i = 0; i < points.length; i += 3) {
      const depth = rest[i + 1], height = rest[i + 2];
      let axisY, axisZ, c, s, tail = 0;
      if (height <= pivot) {
        axisY = rail.x; axisZ = rail.y; c = railCos; s = railSin;
        tail = height - pivot;
      } else {
        const along = height + travel;
        if (along <= vertical) {
          axisY = y; axisZ = knee + along - vertical; c = 1; s = 0;
        } else if (along >= curveEnd) {
          axisY = y + radius + along - curveEnd; axisZ = top; c = 0; s = 1;
        } else {
          const angle = (along - vertical) / radius;
          c = Math.cos(angle); s = Math.sin(angle);
          axisY = y + radius * (1 - c); axisZ = knee + radius * s;
        }
      }
      const yy = axisY + depth * c + tail * s;
      const zz = axisZ - depth * s + tail * c;
      points[i + 1] = yy;
      points[i + 2] = zz;
      directions[i + 1] = restDirections[i + 1] * c + restDirections[i + 2] * s;
      directions[i + 2] = -restDirections[i + 1] * s + restDirections[i + 2] * c;
      minY = Math.min(minY, yy); maxY = Math.max(maxY, yy);
      minZ = Math.min(minZ, zz); maxZ = Math.max(maxZ, zz);
    }
    box.min.set(minX, minY, minZ);
    box.max.set(maxX, maxY, maxZ);
    box.getBoundingSphere(sphere);
    position.needsUpdate = normal.needsUpdate = true;
  };
}
