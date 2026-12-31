// Pack the exported GLBs and an entirely local WebGL viewer into one HTML file.
import { build } from 'esbuild';
import { strict as assert } from 'node:assert';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('.', import.meta.url));
const dir = resolve(root, '../out/vehicles');
const files = {}, parts = {};

// The two finishes share a binary chunk. Keep the original JSON padding so
// each downloadable GLB still matches the checksum from the Python exporter.
function store(chunk) {
    const id = createHash('sha256').update(chunk).digest('hex');
    parts[id] ??= chunk.toString('base64');
    return id;
}
for (const name of ['highland-white', 'model3', 'cybercab']) {
    const raw = readFileSync(resolve(dir, name + '.glb'));
    assert.equal(raw.toString('ascii', 0, 4), 'glTF');
    assert.equal(raw.readUInt32LE(4), 2);
    assert.equal(raw.readUInt32LE(8), raw.length);
    assert.equal(raw.toString('ascii', 16, 20), 'JSON');
    const end = 20 + raw.readUInt32LE(12);
    const meta = JSON.parse(raw.toString('utf8', 20, end));
    for (const entry of [...meta.buffers, ...(meta.images ?? [])]) {
        assert(!('uri' in entry), 'External resource in ' + name);
    }
    files[name] = [store(raw.subarray(0, end)), store(raw.subarray(end))];
}

const { outputFiles } = await build({
    absWorkingDir: root, entryPoints: ['studio.js'], target: 'es2020',
    format: 'iife', bundle: true, write: false, minify: true, charset: 'utf8',
    legalComments: 'inline',
});
const js = outputFiles[0].text;
assert(!/<\/script/i.test(js));
const license = readFileSync(resolve(root, 'node_modules/three/LICENSE'), 'utf8');
const page = readFileSync(resolve(root, 'studio.html'), 'utf8')
    .replace('__THREE_LICENSE__', () => license)
    .replace('__BUNDLE__', () => js)
    .replace('__MODELS__', () => JSON.stringify({ files, parts }));
const dest = resolve(dir, 'vehicle-studio.html');
writeFileSync(dest, page);
console.log(dest);
