// Local-only inventory with bundled renderer and workers. The basemap stays online.
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
const root = fileURLToPath(new URL('.', import.meta.url));
const dest = resolve(root, '../out/world');
const read = name => readFileSync(resolve(root, name), 'utf8');
const inventory = JSON.parse(read('../out/world/inventory.json'));
assert.equal(inventory.distribution, 'local only');
const lib = './node_modules/maplibre-gl/dist/';
const bundle = async options => (await build({
    absWorkingDir: root, bundle: true, write: false, minify: true,
    format: 'esm', target: 'es2022', legalComments: 'inline', ...options,
})).outputFiles[0].text;
const worker = await bundle({entryPoints: [lib + 'maplibre-gl-worker.mjs']});
const contents = read('explorer.js').replace('./maplibre/maplibre-gl.mjs', 'maplibre-gl')
    .replace('const $ =', () => `maplibre.setWorkerUrl(URL.createObjectURL(new Blob([${JSON.stringify(worker)}], {type:'text/javascript'})));
const $ =`);
const js = await bundle({stdin:{contents, resolveDir:root}, external:['./scene.js']});
assert(!/<\/script/i.test(js));
const page = read('explorer.html')
    .replace("script-src 'self'", "script-src 'unsafe-inline'")
    .replace('<link rel="stylesheet" href="maplibre/maplibre-gl.css">', () => '<style>'+read(lib+'maplibre-gl.css')+'</style>')
    .replace(/<nav .*?<\/nav>/, '<b>Private map</b>')
    .replace('from OpenStreetMap, and detailed 3D models of the Model 3 and Cybercab', 'from Supercharge.info')
    .replace('<script type="module" src="explorer.js"></script>', () =>
        '<!-- '+read('node_modules/maplibre-gl/LICENSE.txt')+' -->\n'+
        '<script id="inventory" type="application/json">'+JSON.stringify(inventory).replaceAll('<','\\u003c')+'</script>\n'+
        '<script type="module">'+js+'</script>');
writeFileSync(resolve(dest, 'index.html'),page);
