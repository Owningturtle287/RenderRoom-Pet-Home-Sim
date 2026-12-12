import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { mix, sequencePose, smooth } from './sequence.js';
import { curtainFrame, doorMetres, mountCurtain } from './door.js';

const vector = (values) => new T.Vector3(...values);
const zUp = new T.Vector3(0, 0, 1);
const xAxis = new T.Vector3(1, 0, 0);
const views = {
  orbit: [1.35, -2.35, 1.38],
  front: [0, -1, .015],
  rear: [0, 1, .015],
  left: [-1, 0, .015],
  right: [1, 0, .015],
  top: [0, -.001, 1],
  bottom: [0, -.001, -1],
};

export async function loadBuiltIn(modelFolder) {
  const assets = new URL('models/', new URL(import.meta.env.BASE_URL, document.baseURI));
  const folder = new URL(`${modelFolder}/`, assets);
  const response = await fetch(new URL('assembly.json', folder));
  if (!response.ok) throw new Error('The selected model geometry is unavailable.');
  const manifest = await response.json();
  const loader = new GLTFLoader();
  const meshes = new Map();
  const assetsByPart = new Map(manifest.parts.map(part => [part.asset || part.key, part]));
  const sharedParts = new Set(manifest.sharedParts);
  await Promise.all([...assetsByPart].map(async ([asset, part]) => {
    const shared = manifest.assetFolders?.[asset] || (sharedParts.has(asset) ? 'r20' : null);
    const meshFolder = shared ? new URL(`${shared}/`, assets) : folder;
    const { scene } = await loader.loadAsync(new URL(`${asset}.glb`, meshFolder).href);
    scene.rotation.x = Math.PI / 2;
    scene.scale.setScalar(.001);
    scene.updateMatrixWorld(true);
    const primitives = [];
    let material;
    scene.traverse((node) => {
      if (!node.isMesh) return;
      material ??= node.material;
      const source = node.geometry;
      const geometry = new T.BufferGeometry();
      geometry.setAttribute('position', source.getAttribute('position').clone());
      if (source.hasAttribute('normal')) geometry.setAttribute('normal', source.getAttribute('normal').clone());
      if (source.index) geometry.setIndex(source.index.clone());
      else geometry.setIndex(Array.from({ length: geometry.getAttribute('position').count }, (_, index) => index));
      if (!geometry.hasAttribute('normal')) geometry.computeVertexNormals();
      geometry.applyMatrix4(node.matrixWorld);
      primitives.push(geometry);
    });
    const merged = mergeGeometries(primitives);
    if (!merged || !material) throw new Error(`Missing mesh geometry for ${asset}.`);
    material.roughness = part.hardware ? .30 : .52;
    material.metalness = part.hardware ? .28 : 0;
    meshes.set(asset, new T.Mesh(merged, material));
  }));
  const parts = manifest.parts.map((part) => ({
    ...part, p: vector(part.p).multiplyScalar(.001), spread: vector(part.spread).multiplyScalar(.001),
    approach: vector(part.approach).multiplyScalar(.001),
    visual: meshes.get(part.asset || part.key).clone(true),
  }));
  const hinges = manifest.hinges && {
    ...manifest.hinges, pivots: manifest.hinges.pivots.map(pivot => vector(pivot).multiplyScalar(.001)),
  };
  return { parts, door: manifest.door, hinges, size: manifest.size,
    revision: manifest.revision, title: manifest.title || 'Pet home', builtIn: true };
}

function makeFloor() {
  const textureCanvas = document.createElement('canvas');
  textureCanvas.width = textureCanvas.height = 128;
  const ctx = textureCanvas.getContext('2d');
  const shadow = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
  shadow.addColorStop(0, 'rgba(51,68,55,.32)');
  shadow.addColorStop(.5, 'rgba(51,68,55,.22)');
  shadow.addColorStop(1, 'rgba(51,68,55,0)');
  ctx.fillStyle = shadow;
  ctx.fillRect(0, 0, 128, 128);
  const map = new T.CanvasTexture(textureCanvas);
  map.colorSpace = T.SRGBColorSpace;
  const plane = new T.Mesh(new T.PlaneGeometry(1.63, 1.24), new T.MeshBasicMaterial({
    map, transparent: true, depthWrite: false,
  }));
  plane.position.set(.5334, .3556, -.002);
  return plane;
}

