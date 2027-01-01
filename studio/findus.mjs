// Bundle the local review file separately from the OSM-only Pages build.
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = fileURLToPath(new URL('.', import.meta.url));
const dir = resolve(process.argv[2]);
const read = path => JSON.parse(readFileSync(resolve(dir, path), 'utf8'));
const templates = {}, scenes = [];
const index = read('index.json');
for (const { name, slug, count, scene, evidence } of index.sites) {
    if (!scene) continue;
    assert.match(scene, /^scenes\/[0-9a-f]{64}\.gltf$/);
    const doc = read(scene);
    const key = evidence.model;
    assert(['hoop', 'slab'].includes(key));
    assert.equal(doc.nodes.length, count);
    scenes.push({ name, slug, count, evidence, nodes: doc.nodes });
    if (templates[key]) continue;
    const bytes = readFileSync(resolve(dir, 'scenes', key + '.bin'));
    doc.buffers[0].uri = 'data:application/octet-stream;base64,' + bytes.toString('base64');
    delete doc.asset.extras;
    delete doc.nodes;
    templates[key] = doc;
}
const { outputFiles } = await build({
    absWorkingDir: root, entryPoints: ['findus.js'], bundle: true, minify: true,
    write: false, legalComments: 'inline',
});
const js = outputFiles[0].text;
assert(!/<\/script/i.test(js));
const data = JSON.stringify({ scenes, templates }).replaceAll('<', '\\u003c');
const license = readFileSync(resolve(root, 'node_modules/three/LICENSE'), 'utf8');
const page = readFileSync(resolve(root, 'findus.html'), 'utf8')
    .replace('<title>Find Us', index.source === 'OSM survey' ? '<title>OSM survey' : '<title>Find Us')
    .replace('__DATA__', () => data).replace('__JS__', () => js)
    .replace('__LICENSE__', () => license);
writeFileSync(resolve(dir, 'review.html'), page);
