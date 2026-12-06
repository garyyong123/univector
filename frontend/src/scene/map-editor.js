// Interactive 3D Map Editor (available in DEV_MODE or for admins).
// Lets the user:
//   - Add labels/footprints for unlabeled buildings by clicking on the 3D map
//   - Edit existing building names (EN/ZH/MS), categories, heights, positions, or delete them
//   - Draw new roads/lanes with multi-point curves (snapping to existing junctions)
//   - Reshape, reverse direction, toggle accessibility, or delete existing paths
//   - Move outdoor road junctions
// Every save persists via PUT /api/dev/campus_data (updates campus.json + DB + reloads campus).
import * as THREE from 'three';
import * as api from '../api.js';
import { GROUPS, categoryGroupsFor, groupIcon, groupLabel } from '../categories.js';
import { pickText } from '../i18n.js';
import { getState } from '../store.js';
import { clear, el, icon } from '../ui/dom.js';
import { footprintCentroid, worldToCampus } from './campus-layer.js';

const SNAP_RADIUS_M = 12;
const EDGE_PICK_DIST_M = 14;

function round1(n) {
  return Math.round(n * 10) / 10;
}

function rotateFootprint(footprint, deg) {
  if (!deg || !Array.isArray(footprint) || footprint.length < 3) return footprint;
  const rad = (deg * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const c = footprintCentroid(footprint);
  return footprint.map(([fx, fy]) => {
    const dx = fx - c.x;
    const dy = fy - c.y;
    return [round1(c.x + dx * cos - dy * sin), round1(c.y + dx * sin + dy * cos)];
  });
}

function measureFootprintBox(footprint) {
  if (!Array.isArray(footprint) || footprint.length < 3) {
    return { width: 34, length: 26, angleDeg: 0 };
  }
  if (footprint.length === 4) {
    const [p0, p1, p2] = footprint;
    const width = Math.max(4, round1(Math.hypot(p1[0] - p0[0], p1[1] - p0[1])));
    const length = Math.max(4, round1(Math.hypot(p2[0] - p1[0], p2[1] - p1[1])));
    const angleDeg = round1((Math.atan2(p1[1] - p0[1], p1[0] - p0[0]) * 180) / Math.PI);
    return { width, length, angleDeg };
  }
  const xs = footprint.map((p) => p[0]);
  const ys = footprint.map((p) => p[1]);
  return {
    width: Math.max(4, round1(Math.max(...xs) - Math.min(...xs))),
    length: Math.max(4, round1(Math.max(...ys) - Math.min(...ys))),
    angleDeg: 0,
  };
}

function buildBoxFootprint(cx, cy, width, length, angleDeg = 0) {
  const hw = Math.max(2, Number(width) || 34) / 2;
  const hl = Math.max(2, Number(length) || 26) / 2;
  const rad = ((Number(angleDeg) || 0) * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const corners = [
    [-hw, -hl],
    [hw, -hl],
    [hw, hl],
    [-hw, hl],
  ];
  return corners.map(([dx, dy]) => [
    round1(cx + dx * cos - dy * sin),
    round1(cy + dx * sin + dy * cos),
  ]);
}

function buildFloorsSpec(levelsCount, hasBasement = false) {
  const count = Math.max(1, Math.min(20, Math.round(Number(levelsCount) || 1)));
  const floors = [];
  const floor_labels = {};
  if (hasBasement) {
    floors.push(-1);
    floor_labels['-1'] = 'B';
  }
  for (let i = 0; i < count; i++) {
    floors.push(i);
    floor_labels[String(i)] = i === 0 ? 'G' : `L${i}`;
  }
  return { floors, floor_labels };
}

function polylineLength(pts) {
  let total = 0;
  for (let i = 0; i + 1 < pts.length; i++) {
    total += Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
  }
  return Math.max(1, Math.round(total * 10) / 10);
}

function distToSegment(px, py, ax, ay, bx, by) {
  const dx = bx - ax;
  const dy = by - ay;
  const lenSq = dx * dx + dy * dy;
  if (lenSq < 1e-6) return Math.hypot(px - ax, py - ay);
  const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / lenSq));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

function distToPolyline(px, py, pts) {
  let best = Infinity;
  for (let i = 0; i + 1 < pts.length; i++) {
    const d = distToSegment(px, py, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]);
    if (d < best) best = d;
  }
  return best;
}

function makeMultilingual(en, zh, ms, languages = ['zh', 'en', 'ms']) {
  const fallback = (en || zh || ms || '').trim();
  const obj = {};
  for (const lang of languages) {
    if (lang === 'en') obj.en = (en || fallback).trim();
    else if (lang === 'zh') obj.zh = (zh || fallback).trim();
    else if (lang === 'ms') obj.ms = (ms || fallback).trim();
  }
  return obj;
}

function uniqueId(prefix, existingSet) {
  let i = 1;
  while (existingSet.has(`${prefix}${i}`)) i++;
  return `${prefix}${i}`;
}

function cloneCampusPayload(data) {
  return {
    model: data.model ?? null,
    buildings: structuredClone(data.buildings || []),
    nodes: structuredClone(data.nodes || []),
    edges: structuredClone(data.edges || []),
  };
}

