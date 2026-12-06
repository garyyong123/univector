// Copies static campus media (models/*.glb, plots/*, logo.*, cover.*) into frontend/dist/campus-assets/<slug>/
// so Vercel serves large 3D models (e.g. 58 MB map.glb) and images directly from the static CDN
// instead of through the 4.5 MB-capped serverless API function.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..', '..');
const campusesDir = path.join(repoRoot, 'backend', 'campuses');
const outRoot = path.join(repoRoot, 'frontend', 'dist', 'campus-assets');

const ASSET_EXTS = new Set(['.glb', '.gltf', '.png', '.jpg', '.jpeg', '.webp']);

function copyMatching(srcDir, dstDir) {
  if (!fs.existsSync(srcDir)) return 0;
  let copied = 0;
  for (const entry of fs.readdirSync(srcDir, { withFileTypes: true })) {
    const src = path.join(srcDir, entry.name);
    const dst = path.join(dstDir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === 'models' || entry.name === 'plots') {
        copied += copyMatching(src, dst);
      }
    } else if (entry.isFile() && ASSET_EXTS.has(path.extname(entry.name).toLowerCase())) {
      fs.mkdirSync(dstDir, { recursive: true });
      fs.copyFileSync(src, dst);
      copied += 1;
    }
  }
  return copied;
}

if (fs.existsSync(campusesDir)) {
  let total = 0;
  for (const entry of fs.readdirSync(campusesDir, { withFileTypes: true })) {
    if (!entry.isDirectory()) continue;
    total += copyMatching(path.join(campusesDir, entry.name), path.join(outRoot, entry.name));
  }
  console.log(`[copy-campus-assets] copied ${total} campus asset(s) to frontend/dist/campus-assets`);
}
