import { cpSync, existsSync, mkdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const distDir = process.env.NEXT_DIST_DIR || '.next';
const outputDir = path.resolve(root, distDir);
const standaloneDir = path.join(outputDir, 'standalone');
const standaloneBuildDir = path.join(standaloneDir, distDir);
const staticDir = path.join(outputDir, 'static');

if (!existsSync(staticDir)) {
  throw new Error(`Next static assets not found: ${staticDir}. Build the frontend first.`);
}

mkdirSync(standaloneBuildDir, { recursive: true });
cpSync(staticDir, path.join(standaloneBuildDir, 'static'), { recursive: true, force: true });

const publicDir = path.join(root, 'public');
if (existsSync(publicDir)) {
  cpSync(publicDir, path.join(standaloneDir, 'public'), { recursive: true, force: true });
}
