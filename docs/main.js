import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Reflector } from 'three/addons/objects/Reflector.js';
import * as build from './scenes.js';

const { ease } = build, query = new URLSearchParams(location.search), capture = query.has('capture');
const [e, ci] = await Promise.all(['evidence.json', 'ci.json'].map(f => fetch(f).then(r => r.json())));
await Promise.all(['400 40px Cormorant', '400 16px "IBM Plex Mono"', '500 16px "IBM Plex Sans"'].map(f => document.fonts.load(f)));
const s = e.advisories.status, l = e.labelled, big = e.public.largest, num = x => x.toLocaleString('en'), dated = e.advisories.list.filter(a => a.date).length;
const paper = '<a href="https://arxiv.org/abs/2108.02922">Peng, Mathur and Narayanan</a>';

const CHAPTERS = [
  ['vault', 9, `<h2><em>${s.withdrawn}</em> of these ${e.advisories.total} datasets were taken back</h2><p>One slab for every entry on the list. The cracked ones have been withdrawn by the people who published or hosted them.</p>`],
  ['afterlife', 9, `<h2>Withdrawn in 2019, <em>still in use</em> in 2020</h2><p>Each sheet is a paper that used the data in the year after it was taken down.</p><small>A 20% sample of the literature, counted by ${paper}.</small>`],
  ['reading', 8, `<h2>It reads your code and <em>never runs it</em></h2><p>Two short files, three datasets nobody should be starting with. Each seal marks a line you would have to change.</p>`],
  ['folding', 9, `<h2>${num(big.files_naming_it)} files, <em>one</em> entry</h2><p>In one public repository with ${num(big.files)} files, this many name the same dataset. You hear about it once.</p>`],
  ['trays', 8, `<h2>${l.tp} caught, <em>${l.fn} missed</em></h2><p>${l.files} files from public repositories, each read and labelled. Three labels were corrected after the first scoring. Precision ${l.precision}%, recall ${l.recall}%.</p><small>95% intervals ${l.precision_ci.join(' to ')} and ${l.recall_ci.join(' to ')}.</small>`],
  ['rail', 8, `<h2>The bad news keeps <em>arriving</em></h2><p>${dated} entries carry a date from their source. The other ${e.advisories.total - dated} do not, and the tool says so.</p>`],
  ['colonnade', 9, `<h2>${num(ci.tests * ci.environments.length)} pearls, <em>none</em> missing</h2><p>${ci.tests} tests on ${ci.environments.length} machines. A pearl is a test that passed.</p>`],
].map(([id, seconds, html], i) => ({ id, seconds, html, side: i % 2 ? 'right' : 'left' }));
const N = CHAPTERS.length, data = { advisories: e.advisories, afterlife: e.afterlife, files: e.files, largest: big, labelled: l, ci };

const story = document.querySelector('#story'), intro = story.querySelector('section');
const sections = CHAPTERS.map(c => { const d = document.createElement('section'); d.className = c.side; d.innerHTML = c.html; return story.appendChild(d); });

// Without WebGL the constructor throws, and the chapters above stay on the page as ordinary text.
const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector('#gl'), antialias: true, preserveDrawingBuffer: capture, powerPreference: 'high-performance' });
document.body.classList.add('live'); if (capture) document.body.classList.add('capture');
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(34, 1, 0.5, 140);
scene.background = new THREE.Color(0x0b0807); scene.fog = new THREE.Fog(0x0b0807, 17, 40);

// A dark room with a few warm windows gives glass and metal something to reflect.
{ const room = new THREE.Scene(), panel = (x, y, z, w, h, c, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m); };
  room.background = new THREE.Color(0x0e0a08);
  panel(0, 9, 2, 9, 3, 0xffe3c0, 9); panel(-9, 3, 3, 1.4, 8, 0xffd2a4, 8); panel(9, 3, 3, 1.4, 8, 0xffefdd, 7); panel(0, 2, -9, 10, 1.2, 0xff8a5c, 2.4); panel(4, -2, 9, 5, 2, 0xffc89a, 2);
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(room, 0.02).texture; scene.environmentIntensity = 0.7; }

