import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { partFromObject } from './scene.js';

const supported = new Set(['stl', 'obj', 'glb', 'gltf', 'ply', 'fbx', '3mf', 'dae', 'step', 'stp', 'iges', 'igs', 'brep']);
const extension = (file) => file.name.split('.').pop().toLowerCase();
const virtualRoot = 'https://local-model.invalid/';

function fileResources(files) {
  const urls = new Map();
  const manager = new T.LoadingManager();
  manager.setURLModifier((url) => {
    if (/^(blob:|data:)/i.test(url)) return url;
    const parsed = new URL(url.replaceAll('\\', '/'), virtualRoot);
    if (parsed.origin !== new URL(virtualRoot).origin) throw new Error('Add external textures and buffers as local companion files.');
    const basename = decodeURIComponent(parsed.pathname.split('/').at(-1)).toLowerCase();
    if (!urls.has(basename)) {
      const file = files.find((item) => item.name.toLowerCase() === basename);
      if (!file) throw new Error(`Add the companion file ${basename} and try again.`);
      urls.set(basename, URL.createObjectURL(file));
    }
    return urls.get(basename);
  });
  return { manager, release: () => urls.forEach((url) => URL.revokeObjectURL(url)) };
}

function geometryObject(geometry, color = 0x9bb19e) {
  const hasColors = Boolean(geometry.getAttribute('color'));
  const material = new T.MeshStandardMaterial({ color: hasColors ? 0xffffff : color, vertexColors: hasColors,
    roughness: .61, side: T.DoubleSide });
  if (!geometry.getAttribute('normal')) geometry.computeVertexNormals();
  return new T.Mesh(geometry, material);
}

let cadEngine;
async function importCad(data, ext) {
  if (!cadEngine) {
    cadEngine = Promise.all([
      import('occt-import-js'),
      import('occt-import-js/dist/occt-import-js.wasm?url'),
    ]).then(([{default: init}, {default: wasm}]) => init({ locateFile: () => wasm }))
      .catch((error) => { cadEngine = null; throw error; });
  }
  const occt = await cadEngine;
  const method = ext === 'brep' ? 'ReadBrepFile' : ext === 'step' || ext === 'stp' ? 'ReadStepFile' : 'ReadIgesFile';
  const result = occt[method](new Uint8Array(data), { linearUnit: 'millimeter' });
  if (!result.success) throw new Error('Could not read the CAD model. Verify that the file opens in your CAD application.');
  const group = new T.Group();
  for (const mesh of result.meshes) {
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.Float32BufferAttribute(mesh.attributes.position.array, 3));
    if (mesh.attributes.normal?.array.length) geometry.setAttribute('normal', new T.Float32BufferAttribute(mesh.attributes.normal.array, 3));
    geometry.setIndex(mesh.index.array);
    const object = geometryObject(geometry, mesh.color ? new T.Color(...mesh.color) : undefined);
    object.name = mesh.name;
    group.add(object);
  }
  return group;
}

