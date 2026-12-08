import fs from 'node:fs';
globalThis.self = globalThis; globalThis.window = globalThis;
const THREE = await import('three');
const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js');
const buf = fs.readFileSync(process.argv[2]);
new GLTFLoader().parse(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), '', (g) => {
  const s = g.scene; s.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(s); console.log('box', box.min.toArray().map(n=>n.toFixed(2)), box.max.toArray().map(n=>n.toFixed(2)));
  let chain = []; let o = null; s.traverse(x => { if (x.name === 'Bip01_L_UpperArm') o = x; });
  for (let p = o; p; p = p.parent) chain.push(p.name + (p.scale.x !== 1 ? `(s${p.scale.x.toFixed(3)})` : ''));
  console.log('chain', chain.join(' <- '));
  const v = new THREE.Vector3();
  for (const n of ['Bip01', 'Bip01_Pelvis', 'Bip01_Spine2', 'Bip01_Neck', 'Bip01_Head', 'Bip01_L_Clavicle', 'Bip01_L_UpperArm', 'Bip01_L_Forearm', 'Bip01_L_Hand', 'Bip01_R_UpperArm', 'Bip01_R_Forearm', 'Bip01_LEye', 'Bip01_MJaw']) {
    const b = s.getObjectByName(n); if (!b) { console.log('missing', n); continue; }
    b.getWorldPosition(v);
    const e = new THREE.Euler().setFromQuaternion(b.quaternion);
    // local X axis direction in world
    const ax = new THREE.Vector3(1,0,0).transformDirection(b.matrixWorld);
    const az = new THREE.Vector3(0,0,1).transformDirection(b.matrixWorld);
    console.log(n.padEnd(18), 'world', v.toArray().map(n=>n.toFixed(2)).join(','), 'localX->', ax.toArray().map(n=>n.toFixed(2)).join(','), 'localZ->', az.toArray().map(n=>n.toFixed(2)).join(','));
  }
  const meshes = []; s.traverse(x => { if (x.isSkinnedMesh) meshes.push(x.name + ':' + Object.keys(x.morphTargetDictionary||{}).length); });
  console.log(meshes.join(' '));
}, (e) => console.error(e));
