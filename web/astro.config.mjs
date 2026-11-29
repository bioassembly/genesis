import { defineConfig } from 'astro/config';
import fs from 'node:fs';
import { base, origin } from './scripts/site-config.mjs';

const metaFile = new URL('./src/data/meta.json', import.meta.url);
if (!fs.existsSync(metaFile)) throw new Error('Run npm run sync before starting Astro');
const meta = JSON.parse(fs.readFileSync(metaFile, 'utf8'));
if (meta.base !== base) {
  throw new Error('Run npm run sync with the same GENESIS_BASE_PATH before starting Astro');
}

export default defineConfig({ outDir: '../dist-web', site: origin, base });
