/* Visor del modelo 3D. Carga el GLB indicado en data-glb cuando la sección
   se acerca a la pantalla y dibuja solo cuando algo cambia. Para publicar un
   modelo nuevo basta con cambiar el archivo (ver src/versiones.yaml). */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const caja = document.querySelector('.visor');
const estado = caja?.querySelector('.estado');
const sinMovimiento = matchMedia('(prefers-reduced-motion: reduce)').matches;

function iniciar() {
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  } catch {
    estado.textContent = caja.dataset.lError; return;
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  caja.prepend(renderer.domElement);

  const escena = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  escena.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  escena.environmentIntensity = 0.3;

  // luz rasante desde arriba a la izquierda: hace legibles las incisiones
  const rasante = new THREE.DirectionalLight(0xfff1df, 3.2);
  rasante.position.set(-0.12, 0.09, 0.05);
  escena.add(rasante, new THREE.HemisphereLight(0xd9dcf0, 0x1a1c28, 0.35));

  const camara = new THREE.PerspectiveCamera(30, 1, 0.001, 2);
  const controles = new OrbitControls(camara, renderer.domElement);
  controles.enableDamping = true;
  controles.minDistance = 0.05;
  controles.maxDistance = 0.4;
  controles.autoRotateSpeed = 1.6;
  const inicial = { pos: new THREE.Vector3(0.02, 0.022, 0.17), objetivo: new THREE.Vector3() };

  let pendiente = true;
  const pedir = () => { pendiente = true; };
  controles.addEventListener('change', pedir);

  function tam() {
    const w = caja.clientWidth, h = caja.clientHeight;
    renderer.setSize(w, h, false);
    camara.aspect = w / h; camara.updateProjectionMatrix(); pedir();
  }
  new ResizeObserver(tam).observe(caja);

  function bucle() {
    requestAnimationFrame(bucle);
    const mov = controles.update();
    if (mov || pendiente || controles.autoRotate) { renderer.render(escena, camara); pendiente = false; }
  }

  function reset() {
    camara.position.copy(inicial.pos); controles.target.copy(inicial.objetivo); controles.update(); pedir();
  }

  const bGirar = caja.querySelector('[data-accion=girar]');
  bGirar.addEventListener('click', () => {
    controles.autoRotate = !controles.autoRotate;
    bGirar.setAttribute('aria-pressed', controles.autoRotate);
  });
  caja.querySelector('[data-accion=reset]').addEventListener('click', reset);

  new GLTFLoader().load(caja.dataset.glb, (gltf) => {
    const obj = gltf.scene;
    const bb = new THREE.Box3().setFromObject(obj);
    obj.position.sub(bb.getCenter(new THREE.Vector3()));
    obj.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } });
    escena.add(obj);
    estado.remove();
    reset();
    if (!sinMovimiento) { controles.autoRotate = true; bGirar.setAttribute('aria-pressed', 'true'); }
    caja.dataset.listo = '1';
  }, (e) => {
    if (e.total) estado.textContent = `${caja.dataset.lCargando} ${Math.round(e.loaded / e.total * 100)} %`;
    else estado.textContent = `${caja.dataset.lCargando} ${(e.loaded / 1048576).toFixed(1)} MB`;
  }, () => { estado.textContent = caja.dataset.lError; });

  tam(); bucle();
  // permite revisar el visor sin animación (pruebas automáticas)
  window.__visor = { renderer, escena, camara, controles, render: () => renderer.render(escena, camara) };
}

if (caja) {
  const io = new IntersectionObserver((e) => {
    if (e.some((x) => x.isIntersecting)) { io.disconnect(); iniciar(); }
  }, { rootMargin: '400px' });
  io.observe(caja);
}