export function createScene(host, labels, onPick) {
  const scene = new T.Scene();
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
  renderer.localClippingEnabled = true;
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = T.SRGBColorSpace;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.domElement.setAttribute('aria-label', '3D model. Use the camera and parts controls for keyboard navigation.');
  host.append(renderer.domElement);

  const camera = new T.PerspectiveCamera(39, 1, .008, 150);
  camera.up.copy(zUp);
  camera.position.set(2.2, -2.05, 1.66);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = .095;
  controls.minDistance = .018;
  controls.maxDistance = 16;
  controls.target.set(.5334, .3556, .40);
  const hemisphere = new T.HemisphereLight(0xfafff7, 0x889d88, 2.34);
  hemisphere.position.z = 2;
  scene.add(hemisphere);
  for (const [color, intensity, position] of [[0xffefda, 2.42, [-3,-4,5]], [0xe1f1ff, 1.12, [4,2,3]]]) {
    const light = new T.DirectionalLight(color, intensity);
    light.position.set(...position);
    scene.add(light);
  }
  const floor = makeFloor();
  scene.add(floor);

  const grid = new T.GridHelper(5, 40, 0xa7b9aa, 0xb4c3b7);
  grid.rotation.x = Math.PI / 2;
  grid.material.transparent = true;
  grid.material.opacity = .22;
  grid.material.depthWrite = false;
  grid.position.set(.5, .375, -.006);
  scene.add(grid);
  const root = new T.Group();
  const guides = new T.Group();
  scene.add(root, guides);

  const ray = new T.Raycaster();
  const point = new T.Vector2();
  let tap = null;
  const moved = (event) => Math.hypot(tap.x - event.clientX, tap.y - event.clientY) > 7;
  renderer.domElement.addEventListener('pointerdown', (event) => {
    tap = event.isPrimary && event.button === 0 ? { id: event.pointerId, x: event.clientX, y: event.clientY } : null;
  });
  renderer.domElement.addEventListener('pointermove', (event) => {
    if (tap?.id === event.pointerId && moved(event)) tap = null;
  });
  renderer.domElement.addEventListener('pointercancel', () => { tap = null; });
  renderer.domElement.addEventListener('pointerup', (event) => {
    if (tap?.id !== event.pointerId) return;
    const dragged = moved(event);
    tap = null;
    if (dragged) return;
    const rect = renderer.domElement.getBoundingClientRect();
    point.set(2 * (event.clientX - rect.left) / rect.width - 1, 1 - 2 * (event.clientY - rect.top) / rect.height);
    ray.setFromCamera(point, camera);
    const seen = ray.intersectObjects(entries.filter((entry) => entry.node.visible).map((entry) => entry.node));
    const picked = seen.find(hit => !sectionActive || cutPlane.distanceToPoint(hit.point) >= -1e-5);
    let node = picked?.object;
    while (node && !node.userData.partId) node = node.parent;
    onPick(node?.userData.partId ?? '');
  });

  let entries = [];
  const markerGroups = new Map();
  let activeCamera = 'orbit';
  let move = null;
  let lastGuideKey = '';
  let state = {};
  let renderCallback = () => {};
  const isReduced = matchMedia('(prefers-reduced-motion: reduce)');
  const poseTarget = new T.Vector3();
  const previousPosition = new T.Vector3();
  const projected = new T.Vector3();
  const turn = new T.Quaternion();
  const restingBounds = new T.Box3();
  const parkedBounds = new T.Box3();
  const cutPlane = new T.Plane();
  const clippingPlanes = [cutPlane];
  let sectionActive = false;
  let doorPath;
  let doorPart;
  let hinges;
  let doorDistance = 0;
  let previousDoorDistance = 0;
  let viewportWidth = 1, viewportHeight = 1;
  const pullFrame = {};
  const outlineMaterial = new T.LineBasicMaterial({color: 0x253830, transparent: true, opacity: .55});
  const outlineGeometries = new Map();
  let edgesVisible = false;

  new ResizeObserver(() => {
    const w = Math.max(1, host.clientWidth), h = Math.max(1, host.clientHeight);
    viewportWidth = w;
    viewportHeight = h;
    renderer.setPixelRatio(Math.min(devicePixelRatio, w < 620 ? 1.4 : 1.8));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }).observe(host);

  controls.addEventListener('start', () => { move = null; });

  function parkPosition(part, axis) {
    const parked = part.p.clone().add(part.spread);
    if (part.key === 'P02') parked.y += .42;
    if (part.key === 'P25' || part.key === 'P26') parked.addScaledVector(axis, .28);
    if (part.key === 'P27') parked.z += .15;
    if (part.key === 'P28' || part.key === 'P29') {
      parked.y += .065;
      parked.z += .17;
    }
    return parked;
  }

  function targetPosition(entry, pose, sequence, target) {
    const {part, parked} = entry;
    target.copy(part.p).addScaledVector(sequence ? part.approach : part.spread, pose.amount);
    if (pose.parking) target.lerp(parked, pose.parking);
    target.z += pose.lift;
    target.x += pose.slide;
    return target;
  }

  function setSection(plane) {
    if (plane) cutPlane.copy(plane);
    const enabled = Boolean(plane);
    if (sectionActive === enabled) return;
    sectionActive = enabled;
    outlineMaterial.clippingPlanes = enabled ? clippingPlanes : null;
    outlineMaterial.needsUpdate = true;
    for (const entry of entries) for (const [material, side] of entry.surfaceMaterials) {
      material.clippingPlanes = enabled ? clippingPlanes : null;
      material.side = enabled ? T.DoubleSide : side;
      material.needsUpdate = true;
    }
  }

  function setEdges(visible) {
    edgesVisible = visible;
    for (const entry of entries) {
      if (visible && !entry.outlines) {
        entry.outlines = [];
        entry.node.traverse(mesh => {
          if (!mesh.isMesh) return;
          const curtain = mesh === entry.visual && entry.curtainRest;
          const source = curtain || mesh.geometry;
          if (!outlineGeometries.has(source)) outlineGeometries.set(source, new T.EdgesGeometry(source, 27));
          const outline = new T.LineSegments(outlineGeometries.get(source), outlineMaterial);
          outline.raycast = () => {};
          mesh.add(outline);
          entry.outlines.push(outline);
          if (curtain) {
            entry.moveOutline = mountCurtain(outline, entry.doorDimensions);
            entry.moveOutline(doorDistance);
          }
        });
      }
      for (const outline of entry.outlines ?? []) outline.visible = visible;
      for (const [material] of entry.surfaceMaterials) {
        material.polygonOffset = visible;
        material.polygonOffsetFactor = 1;
        material.polygonOffsetUnits = 1;
      }
    }
  }

  function setModel(model) {
    setSection(null);
    for (const geometry of outlineGeometries.values()) geometry.dispose();
    outlineGeometries.clear();
    for (const {node, visual, curtainRest} of entries) {
      node.traverse((entry) => {
        if (entry.isMesh) {
          for (const material of Array.isArray(entry.material) ? entry.material : [entry.material]) material.dispose();
        }
      });
      if (curtainRest) visual.geometry.dispose();
    }
    root.clear();
    labels.replaceChildren();
    markerGroups.clear();
    previousDoorDistance = doorDistance = 0;
    doorPath = model.door && doorMetres(model.door);
    doorPart = model.parts.find(part => part.door);
    hinges = model.hinges;
    entries = model.parts.map((part) => {
      const node = new T.Group();
      const axis = vector(part.z ?? [0,0,1]);
      if (part.x) {
        const x = vector(part.x);
        node.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(x, axis.clone().cross(x), axis));
      } else node.quaternion.setFromUnitVectors(zUp, axis);
      node.userData.partId = part.id;
      node.position.copy(part.p);
      const curtainRest = part.door && model.door ? part.visual.geometry : null;
      const visual = curtainRest ? part.visual.clone() : part.visual;
      if (curtainRest) visual.geometry = curtainRest.clone();
      node.add(visual);
      const highlight = [];
      const surfaceMaterials = [];
      node.traverse((child) => {
        if (!child.isMesh) return;
        const materials = Array.isArray(child.material) ? child.material : [child.material];
        const custom = materials.map((m) => m.clone());
        child.material = Array.isArray(child.material) ? custom : custom[0];
        for (const material of custom) highlight.push({
          material, color: material.color?.clone(), emissive: material.emissive?.clone(),
          intensity: material.emissiveIntensity, metalness: material.metalness,
        });
        surfaceMaterials.push(...custom.map(material => [material, material.side]));
      });
      root.add(node);
      const moveDoor = curtainRest ? mountCurtain(visual, model.door) : null;
      moveDoor?.(0);
      const latchPose = part.latch && {offset: new T.Vector3(), applied: new T.Vector3(), angle: 0};
      const anchor = new T.Vector3();
      const entry = { part, node, visual, moveDoor, curtainRest, doorDimensions: model.door, latchPose,
        anchor, moving: false, lastAmount: 0,
        guideAxis: part.routeAxis ? vector(part.routeAxis) : axis,
        rest: node.quaternion.clone(), parked: parkPosition(part, axis), highlight, surfaceMaterials, selected: false };
      if (model.builtIn && part.key) {
        if (!markerGroups.has(part.key)) {
          const marker = document.createElement('span');
          marker.className = 'part-marker';
          marker.dataset.partNumber = part.key;
          marker.hidden = true;
          labels.append(marker);
          markerGroups.set(part.key, { marker, members: [] });
        }
        markerGroups.get(part.key).members.push(entry);
        node.worldToLocal(new T.Box3().setFromObject(node).getCenter(anchor));
      }
      return entry;
    });
    restingBounds.makeEmpty();
    restingBounds.setFromObject(root);
    parkedBounds.copy(restingBounds);
    if (model.builtIn) {
      const bounds = new T.Box3();
      for (const entry of entries) {
        const {part, node, moveDoor} = entry;
        if (moveDoor) moveDoor((model.door.travel + model.door.height) / 1000);
        bounds.setFromObject(node);
        parkedBounds.union(bounds.translate(targetPosition(entry, sequencePose(part, 0), true, poseTarget).sub(part.p)));
        moveDoor?.(0);
      }
    }
    floor.visible = model.builtIn;
    activeCamera = 'orbit';
    lastGuideKey = '';
    setEdges(edgesVisible);
  }

  function frame(name = activeCamera, immediate = false, sequenceRoom = false) {
    activeCamera = name;
    const box = new T.Box3();
    for (const {node} of entries) if (node.visible) box.expandByObject(node);
    if (box.isEmpty()) box.set(new T.Vector3(0,0,0), new T.Vector3(1,.72,.8));
    if (sequenceRoom && !state.isolated) box.union(parkedBounds);
    if (state.mode === 'exploded' && state.amount < .05 && !state.isolated && !state.swing?.some(Boolean) &&
        entries[0]?.part.key === 'P01') {
      box.copy(restingBounds);
    }
    const center = box.getCenter(new T.Vector3());
    const dims = box.getSize(new T.Vector3());
    const fov = T.MathUtils.degToRad(camera.fov / 2);
    const direction = vector(views[name] ?? views.orbit).normalize();
    const right = new T.Vector3().crossVectors(zUp, direction).normalize();
    const vertical = new T.Vector3().crossVectors(direction, right).normalize();
    const half = dims.multiplyScalar(.5);
    const projection = (axis) => Math.abs(axis.x)*half.x + Math.abs(axis.y)*half.y + Math.abs(axis.z)*half.z;
    const distance = Math.max(projection(vertical), projection(right) / camera.aspect) * 1.13 / Math.tan(fov) + projection(direction) * .64;
    const position = center.clone().addScaledVector(direction, Math.max(.04, distance));
    if (immediate || isReduced.matches) {
      controls.target.copy(center);
      camera.position.copy(position);
      controls.update();
      move = null;
    } else move = { from: camera.position.clone(), target: controls.target.clone(), position, center, elapsed: 0 };
  }

  function apply(nextState) {
    state = nextState;
    const sequence = state.mode === 'sequence' && !state.isolated;
    const installing = sequence && state.timeline < 1;
    doorDistance = !doorPath ? 0 : installing
      ? (doorPath.travel + doorPath.height) * sequencePose(doorPart, state.timeline).amount
      : doorPath.travel * (state.doorReady ? state.doorPosition : 0);
    if (doorPath) curtainFrame(doorPath, doorPath.pivot + doorDistance, pullFrame);
    for (const entry of entries) {
      const {part} = entry;
      let pose = { amount: 0, lift: 0, slide: 0, parking: 0 };
      if (sequence) pose = sequencePose(part, state.timeline);
      if (state.mode === 'exploded' && !state.isolated) pose.amount = state.amount;
      if (state.mode === 'manual' && !state.isolated) pose.amount = state.manual.get(part.id) ?? 0;
      entry.moveDoor?.(doorDistance);
      entry.moveOutline?.(doorDistance);
      if (entry.latchPose) {
        const {y, z, c, s} = pullFrame;
        const side = part.latch < 0 ? 0 : 1;
        const lift = (part.latchLift / 1000) * state.latchLift[side];
        const arm = part.p.z - doorPath.bottom - doorPath.pivot + lift;
        const onRail = 1 - pose.parking;
        const extension = state.latches[side];
        entry.latchPose.offset.set(part.latch / 1000 * extension,
          onRail * (y + arm * s - part.p.y), onRail * (z + arm * c - part.p.z));
        entry.latchPose.angle = -Math.atan2(s, c) * onRail;
      }
      entry.pose = pose;
      const show = (!state.isolated || state.isolated === part.id) &&
        (state.hardware || !part.hardware || state.isolated === part.id || state.selected === part.id);
      entry.node.visible = show;
      const selected = state.selected === part.id;
      if (selected !== entry.selected) {
        entry.selected = selected;
        for (const {material, color, emissive, intensity, metalness} of entry.highlight) {
          if (color) material.color.copy(color);
          if (emissive) material.emissive.copy(emissive);
          if (selected) {
            material.color?.setHex(0xff610e);
            material.emissive?.setHex(0xbf3508);
          }
          if (intensity !== undefined) material.emissiveIntensity = selected ? .25 : intensity;
          if (metalness !== undefined) material.metalness = selected ? 0 : metalness;
        }
      }
    }
  }

  const labelOffsets = [[0, 0], [0, -20], [50, 0], [-50, 0], [0, 20], [50, -20], [-50, -20], [50, 20], [-50, 20]];

  function markerPoint({anchor, node, visual, moveDoor}) {
    if (moveDoor) visual.geometry.boundingBox.getCenter(projected).applyMatrix4(visual.matrixWorld);
    else projected.copy(anchor).applyMatrix4(node.matrixWorld);
    if (sectionActive && cutPlane.distanceToPoint(projected) < 0) return null;
    projected.project(camera);
    if (Math.abs(projected.x) > 1 || Math.abs(projected.y) > 1 || Math.abs(projected.z) > 1) return null;
    return [
      Math.round((projected.x + 1) * viewportWidth / 2) + 10,
      Math.round((1 - projected.y) * viewportHeight / 2) - 12,
    ];
  }

  function updateMarkers() {
    const positioned = [];
    for (const [key, {marker, members}] of markerGroups) {
      const moving = members.filter(entry => entry.moving && entry.node.visible);
      const inView = moving.map(markerPoint).filter(Boolean);
      const selected = members.find(entry => entry.selected && entry.node.visible);
      const selectedPoint = selected && markerPoint(selected);
      let anchor = selectedPoint && (!inView.length || selected.moving) ? selectedPoint : null;
      const emphasized = Boolean(anchor);
      if (!anchor && inView.length) {
        const x = inView.reduce((sum, point) => sum + point[0], 0) / inView.length;
        const y = inView.reduce((sum, point) => sum + point[1], 0) / inView.length;
        const distance = (point) => (point[0] - x) ** 2 + (point[1] - y) ** 2;
        anchor = inView.reduce((best, point) => distance(point) < distance(best) ? point : best);
      }
      if (!anchor) {
        marker.hidden = true;
        continue;
      }
      const count = inView.length ? moving.length : 1;
      const label = count > 1 ? `${key} ×${count}` : key;
      if (marker.textContent !== label) marker.textContent = label;
      marker.classList.toggle('selected', emphasized);
      const position = {marker, anchor, halfWidth: count > 1 ? 25 : 18};
      if (emphasized) positioned.unshift(position);
      else positioned.push(position);
    }
    const occupied = [];
    for (const {marker, anchor: [x, y], halfWidth} of positioned) {
      let position;
      for (const [dx, dy] of labelOffsets) {
        const left = T.MathUtils.clamp(x + dx, halfWidth, viewportWidth - halfWidth);
        const top = T.MathUtils.clamp(y + dy, 12, viewportHeight - 12);
        position ??= [left, top];
        if (occupied.some(([ox, oy, half]) => Math.abs(left - ox) < halfWidth + half && Math.abs(top - oy) < 19)) continue;
        position = [left, top];
        break;
      }
      occupied.push([...position, halfWidth]);
      marker.style.transform = `translate(${position[0]}px, ${position[1]}px) translate(-50%, -50%)`;
      marker.hidden = false;
    }
  }

  function aimGuides() {
    let routes = [];
    if (state.guides && !state.isolated && !sectionActive) {
      const selected = entries.find(({part}) => part.id === state.selected);
      if (selected?.part.route) routes = [selected];
      else if (state.mode === 'sequence' && state.hardware) routes = entries.filter(({part}) =>
        part.route && state.timeline >= part.window[0] - .07 && state.timeline <= part.window[1] + .13);
    }
    const key = routes.map(({part}) => part.id).join('|');
    if (key !== lastGuideKey) {
      for (const arrow of [...guides.children]) {
        arrow.line.material.dispose();
        arrow.cone.material.dispose();
        guides.remove(arrow);
      }
      for (const entry of routes) {
        const arrow = new T.ArrowHelper(entry.guideAxis.clone().negate(), new T.Vector3(), .10, 0xc36522, .025, .017);
        arrow.traverse((object) => {
          object.renderOrder = 4;
          if (object.material) {
            object.material.depthTest = false;
            object.material.depthWrite = false;
            object.material.toneMapped = false;
          }
        });
        guides.add(arrow);
      }
      lastGuideKey = key;
    }
    for (const [index, entry] of routes.entries()) {
      const {part, pose, guideAxis} = entry;
      const end = poseTarget.copy(part.p);
      end.x += pose.slide;
      end.z += pose.lift;
      const length = Math.max(.07, part.approach.length() * .96);
      const arrow = guides.children[index];
      arrow.position.copy(end).addScaledVector(guideAxis, length + .004);
      arrow.setLength(length, .018, .013);
    }
  }

  let last = performance.now();
  renderer.setAnimationLoop((now) => {
    const elapsed = Math.max(0, (now - last) / 1000);
    const dt = Math.min(elapsed, .06);
    last = now;
    renderCallback(dt, elapsed);
    const follow = isReduced.matches ? 1 : 1 - Math.exp(-dt * (state.mode === 'manual' ? 8.5 * (state.speed || 1) : 24));
    for (const entry of entries) {
      const {node, part, pose, rest, latchPose} = entry;
      if (!pose) continue;
      previousPosition.copy(node.position);
      targetPosition(entry, pose, state.mode === 'sequence', poseTarget);
      if (latchPose) node.position.sub(latchPose.applied);
      if (part.swingSide != null) {
        const side = part.swingSide;
        const pivot = hinges.pivots[side];
        const opening = state.hingeReady ? state.swing[side] : 0;
        const hand = side === 0 ? -1 : 1;
        const angle = T.MathUtils.degToRad(hinges.angle) * opening * hand;
        let paddleAngle = 0;
        if (part.sideBolt && state.hingeReady) {
          poseTarget.y -= state.latches[side] * hinges.stroke / 1000;
          poseTarget.z += state.latchLift[side] * hinges.lift / 1000;
        }
        if (part.flushPart) {
          const release = state.hingeReady ? state.paddle[side] : 0;
          const latch = hinges.flush;
          const lever = T.MathUtils.degToRad(latch.angle) * release;
          const stroke = Math.sin(lever) * latch.radius;
          if (part.flushPart === 'paddle') paddleAngle = -lever * hand;
          if (part.flushPart === 'bolt') poseTarget.y += stroke / 1000;
          if (part.flushPart === 'safety' && state.hingeReady) poseTarget.z -= state.latches[side] * latch.safetyTravel / 1000;
          if (part.flushPart === 'spring') node.scale.x = 1 - stroke / latch.springLength;
        }
        poseTarget.sub(pivot).applyAxisAngle(zUp, angle).add(pivot);
        turn.setFromAxisAngle(zUp, angle + paddleAngle);
        node.quaternion.copy(turn).multiply(rest);
      }
      if (node.visible && !(part.swingSide != null && state.hingeReady)) node.position.lerp(poseTarget, follow);
      else node.position.copy(poseTarget);
      if (part.route === 'screw') {
        turn.setFromAxisAngle(zUp, 4 * Math.PI * pose.amount);
        node.quaternion.copy(rest).multiply(turn);
      } else if (latchPose) {
        node.position.add(latchPose.offset);
        latchPose.applied.copy(latchPose.offset);
        turn.setFromAxisAngle(xAxis, latchPose.angle);
        node.quaternion.copy(turn).multiply(rest);
      }
      entry.moving = state.playback && (
        previousPosition.distanceToSquared(node.position) > 1e-10 ||
        (part.route === 'screw' && Math.abs(pose.amount - entry.lastAmount) > 1e-6) ||
        (entry.moveDoor && Math.abs(doorDistance - previousDoorDistance) > 1e-6)
      );
      entry.lastAmount = pose.amount;
    }
    previousDoorDistance = doorDistance;
    aimGuides();
    if (move) {
      move.elapsed += dt;
      camera.position.lerpVectors(move.from, move.position, smooth(move.elapsed / .36));
      controls.target.lerpVectors(move.target, move.center, smooth(move.elapsed / .36));
      if (move.elapsed >= .36) move = null;
    }
    controls.update();
    renderer.render(scene, camera);
    updateMarkers();
  });
  return { setModel, setSection, setEdges, modelBounds: () => restingBounds.clone(), apply, frame,
    tick: (callback) => { renderCallback = callback; } };
}

export function partFromObject(object, id, center, modelCenter) {
  const group = new T.Group();
  object.position.sub(center);
  group.add(object);
  const spread = center.clone().sub(modelCenter);
  if (spread.lengthSq() < .0001) spread.set(0, 0, .2);
  spread.setLength(mix(.21, .70, Math.min(1, spread.length())));
  return { id, key: id, label: object.name || `Mesh ${id.replace('mesh-', '')}`, visual: group, p: center,
    spread, window: [0,1], group: 'Meshes' };
}
