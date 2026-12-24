// Each scene is a pure function of u, from 0 to 1. Every object stands for something counted in evidence.json.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), TAU = Math.PI * 2;
export const ease = (u, a = 0, b = 1) => { const x = Math.min(1, Math.max(0, (u - a) / (b - a))); return x * x * x * (x * (6 * x - 15) + 10); };
const hash = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
const C = { seal: 0xa90f1b, bronze: 0xa8683a, ivory: 0xc9b797, smoke: 0x4a4038 };
const color = c => new THREE.Color(c);

const bronze = () => new THREE.MeshPhysicalMaterial({ color: C.bronze, metalness: 1, roughness: 0.28, clearcoat: 0.6 });
const wax = () => new THREE.MeshPhysicalMaterial({ color: C.seal, roughness: 0.34, clearcoat: 1, clearcoatRoughness: 0.22, sheen: 1, sheenColor: color(0xff5040) });
const satin = (c = 0xffffff) => new THREE.MeshPhysicalMaterial({ color: c, roughness: 0.55, clearcoat: 0.5, clearcoatRoughness: 0.35 });
export const glass = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xfff3e4, transmission: 1, thickness: 0.5, ior: 1.5, roughness: 0.04, dispersion: 5, attenuationColor: color(0xd9a878), attenuationDistance: 3.2, specularIntensity: 1, ...o });

function solid(geometry, material, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geometry, material); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; return m;
}
function many(count, geometry, material) {
  const m = new THREE.InstancedMesh(geometry, material, count), o = new THREE.Object3D();
  m.frustumCulled = false; m.castShadow = true; m.receiveShadow = true;
  for (let i = 0; i < count; i++) m.setColorAt(i, color(0xffffff));
  m.put = (i, x, y, z, s = 1, rx = 0, ry = 0, rz = 0) => { o.position.set(x, y, z); o.rotation.set(rx, ry, rz); o.scale.setScalar(Math.max(1e-4, s)); o.updateMatrix(); m.setMatrixAt(i, o.matrix); };
  m.done = () => { m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true; };
  return m;
}
// A wax seal is an uneven disc with a pressed ring.
function sealGeometry(r = 0.3) {
  const s = new THREE.Shape();
  for (let i = 0; i <= 60; i++) { const a = i / 60 * TAU, q = r * (1 + 0.07 * Math.sin(a * 3 + 1) + 0.05 * Math.sin(a * 7)); s[i ? 'lineTo' : 'moveTo'](Math.cos(a) * q, Math.sin(a) * q); }
  const g = new THREE.ExtrudeGeometry(s, { depth: r * 0.12, bevelEnabled: true, bevelSize: r * 0.12, bevelThickness: r * 0.12, bevelSegments: 4 });
  return g;
}
const ringGeometry = r => new THREE.TorusGeometry(r, r * 0.09, 10, 48);
// Cracks start where the seal is pressed and run to the edges of the slab.
function cracks(w, h, seed) {
  const p = [];
  for (let k = 0; k < 7; k++) {
    let a = k / 7 * TAU + hash(seed, k), x = 0, y = 0;
    for (let j = 0; j < 7; j++) {
      a += (hash(seed + j, k) - 0.5) * 0.9; const l = 0.13 * h, nx = x + Math.cos(a) * l, ny = y + Math.sin(a) * l;
      if (Math.abs(nx) > w / 2 || Math.abs(ny) > h / 2) break;
      p.push(x, y, 0, nx, ny, 0); x = nx; y = ny;
    }
  }
  return p;
}
const lines = (points, o = 0.75) => new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(points, 3)), new THREE.LineBasicMaterial({ color: 0xffe2c4, transparent: true, opacity: o }));

function inscribed(w, h, draw, px = 1024) {
  const c = Object.assign(document.createElement('canvas'), { width: px, height: Math.round(px * h / w) });
  draw(c.getContext('2d'), c.width, c.height);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  return new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false }));
}

// A dim warm wall gives clear glass something to bend.
function glow() {
  const c = Object.assign(document.createElement('canvas'), { width: 512, height: 256 }), x = c.getContext('2d'), v = x.createLinearGradient(0, 0, 0, 256), h = x.createLinearGradient(0, 0, 512, 0);
  v.addColorStop(0, '#120a07'); v.addColorStop(0.45, '#6b4026'); v.addColorStop(1, '#170d09'); x.fillStyle = v; x.fillRect(0, 0, 512, 256);
  h.addColorStop(0.03, '#0000'); h.addColorStop(0.22, '#000'); h.addColorStop(0.78, '#000'); h.addColorStop(0.97, '#0000'); x.globalCompositeOperation = 'destination-in'; x.fillStyle = h; x.fillRect(0, 0, 512, 256);
  const m = new THREE.CanvasTexture(c); m.colorSpace = THREE.SRGBColorSpace; return m;
}

