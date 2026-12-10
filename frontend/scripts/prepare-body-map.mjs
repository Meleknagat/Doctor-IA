import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

globalThis.self = globalThis;
globalThis.window = globalThis;
globalThis.document = {
  createElementNS: () => ({ addEventListener() {}, removeEventListener() {}, style: {}, set src(_value) {} }),
  createElement: () => ({ getContext: () => null, style: {} }),
};
globalThis.FileReader = class {
  readAsArrayBuffer(blob) {
    blob.arrayBuffer().then((buffer) => {
      this.result = buffer;
      this.onloadend?.();
      this.onload?.({ target: this });
    });
  }
  readAsDataURL(blob) {
    blob.arrayBuffer().then((buffer) => {
      this.result = `data:${blob.type || 'application/octet-stream'};base64,${Buffer.from(buffer).toString('base64')}`;
      this.onloadend?.();
      this.onload?.({ target: this });
    });
  }
};

const THREE = await import('three');
const { OBJLoader } = await import('three/addons/loaders/OBJLoader.js');
const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
const { mergeVertices } = await import('three/addons/utils/BufferGeometryUtils.js');

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SOURCE_DIR = path.resolve(process.argv[2] || path.join(ROOT, 'assets-src', 'bodyparts3d', 'obj'));
const MANIFEST_PATH = path.join(ROOT, 'assets-src', 'bodyparts3d-atlas-manifest.json');
const OUTPUT_PATH = path.join(ROOT, 'public', 'body-map', 'bodyparts3d-atlas.glb');
const manifest = JSON.parse(fs.readFileSync(MANIFEST_PATH, 'utf8'));

const colors = {
  skin: 0xf0cdb5,
  muscle: 0xb45a4a,
  bone: 0xe9dfc7,
  heart: 0xb6323e,
  lungs: 0xd17a72,
  liver: 0x86503d,
  stomach: 0xe1a45e,
  intestines: 0xd28a59,
};
const materials = Object.fromEntries(Object.entries(colors).map(([system, color]) => [
  system,
  new THREE.MeshStandardMaterial({
    color,
    roughness: 0.72,
    metalness: 0,
    transparent: system === 'skin' || system === 'muscle',
    opacity: system === 'skin' ? 0.06 : system === 'muscle' ? 0.36 : 1,
    depthWrite: system !== 'skin' && system !== 'muscle',
    side: THREE.DoubleSide,
  }),
]));

const sourceSkin = path.join(SOURCE_DIR, 'FJ2810.obj');
if (!fs.existsSync(sourceSkin)) {
  throw new Error(`Missing ${sourceSkin}. Extract the manifest OBJ files from the BodyParts3D 4.0 PART-OF archive first.`);
}

const loader = new OBJLoader();
const parsed = new Map();
const skinObject = loader.parse(fs.readFileSync(sourceSkin, 'utf8'));
skinObject.updateMatrixWorld(true);
const bounds = new THREE.Box3().setFromObject(skinObject);
const center = bounds.getCenter(new THREE.Vector3());
parsed.set('FJ2810', skinObject);

let meshCount = 0;
const centered = new THREE.Group();
centered.name = 'BodyParts3D meshes centered at the skin origin';
centered.position.copy(center).multiplyScalar(-1);
for (const [elementId, asset] of Object.entries(manifest.assets)) {
  const sourcePath = path.join(SOURCE_DIR, `${elementId}.obj`);
  if (!fs.existsSync(sourcePath)) {
    throw new Error(`Missing BodyParts3D element ${elementId}: ${sourcePath}`);
  }

  const object = parsed.get(elementId) || loader.parse(fs.readFileSync(sourcePath, 'utf8'));
  object.name = elementId;
  object.userData = { system: asset.system, sourceName: asset.sourceName, sourceId: elementId };
  object.traverse((child) => {
    if (!child.isMesh) return;
    if (!child.geometry.getAttribute('normal')) child.geometry.computeVertexNormals();
    child.geometry = mergeVertices(child.geometry, 0.0001);
    child.material = materials[asset.system];
    child.name = elementId;
    child.userData = { system: asset.system, sourceName: asset.sourceName, sourceId: elementId };
    meshCount += 1;
  });
  centered.add(object);
}

const scaled = new THREE.Group();
scaled.name = 'millimetres converted to metres';
scaled.add(centered);
scaled.scale.setScalar(0.001);
const oriented = new THREE.Group();
oriented.name = 'BodyParts3D anatomical layers';
oriented.rotation.x = -Math.PI / 2;
oriented.add(scaled);

const exporter = new GLTFExporter();
const data = await exporter.parseAsync(oriented, { binary: true, onlyVisible: true });
fs.mkdirSync(path.dirname(OUTPUT_PATH), { recursive: true });
fs.writeFileSync(OUTPUT_PATH, Buffer.from(data));
console.log(`Wrote ${OUTPUT_PATH} (${(fs.statSync(OUTPUT_PATH).size / 1_000_000).toFixed(1)} MB; ${meshCount} meshes).`);
