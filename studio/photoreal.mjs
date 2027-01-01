// Private offline companion to a Rust survey. No imagery goes into the bundle.
import { build } from 'esbuild';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = fileURLToPath(new URL('.', import.meta.url));
const dir = resolve(process.argv[2]);
const publicDir = resolve(root, '../out/site');
assert(relative(publicDir, dir).startsWith('..' + sep), 'Choose a private survey directory');
const read = path => JSON.parse(readFileSync(resolve(dir, path), 'utf8'));
const sites = [];
const index = read('index.json');
assert.equal(index.source, 'OSM survey');
for (const s of index.sites) {
    if (!s.scene) continue;
    assert.match(s.slug, /^[0-9a-f]{64}$/);
    assert.equal(s.scene, 'scenes/' + s.slug + '.gltf');
    const { nodes } = read(s.scene);
    assert.equal(nodes.length, s.count);
    assert(['slab', 'hoop'].includes(s.evidence.model));
    const posts = nodes.map(({translation:[x,,z], rotation:[,sin,,cos]}) =>
        [x, z, -360 * Math.atan2(sin, cos) / Math.PI]);
    const site = { id:s.id, name:s.name, posts, metric:true, v4:s.evidence.model === 'slab',
        paint:s.evidence.paint, source:s.evidence.attribution ?? 'OpenStreetMap' };
    const context = { buildings:[], woods:[], roads:[], edges:[] };
    const origin = s.trace?.rows[0].posts[0] ?? s.posts[0];
    const local = point => point.map((v,i) => (v-origin[i])*s.metres/s.size);
    if (!s.trace) {
        site.bays = s.bays.filter(b => b.length === 4).map(b => b.map(local));
        if (s.outline.length >= 3) site.outline = s.outline.map(local);
    }
    const path = 'context/' + s.slug + '.json';
    if (existsSync(resolve(dir,path))) {
        const sketch = read(path);
        assert.equal(sketch.id, s.id);
        assert.equal(sketch.fingerprint, s.fingerprint);
        assert(s.trace, 'Context sketches require a traced aerial');
        if (sketch.lot) site.outline = sketch.lot.map(local);
        for (const {ring,height} of sketch.buildings ?? [])
            context.buildings.push({ring:ring.map(local),height,base:0});
        for (const ring of sketch.woods ?? []) context.woods.push(ring.map(local));
        for (const {line,fence} of sketch.edges ?? []) {
            assert.equal(line.length,2);
            context.edges.push({line:line.map(local),fence});
        }
    }
    sites.push({site,context});
}
assert(sites.length, 'No renderable survey sites');
const assets = {};
for (const file of ['models/hoop.glb','models/slab.glb','scans/day.hdr','scans/dusk.hdr',
    'scans/asphalt.jpg','scans/asphalt-normal.jpg','scans/concrete.jpg','scans/concrete-normal.jpg','scans/grass.jpg'])
    assets[file] = readFileSync(resolve(publicDir,file)).toString('base64');
const { outputFiles } = await build({ absWorkingDir:root, entryPoints:['photoreal.js'],
    bundle:true, minify:true, write:false, legalComments:'inline' });
const js = outputFiles[0].text;
assert(!/<\/script/i.test(js));
const license = readFileSync(resolve(root,'node_modules/three/LICENSE'),'utf8');
const data = JSON.stringify({ sites, assets }).replaceAll('<','\\u003c');
writeFileSync(resolve(dir,'photoreal.html'), `<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Supercharger survey · 3D</title>
<style>
body{margin:0;background:#1c2428;color:white;font:14px system-ui}
canvas{width:100vw;height:100dvh;display:block}
nav,footer,output{position:fixed;left:16px;right:16px;display:flex;gap:6px;flex-wrap:wrap}
nav{top:16px}button,select{font:inherit;font-weight:600;border:0;border-radius:22px;
padding:10px 16px;background:#fffffff2;color:#192227;max-width:100%;cursor:pointer}
footer{bottom:12px;text-shadow:0 1px 3px black;font-size:12px}
output{top:48%;justify-content:center;text-shadow:0 1px 3px black;pointer-events:none}
</style>
<canvas></canvas>
<nav><select aria-label="Site"></select><button id="view">Overview</button><button id="light">Dusk</button></nav>
<output></output><footer></footer>
<script type="application/json" id="data">${data}</script>
<!-- ${license} -->
<script>${js}</script>`);