// The archive is a ring. The camera walks its inner circle, so no two rooms are joined by a cut.
const R = 34, STEP = Math.PI * 2 / N, bronze = new THREE.MeshPhysicalMaterial({ color: 0x8d5530, metalness: 1, roughness: 0.34, clearcoat: 0.4 });
const mirror = new Reflector(new THREE.CircleGeometry(80, 96), { textureWidth: 1280, textureHeight: 720, color: 0x777777 }); mirror.rotation.x = -Math.PI / 2; mirror.position.y = -0.02; scene.add(mirror);
// The mirrored picture runs right to left, so a camera that is shifted sideways has to be shifted the other way for it.
{ const reflect = mirror.onBeforeRender; mirror.onBeforeRender = (r, s, c) => { const p = c.projectionMatrix.elements; p[8] = -p[8]; reflect(r, s, c); p[8] = -p[8]; }; }
const floor = new THREE.Mesh(new THREE.CircleGeometry(80, 96), new THREE.MeshStandardMaterial({ color: 0x120d0a, roughness: 0.7, transparent: true, opacity: 0.84 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
for (let i = 0; i < N * 3; i++) { if (i % 3 === 0) continue; const a = (i / 3) * STEP, arch = new THREE.Group(), post = new THREE.CylinderGeometry(0.13, 0.17, 6, 20);
  for (const x of [-2.4, 2.4]) { const p = new THREE.Mesh(post, bronze); p.position.set(x, 3, 0); arch.add(p); }
  const top = new THREE.Mesh(new THREE.TorusGeometry(2.4, 0.13, 14, 60, Math.PI), bronze); top.position.y = 6; arch.add(top);
  arch.position.set(Math.sin(a) * (R + 13), 0, -Math.cos(a) * (R + 13)); arch.rotation.y = -a; scene.add(arch); }

// A soft pool of light stands behind every room.
const haze = (() => { const c = Object.assign(document.createElement('canvas'), { width: 256, height: 256 }), x = c.getContext('2d'), h = x.createRadialGradient(128, 128, 0, 128, 128, 128); h.addColorStop(0, 'rgba(150,84,52,.62)'); h.addColorStop(0.45, 'rgba(92,40,26,.26)'); h.addColorStop(1, 'rgba(40,16,10,0)'); x.fillStyle = h; x.fillRect(0, 0, 256, 256); const m = new THREE.CanvasTexture(c); m.colorSpace = THREE.SRGBColorSpace; return m; })();
CHAPTERS.forEach((c, i) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(24, 15), new THREE.MeshBasicMaterial({ map: haze, transparent: true, depthWrite: false, fog: false })), a = i * STEP; m.position.set(Math.sin(a) * (R + 8), 4, -Math.cos(a) * (R + 8)); m.rotation.y = -a; m.renderOrder = -1; scene.add(m); });

const sets = CHAPTERS.map((c, i) => { const set = build[c.id](data), a = i * STEP; set.group.position.set(Math.sin(a) * R, 0, -Math.cos(a) * R); set.group.rotation.y = -a; scene.add(set.group);
  set.nodes = set.tags.map(t => { const d = document.createElement('div'); d.className = t.cls ?? ''; d.textContent = t.text; return document.querySelector('#tags').appendChild(d); }); set.group.updateMatrixWorld(true); return set; });
const lamp = new THREE.SpotLight(0xffe2bd, 620, 40, 0.62, 0.7, 1.7), rim = new THREE.SpotLight(0xff7a50, 130, 40, 0.7, 1, 1.7);
lamp.castShadow = true; lamp.shadow.mapSize.set(2048, 2048); lamp.shadow.radius = 7; lamp.shadow.bias = -0.0004; lamp.shadow.normalBias = 0.03;
scene.add(lamp, lamp.target, rim, rim.target, new THREE.HemisphereLight(0xffe0c4, 0x1c0f0a, 0.35));

const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 })), lens = new BokehPass(scene, camera, { focus: 11, aperture: 0.0011, maxblur: 0.007 });
composer.addPass(new RenderPass(scene, camera)); composer.addPass(lens); composer.addPass(new UnrealBloomPass(new THREE.Vector2(1, 1), 0.16, 0.45, 1)); composer.addPass(new OutputPass());
const small = () => innerWidth <= 820;
function size() { const r = Math.min(devicePixelRatio, small() ? 1.5 : 2); renderer.setPixelRatio(r); composer.setPixelRatio(r); renderer.setSize(innerWidth, innerHeight, false); composer.setSize(innerWidth, innerHeight); }
addEventListener('resize', size); size();

const pointer = { x: 0, y: 0, sx: 0, sy: 0 }, v = new THREE.Vector3(), eye = new THREE.Vector3(), aim = new THREE.Vector3(), mix = THREE.MathUtils.lerp;
if (!capture) addEventListener('pointermove', p => { pointer.x = p.clientX / innerWidth - 0.5; pointer.y = p.clientY / innerHeight - 0.5; });