// 1. One glass slab for every advisory. Withdrawn ones are cracked and sealed.
export function vault({ advisories }) {
  const g = new THREE.Group(), order = ['withdrawn', 'superseded', 'corrected', 'disputed'];
  const list = [...advisories.list].sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status)), n = list.length;
  const columns = 11, w = 0.86, h = 1.2, place = i => { const c = i % columns, r = Math.floor(i / columns), a = (c - (columns - 1) / 2) * 0.165; return [Math.sin(a) * 6.6, 4.75 - r * 1.42, 6.6 - Math.cos(a) * 6.6 - 1.2, -a]; };
  const slabs = many(n, new RoundedBoxGeometry(w, h, 0.14, 3, 0.03), glass()), rims = many(n, new THREE.BoxGeometry(w * 1.04, 0.05, 0.24), bronze());
  const sealed = list.filter(a => a.status === 'withdrawn').length, seals = many(sealed, sealGeometry(0.25), wax()), rings = many(sealed, ringGeometry(0.14), wax()), marks = [];
  const bars = many(n - sealed, new RoundedBoxGeometry(0.46, 0.055, 0.03, 2, 0.012), satin());
  list.forEach((a, i) => {
    const [x, y, z, ry] = place(i);
    slabs.put(i, x, y, z, 1, 0, ry); rims.put(i, x, y - h / 2 - 0.03, z, 1, 0, ry);
    if (i >= sealed) { bars.put(i - sealed, x + Math.sin(ry) * 0.1, y, z + 0.1, 1, 0, ry, a.status === 'disputed' ? 0.6 : 0); bars.setColorAt(i - sealed, color({ superseded: 0xd08a4e, corrected: C.ivory, disputed: 0x8d8277 }[a.status])); }
    else { const m = lines(cracks(w, h, i)); m.position.set(x + Math.sin(ry) * 0.09, y, z + 0.09); m.rotation.y = ry; g.add(m); marks.push(m); }
  });
  const wall = new THREE.Mesh(new THREE.CylinderGeometry(7.5, 7.5, 6.4, 64, 1, true, Math.PI - 1.12, 2.24), new THREE.MeshBasicMaterial({ map: glow(), side: THREE.BackSide, alphaHash: true })); wall.position.set(0, 2.85, 5.4); g.add(wall);
  [slabs, rims, bars].forEach(m => m.done()); g.add(slabs, rims, bars, seals, rings);
  const count = s => advisories.status[s] ?? 0, row = [['withdrawn', 'seal'], ['superseded', 'bronze'], ['corrected', ''], ['disputed', '']];
  const tags = row.map(([s, cls], k) => ({ text: `${count(s)} ${s}`, cls, at: V([-4.15, -1.35, 1.25, 3.7][k], 6.05, 0), from: 0.1 + k * 0.12 }));
  return { group: g, tags, look: [0, 3.05, 17], update(u) {
    for (let i = 0; i < sealed; i++) {
      const [x, y, z, ry] = place(i), t = ease(u, i / sealed * 0.55, i / sealed * 0.55 + 0.2), d = 0.1 + (1 - t) * 2.2;
      seals.put(i, x + Math.sin(ry) * d, y, z + Math.cos(ry) * d, t, 0, ry, hash(i) * 6); rings.put(i, x + Math.sin(ry) * (d + 0.07), y, z + Math.cos(ry) * (d + 0.07), t, 0, ry);
      marks[i].material.opacity = t > 0.97 ? 0.8 : 0;
    }
    seals.done(); rings.done();
  } };
}

