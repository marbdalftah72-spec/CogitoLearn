// الأفاتار (تاسك محمد): شخصية ثلاثية الأبعاد بتعبيرات وجه وحالة كلام.
// بيشتغل من غير أي ملف VRM — فيه شخصية احتياطية مبنية بالكود عشان الديمو
// ميقفش. لو عنده avatar.vrm: افتح avatar.html?vrm=assets/avatar.vrm
// ومعاه vendor/GLTFLoader.js و vendor/three-vrm.module.js.
import * as THREE from './vendor/three.module.js';

const params = new URLSearchParams(location.search);
const stateEl = document.getElementById('st');
const stage = document.getElementById('stage');

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x000000);

const camera = new THREE.PerspectiveCamera(30, window.innerWidth / window.innerHeight, 0.1, 100);
camera.position.set(0, 0.12, 5.4);
camera.lookAt(0, 0.05, 0);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
stage.appendChild(renderer.domElement);

scene.add(new THREE.AmbientLight(0xffffff, 0.55));
const key = new THREE.DirectionalLight(0xffffff, 1.15);
key.position.set(1.6, 2.2, 2.4);
scene.add(key);
const fill = new THREE.DirectionalLight(0x88aaff, 0.45);
fill.position.set(-2.2, 0.6, 1.4);
scene.add(fill);
const rim = new THREE.DirectionalLight(0xffffff, 0.5);
rim.position.set(0, 1.2, -2.5);
scene.add(rim);

const SKIN = 0xd9b79a;
const avatar = new THREE.Group();
scene.add(avatar);

const head = new THREE.Mesh(
  new THREE.SphereGeometry(0.62, 48, 48),
  new THREE.MeshStandardMaterial({ color: SKIN, roughness: 0.62, metalness: 0.02 })
);
head.scale.set(1, 1.08, 0.94);
avatar.add(head);

const neck = new THREE.Mesh(
  new THREE.CylinderGeometry(0.2, 0.24, 0.4, 24),
  new THREE.MeshStandardMaterial({ color: SKIN, roughness: 0.7 })
);
neck.position.y = -0.72;
avatar.add(neck);

const shoulders = new THREE.Mesh(
  new THREE.CapsuleGeometry(0.42, 0.7, 8, 24),
  new THREE.MeshStandardMaterial({ color: 0x223055, roughness: 0.85 })
);
shoulders.position.y = -1.45;
shoulders.rotation.z = Math.PI / 2;
avatar.add(shoulders);

const hair = new THREE.Mesh(
  new THREE.SphereGeometry(0.635, 40, 40, 0, Math.PI * 2, 0, Math.PI * 0.34),
  new THREE.MeshStandardMaterial({ color: 0x241a15, roughness: 0.92 })
);
hair.position.set(0, 0.1, -0.02);
hair.scale.set(1.02, 1.12, 1.0);
avatar.add(hair);

function eye(x) {
  const g = new THREE.Group();
  const white = new THREE.Mesh(
    new THREE.SphereGeometry(0.1, 24, 24),
    new THREE.MeshStandardMaterial({ color: 0xf7f7fa, roughness: 0.35 })
  );
  const pupil = new THREE.Mesh(
    new THREE.SphereGeometry(0.045, 20, 20),
    new THREE.MeshStandardMaterial({ color: 0x1b2430, roughness: 0.3 })
  );
  pupil.position.z = 0.07;
  g.add(white, pupil);
  g.position.set(x, 0.1, 0.52); g.scale.set(1, 1, 0.55);
  avatar.add(g);
  return g;
}
const eyeL = eye(-0.22);
const eyeR = eye(0.22);

function brow(x) {
  const b = new THREE.Mesh(
    new THREE.BoxGeometry(0.24, 0.045, 0.06),
    new THREE.MeshStandardMaterial({ color: 0x241a15, roughness: 0.9 })
  );
  b.position.set(x, 0.29, 0.56);
  avatar.add(b);
  return b;
}
const browL = brow(-0.22);
const browR = brow(0.22);

const mouth = new THREE.Mesh(
  new THREE.SphereGeometry(0.12, 24, 24),
  new THREE.MeshStandardMaterial({ color: 0x5a2530, roughness: 0.55 })
);
mouth.position.set(0, -0.22, 0.56);
mouth.scale.set(1.3, 0.18, 0.22);
avatar.add(mouth);

