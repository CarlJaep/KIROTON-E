// FitMirror Fitting_Viewer reference implementation (M4).
// Loads body.glb and a garment .glb at the same origin. Outfit_Tool output is
// metre-unit, Y-up glTF with the feet at y=0, so no alignment transform is applied.
// Plain Three.js so M2 can port it to React Three Fiber 1:1
// (<Canvas>, useGLTF, <OrbitControls makeDefault />).
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

export function createFittingViewer(container) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2)); // cap for Iris Xe
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf2f2f4);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8d8d99, 2.0));
  const key = new THREE.DirectionalLight(0xffffff, 2.2);
  key.position.set(1.5, 3, 2.5);
  scene.add(key);
  const rim = new THREE.DirectionalLight(0xffffff, 0.8);
  rim.position.set(-2, 2, -2);
  scene.add(rim);
  const grid = new THREE.GridHelper(2, 10, 0xc8c8d0, 0xdedee4);
  scene.add(grid);

  const camera = new THREE.PerspectiveCamera(35, 1, 0.01, 50);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.enablePan = false;
  controls.minDistance = 0.6;
  controls.maxDistance = 6;

  const loader = new GLTFLoader();
  let body = null;
  let garment = null;
  let garmentVisible = true;
  let garmentRequest = 0;
  const home = { position: new THREE.Vector3(0, 1.0, 4.2), target: new THREE.Vector3(0, 0.9, 0) };

  function resize() {
    const { clientWidth: w, clientHeight: h } = container;
    renderer.setSize(w, h, false);
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    camera.aspect = w / Math.max(h, 1);
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(container);
  resize();

  renderer.setAnimationLoop(() => {
    controls.update();
    renderer.render(scene, camera);
  });

  function dispose(object) {
    if (!object) return;
    scene.remove(object);
    object.traverse((node) => {
      if (!node.isMesh) return;
      node.geometry.dispose();
      for (const material of [node.material].flat()) {
        for (const value of Object.values(material)) if (value?.isTexture) value.dispose();
        material.dispose();
      }
    });
  }

  // Frame the body: distance so the full height fits the vertical FOV.
  function frame(object) {
    const box = new THREE.Box3().setFromObject(object);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const fov = THREE.MathUtils.degToRad(camera.fov);
    const distance = (size.y * 0.6) / Math.tan(fov / 2) + size.z;
    home.target.copy(center);
    home.position.set(center.x, center.y + size.y * 0.05, center.z + distance);
    resetView();
  }

  function resetView() {
    camera.position.copy(home.position);
    controls.target.copy(home.target);
    controls.update();
  }

  async function loadModel(url) {
    const gltf = await loader.loadAsync(url);
    return gltf.scene;
  }

  async function setGarment(url) {
    const request = ++garmentRequest;
    const next = url ? await loadModel(url) : null;
    if (request !== garmentRequest) { dispose(next); return; } // superseded
    dispose(garment);
    garment = next;
    if (garment) {
      garment.visible = garmentVisible;
      scene.add(garment);
    }
  }

  async function load({ bodyUrl, garmentUrl = null }) {
    const [nextBody] = await Promise.all([loadModel(bodyUrl), setGarment(garmentUrl)]);
    dispose(body);
    body = nextBody;
    scene.add(body);
    frame(body);
  }

  function toggleGarment(visible = !garmentVisible) {
    garmentVisible = visible;
    if (garment) garment.visible = visible;
    return garmentVisible;
  }

  return {
    load, setGarment, toggleGarment, resetView,
    get renderer() { return renderer; },
    dispose() {
      renderer.setAnimationLoop(null);
      dispose(body); dispose(garment);
      controls.dispose(); renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
