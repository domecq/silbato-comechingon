/* Visor del modelo 3D. Carga el modelo indicado en data-glb cuando la sección
   se acerca a la pantalla y dibuja solo cuando algo cambia.
   Formatos aceptados en data-glb:
     *.glb        binario glTF (sitio publicado)
     *.b64.txt    el mismo GLB en base64 (vista previa en claude.ai, que no
                  sirve .glb y no deja leer datos embebidos como data: URI)
   El modelo se lee antes de crear el contexto WebGL, así un error del modelo
   y un navegador sin WebGL dan mensajes distintos. */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const caja = document.querySelector('.visor');
const estado = caja?.querySelector('.estado');
const sinMovimiento = matchMedia('(prefers-reduced-motion: reduce)').matches;

function avisar(texto, fase, err) {
  estado.textContent = texto;
  caja.dataset.fase = fase;
  if (err) console.error('[visor3d]', fase, err);
}

async function leerModelo(src) {
  const r = await fetch(src);
  if (!r.ok) throw new Error(`HTTP ${r.status} al leer ${src}`);
  const total = +r.headers.get('content-length') || 0;
  const lector = r.body?.getReader();
  let datos;
  if (lector) {
    const partes = []; let leidos = 0;
    for (;;) {
      const { done, value } = await lector.read();
      if (done) break;
      partes.push(value); leidos += value.length;
      estado.textContent = total
        ? `${caja.dataset.lCargando} ${Math.round(leidos / total * 100)} %`
        : `${caja.dataset.lCargando} ${(leidos / 1048576).toFixed(1)} MB`;
    }
    datos = new Uint8Array(leidos);
    let o = 0; for (const p of partes) { datos.set(p, o); o += p.length; }
  } else {
    datos = new Uint8Array(await r.arrayBuffer());
  }
  if (src.endsWith('.b64.txt')) {
    const bin = atob(new TextDecoder().decode(datos).trim());
    datos = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) datos[i] = bin.charCodeAt(i);
  }
  return new GLTFLoader().parseAsync(datos.buffer, '');
}

function crearRenderer() {
  const prueba = document.createElement('canvas');
  if (!(prueba.getContext('webgl2') || prueba.getContext('webgl'))) return null;
  try { return new THREE.WebGLRenderer({ antialias: true, alpha: true }); } catch { return null; }
}

async function iniciar() {
  let gltf;
  try {
    gltf = await leerModelo(caja.dataset.glb);
  } catch (e) {
    avisar(caja.dataset.lErrorModelo, 'error-modelo', e); return;
  }
  caja.dataset.modelo = 'ok';

  const renderer = crearRenderer();
  if (!renderer) { avisar(caja.dataset.lErrorWebgl, 'sin-webgl'); return; }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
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
  const inicial = { pos: new THREE.Vector3(0, 0.01, 0.13), objetivo: new THREE.Vector3() };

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

  // Los modelos se guardan con la boca hacia arriba (+Y) y el frente hacia +Z.
  // Se muestran acostados, como en las figuras 2 a 5: boca a la izquierda,
  // extremo roto a la derecha, cara frontal hacia la cámara.
  const pieza = new THREE.Group();
  pieza.add(gltf.scene);
  pieza.rotation.z = Math.PI / 2;
  pieza.updateMatrixWorld(true);
  const bb = new THREE.Box3().setFromObject(pieza);
  pieza.position.sub(bb.getCenter(new THREE.Vector3()));
  escena.add(pieza);
  estado.remove();
  reset();
  if (!sinMovimiento) { controles.autoRotate = true; bGirar.setAttribute('aria-pressed', 'true'); }
  caja.dataset.listo = '1';
  caja.dataset.fase = 'listo';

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