// 2. Papers that used two withdrawn datasets the year after. Counts come from Peng, Mathur and Narayanan.
export function afterlife({ afterlife: data }) {
  const g = new THREE.Group(), total = data.reduce((s, d) => s + d.papers, 0), sheets = many(total, new THREE.BoxGeometry(0.34, 0.46, 0.012), satin(C.ivory)), tags = [];
  const at = k => (k ? 2.15 : -2.15);
  data.forEach((d, k) => {
    const slab = solid(new RoundedBoxGeometry(2.1, 3.1, 0.42, 5, 0.07), glass({ thickness: 1.1 }), at(k), 2.35, 0); g.add(slab);
    g.add(solid(new RoundedBoxGeometry(2.7, 0.22, 1.1, 3, 0.05), bronze(), at(k), 0.62, 0));
    const c = lines(cracks(2.1, 3.1, 40 + k * 5), 0.9); c.position.set(at(k), 2.35, 0.23); g.add(c);
    g.add(solid(sealGeometry(0.5), wax(), at(k), 2.35, 0.24)); g.add(solid(ringGeometry(0.29), wax(), at(k), 2.35, 0.38));
    tags.push({ text: d.name, cls: 'big', at: V(at(k), 5.25, 0), from: 0 }, { text: `${d.papers} papers`, cls: 'seal big', at: V(at(k), 0.05, 1.4), from: 0.55 });
  });
  g.add(sheets);
  return { group: g, tags, look: [0, 2.75, 14.6], update(u) {
    let i = 0;
    data.forEach((d, k) => { for (let j = 0; j < d.papers; j++, i++) {
      const t = ease(u, j / d.papers * 0.6, j / d.papers * 0.6 + 0.3), a = Math.PI * (1.02 + 0.96 * ((j * 0.618034) % 1)), r = 1.42 + 0.32 * (j % 3) / 2, y = 1.0 + 2.9 * (j / d.papers), far = 1 + (1 - t) * 1.6;
      sheets.put(i, at(k) + Math.cos(a) * r * far * 0.98, y + (1 - t) * 3, Math.sin(a) * r * far * 0.9 + 0.35, t, 0.25 * Math.sin(a), -a + Math.PI / 2, 0.12 * Math.sin(j));
    } });
    sheets.done();
  } };
}

// 3. The example project, line for line. A blade of light reads it and seals what it finds.
export function reading({ files }) {
  const g = new THREE.Group(), found = [], tags = [], blade = new THREE.Mesh(new THREE.PlaneGeometry(7.3, 0.035), new THREE.MeshBasicMaterial({ color: color(0xff5a48).multiplyScalar(3), toneMapped: false }));
  let top = 5.35;
  files.forEach((f, k) => {
    const height = 0.62 + f.lines.length * 0.42, y = top - height / 2; top -= height + 0.28;
    const slab = solid(new RoundedBoxGeometry(7, height, 0.2, 4, 0.06), new THREE.MeshPhysicalMaterial({ color: 0x17110e, roughness: 0.3, clearcoat: 1 }), 0, y, 0); g.add(slab);
    const text = inscribed(7, height, (x, w, h) => { const u = w / 7; x.textBaseline = 'middle'; x.font = `${0.2 * u}px "IBM Plex Mono"`; x.fillStyle = '#c98d5b'; x.fillText(f.name, 0.26 * u, 0.3 * u); f.lines.forEach((l, i) => { x.fillStyle = l.hit ? '#ffd9cf' : '#c6b9a8'; x.font = `${0.185 * u}px "IBM Plex Mono"`; x.fillText(l.text, 0.26 * u, (0.72 + i * 0.42) * u); }); }, 2048);
    text.position.set(0, y, 0.108); g.add(text);
    f.lines.forEach((l, i) => { if (l.hit) found.push({ y: y + height / 2 - 0.72 - i * 0.42, name: l.hit }); });
  });
  g.add(blade); const high = 5.5, low = top + 0.2;
  const seals = found.map(f => { const s = new THREE.Group(); s.add(solid(sealGeometry(0.145), wax()), solid(ringGeometry(0.083), wax(), 0, 0, 0.045)); s.position.set(3.2, f.y, 0.12); g.add(s); f.at = (high - f.y) / (high - low) * 0.75; return s; });
  return { group: g, tags, look: [0, 3.0, 12.2], update(u) {
    const p = Math.min(1, u / 0.75); blade.position.set(0, high + (low - high) * p, 0.2); blade.visible = u > 0.001 && p < 1;
    seals.forEach((s, i) => { const t = ease(u, found[i].at, found[i].at + 0.1); s.scale.setScalar(Math.max(1e-4, t * (1 + 0.5 * (1 - t)))); });
  } };
}

