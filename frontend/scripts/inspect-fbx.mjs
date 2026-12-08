import fs from 'node:fs';
globalThis.self = globalThis;
globalThis.window = globalThis;
globalThis.document = { createElementNS: () => ({ addEventListener(){}, removeEventListener(){}, style:{}, set src(v){} }), createElement: () => ({ getContext: () => null, style:{} }) };
const THREE = await import('three');
const { FBXLoader } = await import('three/examples/jsm/loaders/FBXLoader.js');
const file = process.argv[2];
const buf = fs.readFileSync(file);
const loader = new FBXLoader();
const obj = loader.parse(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), '');
const box = new THREE.Box3().setFromObject(obj);
console.log('bbox', box.min.toArray().map(n=>n.toFixed(1)), box.max.toArray().map(n=>n.toFixed(1)));
obj.traverse(o => {
  if (o.isMesh) {
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    console.log('MESH', o.name, o.type, 'verts', o.geometry.attributes.position.count, 'mats', mats.map(m => m.name + (m.map ? '[map:' + (m.map.name||'') + ']' : '')).join(','), 'morphs', o.morphTargetDictionary ? Object.keys(o.morphTargetDictionary).length : 0);
    if (o.morphTargetDictionary && process.argv[3]) console.log('  ', Object.keys(o.morphTargetDictionary).join(' '));
  }
});
const bones = []; obj.traverse(o => { if (o.isBone) bones.push(o.name); });
console.log('bones', bones.length, bones.filter(b=>/Head|Neck|Spine|Eye|Jaw|UpperArm|Clavicle|Forearm|Hand$|Pelvis/i.test(b)).join(' '));
console.log('animations', obj.animations.length);