async function decode(file, files, manager) {
  const ext = extension(file);
  const data = await file.arrayBuffer();
  if (ext === 'stl') {
    const { STLLoader } = await import('three/addons/loaders/STLLoader.js');
    return geometryObject(new STLLoader(manager).parse(data));
  }
  if (ext === 'ply') {
    const { PLYLoader } = await import('three/addons/loaders/PLYLoader.js');
    const geometry = new PLYLoader(manager).parse(data);
    return geometry.index ? geometryObject(geometry) : new T.Points(geometry, new T.PointsMaterial({
      color: geometry.getAttribute('color') ? 0xffffff : 0x567e66, vertexColors: Boolean(geometry.getAttribute('color')), size: .006,
    }));
  }
  if (ext === 'obj') {
    const { OBJLoader } = await import('three/addons/loaders/OBJLoader.js');
    const loader = new OBJLoader(manager);
    const mtl = files.find((item) => extension(item) === 'mtl');
    if (mtl) {
      const { MTLLoader } = await import('three/addons/loaders/MTLLoader.js');
      loader.setMaterials(new MTLLoader(manager).parse(await mtl.text(), virtualRoot));
    }
    return loader.parse(new TextDecoder().decode(data));
  }
  if (ext === 'glb' || ext === 'gltf') {
    const { MeshoptDecoder } = await import('three/addons/libs/meshopt_decoder.module.js');
    return (await new GLTFLoader(manager).setMeshoptDecoder(MeshoptDecoder).parseAsync(data, virtualRoot)).scene;
  }
  if (ext === 'fbx') {
    const { FBXLoader } = await import('three/addons/loaders/FBXLoader.js');
    return new FBXLoader(manager).parse(data, virtualRoot);
  }
  if (ext === 'dae') {
    const { ColladaLoader } = await import('three/addons/loaders/ColladaLoader.js');
    return new ColladaLoader(manager).parse(new TextDecoder().decode(data), virtualRoot).scene;
  }
  if (ext === '3mf') {
    const { ThreeMFLoader } = await import('three/addons/loaders/3MFLoader.js');
    return new ThreeMFLoader(manager).parse(data);
  }
  return importCad(data, ext);
}

export async function loadImport(record) {
  const files = record.files;
  const roots = files.filter((file) => supported.has(extension(file)));
  if (roots.length !== 1) throw new Error('Choose one supported 3D model at a time, plus its companion files.');
  if (files.reduce((sum, file) => sum + file.size, 0) > 150 * 1024 ** 2) throw new Error('Choose a model and companion files totaling 150 MB or less.');

  const {manager, release} = fileResources(files);
  try {
    const root = await decode(roots[0], files, manager);
    if (['glb', 'gltf', 'fbx', 'dae', 'obj'].includes(extension(roots[0]))) root.rotateOnWorldAxis(new T.Vector3(1,0,0), Math.PI / 2);
    root.updateMatrixWorld(true);
    const bounds = new T.Box3().setFromObject(root);
    const size = bounds.getSize(new T.Vector3());
    const largest = Math.max(size.x, size.y, size.z);
    if (!Number.isFinite(largest) || largest <= 0) throw new Error('This file contains no visible 3D geometry.');
    const scale = 1.15 / largest;
    const center = bounds.getCenter(new T.Vector3());
    const offset = new T.Vector3(.53, .36, 0).sub(new T.Vector3(center.x, center.y, bounds.min.z).multiplyScalar(scale));
    const pivot = offset.clone().addScaledVector(center, scale);
    const conversion = new T.Matrix4().makeScale(scale,scale,scale).setPosition(offset);
    const parts = [];
    root.traverse((node) => {
      if (!node.isMesh && !node.isPoints && !node.isLine) return;
      const copy = node.clone(false);
      const world = conversion.clone().multiply(node.matrixWorld);
      world.decompose(copy.position, copy.quaternion, copy.scale);
      copy.updateMatrixWorld(true);
      const partCenter = new T.Box3().setFromObject(copy).getCenter(new T.Vector3());
      parts.push(partFromObject(copy, `mesh-${parts.length + 1}`, partCenter, pivot));
    });
    if (!parts.length) throw new Error('No renderable meshes were found.');
    return { builtIn: false, parts, title: record.name, format: extension(roots[0]).toUpperCase(), release };
  } catch (error) {
    release();
    throw error;
  }
}

const db = new Promise((resolve, reject) => {
  const request = indexedDB.open('renderroom-models', 1);
  request.onupgradeneeded = () => request.result.createObjectStore('models', { keyPath: 'id' });
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});
export async function modelStore(method, value) {
  const database = await db;
  return new Promise((resolve, reject) => {
    const transaction = database.transaction('models', method === 'getAll' ? 'readonly' : 'readwrite');
    const request = transaction.objectStore('models')[method](...(value === undefined ? [] : [value]));
    transaction.oncomplete = () => resolve(request.result);
    transaction.onabort = () => reject(transaction.error);
    transaction.onerror = () => reject(transaction.error);
  });
}
