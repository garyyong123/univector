// 3D Navigation Route Layer: drapes glowing animated route tubes over map.glb outdoors
// and connects seamlessly across multi-floor indoor slabs, lifts and stairs.
import * as THREE from 'three';

export function createRouteLayer(sceneCtx, campusLayer, indoorLayer) {
  const group = new THREE.Group();
  group.name = 'route-layer';
  sceneCtx.scene.add(group);

  const flowArrows = [];
  let startPulseMesh = null;
  let stepFocusMesh = null;
  let cachedOutdoorY = 2.0;

  function computeOutdoorY(campusData) {
    try {
      const saved = localStorage.getItem('univector_editor_level_y');
      if (saved !== null && Number.isFinite(Number(saved))) {
        return Number(saved) + 0.3;
      }
    } catch {
      // ignore storage errors
    }
    const ys = [];
    for (const n of campusData?.nodes || []) {
      if (n.building !== null) continue;
      ys.push(campusLayer.getCampusSurfaceY(n.x, n.y));
    }
    if (!ys.length) return 2.0;
    ys.sort((a, b) => a - b);
    const med = ys[Math.floor(ys.length / 2)];
    return THREE.MathUtils.clamp(med, -10, 20) + 1.8;
  }

  function clear() {
    while (group.children.length) {
      group.remove(group.children[0]);
    }
    flowArrows.length = 0;
    startPulseMesh = null;
    stepFocusMesh = null;
  }

  function nodeWorldPosition(node) {
    if (node.building) {
      const indoorBld = indoorLayer.getBuilding();
      if (indoorBld && indoorBld.id === node.building) {
        return new THREE.Vector3(node.x, indoorLayer.floorWorldY(node.building, node.floor) + 1.25, -node.y);
      }
      const entry = campusLayer.getBuildingEntry(node.building);
      const base = entry ? entry.baseY : 0;
      return new THREE.Vector3(node.x, base + node.floor * 4 + 1.6, -node.y);
    }
    return new THREE.Vector3(node.x, cachedOutdoorY, -node.y);
  }

  function findEdge(edges, fromId, toId) {
    for (const e of edges || []) {
      if ((e.from === fromId && e.to === toId) || (e.from === toId && e.to === fromId)) return e;
    }
    return null;
  }

  function buildRoutePoints(nodeIds, nodesById, edges, outdoorY) {
    const pts = [];
    for (let i = 0; i < nodeIds.length; i++) {
      const curr = nodesById.get(nodeIds[i]);
      if (!curr) continue;
      if (i === 0) {
        pts.push(nodeWorldPosition(curr));
        continue;
      }
      const prev = nodesById.get(nodeIds[i - 1]);
      if (!prev) {
        pts.push(nodeWorldPosition(curr));
        continue;
      }
      // Keep all outdoor path segments on a single uniform flat height (following edge.points when present)
      if (!prev.building && !curr.building) {
        const edge = findEdge(edges, prev.id, curr.id);
        const mid = Array.isArray(edge?.points) && edge.points.length
          ? (edge.from === prev.id ? edge.points : [...edge.points].reverse())
          : [];
        const poly = [[prev.x, prev.y], ...mid, [curr.x, curr.y]];
        for (let k = 0; k + 1 < poly.length; k++) {
          const [ax, ay] = poly[k];
          const [bx, by] = poly[k + 1];
          const dist = Math.hypot(bx - ax, by - ay);
          const subs = Math.max(1, Math.ceil(dist / 12));
          for (let s = 1; s <= subs; s++) {
            const t = s / subs;
            const x = THREE.MathUtils.lerp(ax, bx, t);
            const y = THREE.MathUtils.lerp(ay, by, t);
            pts.push(new THREE.Vector3(x, outdoorY, -y));
          }
        }
      } else {
        pts.push(nodeWorldPosition(curr));
      }
    }
    return pts;
  }

  function drawRoute(routeData, campusData, { color = 0x22d3ee } = {}) {
    clear();
    if (!routeData?.node_ids || routeData.node_ids.length < 2 || !campusData) return;

    cachedOutdoorY = computeOutdoorY(campusData);
    const nodesById = new Map((campusData.nodes || []).map((n) => [n.id, n]));
    const pts = buildRoutePoints(routeData.node_ids, nodesById, campusData.edges, cachedOutdoorY);
    if (pts.length < 2) return;

    const curve = new THREE.CatmullRomCurve3(pts, false, 'catmullrom', 0.18);
    const tubularSegments = Math.min(480, Math.max(48, pts.length * 6));

    // Bright inner core tube
    const coreGeom = new THREE.TubeGeometry(curve, tubularSegments, 1.05, 10, false);
    const coreMat = new THREE.MeshStandardMaterial({
      color,
      emissive: color,
      emissiveIntensity: 0.95,
      roughness: 0.25,
      metalness: 0.1,
    });
    group.add(new THREE.Mesh(coreGeom, coreMat));

    // Soft outer glow halo tube
    const glowGeom = new THREE.TubeGeometry(curve, tubularSegments, 2.35, 10, false);
    const glowMat = new THREE.MeshBasicMaterial({
      color,
      transparent: true,
      opacity: 0.22,
      depthWrite: false,
    });
    group.add(new THREE.Mesh(glowGeom, glowMat));

    // Animated directional chevrons flowing along the curve
    const totalLen = curve.getLength();
    const arrowCount = Math.min(28, Math.max(4, Math.floor(totalLen / 24)));
    const coneGeom = new THREE.ConeGeometry(1.65, 3.8, 12);
    coneGeom.rotateX(Math.PI / 2);
    const coneMat = new THREE.MeshBasicMaterial({ color: 0xffffff });

    for (let i = 0; i < arrowCount; i++) {
      const cone = new THREE.Mesh(coneGeom, coneMat);
      group.add(cone);
      flowArrows.push({ mesh: cone, curve, baseU: i / arrowCount });
    }

    // Start marker (pulsing blue beacon)
    const startPt = pts[0];
    const startOrb = new THREE.Mesh(
      new THREE.SphereGeometry(2.6, 20, 20),
      new THREE.MeshStandardMaterial({ color: 0x3b82f6, emissive: 0x2563eb, emissiveIntensity: 0.9 }),
    );
    startOrb.position.copy(startPt);
    group.add(startOrb);

    startPulseMesh = new THREE.Mesh(
      new THREE.RingGeometry(3.2, 5.6, 32),
      new THREE.MeshBasicMaterial({ color: 0x60a5fa, side: THREE.DoubleSide, transparent: true, opacity: 0.75 }),
    );
    startPulseMesh.rotation.x = -Math.PI / 2;
    startPulseMesh.position.set(startPt.x, startPt.y - 0.5, startPt.z);
    group.add(startPulseMesh);

    // Destination beacon (cyan pin + light pillar)
    const endPt = pts[pts.length - 1];
    const endOrb = new THREE.Mesh(
      new THREE.SphereGeometry(3.0, 20, 20),
      new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x06b6d4, emissiveIntensity: 1.1 }),
    );
    endOrb.position.set(endPt.x, endPt.y + 2.5, endPt.z);
    group.add(endOrb);

    const beam = new THREE.Mesh(
      new THREE.CylinderGeometry(0.45, 2.2, 26, 16, 1, true),
      new THREE.MeshBasicMaterial({
        color: 0x22d3ee,
        transparent: true,
        opacity: 0.28,
        side: THREE.DoubleSide,
        depthWrite: false,
      }),
    );
    beam.position.set(endPt.x, endPt.y + 13, endPt.z);
    group.add(beam);
  }

  function highlightStepNode(node) {
    if (stepFocusMesh) {
      group.remove(stepFocusMesh);
      stepFocusMesh = null;
    }
    if (!node) return;
    const pos = nodeWorldPosition(node);
    stepFocusMesh = new THREE.Mesh(
      new THREE.RingGeometry(4.0, 6.2, 32),
      new THREE.MeshBasicMaterial({ color: 0xfacc15, side: THREE.DoubleSide, transparent: true, opacity: 0.9 }),
    );
    stepFocusMesh.rotation.x = -Math.PI / 2;
    stepFocusMesh.position.set(pos.x, pos.y - 0.3, pos.z);
    group.add(stepFocusMesh);
    return pos;
  }

  // Animate chevron flow & beacon pulse on every frame
  sceneCtx.onFrame((now) => {
    const tSec = now * 0.001;
    for (const item of flowArrows) {
      const u = (item.baseU + tSec * 0.12) % 1;
      const p = item.curve.getPointAt(u);
      const tangent = item.curve.getTangentAt(u);
      item.mesh.position.copy(p);
      item.mesh.position.y += 0.35;
      item.mesh.lookAt(p.clone().add(tangent));
    }
    if (startPulseMesh) {
      const s = 1 + 0.45 * Math.sin(tSec * 3.2);
      startPulseMesh.scale.set(s, s, 1);
      startPulseMesh.material.opacity = 0.75 - 0.35 * Math.sin(tSec * 3.2);
    }
    if (stepFocusMesh) {
      const s = 1 + 0.25 * Math.sin(tSec * 4.5);
      stepFocusMesh.scale.set(s, s, 1);
    }
  });

  return {
    drawRoute,
    clear,
    highlightStepNode,
    nodeWorldPosition,
    setVisible(visible) {
      group.visible = !!visible;
    },
  };
}
