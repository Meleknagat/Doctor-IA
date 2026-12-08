/**
 * Build step: Microsoft Rocketbox (MIT) FBX avatars -> compact GLB for the web.
 *  - parses the "_facial" FBX (hi-poly, 81 bones, 175 blendshapes)
 *  - splits the skinned mesh per material (head / opacity / body / props)
 *  - keeps only the blendshapes the runtime uses (15 visemes + ~40 ARKit) on head & opacity parts
 *  - welds vertices, strips the T-pose take, exports binary glTF (textures applied at runtime)
 * Textures are converted separately by scripts/convert-textures.py (TGA -> WebP).
 *
 * Usage: node scripts/prepare-avatars.mjs
 */
import fs from 'node:fs';
import path from 'node:path';

globalThis.self = globalThis;
globalThis.window = globalThis;
globalThis.document = {
  createElementNS: () => ({ addEventListener() {}, removeEventListener() {}, style: {}, set src(_v) {} }),
  createElement: () => ({ getContext: () => null, style: {} }),
};
globalThis.FileReader = class {
  readAsArrayBuffer(blob) { blob.arrayBuffer().then((b) => { this.result = b; this.onloadend?.(); this.onload?.({ target: this }); }); }
  readAsDataURL(blob) { blob.arrayBuffer().then((b) => { this.result = 'data:' + (blob.type || 'application/octet-stream') + ';base64,' + Buffer.from(b).toString('base64'); this.onloadend?.(); this.onload?.({ target: this }); }); }
};

const THREE = await import('three');
const { FBXLoader } = await import('three/examples/jsm/loaders/FBXLoader.js');
const { GLTFExporter } = await import('three/examples/jsm/exporters/GLTFExporter.js');
const { mergeVertices } = await import('three/examples/jsm/utils/BufferGeometryUtils.js');

const ROOT = path.resolve('assets-src/rocketbox');
const OUT = path.resolve('public/avatars');

export const AVATARS = [
  { id: 'nour', src: 'Medical_Female_02', code: 'f153' },
  { id: 'adam', src: 'Medical_Male_01', code: 'm152' },
  { id: 'lina', src: 'Medical_Female_01', code: 'f152' },
];

const VISEMES = { AA_VI_00_Sil: 'viseme_sil', AA_VI_01_PP: 'viseme_PP', AA_VI_02_FF: 'viseme_FF', AA_VI_03_TH: 'viseme_TH', AA_VI_04_DD: 'viseme_DD',
  AA_VI_05_KK: 'viseme_kk', AA_VI_06_CH: 'viseme_CH', AA_VI_07_SS: 'viseme_SS', AA_VI_08_nn: 'viseme_nn', AA_VI_09_RR: 'viseme_RR',
  AA_VI_10_aa: 'viseme_aa', AA_VI_11_E: 'viseme_E', AA_VI_12_I: 'viseme_I', AA_VI_13_O: 'viseme_O', AA_VI_14_U: 'viseme_U' };
const ARKIT_KEEP = ['BrowDownLeft', 'BrowDownRight', 'BrowInnerUp', 'BrowOuterUpLeft', 'BrowOuterUpRight', 'CheekPuff', 'CheekSquintLeft', 'CheekSquintRight',
  'EyeBlinkLeft', 'EyeBlinkRight', 'EyeSquintLeft', 'EyeSquintRight', 'EyeWideLeft', 'EyeWideRight', 'JawOpen', 'MouthClose', 'MouthFunnel', 'MouthPucker',
  'MouthSmileLeft', 'MouthSmileRight', 'MouthFrownLeft', 'MouthFrownRight', 'MouthPressLeft', 'MouthPressRight', 'MouthRollLower', 'MouthRollUpper',
  'MouthStretchLeft', 'MouthStretchRight', 'MouthDimpleLeft', 'MouthDimpleRight', 'NoseSneerLeft', 'NoseSneerRight', 'MouthShrugLower', 'MouthShrugUpper'];

function cleanMorphName(raw) {
  const n = raw.replace(/^blendShape\d*\./, '');
  if (VISEMES[n]) return VISEMES[n];
  const m = n.match(/^AK_\d+_(.+)$/);
  if (m && ARKIT_KEEP.includes(m[1])) return m[1][0].toLowerCase() + m[1].slice(1);
  return null;
}

function subsetGeometry(geo, start, count, keepMorphs) {
  const g = new THREE.BufferGeometry();
  const idx = geo.index;
  const pick = (attr) => {
    const out = new attr.array.constructor(count * attr.itemSize);
    for (let i = 0; i < count; i++) {
      const src = idx ? idx.getX(start + i) : start + i;
      for (let k = 0; k < attr.itemSize; k++) out[i * attr.itemSize + k] = attr.array[src * attr.itemSize + k];
    }
    return new THREE.BufferAttribute(out, attr.itemSize, attr.normalized);
  };
  for (const name of ['position', 'normal', 'uv', 'skinIndex', 'skinWeight']) if (geo.attributes[name]) g.setAttribute(name, pick(geo.attributes[name]));
  if (keepMorphs) {
    const morphs = [];
    const dict = {};
    for (const [raw, i] of Object.entries(keepMorphs.dict)) {
      const clean = cleanMorphName(raw);
      if (!clean || dict[clean] !== undefined) continue;
      const a = pick(geo.morphAttributes.position[i]);
      a.name = clean;
      dict[clean] = morphs.length;
      morphs.push(a);
    }
    g.morphAttributes.position = morphs;
    g.morphTargetsRelative = geo.morphTargetsRelative;
  }
  return mergeVertices(g, 1e-4);
}

async function build({ id, src, code }) {
  const file = path.join(ROOT, src, `${src}_facial.fbx`);
  const buf = fs.readFileSync(file);
  const obj = new FBXLoader().parse(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), '');
  let skinned;
  obj.traverse((o) => { if (o.isSkinnedMesh) skinned = o; });
  const geo = skinned.geometry;
  const mats = Array.isArray(skinned.material) ? skinned.material : [skinned.material];
  const parts = [];
  for (const grp of geo.groups) {
    const mname = mats[grp.materialIndex].name.replace(`${code}_`, '');
    const morphed = mname === 'head' || mname === 'opacity';
    const g = subsetGeometry(geo, grp.start, grp.count, morphed ? { dict: skinned.morphTargetDictionary } : null);
    const material = new THREE.MeshStandardMaterial({ name: mname });
    const mesh = new THREE.SkinnedMesh(g, material);
    mesh.name = `${id}_${mname}`;
    parts.push(mesh);
  }
  skinned.parent.add(...parts);
  for (const m of parts) m.bind(skinned.skeleton, skinned.bindMatrix);
  skinned.parent.remove(skinned);
  obj.animations = [];
  obj.name = `avatar_${id}`;
  obj.traverse((o) => { if (o.isLight || o.isCamera) o.parent?.remove(o); });

  const exporter = new GLTFExporter();
  const glb = await exporter.parseAsync(obj, { binary: true, onlyVisible: false });
  fs.mkdirSync(path.join(OUT, id), { recursive: true });
  const outFile = path.join(OUT, id, `${id}.glb`);
  fs.writeFileSync(outFile, Buffer.from(glb));
  const morphCount = parts.find((p) => p.name.endsWith('head'))?.geometry.morphAttributes.position.length;
  console.log(`${id}: ${(fs.statSync(outFile).size / 1e6).toFixed(2)} MB, parts=${parts.map((p) => `${p.name}(${p.geometry.attributes.position.count})`).join(' ')}, morphs=${morphCount}`);
}

for (const a of AVATARS) await build(a);
