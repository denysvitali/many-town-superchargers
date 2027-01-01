// Assemble the public site in out/site from the viewer, the map and an OSM-only site list.
import { strict as assert } from 'node:assert';
import { cpSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import { fetchAssets } from './assets.mjs';

const root = fileURLToPath(new URL('.', import.meta.url));
const dest = resolve(root, '../out/site');
const { license, sites } = JSON.parse(readFileSync(resolve(dest, 'sites.json')));
assert.equal(license, 'ODbL-1.0');
assert(sites.length);

mkdirSync(resolve(dest, 'cars'), { recursive: true });
cpSync(resolve(root, 'explorer.html'), resolve(dest, 'index.html'));
cpSync(resolve(root, 'explorer.js'), resolve(dest, 'explorer.js'));
await build({
    absWorkingDir: root, entryPoints: ['scene.js'], outfile: resolve(dest, 'scene.js'),
    format: 'esm', target: 'es2022', bundle: true, minify: true, legalComments: 'inline',
});
for (const post of ['hoop', 'slab']) assert(existsSync(resolve(dest, `models/${post}.glb`)));
for (const car of ['highland-white', 'model3'])
    cpSync(resolve(root, `../out/vehicles/${car}.glb`), resolve(dest, `models/${car}.glb`));
await fetchAssets(resolve(root, '../out/cache/polyhaven'), resolve(dest, 'scans'));
const maplibre = resolve(root, 'node_modules/maplibre-gl');
for (const file of ['maplibre-gl.mjs', 'maplibre-gl-shared.mjs', 'maplibre-gl-worker.mjs', 'maplibre-gl.css'])
    cpSync(resolve(maplibre, 'dist', file), resolve(dest, 'maplibre', file));
cpSync(resolve(maplibre, 'LICENSE.txt'), resolve(dest, 'maplibre/LICENSE.txt'));

// The offline viewer has nowhere to go back to. Turn its logo into a link here.
const viewer = readFileSync(resolve(root, '../out/vehicles/vehicle-studio.html'), 'utf8');
const brand = /<div class="brand">([\s\S]*?)<strong>many-town<\/strong><span>Vehicle studio<\/span>\s*<\/div>/;
assert(brand.test(viewer));
writeFileSync(resolve(dest, 'cars/index.html'), viewer.replace(brand, (_, mark) =>
    `<a class="brand" href="../" aria-label="All Supercharger sites" style="pointer-events:auto;color:inherit;text-decoration:none">${mark}<strong>many-town</strong><span>← Sites</span></a>`));
console.log(dest, sites.length, 'sites');