// `at` is a position on the ring, `us` says how far each scene has played, `sway` turns the camera a little.
function draw(at, us, { sway = 0, shift = null, close = 1, words = true } = {}) {
  const i = Math.min(N - 1, Math.floor(at)), k = Math.min(N - 1, i + 1), d = at - i, A = sets[i], B = sets[k], a = at * STEP, w = innerWidth, h = innerHeight;
  const wide = Math.max(1, (small() ? 1.13 : 1.85) / (w / h)), ly = mix(A.look[1], B.look[1], d), z = mix(A.look[2], B.look[2], d) * wide * close + Math.sin(d * Math.PI) * 3.5, lift = mix(A.lift ?? 0.7, B.lift ?? 0.7, d);
  const turn = a + (sway * 0.16 + pointer.sx * 0.12) * (R / 40);
  eye.set(Math.sin(a) * R - Math.sin(turn) * z, ly + lift - pointer.sy * 0.8, -Math.cos(a) * R + Math.cos(turn) * z); aim.set(Math.sin(a) * R, ly, -Math.cos(a) * R);
  camera.position.copy(eye); camera.lookAt(aim); camera.aspect = w / h;
  const side = j => (CHAPTERS[j].side === 'left' ? 0.225 : -0.225), push = small() ? 0 : shift ?? mix(side(i), side(k), ease(d));
  camera.setViewOffset(w, h, -push * w, small() ? h * 0.17 : 0, w, h); camera.updateProjectionMatrix(); camera.updateMatrixWorld();
  lamp.position.set(Math.sin(a) * (R - 6) + Math.cos(a) * 4, 13, -Math.cos(a) * (R - 6) + Math.sin(a) * 4); lamp.target.position.set(aim.x, 1.6, aim.z);
  rim.position.set(Math.sin(a) * (R + 7) - Math.cos(a) * 5, 7, -Math.cos(a) * (R + 7) - Math.sin(a) * 5); rim.target.position.copy(aim);
  lens.uniforms.focus.value = eye.distanceTo(aim) - 0.4;
  scene.fog.near = z + 5; scene.fog.far = z + 26;
  sets.forEach((set, j) => {
    set.group.visible = Math.abs(j - at) < 1.01; if (set.group.visible && set.last !== us(j)) set.update(set.last = us(j));
    const here = words ? 1 - ease(Math.abs(j - at), 0.02, 0.16) : 0;
    set.tags.forEach((t, q) => { const o = here * ease(us(j), t.from, t.from + 0.1); set.nodes[q].style.opacity = o; if (!o) return; v.copy(t.at).applyMatrix4(set.group.matrixWorld).project(camera); set.nodes[q].style.transform = `translate(${((v.x + 1) / 2 * w).toFixed(1)}px,${((1 - v.y) / 2 * h).toFixed(1)}px) translate(-50%,-50%)`; });
  });
  composer.render();
}
function text(which, opacity) { [intro, ...sections].forEach((n, j) => { const o = j - 1 === which ? opacity : 0; n.style.opacity = o; n.style.visibility = o > 0.01 ? 'visible' : 'hidden'; }); }

// One chapter plays for most of its stretch of scroll, then the camera walks on.
const HOLD = 0.68, UNITS = N - 1 + HOLD;
function travel(p, sway = 0) {
  const x = Math.min(p, 0.99999) * UNITS, i = Math.min(N - 1, Math.floor(x)), d = x - i, walk = i < N - 1 ? ease(d, HOLD, 1) : 0;
  draw(i + walk, j => (j < i ? 1 : j === i ? Math.min(1, d / HOLD * 1.12) : 0), { sway });
  text(walk > 0.5 ? i + 1 : i, walk > 0.5 ? ease(walk, 0.75, 1) : 1 - ease(walk, 0, 0.25));
}
const loop = t => (t < 0.72 ? t / 0.72 : t < 0.9 ? 1 : 1 - ease(t, 0.9, 1));

window.shot = {
  chapters: CHAPTERS.map(({ id, seconds }) => ({ id, seconds })),
  clip(id, t) { const i = CHAPTERS.findIndex(c => c.id === id); draw(i, j => (j === i ? loop(t) : 0), { sway: Math.sin(t * Math.PI * 2) }); text(i, 1); },
  journey(t) { travel(t, 0); },
  banner(t) { document.body.classList.add('banner'); draw(0, () => loop(t), { sway: Math.sin(t * Math.PI * 2), shift: 0.21, close: 0.95, words: false }); text(-1, 1); },
};

if (!capture) {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches, track = document.body.appendChild(document.createElement('div')); track.style.height = N * 230 + 'vh';
  let at = 0, last = '';
  const tick = () => {
    const top = scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight); at += (top - at) * (still ? 1 : 0.08);
    if (!still) { pointer.sx += (pointer.x - pointer.sx) * 0.05; pointer.sy += (pointer.y - pointer.sy) * 0.05; }
    const now = [at.toFixed(5), pointer.sx.toFixed(4), pointer.sy.toFixed(4), innerWidth, innerHeight].join();
    if (now !== last && !document.hidden) { last = now;
      if (at < 0.02) { draw(0, () => 0, { words: false }); text(-1, 1 - ease(at, 0.012, 0.02)); } else travel((at - 0.02) / 0.98); }
    requestAnimationFrame(tick);
  };
  tick();
}
window.ready = true;
