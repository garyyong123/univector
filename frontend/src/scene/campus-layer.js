// Campus 3D layer: loads the campus-wide GLB (campus.json "model", optional) as the 3D map, calibrates coordinates,
// provides terrain elevation raycasting, building footprint hit-testing/highlighting, and walkways.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export const FLOOR_HEIGHT = 4;

// CLAUDE.md coordinate rule: world.x = x (east), world.z = -y (north), world.y = floor * 4
export function campusToWorld(x, y, floor = 0, explode = 1) {
  return new THREE.Vector3(x, floor * FLOOR_HEIGHT * explode, -y);
}

export function worldToCampus(vec3) {
  return { x: vec3.x, y: -vec3.z };
}

function pointInPolygon(x, y, polygon) {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [xi, yi] = polygon[i];
    const [xj, yj] = polygon[j];
    const intersect = yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi + 1e-12) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

export function footprintCentroid(footprint) {
  let sx = 0;
  let sy = 0;
  for (const [x, y] of footprint) {
    sx += x;
    sy += y;
  }
  const n = Math.max(footprint.length, 1);
  return { x: sx / n, y: sy / n };
}

export function createCampusLayer(sceneCtx) {
  const root = new THREE.Group();
  root.name = 'campus-layer';
  sceneCtx.scene.add(root);

  const glbGroup = new THREE.Group();
  const buildingsGroup = new THREE.Group();
  const pathwaysGroup = new THREE.Group();
  const landscapeGroup = new THREE.Group();
  const maintenanceGroup = new THREE.Group();
  root.add(glbGroup, buildingsGroup, pathwaysGroup, landscapeGroup, maintenanceGroup);

  const loader = new GLTFLoader();
  const downRay = new THREE.Raycaster();
  const rayOrigin = new THREE.Vector3();
  const rayDir = new THREE.Vector3(0, -1, 0);

  let terrainMeshes = [];
  let surfaceCache = new Map();
  let buildingEntries = new Map(); // buildingId -> { building, centroid, mesh, outline, topY }
  let maintenanceZones = []; // [{ id, label, worldPos }]
  let selectedBuildingId = null;
  let currentHasMainGlb = false;
  let glbCacheUrl = null;
  let cachedGlbObject = null;

  function clearGroup(group) {
    while (group.children.length) {
      const child = group.children[0];
      group.remove(child);
    }
  }

  function loadGlbWithFallback(urls, onProgress) {
    let index = 0;
    return new Promise((resolve, reject) => {
      const tryNext = () => {
        if (index >= urls.length) {
          reject(new Error('Could not load 3D campus model.'));
          return;
        }
        const url = urls[index++];
        if (cachedGlbObject && glbCacheUrl === url) {
          resolve({ scene: cachedGlbObject.clone(true), url, cached: true });
          return;
        }
        loader.load(
          url,
          (gltf) => {
            cachedGlbObject = gltf.scene;
            glbCacheUrl = url;
            resolve({ scene: gltf.scene.clone(true), url, cached: false });
          },
          (evt) => {
            if (onProgress && evt.lengthComputable && evt.total > 0) {
              onProgress(evt.loaded / evt.total);
            }
          },
          () => tryNext(),
        );
      };
      tryNext();
    });
  }

  function prepareMainMapModel(modelScene) {
    modelScene.updateMatrixWorld(true);
    const rawBox = new THREE.Box3().setFromObject(modelScene);
    const rawSize = new THREE.Vector3();
    rawBox.getSize(rawSize);

    const wrapper = new THREE.Group();
    wrapper.add(modelScene);

    // Trimesh / photogrammetry campus GLBs have X=east, Y=north, Z=up (thin Z axis).
    // Rotating -90 deg around X maps: +X -> +X (east), +Z -> +Y (up), +Y -> -Z (north), matching CLAUDE.md!
    if (rawSize.z < rawSize.y * 0.4) {
      modelScene.rotation.x = -Math.PI / 2;
    }

    // Normalized unit-width campus reconstructions (width ~ 1.0) map 1 unit -> 1000 metres.
    const horizontalSpan = Math.max(rawSize.x, rawSize.y, rawSize.z);
    if (horizontalSpan > 0 && horizontalSpan <= 10) {
      const scale = 1000 / horizontalSpan;
      wrapper.scale.setScalar(scale);
    }

    const meshes = [];
    modelScene.traverse((node) => {
      if (!node.isMesh) return;
      if (node.geometry && !node.geometry.attributes.normal) {
        node.geometry.computeVertexNormals();
      }
      const mats = Array.isArray(node.material) ? node.material : [node.material];
      const tunedMats = mats.map((mat) => {
        if (!mat) return mat;
        const m = mat.clone();
        if (m.map) {
          m.map.colorSpace = THREE.SRGBColorSpace;
          m.map.anisotropy = Math.min(8, sceneCtx.maxAnisotropy || 4);
        }
        // Release heavy 8K metallicRoughness map & avoid dark metallic shading without HDRI envMap
        if (m.metalnessMap) m.metalnessMap = null;
        if (m.roughnessMap) m.roughnessMap = null;
        if ('metalness' in m) m.metalness = 0.04;
        if ('roughness' in m) m.roughness = 0.86;
        m.needsUpdate = true;
        return m;
      });
      node.material = Array.isArray(node.material) ? tunedMats : tunedMats[0];
      node.castShadow = true;
      node.receiveShadow = true;
      node.userData.isCampusTerrain = true;
      meshes.push(node);
    });

    wrapper.updateMatrixWorld(true);
    return { wrapper, meshes, bounds: new THREE.Box3().setFromObject(wrapper) };
  }

  // Height grid built once from the terrain vertices. Raycasting a ~2M-triangle photogrammetry
  // mesh costs ~0.2 s per ray (no BVH), so hundreds of samples froze the page for a minute.
  // Each cell keeps the highest vertex Y in it (= what a downward ray hits first).
  const HEIGHT_CELL = 2; // metres per grid cell
  let heightGrid = null; // { minX, minZ, cols, rows, data: Float32Array (NaN = empty) }

  function buildHeightGrid(meshes) {
    const box = new THREE.Box3();
    for (const m of meshes) {
      m.updateWorldMatrix(true, false);
      box.expandByObject(m);
    }
    if (box.isEmpty()) return null;
    const minX = box.min.x;
    const minZ = box.min.z;
    const cols = Math.max(1, Math.ceil((box.max.x - minX) / HEIGHT_CELL) + 1);
    const rows = Math.max(1, Math.ceil((box.max.z - minZ) / HEIGHT_CELL) + 1);
    const data = new Float32Array(cols * rows).fill(Number.NaN);
    const v = new THREE.Vector3();
    for (const m of meshes) {
      const pos = m.geometry?.attributes?.position;
      if (!pos) continue;
      for (let i = 0; i < pos.count; i++) {
        v.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
        const c = Math.floor((v.x - minX) / HEIGHT_CELL);
        const r = Math.floor((v.z - minZ) / HEIGHT_CELL);
        const idx = r * cols + c;
        const cur = data[idx];
        if (Number.isNaN(cur) || v.y > cur) data[idx] = v.y;
      }
    }
    return { minX, minZ, cols, rows, data };
  }

  // Nearest non-empty cell within a small ring; undefined when the grid has nothing nearby.
  function lookupHeight(worldX, worldZ) {
    const g = heightGrid;
    if (!g) return undefined;
    const c0 = Math.floor((worldX - g.minX) / HEIGHT_CELL);
    const r0 = Math.floor((worldZ - g.minZ) / HEIGHT_CELL);
    for (let ring = 0; ring <= 10; ring++) {
      let best;
      for (let dr = -ring; dr <= ring; dr++) {
        for (let dc = -ring; dc <= ring; dc++) {
          if (Math.max(Math.abs(dr), Math.abs(dc)) !== ring) continue;
          const r = r0 + dr;
          const c = c0 + dc;
          if (r < 0 || c < 0 || r >= g.rows || c >= g.cols) continue;
          const y = g.data[r * g.cols + c];
          if (!Number.isNaN(y) && (best === undefined || y > best)) best = y;
        }
      }
      if (best !== undefined) return best;
    }
    return undefined;
  }

  function getSurfaceY(worldX, worldZ) {
    if (!terrainMeshes.length) return 0;
    const key = `${Math.round(worldX)}:${Math.round(worldZ)}`;
    const cached = surfaceCache.get(key);
    if (cached !== undefined) return cached;
    let y = lookupHeight(worldX, worldZ);
    if (y === undefined) {
      // Outside the grid / a hole in the mesh: fall back to a real (slow) raycast.
      rayOrigin.set(worldX, 320, worldZ);
      downRay.set(rayOrigin, rayDir);
      const hits = downRay.intersectObjects(terrainMeshes, false);
      y = hits.length > 0 ? hits[0].point.y : 0;
    }
    if (surfaceCache.size > 20000) surfaceCache.clear();
    surfaceCache.set(key, y);
    return y;
  }

  function getCampusSurfaceY(campusX, campusY) {
    return getSurfaceY(campusX, -campusY);
  }

  function buildBuildingZones(buildings, hasMainGlb) {
    clearGroup(buildingsGroup);
    buildingEntries.clear();

    for (const b of buildings || []) {
      if (!Array.isArray(b.footprint) || b.footprint.length < 3) continue;
      const centroid = footprintCentroid(b.footprint);
      const cornerYs = hasMainGlb ? b.footprint.map(([fx, fy]) => getCampusSurfaceY(fx, fy)) : [0];
      const baseY = hasMainGlb ? THREE.MathUtils.clamp(Math.min(...cornerYs), -8, 10) : 0;
      const roofSample = hasMainGlb ? getCampusSurfaceY(centroid.x, centroid.y) : baseY + (b.height_m || 12);

      // Extrude footprint in XY then rotate -90 deg on X so (fx, fy) -> (worldX=fx, worldZ=-fy)
      const shape = new THREE.Shape();
      b.footprint.forEach(([fx, fy], idx) => {
        if (idx === 0) shape.moveTo(fx, fy);
        else shape.lineTo(fx, fy);
      });
      shape.closePath();

      const extrudeHeight = Math.max(b.height_m || 12, roofSample - baseY + 2, 6);
      const geom = new THREE.ExtrudeGeometry(shape, {
        depth: extrudeHeight,
        bevelEnabled: false,
      });
      geom.rotateX(-Math.PI / 2);

      // When map.glb is loaded, buildings already have photorealistic 3D geometry in map.glb,
      // so the footprint prism acts as an invisible click target + glowing cyan selection shell!
      const mat = new THREE.MeshStandardMaterial({
        color: hasMainGlb ? 0x22d3ee : 0x1e3a5f,
        emissive: hasMainGlb ? 0x0891b2 : 0x0f172a,
        emissiveIntensity: hasMainGlb ? 0.3 : 0.15,
        roughness: 0.55,
        metalness: 0.15,
        transparent: true,
        opacity: hasMainGlb ? 0.0 : 0.88,
        depthWrite: !hasMainGlb,
      });

      const mesh = new THREE.Mesh(geom, mat);
      mesh.position.y = baseY;
      mesh.userData.buildingId = b.id;
      buildingsGroup.add(mesh);

      const edgesGeom = new THREE.EdgesGeometry(geom);
      const outline = new THREE.LineSegments(
        edgesGeom,
        new THREE.LineBasicMaterial({
          color: 0x22d3ee,
          transparent: true,
          opacity: hasMainGlb ? 0.0 : 0.45,
        }),
      );
      outline.position.copy(mesh.position);
      buildingsGroup.add(outline);

      // Roof elevation on map.glb so labels & markers float cleanly above the real 3D roof
      const sampledPeak = hasMainGlb
        ? Math.max(roofSample + 4, baseY + Math.min(b.height_m || 14, 26))
        : baseY + extrudeHeight + 2;
      buildingEntries.set(b.id, {
        building: b,
        centroid,
        mesh,
        outline,
        hasMainGlb,
        topY: sampledPeak,
        baseY,
      });
    }
  }

  function buildPathwaysOverlay(campusData) {
    clearGroup(pathwaysGroup);
    clearGroup(landscapeGroup);
    if (!campusData) return;

    const nodesById = new Map((campusData.nodes || []).map((n) => [n.id, n]));
    const positions = [];

    for (const edge of campusData.edges || []) {
      if (edge.kind !== 'walk') continue;
      const a = nodesById.get(edge.from);
      const b = nodesById.get(edge.to);
      if (!a || !b || a.building || b.building) continue;
      // Optional edge.points describe a curved path (drawing only; routing uses length_m)
      const pts = [[a.x, a.y], ...(edge.points || []), [b.x, b.y]];
      for (let k = 0; k + 1 < pts.length; k++) {
        const [ax, ay] = pts[k];
        const [bx, by] = pts[k + 1];
        const steps = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / 10));
        for (let i = 0; i < steps; i++) {
          const x0 = THREE.MathUtils.lerp(ax, bx, i / steps);
          const y0 = THREE.MathUtils.lerp(ay, by, i / steps);
          const x1 = THREE.MathUtils.lerp(ax, bx, (i + 1) / steps);
          const y1 = THREE.MathUtils.lerp(ay, by, (i + 1) / steps);
          positions.push(x0, getCampusSurfaceY(x0, y0) + 0.65, -y0, x1, getCampusSurfaceY(x1, y1) + 0.65, -y1);
        }
      }
    }

    if (positions.length > 0) {
      const lineGeom = new THREE.BufferGeometry();
      lineGeom.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
      const lineMat = new THREE.LineBasicMaterial({
        color: 0x38bdf8,
        transparent: true,
        opacity: 0.35,
      });
      pathwaysGroup.add(new THREE.LineSegments(lineGeom, lineMat));
    }

  }

  function buildMaintenanceZones(campusData) {
    clearGroup(maintenanceGroup);
    maintenanceZones = [];
    const zones = campusData?.branding?.maintenance_zones;
    if (!Array.isArray(zones) || !zones.length) return;

    for (const z of zones) {
      if (!Array.isArray(z.polygon) || z.polygon.length < 3) continue;
      const shape = new THREE.Shape();
      z.polygon.forEach(([fx, fy], idx) => {
        if (idx === 0) shape.moveTo(fx, fy);
        else shape.lineTo(fx, fy);
      });
      shape.closePath();

      const center = Array.isArray(z.center) && z.center.length === 2
        ? { x: z.center[0], y: z.center[1] }
        : footprintCentroid(z.polygon);
      const sampleYs = z.polygon.map(([fx, fy]) => getCampusSurfaceY(fx, fy));
      sampleYs.push(getCampusSurfaceY(center.x, center.y));
      const minY = Math.min(...sampleYs);
      const maxY = Math.max(...sampleYs);
      const baseY = minY - 4;
      const shadeHeight = Math.max(24, maxY - baseY + 14);

      // Dark translucent shroud over both terrain and buildings inside the zone
      const geom = new THREE.ExtrudeGeometry(shape, { depth: shadeHeight, bevelEnabled: false });
      geom.rotateX(-Math.PI / 2);
      const mat = new THREE.MeshBasicMaterial({
        color: 0x03060d,
        transparent: true,
        opacity: 0.68,
        depthWrite: false,
        side: THREE.DoubleSide,
      });
      const mesh = new THREE.Mesh(geom, mat);
      mesh.position.y = baseY;
      mesh.renderOrder = 3;
      maintenanceGroup.add(mesh);

      // Subtle glowing perimeter border at top of the darkened zone
      const borderPts = z.polygon.map(([fx, fy]) => new THREE.Vector3(fx, baseY + shadeHeight + 0.3, -fy));
      borderPts.push(borderPts[0].clone());
      const borderGeom = new THREE.BufferGeometry().setFromPoints(borderPts);
      const borderMat = new THREE.LineBasicMaterial({
        color: 0xf59e0b,
        transparent: true,
        opacity: 0.85,
      });
      maintenanceGroup.add(new THREE.Line(borderGeom, borderMat));

      maintenanceZones.push({
        id: z.id || 'maintenance',
        label: z.label || { en: 'Under Maintenance', zh: '维护中', ms: 'Dalam Penyelenggaraan' },
        worldPos: new THREE.Vector3(center.x, baseY + shadeHeight + 12, -center.y),
      });
    }
  }

  function selectBuilding(buildingId) {
    selectedBuildingId = buildingId;
    for (const [id, entry] of buildingEntries) {
      const active = id === buildingId;
      if (entry.hasMainGlb) {
        entry.mesh.material.opacity = active ? 0.22 : 0.0;
        entry.outline.material.opacity = active ? 0.9 : 0.0;
      } else {
        entry.mesh.material.opacity = active ? 0.96 : 0.84;
        entry.mesh.material.color.setHex(active ? 0x0891b2 : 0x1e3a5f);
        entry.outline.material.opacity = active ? 0.95 : 0.45;
      }
    }
  }

  function setTerrainDimmed(dimmed, opacity = 0.5) {
    for (const mesh of terrainMeshes) {
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      for (const m of mats) {
        if (!m) continue;
        m.transparent = dimmed;
        m.opacity = dimmed ? opacity : 1.0;
        m.depthWrite = !(dimmed && opacity <= 0.15);
        m.needsUpdate = true;
      }
    }
  }

  function resolveBuildingAtHit(hit) {
    if (!hit) return null;
    let obj = hit.object;
    while (obj) {
      if (obj.userData?.buildingId) return obj.userData.buildingId;
      obj = obj.parent;
    }
    // Check if the 3D click point on map.glb falls inside or right next to a building footprint
    const { x, y } = worldToCampus(hit.point);
    for (const [id, entry] of buildingEntries) {
      if (pointInPolygon(x, y, entry.building.footprint)) return id;
    }
    let bestId = null;
    let bestDist = 30;
    for (const [id, entry] of buildingEntries) {
      const d = Math.hypot(x - entry.centroid.x, y - entry.centroid.y);
      if (d < bestDist) {
        bestDist = d;
        bestId = id;
      }
    }
    return bestId;
  }

  async function loadCampus(campusData, { onProgress } = {}) {
    clearGroup(glbGroup);
    terrainMeshes = [];
    heightGrid = null;
    surfaceCache.clear();
    selectedBuildingId = null;

    // Try static CDN asset first (used on Vercel for large >4.5MB GLBs), then Flask API fallback.
    const urls = [];
    if (campusData?.model && campusData?.slug) {
      urls.push(`/campus-assets/${encodeURIComponent(campusData.slug)}/models/${encodeURIComponent(campusData.model)}`);
      urls.push(`/api/campus/models/${encodeURIComponent(campusData.model)}?campus=${encodeURIComponent(campusData.slug)}`);
    }

    let bounds = null;
    let hasMainGlb = false;
    try {
      const loaded = await loadGlbWithFallback(urls, onProgress);
      const prepared = prepareMainMapModel(loaded.scene);
      glbGroup.add(prepared.wrapper);
      terrainMeshes = prepared.meshes;
      heightGrid = buildHeightGrid(terrainMeshes);
      bounds = prepared.bounds;
      hasMainGlb = true;
    } catch {
      hasMainGlb = false;
    }

    currentHasMainGlb = hasMainGlb;
    buildBuildingZones(campusData?.buildings || [], hasMainGlb);
    buildPathwaysOverlay(campusData);
    buildMaintenanceZones(campusData);

    if (!bounds || bounds.isEmpty()) {
      bounds = new THREE.Box3().setFromObject(buildingsGroup);
    }
    sceneCtx.setHomeFromBounds(bounds);
    sceneCtx.setPickTargets([...terrainMeshes, ...buildingsGroup.children.filter((c) => c.isMesh)]);

    return { bounds, hasMainGlb };
  }

  return {
    loadCampus,
    refreshCampusOverlays(campusData) {
      buildBuildingZones(campusData?.buildings || [], currentHasMainGlb);
      buildPathwaysOverlay(campusData);
      buildMaintenanceZones(campusData);
      sceneCtx.setPickTargets([...terrainMeshes, ...buildingsGroup.children.filter((c) => c.isMesh)]);
    },
    getMaintenanceZones: () => maintenanceZones,
    getSurfaceY,
    getCampusSurfaceY,
    getBuildingEntry: (id) => buildingEntries.get(id) || null,
    getBuildingEntries: () => buildingEntries,
    selectBuilding,
    getSelectedBuilding: () => selectedBuildingId,
    resolveBuildingAtHit,
    setTerrainDimmed,
    setCampusVisible(visible) {
      const show = !!visible;
      glbGroup.visible = show;
      buildingsGroup.visible = show;
      pathwaysGroup.visible = show;
      maintenanceGroup.visible = show;
    },
    setPathwaysVisible(visible) {
      pathwaysGroup.visible = !!visible;
    },
    setLandscapeVisible(visible) {
      landscapeGroup.visible = !!visible;
    },
  };
}
