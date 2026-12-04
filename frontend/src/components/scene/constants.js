// Shared 3D coordinate mapping (see CLAUDE.md "Coordinates and floors").
export const FLOOR_HEIGHT = 4

// campus (x east, y north, floor) -> Three.js world position [x, y, z]
export function toWorld(x, y, floor = 0, explodeFactor = 1) {
  return [x, floor * FLOOR_HEIGHT * explodeFactor, -y]
}