export function createMapEditor({ sceneCtx, campusLayer, indoorLayer, panelContainer, onDataSaved, onActiveChange, onFloorPlanMode }) {
  const editorGroup = new THREE.Group();
  editorGroup.name = 'map-editor-layer';
  editorGroup.visible = false;
  sceneCtx.scene.add(editorGroup);

  const roadsOverlay = new THREE.Group();
  const nodesOverlay = new THREE.Group();
  const footprintsOverlay = new THREE.Group();
  const draftOverlay = new THREE.Group();
  editorGroup.add(footprintsOverlay, roadsOverlay, nodesOverlay, draftOverlay);

  let active = false;
  let tool = 'edit-building'; // 'add-building' | 'edit-building' | 'draw-road' | 'edit-road' | 'move-node'
  let busy = false;
  let statusMsg = '';
  let statusKind = 'info'; // 'info' | 'ok' | 'err'

  // Tool states
  let newBuildingPos = null; // { x, y }
  let selectedBuildingId = null;
  let repositioningBuilding = false;
  let previewBox = null; // { width, length, height, angleDeg, dirty }

  function initPreviewBoxForBuilding(b) {
    if (!b) {
      previewBox = null;
      return;
    }
    const m = measureFootprintBox(b.footprint);
    previewBox = {
      width: m.width,
      length: m.length,
      height: Math.max(3, Number(b.height_m) || 20),
      angleDeg: m.angleDeg,
      dirty: false,
    };
  }
  let draftRoadPts = []; // [{ x, y, snapNodeId }]
  let draftRoadAccessible = true;
  let selectedEdgeIdx = null;
  let redrawingEdge = false;
  let redrawPts = []; // [[x, y], ...]
  let selectedNodeId = null;
  let movingSelectedNode = false;
  let quickDeletePoints = false;
  let levelY = null; // uniform elevation Y for all outdoor points & roads
  let selectedFloor = 0;
  let selectedRoomId = null;
  let movingRoomBox = false;
  let newRoomPos = null; // { x, y } on active floor slab
  let newRoomRotDeg = 0;
  let previewRoomRotDeg = null; // live rotation override for selectedRoomId

  function computeAutoLevelY() {
    const data = getCampusData();
    const ys = [];
    for (const n of data?.nodes || []) {
      if (n.building !== null) continue;
      ys.push(campusLayer.getCampusSurfaceY(n.x, n.y));
    }
    if (!ys.length) return 2.0;
    ys.sort((a, b) => a - b);
    const med = ys[Math.floor(ys.length / 2)];
    return Math.round((THREE.MathUtils.clamp(med, -10, 20) + 1.5) * 2) / 2;
  }

  function getLevelY() {
    if (levelY === null) {
      const saved = Number(localStorage.getItem('univector_editor_level_y'));
      levelY = Number.isFinite(saved) && localStorage.getItem('univector_editor_level_y') !== null
        ? saved
        : computeAutoLevelY();
    }
    return levelY;
  }

  function setLevelY(val) {
    const clamped = Math.round(THREE.MathUtils.clamp(Number(val) || 0, -30, 60) * 2) / 2;
    levelY = clamped;
    try {
      localStorage.setItem('univector_editor_level_y', String(clamped));
    } catch {
      // ignore storage errors
    }
    rebuild3DVisuals();
  }

  function clearGroup(g) {
    while (g.children.length) {
      const child = g.children[0];
      g.remove(child);
      if (child.geometry) child.geometry.dispose();
      if (child.material) {
        if (Array.isArray(child.material)) child.material.forEach((m) => m.dispose());
        else child.material.dispose();
      }
    }
  }

  function setStatus(msg, kind = 'info') {
    statusMsg = msg;
    statusKind = kind;
    renderPanel();
  }

  function getCampusData() {
    return getState().campusData;
  }

  function getLanguages() {
    return getCampusData()?.branding?.languages || ['zh', 'en', 'ms'];
  }

  function findNearestOutdoorNode(x, y, maxDist = SNAP_RADIUS_M) {
    const data = getCampusData();
    if (!data) return null;
    let best = null;
    let bestD = maxDist;
    for (const n of data.nodes || []) {
      if (n.building !== null) continue;
      const d = Math.hypot(n.x - x, n.y - y);
      if (d < bestD) {
        bestD = d;
        best = n;
      }
    }
    return best;
  }

  function findNearestOutdoorEdge(x, y, maxDist = EDGE_PICK_DIST_M) {
    const data = getCampusData();
    if (!data) return null;
    const nodesById = new Map((data.nodes || []).map((n) => [n.id, n]));
    let bestIdx = null;
    let bestD = maxDist;
    (data.edges || []).forEach((e, idx) => {
      if (e.kind !== 'walk') return;
      const a = nodesById.get(e.from);
      const b = nodesById.get(e.to);
      if (!a || !b || a.building || b.building) return;
      const pts = [[a.x, a.y], ...(e.points || []), [b.x, b.y]];
      const d = distToPolyline(x, y, pts);
      if (d < bestD) {
        bestD = d;
        bestIdx = idx;
      }
    });
    return bestIdx;
  }

  function edgePolyline(edge, nodesById) {
    const a = nodesById.get(edge.from);
    const b = nodesById.get(edge.to);
    if (!a || !b) return [];
    return [[a.x, a.y], ...(edge.points || []), [b.x, b.y]];
  }

  // ------------------------------------------------------------------ 3D visuals

  function makeDrapedTube(pts2d, color, radius = 1.1, yOffset = 0) {
    const baseY = getLevelY() + yOffset;
    const worldPts = [];
    for (let k = 0; k + 1 < pts2d.length; k++) {
      const [ax, ay] = pts2d[k];
      const [bx, by] = pts2d[k + 1];
      const segLen = Math.hypot(bx - ax, by - ay);
      const subs = Math.max(1, Math.ceil(segLen / 12));
      for (let s = k === 0 ? 0 : 1; s <= subs; s++) {
        const t = s / subs;
        const x = THREE.MathUtils.lerp(ax, bx, t);
        const y = THREE.MathUtils.lerp(ay, by, t);
        worldPts.push(new THREE.Vector3(x, baseY, -y));
      }
    }
    if (worldPts.length < 2) return null;
    const curve = new THREE.CatmullRomCurve3(worldPts, false, 'catmullrom', 0.08);
    const segs = Math.min(180, Math.max(12, worldPts.length * 3));
    const geom = new THREE.TubeGeometry(curve, segs, radius, 6, false);
    const mat = new THREE.MeshStandardMaterial({
      color,
      emissive: color,
      emissiveIntensity: 0.65,
      roughness: 0.35,
    });
    return { mesh: new THREE.Mesh(geom, mat), curve };
  }

  function rebuild3DVisuals() {
    clearGroup(footprintsOverlay);
    clearGroup(roadsOverlay);
    clearGroup(nodesOverlay);
    clearGroup(draftOverlay);
    if (!active) return;

    const data = getCampusData();
    if (!data) return;
    const nodesById = new Map((data.nodes || []).map((n) => [n.id, n]));

    // 1. Building footprint outlines (so user sees what is already labeled + live 3D box resize/height/rotation preview)
    for (const b of data.buildings || []) {
      if (!Array.isArray(b.footprint) || b.footprint.length < 3) continue;
      const isSelected = b.id === selectedBuildingId;
      const c = footprintCentroid(b.footprint);
      const fp = isSelected && previewBox?.dirty
        ? buildBoxFootprint(c.x, c.y, previewBox.width, previewBox.length, previewBox.angleDeg)
        : b.footprint;

      if (isSelected) {
        const boxH = Math.max(3, Number(previewBox?.height ?? b.height_m) || 20);
        const cornerYs = fp.map(([fx, fy]) => campusLayer.getCampusSurfaceY(fx, fy));
        const baseY = THREE.MathUtils.clamp(Math.min(...cornerYs), -8, 10);
        const shape = new THREE.Shape();
        fp.forEach(([fx, fy], idx) => {
          if (idx === 0) shape.moveTo(fx, fy);
          else shape.lineTo(fx, fy);
        });
        shape.closePath();
        const extrudeGeom = new THREE.ExtrudeGeometry(shape, { depth: boxH, bevelEnabled: false });
        extrudeGeom.rotateX(-Math.PI / 2);

        const fillMat = new THREE.MeshBasicMaterial({
          color: 0xfacc15,
          transparent: true,
          opacity: 0.24,
          side: THREE.DoubleSide,
          depthWrite: false,
        });
        const fillMesh = new THREE.Mesh(extrudeGeom, fillMat);
        fillMesh.position.y = baseY;
        footprintsOverlay.add(fillMesh);

        const edgesMesh = new THREE.LineSegments(
          new THREE.EdgesGeometry(extrudeGeom),
          new THREE.LineBasicMaterial({ color: 0xfacc15, transparent: true, opacity: 1.0 }),
        );
        edgesMesh.position.y = baseY;
        footprintsOverlay.add(edgesMesh);
      } else {
        const verts = [];
        for (let i = 0; i < fp.length; i++) {
          const [x, y] = fp[i];
          verts.push(new THREE.Vector3(x, campusLayer.getCampusSurfaceY(x, y) + 1.8, -y));
        }
        verts.push(verts[0].clone());
        const geom = new THREE.BufferGeometry().setFromPoints(verts);
        const mat = new THREE.LineBasicMaterial({
          color: 0x22d3ee,
          transparent: true,
          opacity: 0.7,
        });
        footprintsOverlay.add(new THREE.Line(geom, mat));
      }
    }

    // 2. Outdoor roads/paths + direction cones (all on uniform levelY)
    (data.edges || []).forEach((e, idx) => {
      if (e.kind !== 'walk') return;
      const a = nodesById.get(e.from);
      const b = nodesById.get(e.to);
      if (!a || !b || a.building || b.building) return;
      const pts = [[a.x, a.y], ...(e.points || []), [b.x, b.y]];
      const isSelected = idx === selectedEdgeIdx;
      const color = isSelected ? 0xfacc15 : e.accessible ? 0x38bdf8 : 0xf97316;
      const built = makeDrapedTube(pts, color, isSelected ? 1.55 : 0.95, isSelected ? 0.35 : 0);
      if (built) {
        roadsOverlay.add(built.mesh);
        // Midpoint directional arrow showing edge from -> to direction
        const mid = built.curve.getPointAt(0.5);
        const tangent = built.curve.getTangentAt(0.5);
        const coneGeom = new THREE.ConeGeometry(isSelected ? 2.4 : 1.6, isSelected ? 5.2 : 3.6, 8);
        coneGeom.rotateX(Math.PI / 2);
        const cone = new THREE.Mesh(
          coneGeom,
          new THREE.MeshBasicMaterial({ color: isSelected ? 0xffffff : color }),
        );
        cone.position.copy(mid);
        cone.position.y += 0.6;
        cone.lookAt(mid.clone().add(tangent));
        roadsOverlay.add(cone);
      }
    });

    // 3. Outdoor junction node spheres (all on uniform adjustable levelY)
    const ptY = getLevelY() + 0.4;
    const sphereGeom = new THREE.SphereGeometry(2.1, 12, 12);
    for (const n of data.nodes || []) {
      if (n.building !== null) continue;
      const isSelected = n.id === selectedNodeId;
      const color = isSelected ? 0xfacc15 : n.is_start_point ? 0xa855f7 : 0x10b981;
      const mat = new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: isSelected ? 1.0 : 0.55,
      });
      const mesh = new THREE.Mesh(sphereGeom.clone(), mat);
      mesh.position.set(n.x, ptY, -n.y);
      nodesOverlay.add(mesh);
    }

    // 4. Draft visuals (new building pin, drawn road polyline, or redrawn edge)
    if (tool === 'add-building' && newBuildingPos) {
      const sy = campusLayer.getCampusSurfaceY(newBuildingPos.x, newBuildingPos.y);
      const pin = new THREE.Mesh(
        new THREE.CylinderGeometry(1.2, 3.2, 14, 16),
        new THREE.MeshStandardMaterial({ color: 0x34d399, emissive: 0x10b981, emissiveIntensity: 0.9 }),
      );
      pin.position.set(newBuildingPos.x, sy + 7, -newBuildingPos.y);
      draftOverlay.add(pin);
    }

    if (tool === 'draw-road' && draftRoadPts.length > 0) {
      const pts2d = draftRoadPts.map((p) => [p.x, p.y]);
      if (pts2d.length >= 2) {
        const built = makeDrapedTube(pts2d, 0x34d399, 1.45, 0.5);
        if (built) draftOverlay.add(built.mesh);
      }
      for (const p of draftRoadPts) {
        const dot = new THREE.Mesh(
          new THREE.SphereGeometry(2.2, 12, 12),
          new THREE.MeshBasicMaterial({ color: p.snapNodeId ? 0xfacc15 : 0xffffff }),
        );
        dot.position.set(p.x, getLevelY() + 0.8, -p.y);
        draftOverlay.add(dot);
      }
    }

    if (tool === 'edit-road' && redrawingEdge && selectedEdgeIdx !== null) {
      const edge = data.edges?.[selectedEdgeIdx];
      const a = edge ? nodesById.get(edge.from) : null;
      const b = edge ? nodesById.get(edge.to) : null;
      if (a && b) {
        const preview = [[a.x, a.y], ...redrawPts, [b.x, b.y]];
        const built = makeDrapedTube(preview, 0x34d399, 1.6, 0.6);
        if (built) draftOverlay.add(built.mesh);
        for (const [wx, wy] of redrawPts) {
          const dot = new THREE.Mesh(
            new THREE.SphereGeometry(2.1, 12, 12),
            new THREE.MeshBasicMaterial({ color: 0xffffff }),
          );
          dot.position.set(wx, getLevelY() + 0.8, -wy);
          draftOverlay.add(dot);
        }
      }
    }

    if (tool === 'classrooms' && indoorLayer) {
      const b = (data.buildings || []).find((item) => item.id === selectedBuildingId) || null;
      if (b) {
        // Hide 3D building exterior / terrain & outdoor overlays so only the clean floor plan is visible
        clearGroup(footprintsOverlay);
        clearGroup(roadsOverlay);
        clearGroup(nodesOverlay);
        campusLayer.setCampusVisible?.(false);
        onFloorPlanMode?.(true);

        const floors = Array.isArray(b.floors) && b.floors.length ? b.floors : [0];
        if (!floors.includes(selectedFloor)) selectedFloor = floors[0];
        const roomRotationsOverride =
          selectedRoomId && previewRoomRotDeg !== null ? { [selectedRoomId]: previewRoomRotDeg } : undefined;
        indoorLayer.render(b, data, {
          floor: selectedFloor,
          exploded: true,
          selectedNodeId: selectedRoomId,
          roomRotationsOverride,
        });
        if (newRoomPos) {
          const fy = indoorLayer.floorWorldY(b.id, selectedFloor);
          const boxGeom = new THREE.BoxGeometry(8, 2.6, 6.5);
          const previewBoxMesh = new THREE.Mesh(
            boxGeom,
            new THREE.MeshStandardMaterial({
              color: 0x34d399,
              emissive: 0x10b981,
              emissiveIntensity: 0.8,
              transparent: true,
              opacity: 0.85,
            }),
          );
          previewBoxMesh.position.set(newRoomPos.x, fy + 1.75, -newRoomPos.y);
          previewBoxMesh.rotation.y = ((Number(newRoomRotDeg) || 0) * Math.PI) / 180;
          draftOverlay.add(previewBoxMesh);
        }
      } else {
        campusLayer.setCampusVisible?.(true);
        onFloorPlanMode?.(false);
        indoorLayer.clear();
      }
    } else if (indoorLayer && active) {
      campusLayer.setCampusVisible?.(true);
      onFloorPlanMode?.(false);
      indoorLayer.clear();
    }
  }

  // ------------------------------------------------------------------ persist helper

  async function persistPayload(payload, successMessage) {
    busy = true;
    setStatus('Saving to campus.json & database…', 'info');
    try {
      const saved = await api.saveCampusData(payload);
      busy = false;
      statusMsg = successMessage;
      statusKind = 'ok';
      if (onDataSaved) onDataSaved(saved);
      rebuild3DVisuals();
      renderPanel();
      return true;
    } catch (err) {
      busy = false;
      setStatus(`Save failed: ${err.message}`, 'err');
      return false;
    }
  }

  // ------------------------------------------------------------------ 3D click handler

  function handlePick(hit, ray) {
    if (!active || busy) return false;

    if (tool === 'classrooms') {
      const data = getCampusData();
      const b = (data?.buildings || []).find((item) => item.id === selectedBuildingId);
      if (!b || !indoorLayer) {
        if (hit) {
          const bid = campusLayer.resolveBuildingAtHit(hit);
          if (bid) {
            selectedBuildingId = bid;
            selectedRoomId = null;
            movingRoomBox = false;
            newRoomPos = null;
            const bObj = (data?.buildings || []).find((item) => item.id === bid);
            selectedFloor = bObj?.floors?.[0] ?? 0;
            rebuild3DVisuals();
            renderPanel();
          }
        }
        return true;
      }
      // Intersect ray with the exact horizontal plane of the exploded floor slab
      const fy = indoorLayer.floorWorldY(b.id, selectedFloor) + 0.5;
      let rx = null;
      let ry = null;
      if (ray) {
        const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -fy);
        const pt = new THREE.Vector3();
        if (ray.intersectPlane(plane, pt)) {
          rx = round1(pt.x);
          ry = round1(-pt.z);
        }
      }
      if (rx === null && hit) {
        const c = worldToCampus(hit.point);
        rx = round1(c.x);
        ry = round1(c.y);
      }
      if (rx === null) return true;

      if (movingRoomBox && selectedRoomId) {
        moveClassroomTo(selectedRoomId, rx, ry);
        return true;
      }

      // Check if clicking an existing classroom box on this floor
      const floorRooms = (data.nodes || []).filter(
        (n) => n.building === b.id && n.floor === selectedFloor && n.type === 'room',
      );
      let hitRoom = null;
      let bestD = 7;
      for (const r of floorRooms) {
        const d = Math.hypot(r.x - rx, r.y - ry);
        if (d < bestD) {
          bestD = d;
          hitRoom = r;
        }
      }
      if (hitRoom) {
        selectedRoomId = hitRoom.id;
        previewRoomRotDeg = Number(data.branding?.room_rotations?.[hitRoom.id]) || 0;
        movingRoomBox = false;
        newRoomPos = null;
        setStatus(`Selected classroom "${pickText(hitRoom.name) || hitRoom.id}".`, 'info');
        rebuild3DVisuals();
      } else {
        newRoomPos = { x: rx, y: ry };
        selectedRoomId = null;
        previewRoomRotDeg = null;
        movingRoomBox = false;
        setStatus(`Floor position (${rx}, ${ry}) picked. Enter classroom name and click Add Classroom.`, 'info');
        rebuild3DVisuals();
      }
      return true;
    }

    if (!hit) return false;
    const { x, y } = worldToCampus(hit.point);
    const rx = round1(x);
    const ry = round1(y);

    if (tool === 'add-building') {
      newBuildingPos = { x: rx, y: ry };
      setStatus(`Location picked (${rx}, ${ry}). Fill in the name and click Save Building.`, 'info');
      rebuild3DVisuals();
      return true;
    }

    if (tool === 'edit-building') {
      if (repositioningBuilding && selectedBuildingId) {
        moveSelectedBuildingTo(rx, ry);
        return true;
      }
      const bid = campusLayer.resolveBuildingAtHit(hit);
      if (bid) {
        selectedBuildingId = bid;
        const bObj = (getCampusData()?.buildings || []).find((item) => item.id === bid);
        initPreviewBoxForBuilding(bObj);
        campusLayer.selectBuilding(bid);
        setStatus(`Selected building ${bid}.`, 'info');
        rebuild3DVisuals();
      } else {
        setStatus('No labeled building at that spot. Pick one from the list or switch to Add Building.', 'info');
      }
      return true;
    }

    if (tool === 'draw-road') {
      const snap = findNearestOutdoorNode(rx, ry);
      const pt = snap ? { x: snap.x, y: snap.y, snapNodeId: snap.id } : { x: rx, y: ry, snapNodeId: null };
      draftRoadPts.push(pt);
      setStatus(
        snap
          ? `Snapped to junction ${snap.id} (${draftRoadPts.length} pts).`
          : `Added point (${rx}, ${ry}) (${draftRoadPts.length} pts).`,
        'info',
      );
      rebuild3DVisuals();
      return true;
    }

    if (tool === 'edit-road') {
      if (redrawingEdge && selectedEdgeIdx !== null) {
        redrawPts.push([rx, ry]);
        setStatus(`Added waypoint (${rx}, ${ry}). Click Apply New Path when done.`, 'info');
        rebuild3DVisuals();
        return true;
      }
      const idx = findNearestOutdoorEdge(rx, ry);
      if (idx !== null) {
        selectedEdgeIdx = idx;
        redrawingEdge = false;
        redrawPts = [];
        const e = getCampusData().edges[idx];
        setStatus(`Selected road ${e.from} → ${e.to} (${e.length_m}m).`, 'info');
        rebuild3DVisuals();
      } else {
        setStatus('Click closer to a cyan/orange road line to select it.', 'info');
      }
      return true;
    }

    if (tool === 'move-node') {
      if (movingSelectedNode && selectedNodeId) {
        moveSelectedNodeTo(rx, ry);
        return true;
      }
      const nearest = findNearestOutdoorNode(rx, ry, 20);
      if (nearest) {
        if (quickDeletePoints) {
          deleteOutdoorNode(nearest.id);
        } else {
          selectedNodeId = nearest.id;
          movingSelectedNode = false;
          setStatus(`Selected point ${nearest.id}. Click Move or Delete below.`, 'info');
          rebuild3DVisuals();
        }
      } else {
        setStatus('Click closer to a green dot (or pick one from the list).', 'info');
      }
      return true;
    }

    return true;
  }

  // ------------------------------------------------------------------ mutation actions

  async function saveNewBuilding({ id, en, zh, ms, category, width, depth, height, floorsCount, autoConnect }) {
    const data = getCampusData();
    if (!data || !newBuildingPos) return;
    const payload = cloneCampusPayload(data);
    const existingBIds = new Set(payload.buildings.map((b) => b.id));
    const existingNIds = new Set(payload.nodes.map((n) => n.id));

    const bid = (id || '').trim() || uniqueId('BLDG_', existingBIds);
    if (existingBIds.has(bid)) {
      setStatus(`Building ID "${bid}" already exists. Choose a different ID.`, 'err');
      return;
    }
    if (!en.trim() && !zh.trim() && !ms.trim()) {
      setStatus('Please enter a building name in at least one language.', 'err');
      return;
    }

    const hw = Math.max(4, Number(width) || 34) / 2;
    const hd = Math.max(4, Number(depth) || 26) / 2;
    const h = Math.max(3, Number(height) || 20);
    const cx = newBuildingPos.x;
    const cy = newBuildingPos.y;
    const langs = getLanguages();
    const nameObj = makeMultilingual(en, zh, ms, langs);
    const { floors, floor_labels } = buildFloorsSpec(floorsCount, false);

    // Counter-clockwise rectangular footprint centered on the clicked point
    const footprint = [
      [round1(cx - hw), round1(cy - hd)],
      [round1(cx + hw), round1(cy - hd)],
      [round1(cx + hw), round1(cy + hd)],
      [round1(cx - hw), round1(cy + hd)],
    ];

    payload.buildings.push({
      id: bid,
      name: nameObj,
      category: category || 'academic',
      footprint,
      floors,
      floor_labels,
      height_m: h,
      has_indoor: floors.length > 1,
      model: null,
      rotation_deg: 0,
    });

    // Create ground-floor entrance + outdoor door node so routing & navigation work immediately
    const entId = uniqueId(`${bid}_ent_`, existingNIds);
    existingNIds.add(entId);
    const outId = uniqueId(`OUT_${bid}_`, existingNIds);
    existingNIds.add(outId);

    const doorX = round1(cx);
    const doorY = round1(cy - hd);
    const outY = round1(cy - hd - 5);

    payload.nodes.push({
      id: entId,
      type: 'entrance',
      building: bid,
      floor: 0,
      x: doorX,
      y: doorY,
      name: makeMultilingual(
        `${nameObj.en || bid} Entrance`,
        `${nameObj.zh || bid} 入口`,
        `Pintu Masuk ${nameObj.ms || bid}`,
        langs,
      ),
    });

    payload.nodes.push({
      id: outId,
      type: 'outdoor',
      building: null,
      floor: 0,
      x: doorX,
      y: outY,
    });

    payload.edges.push({
      from: entId,
      to: outId,
      kind: 'door',
      length_m: 5,
      accessible: true,
    });

    if (autoConnect) {
      let nearest = null;
      let bestD = Infinity;
      for (const n of payload.nodes) {
        if (n.building !== null || n.id === outId) continue;
        const d = Math.hypot(n.x - doorX, n.y - outY);
        if (d < bestD) {
          bestD = d;
          nearest = n;
        }
      }
      if (nearest) {
        payload.edges.push({
          from: outId,
          to: nearest.id,
          kind: 'walk',
          length_m: Math.max(1, round1(bestD)),
          accessible: true,
        });
      }
    }

    const ok = await persistPayload(payload, `Added building "${pickText(nameObj)}" (${bid}).`);
    if (ok) {
      newBuildingPos = null;
      selectedBuildingId = bid;
      rebuild3DVisuals();
      renderPanel();
    }
  }

  async function saveEditedBuilding({ en, zh, ms, category, width, length, height, floorsCount, hasBasement, angleDeg, boxDirty }) {
    const data = getCampusData();
    if (!data || !selectedBuildingId) return;
    if (!en.trim() && !zh.trim() && !ms.trim()) {
      setStatus('Please enter a building name in at least one language.', 'err');
      return;
    }
    const payload = cloneCampusPayload(data);
    const b = payload.buildings.find((item) => item.id === selectedBuildingId);
    if (!b) return;
    b.name = makeMultilingual(en, zh, ms, getLanguages());
    b.category = category || b.category;
    const h = Number(height);
    if (Number.isFinite(h) && h > 0) b.height_m = round1(h);

    // Update floors / levels and keep any existing indoor nodes on valid floors
    const { floors, floor_labels } = buildFloorsSpec(floorsCount, hasBasement);
    b.floors = floors;
    b.floor_labels = floor_labels;
    if (floors.length > 1) b.has_indoor = true;
    const floorSet = new Set(floors);
    for (const n of payload.nodes) {
      if (n.building === b.id && !floorSet.has(n.floor)) {
        n.floor = floors.reduce((best, f) => (Math.abs(f - n.floor) < Math.abs(best - n.floor) ? f : best), floors[0]);
      }
    }

    // Apply box width, length, and rotation if edited
    if (boxDirty) {
      const c = footprintCentroid(b.footprint);
      b.footprint = buildBoxFootprint(c.x, c.y, width, length, angleDeg);
      b.rotation_deg = round1(((Number(angleDeg) || 0) % 360 + 360) % 360);
    }

    initPreviewBoxForBuilding(b);
    await persistPayload(payload, `Updated building "${pickText(b.name)}" (${floors.length} level${floors.length > 1 ? 's' : ''}).`);
  }

  async function moveSelectedBuildingTo(nx, ny) {
    const data = getCampusData();
    if (!data || !selectedBuildingId) return;
    const payload = cloneCampusPayload(data);
    const b = payload.buildings.find((item) => item.id === selectedBuildingId);
    if (!b) return;
    const c = footprintCentroid(b.footprint);
    const dx = nx - c.x;
    const dy = ny - c.y;
    b.footprint = b.footprint.map(([fx, fy]) => [round1(fx + dx), round1(fy + dy)]);
    for (const n of payload.nodes) {
      if (n.building === selectedBuildingId) {
        n.x = round1(n.x + dx);
        n.y = round1(n.y + dy);
      }
    }
    repositioningBuilding = false;
    await persistPayload(payload, `Moved building ${b.id} to (${nx}, ${ny}).`);
  }

  async function deleteSelectedBuilding() {
    const data = getCampusData();
    if (!data || !selectedBuildingId) return;
    const payload = cloneCampusPayload(data);
    const bid = selectedBuildingId;
    const removedNodes = new Set(payload.nodes.filter((n) => n.building === bid).map((n) => n.id));
    payload.buildings = payload.buildings.filter((b) => b.id !== bid);
    payload.nodes = payload.nodes.filter((n) => n.building !== bid);
    payload.edges = payload.edges.filter((e) => !removedNodes.has(e.from) && !removedNodes.has(e.to));
    selectedBuildingId = null;
    repositioningBuilding = false;
    await persistPayload(payload, `Deleted building ${bid}.`);
  }

  async function saveDrawnRoad() {
    const data = getCampusData();
    if (!data || draftRoadPts.length < 2) {
      setStatus('Click at least 2 points on the map to draw a road.', 'err');
      return;
    }
    const payload = cloneCampusPayload(data);
    const existingNIds = new Set(payload.nodes.map((n) => n.id));

    const first = draftRoadPts[0];
    const last = draftRoadPts[draftRoadPts.length - 1];

    let fromId = first.snapNodeId;
    if (!fromId || !existingNIds.has(fromId)) {
      fromId = uniqueId('OUT_pt_', existingNIds);
      existingNIds.add(fromId);
      payload.nodes.push({ id: fromId, type: 'outdoor', building: null, floor: 0, x: first.x, y: first.y });
    }

    let toId = last.snapNodeId;
    if (!toId || !existingNIds.has(toId) || toId === fromId) {
      toId = uniqueId('OUT_pt_', existingNIds);
      existingNIds.add(toId);
      payload.nodes.push({ id: toId, type: 'outdoor', building: null, floor: 0, x: last.x, y: last.y });
    }

    const midPts = draftRoadPts.slice(1, -1).map((p) => [p.x, p.y]);
    const fullPts = draftRoadPts.map((p) => [p.x, p.y]);
    const newEdge = {
      from: fromId,
      to: toId,
      kind: 'walk',
      length_m: polylineLength(fullPts),
      accessible: draftRoadAccessible,
    };
    if (midPts.length > 0) newEdge.points = midPts;
    payload.edges.push(newEdge);

    const ok = await persistPayload(payload, `Saved new road ${fromId} → ${toId} (${newEdge.length_m}m).`);
    if (ok) {
      draftRoadPts = [];
      rebuild3DVisuals();
      renderPanel();
    }
  }

  async function applyRedrawnEdge() {
    const data = getCampusData();
    if (!data || selectedEdgeIdx === null) return;
    const payload = cloneCampusPayload(data);
    const edge = payload.edges[selectedEdgeIdx];
    if (!edge) return;
    const nodesById = new Map(payload.nodes.map((n) => [n.id, n]));
    const a = nodesById.get(edge.from);
    const b = nodesById.get(edge.to);
    if (!a || !b) return;

    if (redrawPts.length > 0) edge.points = redrawPts.map(([x, y]) => [round1(x), round1(y)]);
    else delete edge.points;
    edge.length_m = polylineLength([[a.x, a.y], ...(edge.points || []), [b.x, b.y]]);

    redrawingEdge = false;
    redrawPts = [];
    await persistPayload(payload, `Updated path ${edge.from} → ${edge.to} (${edge.length_m}m).`);
  }

  async function reverseSelectedEdge() {
    const data = getCampusData();
    if (!data || selectedEdgeIdx === null) return;
    const payload = cloneCampusPayload(data);
    const edge = payload.edges[selectedEdgeIdx];
    if (!edge) return;
    const oldFrom = edge.from;
    edge.from = edge.to;
    edge.to = oldFrom;
    if (Array.isArray(edge.points) && edge.points.length) {
      edge.points = [...edge.points].reverse();
    }
    await persistPayload(payload, `Reversed direction: now ${edge.from} → ${edge.to}.`);
  }

  async function straightenSelectedEdge() {
    const data = getCampusData();
    if (!data || selectedEdgeIdx === null) return;
    const payload = cloneCampusPayload(data);
    const edge = payload.edges[selectedEdgeIdx];
    if (!edge) return;
    delete edge.points;
    const nodesById = new Map(payload.nodes.map((n) => [n.id, n]));
    const a = nodesById.get(edge.from);
    const b = nodesById.get(edge.to);
    if (a && b) edge.length_m = polylineLength([[a.x, a.y], [b.x, b.y]]);
    await persistPayload(payload, `Straightened path ${edge.from} → ${edge.to}.`);
  }

  async function toggleSelectedEdgeAccessible() {
    const data = getCampusData();
    if (!data || selectedEdgeIdx === null) return;
    const payload = cloneCampusPayload(data);
    const edge = payload.edges[selectedEdgeIdx];
    if (!edge) return;
    edge.accessible = !edge.accessible;
    await persistPayload(payload, `Path accessible set to ${edge.accessible ? 'Yes' : 'No'}.`);
  }

  async function deleteSelectedEdge() {
    const data = getCampusData();
    if (!data || selectedEdgeIdx === null) return;
    const payload = cloneCampusPayload(data);
    const removed = payload.edges[selectedEdgeIdx];
    payload.edges.splice(selectedEdgeIdx, 1);
    selectedEdgeIdx = null;
    redrawingEdge = false;
    redrawPts = [];
    await persistPayload(payload, `Deleted path ${removed.from} → ${removed.to}.`);
  }

  async function deleteAllOutdoorRoads() {
    const data = getCampusData();
    if (!data) return;
    const payload = cloneCampusPayload(data);
    const nodesById = new Map(payload.nodes.map((n) => [n.id, n]));
    const keptEdges = payload.edges.filter((e) => {
      if (e.kind !== 'walk') return true;
      const a = nodesById.get(e.from);
      const b = nodesById.get(e.to);
      return !(a && b && a.building === null && b.building === null);
    });
    const usedNodes = new Set();
    for (const e of keptEdges) {
      usedNodes.add(e.from);
      usedNodes.add(e.to);
    }
    const keptNodes = payload.nodes.filter(
      (n) => n.building !== null || Boolean(n.name) || usedNodes.has(n.id),
    );
    const removedCount = payload.edges.length - keptEdges.length;
    payload.edges = keptEdges;
    payload.nodes = keptNodes;
    selectedEdgeIdx = null;
    redrawingEdge = false;
    redrawPts = [];
    selectedNodeId = null;
    await persistPayload(payload, `Cleared ${removedCount} outdoor road(s). Ready to draw new roads.`);
  }

  async function moveSelectedNodeTo(nx, ny) {
    const data = getCampusData();
    if (!data || !selectedNodeId) return;
    const payload = cloneCampusPayload(data);
    const node = payload.nodes.find((n) => n.id === selectedNodeId);
    if (!node) return;
    node.x = nx;
    node.y = ny;
    const nodesById = new Map(payload.nodes.map((n) => [n.id, n]));
    for (const e of payload.edges) {
      if (e.from === selectedNodeId || e.to === selectedNodeId) {
        const pts = edgePolyline(e, nodesById);
        if (pts.length >= 2) e.length_m = polylineLength(pts);
      }
    }
    const movedId = selectedNodeId;
    selectedNodeId = null;
    movingSelectedNode = false;
    await persistPayload(payload, `Moved point ${movedId} to (${nx}, ${ny}).`);
  }

  async function deleteOutdoorNode(nodeId) {
    const data = getCampusData();
    if (!data || !nodeId) return;
    const payload = cloneCampusPayload(data);
    // Find any building entrance nodes that only connected outdoors through this node
    const orphanedEntrances = [];
    for (const e of payload.edges) {
      if (e.kind !== 'door') continue;
      if (e.from === nodeId) orphanedEntrances.push(e.to);
      else if (e.to === nodeId) orphanedEntrances.push(e.from);
    }
    payload.nodes = payload.nodes.filter((n) => n.id !== nodeId);
    payload.edges = payload.edges.filter((e) => e.from !== nodeId && e.to !== nodeId);
    // Re-attach orphaned building entrances to the nearest remaining outdoor node so routing still works
    const remainingOut = payload.nodes.filter((n) => n.building === null);
    const nodesById = new Map(payload.nodes.map((n) => [n.id, n]));
    for (const entId of orphanedEntrances) {
      const ent = nodesById.get(entId);
      if (!ent || !remainingOut.length) continue;
      const alreadyHasDoor = payload.edges.some((e) => e.kind === 'door' && (e.from === entId || e.to === entId));
      if (alreadyHasDoor) continue;
      let nearest = remainingOut[0];
      let bestD = Math.hypot(nearest.x - ent.x, nearest.y - ent.y);
      for (const o of remainingOut) {
        const d = Math.hypot(o.x - ent.x, o.y - ent.y);
        if (d < bestD) {
          bestD = d;
          nearest = o;
        }
      }
      payload.edges.push({
        from: entId,
        to: nearest.id,
        kind: 'door',
        length_m: Math.max(1, round1(bestD)),
        accessible: true,
      });
    }
    if (selectedNodeId === nodeId) selectedNodeId = null;
    movingSelectedNode = false;
    await persistPayload(payload, `Deleted point ${nodeId} and its connected edges.`);
  }

  // ------------------------------------------------------------------ classroom actions

  async function addClassroom({ nameText, roomNumber, category }) {
    const data = getCampusData();
    const b = (data?.buildings || []).find((item) => item.id === selectedBuildingId);
    if (!data || !b) return;
    if (!nameText.trim()) {
      setStatus('Please enter a classroom name.', 'err');
      return;
    }
    const payload = cloneCampusPayload(data);
    const pb = payload.buildings.find((item) => item.id === b.id);
    if (!pb) return;
    pb.has_indoor = true;
    if (!pb.floors.includes(selectedFloor)) {
      pb.floors.push(selectedFloor);
      pb.floors.sort((a, c) => a - c);
      pb.floor_labels[String(selectedFloor)] = selectedFloor < 0 ? `B${Math.abs(selectedFloor)}` : selectedFloor === 0 ? 'G' : `L${selectedFloor}`;
    }

    const existingNIds = new Set(payload.nodes.map((n) => n.id));
    const roomId = uniqueId(`${pb.id}_${selectedFloor}_rm_`, existingNIds);
    const c = footprintCentroid(pb.footprint);
    const rx = newRoomPos ? newRoomPos.x : round1(c.x);
    const ry = newRoomPos ? newRoomPos.y : round1(c.y);

    const newNode = {
      id: roomId,
      type: 'room',
      building: pb.id,
      floor: selectedFloor,
      x: rx,
      y: ry,
      name: makeMultilingual(nameText, nameText, nameText, getLanguages()),
      category: category || 'classroom',
    };
    if (roomNumber.trim()) newNode.room_number = roomNumber.trim();
    payload.nodes.push(newNode);

    // Connect to nearest node on the same floor, else connect via lift to another floor node (e.g. entrance)
    const sameFloor = payload.nodes.filter((n) => n.building === pb.id && n.floor === selectedFloor && n.id !== roomId);
    if (sameFloor.length) {
      const nearest = sameFloor.reduce((best, n) =>
        Math.hypot(n.x - rx, n.y - ry) < Math.hypot(best.x - rx, best.y - ry) ? n : best,
      );
      payload.edges.push({
        from: roomId,
        to: nearest.id,
        kind: 'walk',
        length_m: Math.max(2, round1(Math.hypot(nearest.x - rx, nearest.y - ry))),
        accessible: true,
      });
    } else {
      const otherFloor = payload.nodes.filter((n) => n.building === pb.id && n.id !== roomId);
      if (otherFloor.length) {
        const anchor = otherFloor.find((n) => n.type === 'entrance') || otherFloor[0];
        const dist = Math.max(4, round1(Math.hypot(anchor.x - rx, anchor.y - ry) + Math.abs(anchor.floor - selectedFloor) * 4));
        payload.edges.push({
          from: roomId,
          to: anchor.id,
          kind: 'lift',
          length_m: dist,
          accessible: true,
        });
      }
    }

    if (newRoomRotDeg) {
      payload.room_rotations = { ...(data.branding?.room_rotations || {}), [roomId]: round1(newRoomRotDeg) };
    }

    const ok = await persistPayload(payload, `Added classroom "${nameText.trim()}" on floor ${pb.floor_labels[String(selectedFloor)] || selectedFloor}.`);
    if (ok) {
      newRoomPos = null;
      selectedRoomId = roomId;
      previewRoomRotDeg = round1(newRoomRotDeg);
      rebuild3DVisuals();
      renderPanel();
    }
  }

  async function moveClassroomTo(roomId, nx, ny) {
    const data = getCampusData();
    if (!data || !roomId) return;
    const payload = cloneCampusPayload(data);
    const node = payload.nodes.find((n) => n.id === roomId);
    if (!node) return;
    node.x = round1(nx);
    node.y = round1(ny);
    const nodesById = new Map(payload.nodes.map((n) => [n.id, n]));
    for (const e of payload.edges) {
      if (e.from === roomId || e.to === roomId) {
        const a = nodesById.get(e.from);
        const b = nodesById.get(e.to);
        if (a && b) e.length_m = Math.max(1, round1(Math.hypot(a.x - b.x, a.y - b.y) + Math.abs(a.floor - b.floor) * 4));
      }
    }
    movingRoomBox = false;
    await persistPayload(payload, `Moved classroom box to (${node.x}, ${node.y}).`);
  }

  async function renameClassroom(roomId, newName, newRoomNum, rotDeg) {
    const data = getCampusData();
    if (!data || !roomId || !newName.trim()) return;
    const payload = cloneCampusPayload(data);
    const node = payload.nodes.find((n) => n.id === roomId);
    if (!node) return;
    node.name = makeMultilingual(newName, newName, newName, getLanguages());
    if (newRoomNum.trim()) node.room_number = newRoomNum.trim();
    else delete node.room_number;
    if (rotDeg !== undefined && rotDeg !== null) {
      payload.room_rotations = { ...(data.branding?.room_rotations || {}), [roomId]: round1(Number(rotDeg) || 0) };
    }
    await persistPayload(payload, `Saved classroom "${newName.trim()}".`);
  }

  async function deleteClassroom(roomId) {
    const data = getCampusData();
    if (!data || !roomId) return;
    const payload = cloneCampusPayload(data);
    payload.nodes = payload.nodes.filter((n) => n.id !== roomId);
    payload.edges = payload.edges.filter((e) => e.from !== roomId && e.to !== roomId);
    if (selectedRoomId === roomId) selectedRoomId = null;
    movingRoomBox = false;
    await persistPayload(payload, `Deleted classroom ${roomId}.`);
  }

  // ------------------------------------------------------------------ UI Panel

  function inputField(labelText, attrs = {}) {
    return el('label', { class: 'block space-y-1' }, [
      el('span', { class: 'text-[10px] uppercase tracking-wider text-slate-400 font-semibold', text: labelText }),
      el('input', {
        class:
          'w-full bg-slate-800/80 border border-slate-700/70 rounded-lg px-2.5 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand',
        ...attrs,
      }),
    ]);
  }

  function categoryPicker(selectedRaw) {
    const data = getCampusData();
    const selected = new Set(categoryGroupsFor(data, selectedRaw));
    if (!selected.size) selected.add('academic');

    const grid = el('div', { class: 'grid grid-cols-2 gap-1.5' });
    const renderChips = () => {
      clear(grid);
      for (const { key } of GROUPS) {
        const on = selected.has(key);
        grid.append(
          el(
            'button',
            {
              type: 'button',
              class: `py-1 px-2 rounded-md text-[10px] font-semibold border flex items-center gap-1.5 text-left transition-all ${
                on
                  ? 'bg-brand/20 border-brand text-brand'
                  : 'bg-slate-800/70 border-slate-700/60 text-slate-400 hover:text-slate-200'
              }`,
              onclick: () => {
                if (selected.has(key)) {
                  if (selected.size > 1) selected.delete(key);
                } else {
                  selected.add(key);
                }
                renderChips();
              },
            },
            [icon(groupIcon(key), 'text-[9px] w-3 flex-shrink-0'), el('span', { class: 'truncate', text: groupLabel(key) })],
          ),
        );
      }
    };
    renderChips();

    const wrap = el('div', { class: 'space-y-1.5' }, [
      el('span', { class: 'text-[10px] uppercase tracking-wider text-slate-400 font-semibold block', text: 'Categories (multi-select)' }),
      grid,
    ]);
    return {
      el: wrap,
      getValue: () => Array.from(selected).join(','),
    };
  }

  function setTool(nextTool) {
    tool = nextTool;
    repositioningBuilding = false;
    previewBox = null;
    redrawingEdge = false;
    redrawPts = [];
    selectedNodeId = null;
    movingSelectedNode = false;
    movingRoomBox = false;
    newRoomPos = null;
    if (tool === 'classrooms' && selectedBuildingId) {
      const b = (getCampusData()?.buildings || []).find((item) => item.id === selectedBuildingId);
      if (b) {
        const floors = Array.isArray(b.floors) && b.floors.length ? b.floors : [0];
        if (!floors.includes(selectedFloor)) selectedFloor = floors[0];
        const entry = campusLayer.getBuildingEntry(b.id);
        if (entry) sceneCtx.focusWorldPoint(new THREE.Vector3(entry.centroid.x, entry.baseY + 12, -entry.centroid.y), 110);
      }
    }
    statusMsg = '';
    rebuild3DVisuals();
    renderPanel();
  }

  function renderToolBody() {
    const data = getCampusData();
    if (!data) return el('p', { class: 'text-xs text-slate-400', text: 'Loading campus…' });

    if (tool === 'add-building') {
      const existingBIds = new Set((data.buildings || []).map((b) => b.id));
      const suggestedId = uniqueId('B', existingBIds);
      const idIn = inputField('Building ID', { id: 'ed-b-id', type: 'text', value: suggestedId, placeholder: 'e.g. B2' });
      const enIn = inputField('Name (English)', { id: 'ed-b-en', type: 'text', placeholder: 'e.g. Block B2 · Library' });
      const zhIn = inputField('Name (Chinese / Optional)', { id: 'ed-b-zh', type: 'text', placeholder: '例如：B2 教学楼' });
      const msIn = inputField('Name (Malay / Optional)', { id: 'ed-b-ms', type: 'text', placeholder: 'cth. Blok B2' });
      const catPicker = categoryPicker('academic');
      const wIn = inputField('Width (m)', { id: 'ed-b-w', type: 'number', value: '34', min: '6', max: '200' });
      const dIn = inputField('Depth (m)', { id: 'ed-b-d', type: 'number', value: '26', min: '6', max: '200' });
      const hIn = inputField('Height (m)', { id: 'ed-b-h', type: 'number', value: '20', min: '4', max: '120' });
      const flIn = inputField('Floors', { id: 'ed-b-fl', type: 'number', value: '1', min: '1', max: '20' });
      const autoConn = el('input', { id: 'ed-b-conn', type: 'checkbox', checked: true, class: 'brand-accent' });

      return el('div', { class: 'space-y-2.5' }, [
        el('div', {
          class: 'text-[11px] text-slate-300 bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5 leading-relaxed',
          text: newBuildingPos
            ? `Pin placed at (${newBuildingPos.x}, ${newBuildingPos.y}). Click map again to move pin.`
            : '1. Click on any unlabeled building on the 3D map to place a pin.',
        }),
        idIn,
        enIn,
        zhIn,
        msIn,
        catPicker.el,
        el('div', { class: 'grid grid-cols-2 gap-1.5' }, [wIn, dIn, hIn, flIn]),
        el('label', { class: 'flex items-center gap-2 text-[11px] text-slate-300 cursor-pointer pt-1' }, [
          autoConn,
          el('span', { text: 'Auto-connect entrance to nearest road' }),
        ]),
        el(
          'button',
          {
            type: 'button',
            disabled: !newBuildingPos || busy,
            class:
              'btn-hover w-full py-2 rounded-lg bg-emerald-500/90 hover:bg-emerald-500 disabled:opacity-40 text-white text-xs font-semibold flex items-center justify-center gap-1.5',
            onclick: () =>
              saveNewBuilding({
                id: idIn.querySelector('input').value,
                en: enIn.querySelector('input').value,
                zh: zhIn.querySelector('input').value,
                ms: msIn.querySelector('input').value,
                category: catPicker.getValue(),
                width: wIn.querySelector('input').value,
                depth: dIn.querySelector('input').value,
                height: hIn.querySelector('input').value,
                floorsCount: flIn.querySelector('input').value,
                autoConnect: autoConn.checked,
              }),
          },
          [icon('plus'), el('span', { text: 'Save New Building' })],
        ),
      ]);
    }

    if (tool === 'edit-building') {
      const buildings = data.buildings || [];
      const b = buildings.find((item) => item.id === selectedBuildingId) || null;
      const selector = el(
        'select',
        {
          class:
            'w-full bg-slate-800/80 border border-slate-700/70 rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-brand',
          onchange: (e) => {
            selectedBuildingId = e.target.value || null;
            repositioningBuilding = false;
            const picked = buildings.find((item) => item.id === selectedBuildingId) || null;
            initPreviewBoxForBuilding(picked);
            if (selectedBuildingId) {
              campusLayer.selectBuilding(selectedBuildingId);
              const entry = campusLayer.getBuildingEntry(selectedBuildingId);
              if (entry) sceneCtx.focusWorldPoint(new THREE.Vector3(entry.centroid.x, entry.topY, -entry.centroid.y), 160);
            }
            rebuild3DVisuals();
            renderPanel();
          },
        },
        [
          el('option', { value: '', text: '— Click building on map or select —', selected: !b }),
          ...buildings.map((item) =>
            el('option', {
              value: item.id,
              text: `${item.id} · ${pickText(item.name)}`,
              selected: item.id === selectedBuildingId,
            }),
          ),
        ],
      );

      if (!b) {
        return el('div', { class: 'space-y-2.5' }, [
          el('p', { class: 'text-[11px] text-slate-300', text: 'Click any labeled building on the 3D map or pick one below:' }),
          selector,
        ]);
      }

      if (!previewBox) initPreviewBoxForBuilding(b);

      const enIn = inputField('Name (English)', { type: 'text', value: b.name?.en || '' });
      const zhIn = inputField('Name (Chinese)', { type: 'text', value: b.name?.zh || '' });
      const msIn = inputField('Name (Malay)', { type: 'text', value: b.name?.ms || '' });
      const catPicker = categoryPicker(b.category || 'academic');

      const curFloors = Array.isArray(b.floors) && b.floors.length ? b.floors : [0];
      const curAbove = Math.max(1, curFloors.filter((f) => f >= 0).length);
      const curHasB = curFloors.includes(-1);
      const floorsIn = inputField('Floors (Levels)', { type: 'number', value: String(curAbove), min: '1', max: '20' });
      const basementCheck = el('input', { type: 'checkbox', checked: curHasB, class: 'brand-accent' });
      const floorPreview = el('div', { class: 'text-[10px] font-mono text-slate-400 px-1' });
      const updateFloorPreview = () => {
        const spec = buildFloorsSpec(floorsIn.querySelector('input').value, basementCheck.checked);
        floorPreview.textContent = `Levels: ${spec.floors.map((f) => spec.floor_labels[String(f)]).join(' · ')}`;
      };
      floorsIn.querySelector('input').addEventListener('input', updateFloorPreview);
      basementCheck.addEventListener('change', updateFloorPreview);
      updateFloorPreview();

      // Box Width, Length, Height & Rotation live editor
      const wIn = inputField('Width (m)', { type: 'number', value: String(previewBox.width), min: '4', max: '300', step: '1' });
      const lIn = inputField('Length (m)', { type: 'number', value: String(previewBox.length), min: '4', max: '300', step: '1' });
      wIn.querySelector('input').addEventListener('input', (e) => {
        const v = Number(e.target.value);
        if (Number.isFinite(v) && v >= 4) {
          previewBox.width = v;
          previewBox.dirty = true;
          rebuild3DVisuals();
        }
      });
      lIn.querySelector('input').addEventListener('input', (e) => {
        const v = Number(e.target.value);
        if (Number.isFinite(v) && v >= 4) {
          previewBox.length = v;
          previewBox.dirty = true;
          rebuild3DVisuals();
        }
      });

      const heightLabel = el('span', { class: 'font-mono text-amber-300', text: `${previewBox.height} m` });
      const heightInput = el('input', {
        type: 'number',
        min: '3',
        max: '150',
        step: '1',
        value: String(previewBox.height),
        class: 'w-16 bg-slate-900/80 border border-slate-700/70 rounded px-1.5 py-0.5 text-[11px] text-white font-mono text-right focus:outline-none focus:border-brand',
      });
      const heightSlider = el('input', {
        type: 'range',
        min: '3',
        max: '120',
        step: '1',
        value: String(Math.min(120, previewBox.height)),
        class: 'w-full accent-amber-400 cursor-pointer',
      });
      const syncHeight = (val) => {
        const v = Math.max(3, Math.min(150, Number(val) || 20));
        previewBox.height = v;
        heightLabel.textContent = `${v} m`;
        heightInput.value = String(v);
        heightSlider.value = String(Math.min(120, v));
        rebuild3DVisuals();
      };
      heightSlider.addEventListener('input', (e) => syncHeight(e.target.value));
      heightInput.addEventListener('input', (e) => syncHeight(e.target.value));

      const rotLabel = el('span', { class: 'font-mono text-amber-300', text: `${previewBox.angleDeg}°` });
      const rotSlider = el('input', {
        type: 'range',
        min: '-180',
        max: '180',
        step: '1',
        value: String(previewBox.angleDeg),
        class: 'w-full accent-amber-400 cursor-pointer',
        oninput: (e) => {
          previewBox.angleDeg = Number(e.target.value) || 0;
          previewBox.dirty = true;
          rotLabel.textContent = `${previewBox.angleDeg}°`;
          rebuild3DVisuals();
        },
      });
      const bumpRot = (delta) => {
        let next = round1((previewBox.angleDeg || 0) + delta);
        if (next > 180) next -= 360;
        if (next < -180) next += 360;
        previewBox.angleDeg = next;
        previewBox.dirty = true;
        rotSlider.value = String(next);
        rotLabel.textContent = `${next}°`;
        rebuild3DVisuals();
      };

      return el('div', { class: 'space-y-2.5' }, [
        selector,
        enIn,
        zhIn,
        msIn,
        catPicker.el,
        floorsIn,
        el('label', { class: 'flex items-center gap-2 text-[11px] text-slate-300 cursor-pointer px-0.5' }, [
          basementCheck,
          el('span', { text: 'Include Basement (B)' }),
        ]),
        floorPreview,
        el('div', { class: 'p-2.5 rounded-lg bg-slate-800/60 border border-slate-700/50 space-y-2' }, [
          el('div', { class: 'flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-amber-300 font-bold' }, [
            icon('cube', 'text-[10px]'),
            el('span', { text: 'Box Size & Rotation' }),
          ]),
          el('div', { class: 'grid grid-cols-2 gap-2' }, [wIn, lIn]),
          el('div', { class: 'space-y-1 pt-0.5' }, [
            el('div', { class: 'flex items-center justify-between text-[11px] text-slate-300' }, [
              el('span', { text: 'Box Height' }),
              el('div', { class: 'flex items-center gap-1.5' }, [heightLabel, heightInput]),
            ]),
            heightSlider,
          ]),
          el('div', { class: 'space-y-1 pt-0.5 border-t border-slate-700/40' }, [
            el('div', { class: 'flex items-center justify-between text-[11px] text-slate-300' }, [
              el('span', { class: 'flex items-center gap-1.5' }, [icon('rotate', 'text-amber-400 text-[10px]'), el('span', { text: 'Rotate Box' })]),
              rotLabel,
            ]),
            rotSlider,
            el('div', { class: 'grid grid-cols-5 gap-1' }, [
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white', onclick: () => bumpRot(-15) }, [el('span', { text: '-15°' })]),
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white', onclick: () => bumpRot(-5) }, [el('span', { text: '-5°' })]),
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-amber-300', onclick: () => bumpRot(-previewBox.angleDeg) }, [el('span', { text: '0°' })]),
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white', onclick: () => bumpRot(5) }, [el('span', { text: '+5°' })]),
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white', onclick: () => bumpRot(15) }, [el('span', { text: '+15°' })]),
            ]),
          ]),
        ]),
        el(
          'button',
          {
            type: 'button',
            disabled: busy,
            class:
              'btn-hover w-full py-2 rounded-lg bg-brand/90 hover:bg-brand disabled:opacity-40 text-slate-950 text-xs font-bold flex items-center justify-center gap-1.5',
            onclick: () =>
              saveEditedBuilding({
                en: enIn.querySelector('input').value,
                zh: zhIn.querySelector('input').value,
                ms: msIn.querySelector('input').value,
                category: catPicker.getValue(),
                width: previewBox.width,
                length: previewBox.length,
                height: previewBox.height,
                floorsCount: floorsIn.querySelector('input').value,
                hasBasement: basementCheck.checked,
                angleDeg: previewBox.angleDeg,
                boxDirty: previewBox.dirty,
              }),
          },
          [icon('floppy-disk'), el('span', { text: 'Save Building' })],
        ),
        el('div', { class: 'grid grid-cols-2 gap-2 pt-1' }, [
          el(
            'button',
            {
              type: 'button',
              disabled: busy,
              class: `btn-hover py-1.5 rounded-lg text-[11px] font-semibold border flex items-center justify-center gap-1 ${
                repositioningBuilding
                  ? 'bg-amber-500/25 border-amber-400 text-amber-200'
                  : 'bg-slate-800/70 border-slate-700/60 text-slate-300 hover:border-brand/40'
              }`,
              onclick: () => {
                repositioningBuilding = !repositioningBuilding;
                setStatus(
                  repositioningBuilding ? 'Click the new location on the 3D map to move this building.' : '',
                  'info',
                );
              },
            },
            [icon('arrows-up-down-left-right', 'text-[10px]'), el('span', { text: repositioningBuilding ? 'Click Map…' : 'Move Position' })],
          ),
          el(
            'button',
            {
              type: 'button',
              disabled: busy,
              class:
                'btn-hover py-1.5 rounded-lg bg-red-500/15 border border-red-500/40 text-red-300 hover:bg-red-500/25 text-[11px] font-semibold flex items-center justify-center gap-1',
              onclick: () => {
                if (confirm(`Delete building "${b.id}" and its label?`)) deleteSelectedBuilding();
              },
            },
            [icon('trash', 'text-[10px]'), el('span', { text: 'Delete' })],
          ),
        ]),
      ]);
    }

    if (tool === 'draw-road') {
      const len = draftRoadPts.length >= 2 ? polylineLength(draftRoadPts.map((p) => [p.x, p.y])) : 0;
      const accCheck = el('input', {
        type: 'checkbox',
        checked: draftRoadAccessible,
        class: 'brand-accent',
        onchange: (e) => {
          draftRoadAccessible = e.target.checked;
        },
      });
      return el('div', { class: 'space-y-2.5' }, [
        el('div', {
          class: 'text-[11px] text-slate-300 bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5 leading-relaxed',
          text: 'Click along the road/lane on the map. Clicking near a green dot snaps to that junction.',
        }),
        el('div', { class: 'flex items-center justify-between text-xs text-slate-300 px-1' }, [
          el('span', { text: `Points: ${draftRoadPts.length}` }),
          el('span', { class: 'font-mono text-brand', text: `${len} m` }),
        ]),
        el('label', { class: 'flex items-center gap-2 text-[11px] text-slate-300 cursor-pointer px-1' }, [
          accCheck,
          el('span', { text: 'Wheelchair accessible (no stairs)' }),
        ]),
        el('div', { class: 'grid grid-cols-2 gap-2' }, [
          el(
            'button',
            {
              type: 'button',
              disabled: !draftRoadPts.length || busy,
              class:
                'btn-hover py-1.5 rounded-lg bg-slate-800/70 border border-slate-700/60 text-slate-300 disabled:opacity-40 text-[11px] font-semibold',
              onclick: () => {
                draftRoadPts.pop();
                rebuild3DVisuals();
                renderPanel();
              },
            },
            [icon('rotate-left', 'mr-1 text-[10px]'), el('span', { text: 'Undo Pt' })],
          ),
          el(
            'button',
            {
              type: 'button',
              disabled: !draftRoadPts.length || busy,
              class:
                'btn-hover py-1.5 rounded-lg bg-slate-800/70 border border-slate-700/60 text-slate-300 disabled:opacity-40 text-[11px] font-semibold',
              onclick: () => {
                draftRoadPts = [];
                rebuild3DVisuals();
                renderPanel();
              },
            },
            [icon('xmark', 'mr-1 text-[10px]'), el('span', { text: 'Clear' })],
          ),
        ]),
        el(
          'button',
          {
            type: 'button',
            disabled: draftRoadPts.length < 2 || busy,
            class:
              'btn-hover w-full py-2 rounded-lg bg-emerald-500/90 hover:bg-emerald-500 disabled:opacity-40 text-white text-xs font-semibold flex items-center justify-center gap-1.5',
            onclick: saveDrawnRoad,
          },
          [icon('check'), el('span', { text: 'Save Road / Lane' })],
        ),
      ]);
    }

    if (tool === 'edit-road') {
      const nodesById = new Map((data.nodes || []).map((n) => [n.id, n]));
      const outdoorEdges = (data.edges || [])
        .map((e, idx) => ({ e, idx }))
        .filter(({ e }) => {
          if (e.kind !== 'walk') return false;
          const a = nodesById.get(e.from);
          const b = nodesById.get(e.to);
          return a && b && !a.building && !b.building;
        });

      const edgeSelect = el(
        'select',
        {
          class:
            'w-full bg-slate-800/80 border border-slate-700/70 rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-brand',
          onchange: (e) => {
            selectedEdgeIdx = e.target.value === '' ? null : Number(e.target.value);
            redrawingEdge = false;
            redrawPts = [];
            rebuild3DVisuals();
            renderPanel();
          },
        },
        [
          el('option', { value: '', text: '— Click a road on map or select —', selected: selectedEdgeIdx === null }),
          ...outdoorEdges.map(({ e, idx }) =>
            el('option', {
              value: String(idx),
              text: `${e.from} → ${e.to} (${e.length_m}m)`,
              selected: idx === selectedEdgeIdx,
            }),
          ),
        ],
      );

      const edge = selectedEdgeIdx !== null ? data.edges?.[selectedEdgeIdx] : null;
      const clearAllBtn = el(
        'button',
        {
          type: 'button',
          disabled: !outdoorEdges.length || busy,
          class:
            'btn-hover w-full py-1.5 rounded-lg bg-red-500/15 border border-red-500/40 text-red-300 hover:bg-red-500/25 disabled:opacity-40 text-[11px] font-semibold flex items-center justify-center gap-1.5',
          onclick: () => {
            if (confirm(`Delete all ${outdoorEdges.length} outdoor road(s) and start fresh? (Buildings and entrances are kept.)`)) {
              deleteAllOutdoorRoads();
            }
          },
        },
        [icon('trash', 'text-[10px]'), el('span', { text: `Clear All Roads (${outdoorEdges.length})` })],
      );

      if (!edge) {
        return el('div', { class: 'space-y-2.5' }, [
          el('p', {
            class: 'text-[11px] text-slate-300',
            text: 'Click any cyan/orange road on the 3D map (or pick one below) to change its direction, redraw its curve, or delete it.',
          }),
          edgeSelect,
          clearAllBtn,
        ]);
      }

      return el('div', { class: 'space-y-2.5' }, [
        edgeSelect,
        el('div', { class: 'text-[11px] text-slate-300 bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5 space-y-1' }, [
          el('div', { class: 'font-mono text-white', text: `${edge.from} → ${edge.to}` }),
          el('div', {
            class: 'text-slate-400',
            text: `Length: ${edge.length_m}m · Waypoints: ${(edge.points || []).length} · ${edge.accessible ? 'Accessible' : 'Has stairs/steps'}`,
          }),
        ]),
        redrawingEdge
          ? el('div', { class: 'space-y-2 p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/40' }, [
              el('p', {
                class: 'text-[11px] text-emerald-200',
                text: `Click waypoints on the map (${redrawPts.length} added) to bend this road along the lane.`,
              }),
              el('div', { class: 'grid grid-cols-2 gap-1.5' }, [
                el(
                  'button',
                  {
                    type: 'button',
                    class: 'py-1.5 rounded-lg bg-slate-800/80 text-slate-300 text-[11px]',
                    onclick: () => {
                      redrawPts.pop();
                      rebuild3DVisuals();
                      renderPanel();
                    },
                  },
                  [el('span', { text: 'Undo Pt' })],
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    class: 'py-1.5 rounded-lg bg-slate-800/80 text-slate-300 text-[11px]',
                    onclick: () => {
                      redrawingEdge = false;
                      redrawPts = [];
                      rebuild3DVisuals();
                      renderPanel();
                    },
                  },
                  [el('span', { text: 'Cancel' })],
                ),
              ]),
              el(
                'button',
                {
                  type: 'button',
                  disabled: busy,
                  class: 'w-full py-2 rounded-lg bg-emerald-500 text-white text-xs font-semibold',
                  onclick: applyRedrawnEdge,
                },
                [icon('check', 'mr-1'), el('span', { text: 'Apply New Path' })],
              ),
            ])
          : el('div', { class: 'space-y-2' }, [
              el(
                'button',
                {
                  type: 'button',
                  disabled: busy,
                  class:
                    'btn-hover w-full py-2 rounded-lg bg-brand/90 hover:bg-brand text-slate-950 text-xs font-bold flex items-center justify-center gap-1.5',
                  onclick: () => {
                    redrawingEdge = true;
                    redrawPts = [];
                    setStatus('Click new intermediate points along the lane, then click Apply New Path.', 'info');
                    rebuild3DVisuals();
                  },
                },
                [icon('pen-nib'), el('span', { text: 'Redraw Path / Curve' })],
              ),
              el('div', { class: 'grid grid-cols-2 gap-2' }, [
                el(
                  'button',
                  {
                    type: 'button',
                    disabled: busy,
                    class:
                      'btn-hover py-1.5 rounded-lg bg-slate-800/70 border border-slate-700/60 text-slate-200 hover:border-brand/40 text-[11px] font-semibold flex items-center justify-center gap-1',
                    onclick: reverseSelectedEdge,
                  },
                  [icon('arrows-left-right', 'text-[10px]'), el('span', { text: 'Flip Dir' })],
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    disabled: busy,
                    class:
                      'btn-hover py-1.5 rounded-lg bg-slate-800/70 border border-slate-700/60 text-slate-200 hover:border-brand/40 text-[11px] font-semibold flex items-center justify-center gap-1',
                    onclick: straightenSelectedEdge,
                  },
                  [icon('minus', 'text-[10px]'), el('span', { text: 'Straighten' })],
                ),
              ]),
              el('div', { class: 'grid grid-cols-2 gap-2' }, [
                el(
                  'button',
                  {
                    type: 'button',
                    disabled: busy,
                    class:
                      'btn-hover py-1.5 rounded-lg bg-slate-800/70 border border-slate-700/60 text-slate-200 hover:border-brand/40 text-[11px] font-semibold flex items-center justify-center gap-1',
                    onclick: toggleSelectedEdgeAccessible,
                  },
                  [icon('wheelchair', 'text-[10px]'), el('span', { text: edge.accessible ? 'Accessible' : 'No Ramp' })],
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    disabled: busy,
                    class:
                      'btn-hover py-1.5 rounded-lg bg-red-500/15 border border-red-500/40 text-red-300 hover:bg-red-500/25 text-[11px] font-semibold flex items-center justify-center gap-1',
                    onclick: deleteSelectedEdge,
                  },
                  [icon('trash', 'text-[10px]'), el('span', { text: 'Delete' })],
                ),
              ]),
            ]),
      ]);
    }

    if (tool === 'classrooms') {
      const buildings = data.buildings || [];
      const b = buildings.find((item) => item.id === selectedBuildingId) || null;
      const bSelect = el(
        'select',
        {
          class:
            'w-full bg-slate-800/80 border border-slate-700/70 rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-brand',
          onchange: (e) => {
            selectedBuildingId = e.target.value || null;
            selectedRoomId = null;
            movingRoomBox = false;
            newRoomPos = null;
            const picked = buildings.find((item) => item.id === selectedBuildingId);
            if (picked) {
              selectedFloor = picked.floors?.[0] ?? 0;
              const entry = campusLayer.getBuildingEntry(picked.id);
              if (entry) sceneCtx.focusWorldPoint(new THREE.Vector3(entry.centroid.x, entry.baseY + 12, -entry.centroid.y), 110);
            }
            rebuild3DVisuals();
            renderPanel();
          },
        },
        [
          el('option', { value: '', text: '— Select a building —', selected: !b }),
          ...buildings.map((item) =>
            el('option', {
              value: item.id,
              text: `${item.id} · ${pickText(item.name)}`,
              selected: item.id === selectedBuildingId,
            }),
          ),
        ],
      );

      if (!b) {
        return el('div', { class: 'space-y-2.5' }, [
          el('p', { class: 'text-[11px] text-slate-300', text: 'Select a building (or click it on the map) to manage its floors and classrooms:' }),
          bSelect,
        ]);
      }

      const floors = Array.isArray(b.floors) && b.floors.length ? b.floors : [0];
      if (!floors.includes(selectedFloor)) selectedFloor = floors[0];
      const floorRooms = (data.nodes || []).filter(
        (n) => n.building === b.id && n.floor === selectedFloor && n.type === 'room',
      );
      const selRoom = floorRooms.find((r) => r.id === selectedRoomId) || null;

      const roomNameIn = inputField('Classroom Name', { type: 'text', placeholder: 'e.g. A3-101 · Lecture Hall' });
      const roomNumIn = inputField('Room No. (Optional)', { type: 'text', placeholder: 'e.g. 101' });
      const roomCatSel = el(
        'select',
        {
          class:
            'w-full bg-slate-800/80 border border-slate-700/70 rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-brand',
        },
        ['classroom', 'lecture_hall', 'lab', 'study_room', 'office', 'library', 'toilet'].map((c) =>
          el('option', { value: c, text: c }),
        ),
      );

      const selRoomSection = (() => {
        if (!selRoom) return null;
        const editNameIn = inputField('Rename Classroom', { type: 'text', value: pickText(selRoom.name) || '' });
        const editNumIn = inputField('Room No.', { type: 'text', value: selRoom.room_number || '' });
        if (previewRoomRotDeg === null) {
          previewRoomRotDeg = Number(data.branding?.room_rotations?.[selRoom.id]) || 0;
        }
        const curRotLabel = el('span', { class: 'font-mono text-amber-300', text: `${previewRoomRotDeg}°` });
        const curRotSlider = el('input', {
          type: 'range',
          min: '-180',
          max: '180',
          step: '1',
          value: String(previewRoomRotDeg),
          class: 'w-full accent-amber-400 cursor-pointer',
          oninput: (e) => {
            previewRoomRotDeg = Number(e.target.value) || 0;
            curRotLabel.textContent = `${previewRoomRotDeg}°`;
            rebuild3DVisuals();
          },
        });
        const bumpRoomRot = (delta) => {
          let next = round1((previewRoomRotDeg || 0) + delta);
          if (next > 180) next -= 360;
          if (next < -180) next += 360;
          previewRoomRotDeg = next;
          curRotSlider.value = String(next);
          curRotLabel.textContent = `${next}°`;
          rebuild3DVisuals();
        };
        const nudge = (dx, dy) => moveClassroomTo(selRoom.id, selRoom.x + dx, selRoom.y + dy);
        return el('div', { class: 'p-2.5 rounded-lg bg-amber-400/10 border border-amber-400/40 space-y-2' }, [
          el('div', { class: 'flex items-center justify-between text-[11px]' }, [
            el('span', { class: 'font-bold text-amber-200 truncate', text: pickText(selRoom.name) || selRoom.id }),
            el('span', { class: 'font-mono text-[10px] text-slate-400', text: `(${selRoom.x}, ${selRoom.y})` }),
          ]),
          el(
            'button',
            {
              type: 'button',
              disabled: busy,
              class: `btn-hover w-full py-1.5 rounded-lg text-[11px] font-semibold border flex items-center justify-center gap-1.5 ${
                movingRoomBox
                  ? 'bg-amber-400/25 border-amber-400 text-amber-100'
                  : 'bg-slate-800/80 border-slate-700/60 text-slate-200 hover:border-amber-400/60'
              }`,
              onclick: () => {
                movingRoomBox = !movingRoomBox;
                setStatus(movingRoomBox ? 'Click anywhere on the floor slab to move this classroom box.' : '', 'info');
              },
            },
            [icon('up-down-left-right', 'text-[10px]'), el('span', { text: movingRoomBox ? 'Click Floor Slab…' : 'Move Box on Floor' })],
          ),
          el('div', { class: 'grid grid-cols-4 gap-1' }, [
            el('button', { type: 'button', disabled: busy, class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-200 hover:text-white', onclick: () => nudge(-3, 0) }, [el('span', { text: '← 3m' })]),
            el('button', { type: 'button', disabled: busy, class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-200 hover:text-white', onclick: () => nudge(0, 3) }, [el('span', { text: '↑ 3m' })]),
            el('button', { type: 'button', disabled: busy, class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-200 hover:text-white', onclick: () => nudge(0, -3) }, [el('span', { text: '↓ 3m' })]),
            el('button', { type: 'button', disabled: busy, class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-200 hover:text-white', onclick: () => nudge(3, 0) }, [el('span', { text: '→ 3m' })]),
          ]),
          el('div', { class: 'space-y-1 pt-1 border-t border-amber-400/20' }, [
            el('div', { class: 'flex items-center justify-between text-[11px] text-slate-300' }, [
              el('span', { class: 'flex items-center gap-1' }, [icon('rotate', 'text-amber-400 text-[10px]'), el('span', { text: 'Rotate Classroom' })]),
              curRotLabel,
            ]),
            curRotSlider,
            el('div', { class: 'grid grid-cols-5 gap-1' }, [
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white', onclick: () => bumpRoomRot(-15) }, [el('span', { text: '-15°' })]),
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white', onclick: () => bumpRoomRot(-5) }, [el('span', { text: '-5°' })]),
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-amber-300', onclick: () => bumpRoomRot(-previewRoomRotDeg) }, [el('span', { text: '0°' })]),
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white', onclick: () => bumpRoomRot(5) }, [el('span', { text: '+5°' })]),
              el('button', { type: 'button', class: 'py-1 rounded bg-slate-800 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white', onclick: () => bumpRoomRot(15) }, [el('span', { text: '+15°' })]),
            ]),
          ]),
          editNameIn,
          editNumIn,
          el('div', { class: 'grid grid-cols-2 gap-1.5' }, [
            el(
              'button',
              {
                type: 'button',
                disabled: busy,
                class: 'btn-hover py-1.5 rounded-lg bg-brand/90 text-slate-950 text-[11px] font-bold',
                onclick: () => renameClassroom(selRoom.id, editNameIn.querySelector('input').value, editNumIn.querySelector('input').value, previewRoomRotDeg),
              },
              [el('span', { text: 'Save Changes' })],
            ),
            el(
              'button',
              {
                type: 'button',
                disabled: busy,
                class: 'btn-hover py-1.5 rounded-lg bg-red-500/15 border border-red-500/40 text-red-300 text-[11px] font-semibold',
                onclick: () => deleteClassroom(selRoom.id),
              },
              [el('span', { text: 'Delete' })],
            ),
          ]),
        ]);
      })();

      return el('div', { class: 'space-y-2.5' }, [
        bSelect,
        el('div', { class: 'space-y-1' }, [
          el('span', { class: 'text-[10px] uppercase tracking-wider text-slate-400 font-semibold block', text: 'Select Floor' }),
          el(
            'div',
            { class: 'flex flex-wrap gap-1' },
            floors.map((fl) =>
              el(
                'button',
                {
                  type: 'button',
                  class: `px-2.5 py-1 rounded-md text-[11px] font-semibold border transition-all ${
                    fl === selectedFloor
                      ? 'bg-brand/25 border-brand text-brand'
                      : 'bg-slate-800/70 border-slate-700/60 text-slate-300 hover:text-white'
                  }`,
                  onclick: () => {
                    selectedFloor = fl;
                    selectedRoomId = null;
                    movingRoomBox = false;
                    newRoomPos = null;
                    rebuild3DVisuals();
                    renderPanel();
                  },
                },
                [el('span', { text: b.floor_labels?.[String(fl)] || String(fl) })],
              ),
            ),
          ),
        ]),
        selRoomSection,
        el('div', { class: 'p-2.5 rounded-lg bg-slate-800/60 border border-slate-700/50 space-y-2' }, [
          el('div', { class: 'text-[10px] uppercase tracking-wider text-emerald-300 font-bold', text: 'Add Classroom on This Floor' }),
          el('div', {
            class: 'text-[10px] text-slate-400',
            text: newRoomPos
              ? `Position picked: (${newRoomPos.x}, ${newRoomPos.y})`
              : 'Click on the floor slab to choose spot (or add at center).',
          }),
          roomNameIn,
          el('div', { class: 'grid grid-cols-2 gap-1.5' }, [roomNumIn, el('label', { class: 'block space-y-1' }, [el('span', { class: 'text-[10px] uppercase tracking-wider text-slate-400 font-semibold', text: 'Type' }), roomCatSel])]),
          (() => {
            const newRotLabel = el('span', { class: 'font-mono text-emerald-300', text: `${newRoomRotDeg}°` });
            return el('div', { class: 'space-y-1' }, [
              el('div', { class: 'flex items-center justify-between text-[10px] text-slate-300' }, [
                el('span', { text: 'Angle' }),
                newRotLabel,
              ]),
              el('input', {
                type: 'range',
                min: '-180',
                max: '180',
                step: '5',
                value: String(newRoomRotDeg),
                class: 'w-full accent-emerald-400 cursor-pointer',
                oninput: (e) => {
                  newRoomRotDeg = Number(e.target.value) || 0;
                  newRotLabel.textContent = `${newRoomRotDeg}°`;
                  rebuild3DVisuals();
                },
              }),
            ]);
          })(),
          el(
            'button',
            {
              type: 'button',
              disabled: busy,
              class: 'btn-hover w-full py-2 rounded-lg bg-emerald-500/90 hover:bg-emerald-500 disabled:opacity-40 text-white text-xs font-semibold flex items-center justify-center gap-1.5',
              onclick: () =>
                addClassroom({
                  nameText: roomNameIn.querySelector('input').value,
                  roomNumber: roomNumIn.querySelector('input').value,
                  category: roomCatSel.value,
                }),
            },
            [icon('plus'), el('span', { text: 'Add Classroom' })],
          ),
        ]),
        el('div', { class: 'space-y-1' }, [
          el('span', { class: 'text-[10px] uppercase tracking-wider text-slate-400 font-semibold block', text: `Classrooms on ${b.floor_labels?.[String(selectedFloor)] || selectedFloor} (${floorRooms.length})` }),
          floorRooms.length
            ? el(
                'div',
                { class: 'space-y-1 max-h-36 overflow-y-auto custom-scroll' },
                floorRooms.map((r) =>
                  el(
                    'button',
                    {
                      type: 'button',
                      class: `w-full text-left px-2.5 py-1.5 rounded-lg text-[11px] border flex items-center justify-between ${
                        r.id === selectedRoomId
                          ? 'bg-amber-400/20 border-amber-400 text-amber-200'
                          : 'bg-slate-800/60 border-slate-700/50 text-slate-300 hover:border-brand/40'
                      }`,
                      onclick: () => {
                        selectedRoomId = r.id;
                        previewRoomRotDeg = Number(data.branding?.room_rotations?.[r.id]) || 0;
                        movingRoomBox = false;
                        newRoomPos = null;
                        rebuild3DVisuals();
                        renderPanel();
                      },
                    },
                    [
                      el('span', { class: 'truncate', text: pickText(r.name) || r.id }),
                      el('span', { class: 'text-[9px] text-slate-400 font-mono', text: r.room_number || '' }),
                    ],
                  ),
                ),
              )
            : el('p', { class: 'text-[11px] text-slate-500', text: 'No classrooms on this floor yet.' }),
        ]),
      ]);
    }

    // move-node (Edit / Delete green & cyan points)
    const outdoorNodes = (data.nodes || []).filter((n) => n.building === null);
    const selNode = outdoorNodes.find((n) => n.id === selectedNodeId) || null;
    const connectedCount = selNode
      ? (data.edges || []).filter((e) => e.from === selNode.id || e.to === selNode.id).length
      : 0;

    const nodeSelect = el(
      'select',
      {
        class:
          'w-full bg-slate-800/80 border border-slate-700/70 rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-brand',
        onchange: (e) => {
          selectedNodeId = e.target.value || null;
          movingSelectedNode = false;
          rebuild3DVisuals();
          renderPanel();
        },
      },
      [
        el('option', { value: '', text: '— Click a green dot or select —', selected: !selNode }),
        ...outdoorNodes.map((n) =>
          el('option', {
            value: n.id,
            text: n.name ? `${n.id} · ${pickText(n.name)}` : `${n.id} (${n.x}, ${n.y})`,
            selected: n.id === selectedNodeId,
          }),
        ),
      ],
    );

    const quickDelCheck = el('input', {
      type: 'checkbox',
      checked: quickDeletePoints,
      class: 'brand-accent',
      onchange: (e) => {
        quickDeletePoints = e.target.checked;
        movingSelectedNode = false;
        setStatus(
          quickDeletePoints
            ? 'Quick Delete ON: click any green dot (or cyan pin) to delete it.'
            : 'Quick Delete OFF.',
          'info',
        );
      },
    });

    return el('div', { class: 'space-y-2.5' }, [
      el('div', {
        class: 'text-[11px] text-slate-300 bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5 leading-relaxed',
        text: 'Click any green dot to move or delete it. Click any cyan building pin to edit or delete that building.',
      }),
      el('label', { class: 'flex items-center gap-2 text-[11px] text-red-300 cursor-pointer px-1' }, [
        quickDelCheck,
        el('span', { text: 'Quick Delete: 1-click green/cyan point' }),
      ]),
      nodeSelect,
      selNode
        ? el('div', { class: 'space-y-2 pt-1' }, [
            el('div', { class: 'text-[11px] text-slate-300 bg-slate-800/60 border border-slate-700/50 rounded-lg p-2.5 space-y-1' }, [
              el('div', { class: 'font-mono text-white', text: selNode.id }),
              selNode.name ? el('div', { class: 'text-slate-200', text: pickText(selNode.name) }) : null,
              el('div', {
                class: 'text-slate-400',
                text: `Coords: (${selNode.x}, ${selNode.y}) · Connected edges: ${connectedCount}`,
              }),
            ]),
            el('div', { class: 'grid grid-cols-2 gap-2' }, [
              el(
                'button',
                {
                  type: 'button',
                  disabled: busy,
                  class: `btn-hover py-1.5 rounded-lg text-[11px] font-semibold border flex items-center justify-center gap-1 ${
                    movingSelectedNode
                      ? 'bg-amber-500/25 border-amber-400 text-amber-200'
                      : 'bg-slate-800/70 border-slate-700/60 text-slate-200 hover:border-brand/40'
                  }`,
                  onclick: () => {
                    movingSelectedNode = !movingSelectedNode;
                    setStatus(
                      movingSelectedNode ? `Click the new location on the map for ${selNode.id}.` : '',
                      'info',
                    );
                  },
                },
                [icon('up-down-left-right', 'text-[10px]'), el('span', { text: movingSelectedNode ? 'Click Map…' : 'Move Point' })],
              ),
              el(
                'button',
                {
                  type: 'button',
                  disabled: busy,
                  class:
                    'btn-hover py-1.5 rounded-lg bg-red-500/15 border border-red-500/40 text-red-300 hover:bg-red-500/25 text-[11px] font-semibold flex items-center justify-center gap-1',
                  onclick: () => deleteOutdoorNode(selNode.id),
                },
                [icon('trash', 'text-[10px]'), el('span', { text: 'Delete Point' })],
              ),
            ]),
          ])
        : null,
    ]);
  }

  function renderPanel() {
    if (!panelContainer) return;
    clear(panelContainer);
    if (!active) return;

    const tools = [
      { id: 'add-building', label: 'Add Label', ic: 'plus' },
      { id: 'edit-building', label: 'Edit Label', ic: 'pen' },
      { id: 'classrooms', label: 'Classrooms', ic: 'chalkboard-user' },
      { id: 'draw-road', label: 'Draw Road', ic: 'road' },
      { id: 'edit-road', label: 'Edit Path', ic: 'bezier-curve' },
      { id: 'move-node', label: 'Edit / Del Pt', ic: 'location-dot' },
    ];

    const curLevel = getLevelY();
    const levelLabel = el('span', { class: 'font-mono text-brand', text: `${curLevel.toFixed(1)} m` });
    const levelSlider = el('input', {
      type: 'range',
      min: '-25',
      max: '45',
      step: '0.5',
      value: String(curLevel),
      class: 'w-full accent-cyan-400 cursor-pointer',
      oninput: (e) => {
        setLevelY(e.target.value);
        levelLabel.textContent = `${getLevelY().toFixed(1)} m`;
      },
    });
    const bumpLevel = (delta) => {
      setLevelY(getLevelY() + delta);
      levelSlider.value = String(getLevelY());
      levelLabel.textContent = `${getLevelY().toFixed(1)} m`;
    };

    const statusStyle =
      statusKind === 'ok'
        ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-200'
        : statusKind === 'err'
          ? 'bg-red-500/15 border-red-500/40 text-red-200'
          : 'bg-brand/10 border-brand/30 text-slate-200';

    panelContainer.append(
      el('div', { class: 'p-3.5 border-b border-slate-700/40 flex items-center justify-between' }, [
        el('div', { class: 'flex items-center gap-2' }, [
          icon('pen-ruler', 'text-amber-400 text-xs'),
          el('span', { class: 'text-xs font-bold text-white uppercase tracking-wider', text: 'Map Editor' }),
        ]),
        el(
          'button',
          {
            type: 'button',
            class: 'text-xs text-slate-400 hover:text-white px-2 py-1 rounded bg-slate-800/70 border border-slate-700/60',
            onclick: () => setActive(false),
          },
          [el('span', { text: 'Done' })],
        ),
      ]),
      el('div', { class: 'p-3.5 border-b border-slate-700/40 grid grid-cols-2 gap-1.5' },
        tools.map((item) =>
          el(
            'button',
            {
              type: 'button',
              class: `py-1.5 px-2 rounded-lg text-[11px] font-semibold border flex items-center justify-center gap-1.5 transition-all ${
                tool === item.id
                  ? 'bg-amber-400/20 border-amber-400 text-amber-200'
                  : 'bg-slate-800/60 border-slate-700/50 text-slate-300 hover:border-brand/40'
              }`,
              onclick: () => setTool(item.id),
            },
            [icon(item.ic, 'text-[10px]'), el('span', { text: item.label })],
          ),
        ),
      ),
      el('div', { class: 'px-3.5 py-2.5 border-b border-slate-700/40 bg-slate-900/40 space-y-1.5' }, [
        el('div', { class: 'flex items-center justify-between text-[11px] text-slate-300' }, [
          el('span', { text: 'Points & Roads Level (Y)' }),
          levelLabel,
        ]),
        levelSlider,
        el('div', { class: 'flex items-center gap-1.5' }, [
          el(
            'button',
            {
              type: 'button',
              class: 'flex-1 py-1 rounded bg-slate-800/80 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white',
              onclick: () => bumpLevel(-1),
            },
            [el('span', { text: '-1 m' })],
          ),
          el(
            'button',
            {
              type: 'button',
              class: 'flex-1 py-1 rounded bg-slate-800/80 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white',
              onclick: () => bumpLevel(1),
            },
            [el('span', { text: '+1 m' })],
          ),
          el(
            'button',
            {
              type: 'button',
              class: 'flex-1 py-1 rounded bg-slate-800/80 border border-slate-700/60 text-[10px] text-slate-300 hover:text-brand',
              onclick: () => {
                setLevelY(computeAutoLevelY());
                levelSlider.value = String(getLevelY());
                levelLabel.textContent = `${getLevelY().toFixed(1)} m`;
              },
            },
            [el('span', { text: 'Auto' })],
          ),
        ]),
      ]),
      el('div', { class: 'flex-1 overflow-y-auto custom-scroll p-3.5 space-y-3 select-text' }, [
        statusMsg ? el('div', { class: `text-[11px] rounded-lg border p-2 leading-snug ${statusStyle}`, text: statusMsg }) : null,
        renderToolBody(),
      ]),
    );
  }

  function setActive(next) {
    active = Boolean(next);
    editorGroup.visible = active;
    if (!active) {
      newBuildingPos = null;
      repositioningBuilding = false;
      draftRoadPts = [];
      redrawingEdge = false;
      redrawPts = [];
      selectedNodeId = null;
      selectedRoomId = null;
      previewRoomRotDeg = null;
      movingRoomBox = false;
      newRoomPos = null;
      statusMsg = '';
      clearGroup(footprintsOverlay);
      clearGroup(roadsOverlay);
      clearGroup(nodesOverlay);
      clearGroup(draftOverlay);
      campusLayer.setCampusVisible?.(true);
      onFloorPlanMode?.(false);
      indoorLayer?.clear();
    } else {
      rebuild3DVisuals();
    }
    renderPanel();
    if (onActiveChange) onActiveChange(active);
  }

  return {
    isActive: () => active,
    setActive,
    toggle: () => setActive(!active),
    handlePick,
    selectBuilding: (bid) => {
      if (!active || !bid) return;
      selectedBuildingId = bid;
      if (tool === 'move-node' && quickDeletePoints) {
        if (confirm(`Delete cyan building pin "${bid}" and its label?`)) {
          deleteSelectedBuilding();
        }
        return;
      }
      tool = 'edit-building';
      repositioningBuilding = false;
      const bObj = (getCampusData()?.buildings || []).find((item) => item.id === bid);
      initPreviewBoxForBuilding(bObj);
      campusLayer.selectBuilding(bid);
      setStatus(`Selected building ${bid}.`, 'info');
      rebuild3DVisuals();
      renderPanel();
    },
    refresh: () => {
      if (active) {
        rebuild3DVisuals();
        renderPanel();
      }
    },
  };
}