// 4. Every file of the repository that names one dataset most often. Those files naming the same dataset fold into a single report.
export function folding({ largest }) {
  const n = largest.files, hits = largest.files_naming_it, g = new THREE.Group(), side = Math.ceil(Math.sqrt(n)), scale = Math.min(3, Math.sqrt(15000 / n)), tile = many(n, new THREE.BoxGeometry(0.042, 0.06, 0.012), satin());
  const flagged = new Uint8Array(n); let left = hits; for (let i = 0; i < n; i++) if (hash(i, 3) < left / (n - i)) { flagged[i] = 1; left--; }
  for (let i = 0; i < n; i++) tile.setColorAt(i, color(flagged[i] ? 0xc22a1e : 0x6e5f50));
  tile.castShadow = false; g.add(tile);
  const slab = solid(new RoundedBoxGeometry(1.5, 2.1, 0.22, 4, 0.05), glass({ thickness: 0.8 }), 0, 3.6, 0); g.add(slab);
  const tags = [{ text: `${n.toLocaleString('en')} files`, cls: 'big', at: V(-2.75, 4.7, 0), from: 0 }, { text: `${hits.toLocaleString('en')} name the same dataset`, cls: 'seal', at: V(0, 0.15, 3.4), from: 0.12 }, { text: 'one entry in the report', cls: 'bronze', at: V(2.6, 3.6, 0), from: 0.8 }];
  return { group: g, tags, look: [0, 2.75, 16.2], update(u) {
    slab.scale.setScalar(0.001 + ease(u, 0.6, 0.8));
    for (let i = 0; i < n; i++) {
      const x = (i % side / side - 0.5) * 8.2, z = (Math.floor(i / side) / side - 0.5) * 6.4, y = 0.35 + 0.18 * Math.sin(x * 0.9 + z * 0.7 + u * 2);
      if (!flagged[i]) { tile.put(i, x, y, z, scale, 0, 0.5); continue; }
      const t = ease(u, 0.15 + hash(i) * 0.35, 0.5 + hash(i) * 0.35), a = (1 - t) * 3 + i, r = Math.sin(t * Math.PI) * 1.4;
      tile.put(i, x * (1 - t) + Math.cos(a) * r + t * (hash(i, 1) - 0.5) * 1.1, y * (1 - t) + 3.6 * t + t * (hash(i, 2) - 0.5) * 1.7, z * (1 - t) + Math.sin(a) * r + t * (hash(i, 5) - 0.5) * 0.12, scale * (1 - 0.6 * t), 0, 0.5 + t * a);
    }
    tile.done();
  } };
}

// 5. The labelled files, one marble each, dropped into the tray they earned.
export function trays({ labelled: l }) {
  const g = new THREE.Group(), kinds = [['tp', 'caught', 0xb3141f, 'seal'], ['tn', 'rightly quiet', C.ivory, ''], ['fn', 'missed', 0x6f6257, 'bronze'], ['fp', l.fp === 1 ? 'false alarm' : 'false alarms', 0xc98242, 'bronze']], n = l.files, balls = many(n, new THREE.SphereGeometry(0.17, 28, 20), satin()), spots = [], tags = [];
  kinds.forEach(([k, name, c, cls], q) => {
    const cx = q % 2 ? 2.15 : -2.15, cz = q < 2 ? -1.5 : 1.9, count = l[k], y = q < 2 ? 1.5 : 0.35;
    g.add(solid(new RoundedBoxGeometry(3.9, 0.16, 2.5, 3, 0.05), new THREE.MeshPhysicalMaterial({ color: 0x1f1713, roughness: 0.62, clearcoat: 0.25, clearcoatRoughness: 0.5 }), cx, y, cz));
    const across = 10; for (let j = 0; j < count; j++) { const layer = Math.floor(j / 60), i = j % 60; spots.push([cx + (i % across - (across - 1) / 2) * 0.36 + (layer % 2) * 0.18, y + 0.25 + layer * 0.27, cz + (Math.floor(i / across) - 2.5) * 0.37 + (layer % 2) * 0.18, c]); }
    tags.push({ text: `${count} ${name}`, cls: cls + (q < 2 ? ' big' : ''), at: V(cx, q < 2 ? 3.3 : 0.1, q < 2 ? cz : cz + 1.75), from: 0.55 });
  });
  spots.forEach((s, i) => balls.setColorAt(i, color(s[3]))); g.add(balls);
  return { group: g, tags, look: [0, 1.75, 15], lift: 4, update(u) {
    spots.forEach(([x, y, z], i) => { const t0 = hash(i) * 0.5, q = Math.min(1, Math.max(0, (u - t0) / 0.28)), fall = q < 0.7 ? 1 - (q / 0.7) ** 2 : 0.09 * Math.sin((q - 0.7) / 0.3 * Math.PI); balls.put(i, x, y + fall * 6, z, u > t0 ? 1 : 0); });
    balls.done();
  } };
}

