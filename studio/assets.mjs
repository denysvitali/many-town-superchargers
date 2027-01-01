// Fetch the CC0 skies and surface scans for the site scenes. They stay out of Git.
import { strict as assert } from 'node:assert';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const HOST = 'https://dl.polyhaven.org/file/ph-assets/';
const texture = (name, map) => `Textures/jpg/1k/${name}/${name}_${map}_1k.jpg`;
const FILES = {
    'shrub-diff.jpg': ['Models/jpg/1k/shrub_03/shrub_03_diff_1k.jpg',
        '3cadc7aba46d3aabbd7d6d2b1d04aa32e2a7da0bc87c2d38ef3cb1ee42cb03ec'],
    'shrub-alpha.jpg': ['Models/jpg/1k/shrub_03/shrub_03_alpha_1k.jpg',
        'a696908aa8144a2697eb528815acf103ac6c5e3511aace8383f771b2f9c4ade8'],
    'day.hdr': ['HDRIs/hdr/2k/kloofendal_48d_partly_cloudy_puresky_2k.hdr',
        '5244534e9cf5b606f2ff513aa00ddb161b0a4826ffd88a0d3bd03ac29247d198'],
    'dusk.hdr': ['HDRIs/hdr/2k/qwantani_dusk_2_puresky_2k.hdr',
        '440d1b5d29c79bea0985a13777642df6829e80399602a9d5f39bc20203ae6d1b'],
    'asphalt.jpg': [texture('asphalt_04', 'diff'),
        '837a78bb1e94864c221f847c85480484e953a9ee958772481dd2c501e18def2e'],
    'asphalt-normal.jpg': [texture('asphalt_04', 'nor_gl'),
        '18b91c2a6d83a8fbaa8d7fe84e80a66bd6451e4ec2774a09bf4429498c8f3912'],
    'concrete.jpg': [texture('concrete_pavement', 'diff'),
        '70d3ff969a7421c7ae057b5d16386d11f5e59c6740db643352e1039413f419c4'],
    'concrete-normal.jpg': [texture('concrete_pavement', 'nor_gl'),
        'a5009e409ff0f7b2d19e1316fe5e2b2b4f28e4a6b79990a664be69d4e8a0e690'],
    'grass.jpg': [texture('sparse_grass', 'diff'),
        'ae94f2b34597b9108eefd88217f55eccaec6d6b382e858a478ee92df90e66617'],
};

export async function fetchAssets(cache, dest) {
    mkdirSync(cache, { recursive: true });
    mkdirSync(dest, { recursive: true });
    for (const [name, [path, digest]] of Object.entries(FILES)) {
        const file = resolve(cache, name);
        if (!existsSync(file)) {
            const reply = await fetch(HOST + path);
            assert(reply.ok, `${path} ${reply.status}`);
            writeFileSync(file, Buffer.from(await reply.arrayBuffer()));
        }
        const raw = readFileSync(file);
        assert.equal(createHash('sha256').update(raw).digest('hex'), digest, name);
        writeFileSync(resolve(dest, name), raw);
    }
}