const EXPRESSIONS = {
  neutral:  { browY: 0.29, browTilt: 0, eyeScale: 1, mouthW: 1.4, mouthH: 0.2, mouthY: -0.22 },
  thinking: { browY: 0.3, browTilt: -0.28, eyeScale: 0.92, mouthW: 1.0, mouthH: 0.14, mouthY: -0.23 },
  speaking: { browY: 0.31, browTilt: 0.04, eyeScale: 1.02, mouthW: 1.4, mouthH: 0.42, mouthY: -0.22 },
  happy:    { browY: 0.32, browTilt: 0.12, eyeScale: 1.05, mouthW: 1.8, mouthH: 0.32, mouthY: -0.2 },
  confused: { browY: 0.33, browTilt: -0.4, eyeScale: 0.9, mouthW: 0.9, mouthH: 0.12, mouthY: -0.24 },
};

let current = Object.assign({}, EXPRESSIONS.neutral);
let target = Object.assign({}, EXPRESSIONS.neutral);
let sessionState = 'idle';
let speakingPhase = 0;

function setExpression(name) {
  target = Object.assign({}, EXPRESSIONS[name] || EXPRESSIONS.neutral);
}

function setState(state, expression) {
  sessionState = state || 'idle';
  stateEl.textContent = sessionState;
  if (expression) setExpression(expression);
  if (sessionState === 'listening') setExpression('neutral');
  if (sessionState === 'thinking') setExpression('thinking');
  if (sessionState === 'speaking') setExpression('speaking');
  if (sessionState === 'error') setExpression('confused');
}

function connectBus() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  const ws = new WebSocket(proto + '://' + location.host + '/ws');
  ws.onmessage = (ev) => {
    if (params.get('state')) return;
    try {
      const e = JSON.parse(ev.data);
      setState(e.state, e.expression);
    } catch (err) {}
  };
  ws.onclose = () => setTimeout(connectBus, 1500);
  ws.onerror = () => ws.close();
}
connectBus();

const forced = params.get('state');
if (forced) setState(forced, forced);

const clock = new THREE.Clock();
function lerp(a, b, t) { return a + (b - a) * t; }

function animate() {
  requestAnimationFrame(animate);
  const dt = clock.getDelta();
  const t = clock.elapsedTime;
  for (const k of Object.keys(target)) current[k] = lerp(current[k] || 0, target[k], Math.min(1, dt * 8));
  browL.position.y = browR.position.y = current.browY;
  browL.rotation.z = current.browTilt;
  browR.rotation.z = -current.browTilt;
  eyeL.scale.setScalar(current.eyeScale);
  eyeR.scale.setScalar(current.eyeScale);
  mouth.scale.x = current.mouthW;
  mouth.position.y = current.mouthY;
  if (sessionState === 'speaking') {
    speakingPhase += dt * 11;
    mouth.scale.y = 0.22 + Math.abs(Math.sin(speakingPhase)) * 0.7;
    head.rotation.x = Math.sin(speakingPhase * 0.5) * 0.03;
  } else {
    mouth.scale.y = lerp(mouth.scale.y, current.mouthH, 0.2);
    head.rotation.x = lerp(head.rotation.x, 0, 0.1);
  }
  avatar.position.y = Math.sin(t * 0.9) * 0.012;
  const blink = (Math.sin(t * 0.7) > 0.985) ? 0.15 : 1;
  eyeL.scale.y = current.eyeScale * blink;
  eyeR.scale.y = current.eyeScale * blink;
  renderer.render(scene, camera);
}
animate();

addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

(async () => {
  const vrmPath = params.get('vrm');
  if (!vrmPath) return;
  try {
    const [{ GLTFLoader }, { VRMLoaderPlugin }] = await Promise.all([
      import('./vendor/GLTFLoader.js'),
      import('./vendor/three-vrm.module.js'),
    ]);
    const loader = new GLTFLoader();
    loader.register((parser) => new VRMLoaderPlugin(parser));
    loader.load(vrmPath, (gltf) => {
      const vrm = gltf.userData.vrm;
      if (!vrm) return;
      avatar.visible = false;
      vrm.scene.position.y = -0.9;
      scene.add(vrm.scene);
      window.__vrm = vrm;
    });
  } catch (err) {
    console.warn('VRM غير متاح، الشخصية الاحتياطية شغالة:', err.message);
  }
})();
