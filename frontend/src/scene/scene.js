// Three.js core viewport: renderer, camera, OrbitControls, lighting, presets, and 3D->screen projection.
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

const DAY_BG = new THREE.Color(0x0d1b2e);
const NIGHT_BG = new THREE.Color(0x050914);

export function createCampusScene(container, { onPick, onCameraChange } = {}) {
  const scene = new THREE.Scene();
  scene.background = DAY_BG.clone();
  scene.fog = new THREE.FogExp2(0x0d1b2e, 0.00045);

  const width = Math.max(container.clientWidth, 1);
  const height = Math.max(container.clientHeight, 1);

  const camera = new THREE.PerspectiveCamera(45, width / height, 1, 4500);
  camera.position.set(85, 290, 420);

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    powerPreference: 'high-performance',
    alpha: false,
  });
  renderer.setSize(width, height);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.domElement.style.display = 'block';
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  container.appendChild(renderer.domElement);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.screenSpacePanning = false;
  controls.minDistance = 35;
  controls.maxDistance = 1350;
  controls.maxPolarAngle = Math.PI * 0.465;
  controls.target.set(60, 0, 20);

  // Subtle infinite-feel ground plane beneath the campus plinth
  const baseGridGroup = new THREE.Group();
  const basePlane = new THREE.Mesh(
    new THREE.PlaneGeometry(3600, 3600),
    new THREE.MeshStandardMaterial({
      color: 0x091322,
      roughness: 0.96,
      metalness: 0.02,
    }),
  );
  basePlane.rotation.x = -Math.PI / 2;
  basePlane.position.y = -39;
  basePlane.receiveShadow = true;
  baseGridGroup.add(basePlane);

  const gridHelper = new THREE.GridHelper(2400, 48, 0x22d3ee, 0x1e293b);
  gridHelper.position.y = -38.5;
  gridHelper.material.transparent = true;
  gridHelper.material.opacity = 0.22;
  baseGridGroup.add(gridHelper);
  scene.add(baseGridGroup);

  // Lighting rig (balanced for textured photogrammetry / Hi3D GLBs)
  const hemiLight = new THREE.HemisphereLight(0xf0f9ff, 0x1e293b, 1.45);
  hemiLight.position.set(0, 500, 0);
  scene.add(hemiLight);

  const ambientLight = new THREE.AmbientLight(0xffffff, 0.55);
  scene.add(ambientLight);

  const sunLight = new THREE.DirectionalLight(0xfffbeb, 1.55);
  sunLight.position.set(260, 460, 310);
  sunLight.castShadow = true;
  sunLight.shadow.mapSize.set(2048, 2048);
  sunLight.shadow.camera.near = 50;
  sunLight.shadow.camera.far = 1400;
  const shadowExtent = 560;
  sunLight.shadow.camera.left = -shadowExtent;
  sunLight.shadow.camera.right = shadowExtent;
  sunLight.shadow.camera.top = shadowExtent;
  sunLight.shadow.camera.bottom = -shadowExtent;
  sunLight.shadow.bias = -0.0005;
  scene.add(sunLight);

  const fillLight = new THREE.DirectionalLight(0x93c5fd, 0.45);
  fillLight.position.set(-320, 240, -260);
  scene.add(fillLight);

  // Camera animation state
  let anim = null;
  let homePose = {
    position: new THREE.Vector3(85, 290, 420),
    target: new THREE.Vector3(60, 0, 20),
  };
  let viewMode = '3d';
  let nightMode = false;
  let quality = 'high';
  let pickTargets = [];

  function animateCameraTo(position, target, durationMs = 650) {
    anim = {
      startPos: camera.position.clone(),
      endPos: position.clone(),
      startTarget: controls.target.clone(),
      endTarget: target.clone(),
      startTime: performance.now(),
      duration: durationMs,
    };
  }

  function setHomeFromBounds(box3) {
    if (!box3 || box3.isEmpty()) return;
    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    box3.getCenter(center);
    box3.getSize(size);
    const radius = Math.max(size.x, size.z) * 0.52;
    const target = new THREE.Vector3(center.x + size.x * 0.04, Math.max(0, center.y), center.z + size.z * 0.06);
    const position = new THREE.Vector3(
      target.x + radius * 0.12,
      Math.max(120, radius * 0.62),
      target.z + Math.max(160, radius * 0.86),
    );
    homePose = { position, target };
    camera.position.copy(position);
    controls.target.copy(target);
    controls.maxDistance = Math.max(900, radius * 2.8);
    controls.update();
  }

  function setMode(mode) {
    viewMode = mode === '2d' ? '2d' : '3d';
    const target = controls.target.clone();
    const dist = Math.max(160, camera.position.distanceTo(target));
    if (viewMode === '2d') {
      controls.enableRotate = false;
      controls.mouseButtons = {
        LEFT: THREE.MOUSE.PAN,
        MIDDLE: THREE.MOUSE.DOLLY,
        RIGHT: THREE.MOUSE.PAN,
      };
      // Offset Z by 0.5m to avoid gimbal singularity straight down
      animateCameraTo(new THREE.Vector3(target.x, Math.max(260, dist * 1.05), target.z + 0.5), target);
    } else {
      controls.enableRotate = true;
      controls.mouseButtons = {
        LEFT: THREE.MOUSE.ROTATE,
        MIDDLE: THREE.MOUSE.DOLLY,
        RIGHT: THREE.MOUSE.PAN,
      };
      animateCameraTo(
        new THREE.Vector3(target.x + dist * 0.1, Math.max(120, dist * 0.58), target.z + dist * 0.78),
        target,
      );
    }
  }

  function setPreset(preset) {
    controls.enableRotate = preset !== 'top';
    if (preset === 'top') {
      viewMode = '2d';
      controls.mouseButtons = {
        LEFT: THREE.MOUSE.PAN,
        MIDDLE: THREE.MOUSE.DOLLY,
        RIGHT: THREE.MOUSE.PAN,
      };
      const t = homePose.target.clone();
      animateCameraTo(new THREE.Vector3(t.x, 620, t.z + 0.5), t, 700);
      return;
    }
    viewMode = '3d';
    controls.mouseButtons = {
      LEFT: THREE.MOUSE.ROTATE,
      MIDDLE: THREE.MOUSE.DOLLY,
      RIGHT: THREE.MOUSE.PAN,
    };
    if (preset === 'street') {
      // Low "walking height" view looking north at the current camera target (works for any campus)
      const t = controls.target.clone().setY(Math.max(0, controls.target.y) + 8);
      const p = new THREE.Vector3(t.x, t.y + 14, t.z + 120);
      animateCameraTo(p, t, 750);
    } else {
      // Isometric campus overview
      animateCameraTo(homePose.position, homePose.target, 700);
    }
  }

  function zoomBy(scaleFactor) {
    const offset = camera.position.clone().sub(controls.target);
    const len = THREE.MathUtils.clamp(offset.length() * scaleFactor, controls.minDistance, controls.maxDistance);
    offset.setLength(len);
    animateCameraTo(controls.target.clone().add(offset), controls.target.clone(), 260);
  }

  function rotateBy(deltaRad) {
    if (viewMode === '2d') return;
    const offset = camera.position.clone().sub(controls.target);
    const spherical = new THREE.Spherical().setFromVector3(offset);
    spherical.theta += deltaRad;
    offset.setFromSpherical(spherical);
    animateCameraTo(controls.target.clone().add(offset), controls.target.clone(), 280);
  }

  function resetView() {
    viewMode = '3d';
    controls.enableRotate = true;
    controls.mouseButtons = {
      LEFT: THREE.MOUSE.ROTATE,
      MIDDLE: THREE.MOUSE.DOLLY,
      RIGHT: THREE.MOUSE.PAN,
    };
    animateCameraTo(homePose.position, homePose.target, 650);
  }

  function focusWorldPoint(worldVec, distance = 155) {
    const target = worldVec.clone();
    if (viewMode === '2d') {
      animateCameraTo(new THREE.Vector3(target.x, Math.max(180, distance * 1.3), target.z + 0.4), target, 600);
      return;
    }
    const dir = camera.position.clone().sub(controls.target);
    dir.y = 0;
    if (dir.lengthSq() < 1) dir.set(0.15, 0, 1);
    dir.normalize();
    const pos = target
      .clone()
      .addScaledVector(dir, distance * 0.85)
      .add(new THREE.Vector3(0, Math.max(55, distance * 0.58), 0));
    animateCameraTo(pos, target, 650);
  }

  function setNightMode(enabled) {
    nightMode = !!enabled;
    if (nightMode) {
      scene.background.copy(NIGHT_BG);
      scene.fog.color.copy(NIGHT_BG);
      scene.fog.density = 0.00055;
      hemiLight.color.setHex(0x60a5fa);
      hemiLight.groundColor.setHex(0x090d16);
      hemiLight.intensity = 0.62;
      ambientLight.color.setHex(0x818cf8);
      ambientLight.intensity = 0.35;
      sunLight.color.setHex(0x93c5fd);
      sunLight.intensity = 0.72;
      renderer.toneMappingExposure = 0.92;
      basePlane.material.color.setHex(0x040812);
      gridHelper.material.opacity = 0.34;
    } else {
      scene.background.copy(DAY_BG);
      scene.fog.color.copy(DAY_BG);
      scene.fog.density = 0.00042;
      hemiLight.color.setHex(0xf0f9ff);
      hemiLight.groundColor.setHex(0x1e293b);
      hemiLight.intensity = 1.45;
      ambientLight.color.setHex(0xffffff);
      ambientLight.intensity = 0.55;
      sunLight.color.setHex(0xfffbeb);
      sunLight.intensity = 1.55;
      renderer.toneMappingExposure = 1.15;
      basePlane.material.color.setHex(0x091322);
      gridHelper.material.opacity = 0.22;
    }
  }

  function setQuality(level) {
    quality = level;
    const dpr = window.devicePixelRatio || 1;
    if (level === 'low') {
      renderer.setPixelRatio(Math.min(dpr, 1));
      renderer.shadowMap.enabled = false;
    } else if (level === 'medium') {
      renderer.setPixelRatio(Math.min(dpr, 1.35));
      renderer.shadowMap.enabled = true;
    } else {
      renderer.setPixelRatio(Math.min(dpr, 2));
      renderer.shadowMap.enabled = true;
    }
    sunLight.castShadow = renderer.shadowMap.enabled;
  }

  // Project a 3D world point to container CSS pixels
  const tempProj = new THREE.Vector3();
  function projectToScreen(worldPos) {
    tempProj.copy(worldPos).project(camera);
    const w = container.clientWidth || 1;
    const h = container.clientHeight || 1;
    const visible = tempProj.z >= -1 && tempProj.z <= 1;
    return {
      x: (tempProj.x * 0.5 + 0.5) * w,
      y: (-tempProj.y * 0.5 + 0.5) * h,
      visible,
      distance: camera.position.distanceTo(worldPos),
    };
  }

  // Pointer click picking (ignores camera drag gestures)
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let downPos = null;

  renderer.domElement.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    downPos = { x: e.clientX, y: e.clientY };
    anim = null; // user took manual control
  });

  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!downPos || e.button !== 0) return;
    const moved = Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y);
    downPos = null;
    if (moved > 6 || !onPick || !pickTargets.length) return;
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(pickTargets, true);
    if (hits.length > 0) {
      onPick(hits[0], raycaster.ray.clone());
    } else {
      onPick(null, raycaster.ray.clone());
    }
  });

  renderer.domElement.addEventListener(
    'wheel',
    () => {
      anim = null;
    },
    { passive: true },
  );

  // Resize handling
  const resizeObserver = new ResizeObserver(() => {
    const w = Math.max(container.clientWidth, 1);
    const h = Math.max(container.clientHeight, 1);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  });
  resizeObserver.observe(container);

  // Frame loop
  const frameCallbacks = new Set();
  let rafId = 0;
  function tick(now) {
    rafId = requestAnimationFrame(tick);
    if (anim) {
      const elapsed = now - anim.startTime;
      const rawT = Math.min(1, elapsed / anim.duration);
      const eased = 1 - Math.pow(1 - rawT, 3);
      camera.position.lerpVectors(anim.startPos, anim.endPos, eased);
      controls.target.lerpVectors(anim.startTarget, anim.endTarget, eased);
      if (rawT >= 1) anim = null;
    }
    controls.update();
    frameCallbacks.forEach((fn) => fn(now));
    renderer.render(scene, camera);
    if (onCameraChange) onCameraChange(camera, controls.target);
  }
  rafId = requestAnimationFrame(tick);

  return {
    scene,
    camera,
    renderer,
    controls,
    maxAnisotropy: renderer.capabilities.getMaxAnisotropy(),
    setPickTargets(targets) {
      pickTargets = targets;
    },
    onFrame(fn) {
      frameCallbacks.add(fn);
      return () => frameCallbacks.delete(fn);
    },
    setHomeFromBounds,
    setMode,
    getMode: () => viewMode,
    setPreset,
    zoomBy,
    rotateBy,
    resetView,
    focusWorldPoint,
    setNightMode,
    isNightMode: () => nightMode,
    setQuality,
    getQuality: () => quality,
    projectToScreen,
    dispose() {
      cancelAnimationFrame(rafId);
      resizeObserver.disconnect();
      controls.dispose();
      renderer.dispose();
    },
  };
}
