// Private offline companion to a Rust survey. No imagery goes into the bundle.
import { build } from 'esbuild';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const root = fileURLToPath(new URL('.', import.meta.url));
const dir = resolve(process.argv[2]);
const publicDir = resolve(root, '../out/site');
assert(relative(publicDir, dir).startsWith('..' + sep), 'Choose a private survey directory');
const read = path => JSON.parse(readFileSync(resolve(dir, path), 'utf8'));
const inside = ([x,y], ring) => ring.reduce((hit, [ax,ay], i) => {
    const [bx,by] = ring.at(i-1);
    return ay > y !== by > y && x < (bx-ax)*(y-ay)/(by-ay)+ax ? !hit : hit;
}, false);
const sites = [];
const index = read('index.json');
assert.equal(index.source, 'OSM survey');
// Optional offline scenery for mapped rows without a separate local extract.
// The first mapped post anchors the scene. Inventory pins never supply geometry.
const explorer = new Map();
const backgrounds = process.argv.includes('--backgrounds') ? JSON.parse(readFileSync(0,'utf8')) : {};
if (process.argv.includes('--explorer')) {
    const raw = readFileSync(resolve(publicDir, 'sites.json'));
    assert.equal(createHash('sha256').update(raw).digest('hex'), index.mapSha256);
    const osm = JSON.parse(raw);
    assert.equal(osm.license, 'ODbL-1.0');
    for (const s of osm.sites) explorer.set(s.id, s);
}
let current;
process.on('uncaughtExceptionMonitor', () => current && console.error(`Cannot render ${current}`));
for (const s of index.sites) {
    current = `${s.id} (${s.slug})`;
    if (!s.scene) continue;
    assert.match(s.slug, /^[0-9a-f]{64}$/);
    assert.equal(s.scene, 'scenes/' + s.slug + '.gltf');
    const { nodes } = read(s.scene);
    assert.equal(nodes.length, s.count);
    assert(['slab', 'hoop'].includes(s.evidence.model));
    const slabs = s.evidence.models?.map(m => m === 'slab');
    if (slabs) assert(slabs.length === s.count && s.evidence.models.every(m => ['slab','hoop'].includes(m)));
    const slab = i => slabs ? slabs[i] : s.evidence.model === 'slab';
    const posts = nodes.map(({translation:[x,,z], rotation:[,sin,,cos]}) =>
        [x, z, -360 * Math.atan2(sin, cos) / Math.PI]);
    const site = { id:s.id, slug:s.slug, region:s.region, name:s.name, posts, metric:true, v4:s.evidence.model === 'slab', slabs,
        paint:s.evidence.paint, source:s.evidence.attribution ?? 'OpenStreetMap' };
    const firstRow = s.trace?.rows?.[0];
    if (firstRow) site.aisleBearing = posts[0][2] - (firstRow.facingOffsetDegrees ?? 0);
    const origin = s.trace?.rows?.[0].posts[0] ?? s.trace?.posts?.[0].point ?? s.posts[0];
    const local = point => point.map((v,i) => (v-origin[i])*s.metres/s.size);
    const mapped = !s.trace && explorer.get(s.id);
    const background = s.trace && !s.surroundings && backgrounds[s.slug];
    let g = s.surroundings ?? (background || {}), project = local;
    if (mapped) {
        assert.equal(mapped.posts.length, posts.length);
        for (const field of ['pairs', 'pavers', 'blockPaving'])
            if (mapped[field]) site[field] = mapped[field];
        if (!s.surroundings && mapped.scenery) {
            assert.equal(mapped.scenery, 'scenery/' + s.id.replace('/', '-') + '.json');
            assert.match(mapped.scenery, /^scenery\/(node|way|relation)-[0-9]+\.json$/);
            const [lat, lon] = mapped.posts[0];
            const east = 111320 * Math.cos(lat * Math.PI / 180);
            project = ([y, x]) => [(x - lon) * east, (lat - y) * 111132];
            g = JSON.parse(readFileSync(resolve(publicDir, mapped.scenery)));
            if (mapped.parkingLots) g.parking = mapped.parkingLots;
            if (mapped.parkingSpaces) g.parkingSpaces = mapped.parkingSpaces;
        }
    }
    const context = {
        buildings:(g.buildings ?? []).map(b => ({...b,ring:b.ring.map(project)})),
        roads:(g.roads ?? []).map(r => ({...r,line:r.line.map(project)})),
        woods:(g.woods ?? []).map(r => r.map(project)),
        parkingSpaces:(g.parkingSpaces ?? []).map(r => r.map(project)),
        parking:(g.parking ?? []).map(r => r.map(project)),
        trees:(g.trees ?? []).map(project), lights:(g.lights ?? []).map(project),
        edges:(g.edges ?? []).map(e => ({...e,line:e.line.map(project)})), rooflights:[], islands:[], markings:[],
    };
    if (!s.trace) {
        site.bays = s.bays.filter(b => b.length === 4).map(b => b.map(local));
        if (s.outline.length >= 3) site.outline = s.outline.map(local);
    }
    const path = 'context/' + s.slug + '.json';
    if (existsSync(resolve(dir,path))) {
        const sketch = read(path);
        assert.equal(sketch.id, s.id);
        assert.equal(sketch.fingerprint, s.fingerprint);
        assert(!s.image?.visualOnly, 'This aerial is for visual comparison only');
        assert(s.trace || s.image?.sha256 || sketch.source, 'Context sketches require aerial evidence');
        if (sketch.source) site.source = sketch.source;
        if (sketch.pavers) site.pavers = true;
        if (sketch.paverBearing !== undefined) {
            const bearing = sketch.paverBearing;
            assert(sketch.pavers === true && Number.isFinite(bearing) && bearing >= 0 && bearing < 360);
            site.paverBearing = bearing;
        }
        if (sketch.aisleBearing !== undefined) {
            const bearing = sketch.aisleBearing;
            assert(Number.isFinite(bearing) && bearing >= 0 && bearing < 360);
            site.aisleBearing = bearing;
        }
        const inImage = p => Array.isArray(p) && p.length === 2
            && p.every(x => Number.isFinite(x) && x >= 0 && x <= s.size);
        if (sketch.surfaces) {
            assert(!sketch.pavers, 'Use separate surface polygons or one grid for the lot');
            context.surfaces = sketch.surfaces.map(({ring,material,bearing}) => {
                assert(['redAsphalt','darkAsphalt','greenAsphalt','blueAsphalt','gravel','greyGravel','blockPaving','darkPaving','grassGrid',
                    'interlocking','darkInterlocking','concrete','artificialTurf','poolWater'].includes(material));
                assert(Array.isArray(ring) && ring.length >= 3 && ring.every(inImage));
                if (bearing !== undefined)
                    assert(Number.isFinite(bearing) && bearing >= 0 && bearing < 360);
                return {ring:ring.map(local),material,bearing};
            });
        }
        for (const ring of sketch.parking ?? []) context.parking.push(ring.map(local));
        if (sketch.accessiblePaint !== undefined) {
            assert(['white','yellow'].includes(sketch.accessiblePaint));
            if (sketch.accessiblePaint === 'white')
                site.paint = site.paint?.map(([line,,...style]) => [line,false,...style]);
        }
        if (sketch.lot) site.outline = sketch.lot.map(local);
        for (const {ring,height,kind,id,wallColour,roofColour} of sketch.buildings ?? []) {
            for (const colour of [wallColour,roofColour]) {
                if (colour !== undefined) assert.match(colour,/^#[0-9a-f]{6}$/i);
            }
            const footprint = ring.map(local);
            // The scene leaves out a cabinet that covers a post.
            if (kind === 'power_cabinet' && posts.some(p => inside(p, footprint)))
                console.warn(`${s.name ?? s.id}: a sketched cabinet covers a post and is not drawn`);
            if (id) context.buildings = context.buildings.filter(b => b.id !== id);
            context.buildings.push({ring:footprint,height,kind,wallColour,roofColour,base:0});
        }
        if (sketch.retainMappedParking !== undefined) {
            assert.equal(typeof sketch.retainMappedParking,'boolean');
            context.retainMappedParking = sketch.retainMappedParking;
        }
        if (sketch.markings?.length && !background && !context.retainMappedParking)
            context.parkingSpaces = [];
        const measuredSpan = line => {
            assert(Array.isArray(line) && line.length === 2 && line.every(inImage));
            const [a,b] = line.map(local);
            const length = Math.hypot(a[0]-b[0],a[1]-b[1]);
            assert(length >= .35 && length <= 3);
            return [a,b];
        };
        context.wheelStops = (sketch.wheelStops ?? []).map(({line,color='white'}) => {
            assert(['white','yellow'].includes(color));
            return {line:measuredSpan(line),color};
        });
        if (sketch.footings) {
            assert(Array.isArray(sketch.footings));
            context.footings = [];
            for (const {post,width,depth,height,rounded=false} of sketch.footings) {
                assert(Number.isInteger(post) && post >= 0 && post < posts.length);
                assert(!context.footings[post], 'Duplicate post footing');
                assert([width,depth,height].every(Number.isFinite));
                assert(width >= (slab(post) ? .22 : .9) && width <= 2.5);
                assert(depth >= (slab(post) ? .68 : .36) && depth <= 2.5);
                assert(height > 0 && height <= .75);
                assert(typeof rounded === 'boolean' && (!rounded || width >= depth));
                context.footings[post] = {width,depth,height,rounded};
            }
        }
        const paint = ['white','yellow','blue','red','green'];
        context.stencils = (sketch.stencils ?? []).map(({line,kind,color='white'}) => {
            assert(['riservato','evPlug','plug','tesla','teslaT'].includes(kind));
            assert(paint.includes(color));
            return {line:measuredSpan(line),kind,color};
        });
        for (const {line,color='white',width=.105} of sketch.markings ?? []) {
            assert.equal(line.length,2);
            assert([...paint,'greyPavers','redPavers','darkPavers'].includes(color));
            assert(Number.isFinite(width) && width > 0 && width <= .6, `marking width ${width} m, use at most 0.6`);
            context.markings.push({line:line.map(local),color,width});
        }
        for (const ring of sketch.islands ?? []) context.islands.push(ring.map(local));
        for (const {line,height} of sketch.rooflights ?? [])
            context.rooflights.push({line:line.map(local),height});
        for (const point of sketch.trees ?? []) context.trees.push(local(point));
        for (const point of sketch.lights ?? []) context.lights.push(local(point));
        for (const ring of sketch.woods ?? []) context.woods.push(ring.map(local));
        for (const {line,fence,kind,height} of sketch.edges ?? []) {
            assert.equal(line.length,2);
            assert([undefined,'hedge','wall','fence','kerb','timberRail','timberScreen'].includes(kind));
            if (height !== undefined) {
                const [low,high] = {wall:[.1,10], kerb:[.02,.4]}[kind] ?? [];
                assert(Number.isFinite(height) && height >= low && height <= high);
            }
            context.edges.push({line:line.map(local),fence,kind,height});
        }
    }
    sites.push({site,context});
}
current = undefined;
assert(sites.length, 'No renderable survey sites');
const assets = {};
for (const file of ['models/hoop.glb','models/slab.glb','scans/day.hdr','scans/dusk.hdr',
    'scans/asphalt.jpg','scans/asphalt-normal.jpg','scans/concrete.jpg','scans/concrete-normal.jpg','scans/grass.jpg',
    'scans/shrub-diff.jpg','scans/shrub-alpha.jpg'])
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
select{width:min(100%,360px);text-overflow:ellipsis}
footer{bottom:12px;text-shadow:0 1px 3px black;font-size:12px}
output{top:48%;justify-content:center;text-shadow:0 1px 3px black;pointer-events:none}
</style>
<canvas></canvas>
<nav><select aria-label="Site"></select><button id="view">Eye level</button><button id="buildings">Site view</button><button id="lot">Parking lot</button><button id="light">Dusk</button></nav>
<output></output><footer></footer>
<script type="application/json" id="data">${data}</script>
<!-- ${license} -->
<script>${js}</script>`);