// 6. The advisories that carry a date, stood on the year their source gives.
export function rail({ advisories }) {
  const g = new THREE.Group(), dated = advisories.list.filter(a => a.date).sort((a, b) => a.date.localeCompare(b.date)), years = dated.map(a => +a.date.slice(0, 4)), first = Math.min(...years), last = Math.max(...years);
  const x = y => ((y - first) / (last - first) - 0.5) * 7.6, slabs = many(dated.length, new RoundedBoxGeometry(0.66, 0.5, 0.3, 3, 0.04), new THREE.MeshPhysicalMaterial({ roughness: 0.18, clearcoat: 1, metalness: 0.15 })), tags = [], stack = {};
  g.add(solid(new RoundedBoxGeometry(8.8, 0.12, 0.7, 3, 0.04), bronze(), 0, 0.9, 0));
  const spots = dated.map((a, i) => { const y = years[i], k = stack[y] = (stack[y] ?? 0) + 1; slabs.setColorAt(i, color({ withdrawn: 0xb3141f, superseded: 0xb87340, corrected: C.ivory, disputed: 0x776b60 }[a.status])); return [x(y), 1.22 + (k - 1) * 0.55]; });
  g.add(slabs);
  for (let y = first; y <= last; y++) tags.push({ text: String(y), cls: stack[y] ? '' : 'bronze', at: V(x(y), 0.45, 0.6), from: (y - first) / (last - first) * 0.6 });
  return { group: g, tags, look: [0, 2.6, 14.8], update(u) {
    spots.forEach(([a, b], i) => { const t0 = (years[i] - first) / (last - first) * 0.6 + 0.012 * i, t = ease(u, t0, t0 + 0.16); slabs.put(i, a, b + (1 - t) * 4, 0, t, 0, (1 - t) * 1.6 + (hash(i) - 0.5) * 0.1); });
    slabs.done();
  } };
}

// 7. One pearl for every test that passed, one column for every machine.
export function colonnade({ ci }) {
  const g = new THREE.Group(), m = ci.environments.length, n = ci.tests, pearls = many(m * n, new THREE.SphereGeometry(0.066, 14, 10), new THREE.MeshPhysicalMaterial({ roughness: 0.22, clearcoat: 1, iridescence: 0.5, iridescenceIOR: 1.4 })), tags = [];
  const x = k => (k - (m - 1) / 2) * 1.28, z = k => -Math.cos((k - (m - 1) / 2) * 0.4) * 1.5 + 1;
  ci.environments.forEach((e, k) => {
    for (const y of [0.5, 5.1]) g.add(solid(new THREE.CylinderGeometry(0.46, 0.5, 0.16, 40), bronze(), x(k), y, z(k)));
    g.add(solid(new THREE.CylinderGeometry(0.2, 0.2, 4.5, 28), new THREE.MeshPhysicalMaterial({ color: 0x140f0c, roughness: 0.25, clearcoat: 1 }), x(k), 2.8, z(k)));
    const [os, py] = e; tags.push({ text: os, at: V(x(k), 0.08, z(k) + 0.7), from: 0.05 + k * 0.05 }, { text: py, cls: 'bronze', at: V(x(k), -0.32, z(k) + 0.7), from: 0.05 + k * 0.05 });
    for (let i = 0; i < n; i++) pearls.setColorAt(k * n + i, color(os === 'Windows' ? 0xa8382e : os === 'macOS' ? 0xb0713f : C.ivory));
  });
  g.add(pearls);
  return { group: g, tags, look: [0, 2.6, 15.2], update(u) {
    for (let k = 0; k < m; k++) for (let i = 0; i < n; i++) { const f = i / n, t = ease(u, 0.05 + f * 0.6 + k * 0.03, 0.12 + f * 0.6 + k * 0.03), a = i * TAU / 13.5 + u * 0.6; pearls.put(k * n + i, x(k) + Math.cos(a) * 0.31 * (1 + (1 - t) * 1.5), 0.72 + f * 4.2, z(k) + Math.sin(a) * 0.31 * (1 + (1 - t) * 1.5), t); }
    pearls.done();
  } };
}
