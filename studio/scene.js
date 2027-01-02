// Only mapped posts and bays enter the public scene.
import { fitDistance, obscured } from './framing.js';
import { visibleRuns } from './dividers.js';
import { Detail, finishes } from './landscape.js';
import * as T from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';

const UP = new T.Vector3(0, 1, 0);
const WIDTHS = {
    motorway: 11, trunk: 9, primary: 8, secondary: 7.5, tertiary: 7, minor: 6, service: 4.5, track: 3, path: 1.8,
};
const TIMES = {
    day: { exposure: 1.15, sun: 6, tint: '#fff1dc', fog: '#b9c6d3', lamps: 0.25, turn: 0.55 },
    dusk: { exposure: 0.34, sun: 2.2, tint: '#ff9a62', fog: '#8d8794', lamps: 1, turn: 2.3 },
};
const radians = degrees => degrees * Math.PI / 180;
// Bearings run clockwise from north, which is -Z.
const ahead = turn => new T.Vector2(Math.sin(radians(turn)), -Math.cos(radians(turn)));
const side = d => new T.Vector2(-d.y, d.x);
const spin = turn => new T.Quaternion().setFromAxisAngle(UP, -radians(turn));

// The importer accepts a single ridge only for near-rectangular footprints.
// Close both gable ends with the facade finish and hips with the roof finish.
function roofGeometry(ring, ridge) {
    if (!ridge) {
        const flat = new T.ShapeGeometry(new T.Shape(ring.map(p => new T.Vector2(p.x,-p.y))));
        return flat.rotateX(-Math.PI / 2);
    }
    const [first, h, inset] = ridge;
    const [a,b,c,d] = ring.map((_,i) => ring[(first+i)%4]);
    const left = a.clone().lerp(d,.5), right = b.clone().lerp(c,.5);
    const p = left.clone().lerp(right,inset), q = right.clone().lerp(left,inset);
    const positions = [], uv = [];
    const triangle = (i,j,k,hi=0,hj=0,hk=h) => {
        const axis = j.clone().sub(i).normalize();
        for (const [point,y] of [[i,hi],[j,hj],[k,hk]]) {
            const delta = point.clone().sub(i);
            positions.push(point.x,y,point.y);
            uv.push(delta.dot(axis),Math.hypot(delta.cross(axis),y-hi));
        }
    };
    triangle(a,b,q);
    triangle(c,d,p);
    if (inset < .5) {
        triangle(q,p,a,h,h,0);
        triangle(p,q,c,h,h,0);
    }
    const end = positions.length/3;
    triangle(d,a,p);
    triangle(b,c,q);
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.Float32BufferAttribute(positions,3));
    geometry.setAttribute('uv', new T.Float32BufferAttribute(uv,2));
    geometry.computeVertexNormals();
    geometry.addGroup(0,end,0);
    geometry.addGroup(end,6,inset ? 0 : 1);
    return geometry;
}

function tint(geometry, value, fallback, from=0) {
    const color = new T.Color(value?.startsWith('#') || Object.hasOwn(T.Color.NAMES,value) ? value : fallback);
    const count = geometry.attributes.position.count;
    const colors = geometry.attributes.color ?? new T.BufferAttribute(new Float32Array(count*3),3);
    for (let i=from;i<count;i++) colors.setXYZ(i,color.r,color.g,color.b);
    geometry.setAttribute('color',colors);
}

function inside(p, ring) {
    let hit = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const a = ring[i], b = ring[j];
        if (a.y > p.y !== b.y > p.y && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) hit = !hit;
    }
    return hit;
}

// Repeatable per site, so a shared link shows the same scene.
function random(seed) {
    let n = [...seed].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619), 2166136261);
    return () => {
        n = Math.imul(n ^ n >>> 15, n | 1);
        n ^= n + Math.imul(n ^ n >>> 7, n | 61);
        return ((n ^ n >>> 14) >>> 0) / 4294967296;
    };
}

function canvas(w, h, draw) {
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    draw(c.getContext('2d'), w, h);
    const t = new T.CanvasTexture(c);
    t.wrapS = t.wrapT = T.RepeatWrapping;
    t.anisotropy = 16;
    return t;
}

// A billboard pin marks a station node whose post positions are not mapped.
function stationPin() {
    const texture = canvas(256, 360, g => {
        g.scale(2, 2);
        g.beginPath();
        g.moveTo(64, 168);
        g.bezierCurveTo(56, 146, 12, 102, 12, 60);
        g.arc(64, 60, 52, Math.PI, 2 * Math.PI);
        g.bezierCurveTo(116, 102, 72, 146, 64, 168);
        g.closePath();
        g.lineJoin = g.lineCap = 'round';
        g.lineWidth = 10;
        g.strokeStyle = '#ffffff';
        g.stroke();
        g.fillStyle = '#d3222c';
        g.fill();
        g.beginPath();
        g.arc(64, 60, 17, 0, 2 * Math.PI);
        g.fillStyle = '#ffffff';
        g.fill();
    });
    texture.wrapS = texture.wrapT = T.ClampToEdgeWrapping;
    texture.colorSpace = T.SRGBColorSpace;
    texture.generateMipmaps = false;
    texture.minFilter = T.LinearFilter;
    return new T.SpriteMaterial({
        map: texture, transparent: true, depthTest: false, depthWrite: false,
        fog: false, toneMapped: false,
    });
}

// ShapeGeometry has metre UVs. Periodic waves keep the pool normals
// continuous across repeated two-metre squares in a traced water surface.
function poolWater() {
    const size = 128, normals = new Uint8Array(size*size*4);
    for (let y=0;y<size;y++) for (let x=0;x<size;x++) {
        const a = x*2*Math.PI/size, b = y*2*Math.PI/size;
        const u = Math.cos(3*a+5*b), v = Math.cos(11*a-2*b), w = Math.cos(4*a-15*b);
        normals.set([128+6*u+11*v+2*w,128+10*u-2*v-7*w,254,255],(y*size+x)*4);
    }
    const normalMap = new T.DataTexture(normals,size,size);
    normalMap.wrapS = normalMap.wrapT = T.RepeatWrapping;
    normalMap.repeat.set(.5,.5);
    normalMap.generateMipmaps = true;
    normalMap.magFilter = T.LinearFilter;
    normalMap.minFilter = T.LinearMipmapLinearFilter;
    normalMap.needsUpdate = true;
    return new T.MeshStandardMaterial({color:'#36acc1',normalMap,roughness:.16,
        polygonOffset:true,polygonOffsetFactor:-4,polygonOffsetUnits:-16});
}

function aggregate(grey) {
    // Coarse gravel, a few millimetres per texel. Avoid repeated seams
    // by wrapping the small stones at both edges of the texture.
    const texture = canvas(384,384,(g,w,h) => {
        const r = random('gravel');
        g.fillStyle = grey ? '#575a5c' : '#887969';
        g.fillRect(0,0,w,h);
        const shades = grey ? ['#727477','#87888a','#68696b','#a5a5a5','#95969a','#65676c']
            : ['#b5a18a','#c8bda9','#928677','#ac9d89','#d4c9b6','#a59b8a'];
        for (let i=0;i<22000;i++) {
            const x = r()*w, y = r()*h, radius = .8+2.4*r(), angle = Math.PI*r();
            g.fillStyle = shades[Math.floor(r()*shades.length)];
            for (const u of [x,x+(x<w/2?w:-w)]) for (const v of [y,y+(y<h/2?h:-h)]) {
                if (u < -4 || u > w+4 || v < -4 || v > h+4) continue;
                g.beginPath();
                g.ellipse(u,v,radius,radius*.65,angle,0,2*Math.PI);
                g.fill();
            }
        }
    });
    texture.colorSpace = T.SRGBColorSpace;
    return texture;
}

// The traced span locates each individual marking. Lettering and icons
// approximate the paint appearance without embedding reference photographs.
function stencilTexture(kind) {
    if (kind === 'plug') return canvas(256,512,g => {
        g.fillStyle = '#fff';
        g.fill(new Path2D('M0 94H46V4H78V94H178V4H210V94H256V151Q255 257 145 278V508H111V278Q1 257 0 151Z'));
    });
    if (kind === 'teslaT') return canvas(384,384,g => {
        g.fillStyle = '#fff';
        g.fill(new Path2D('M4 32 Q192 -24 380 32 L374 52 Q192 -1 10 52 Z M13 64 Q89 42 165 42 L192 76 L219 42 Q295 42 371 64 L354 101 Q305 78 228 85 L192 380 L156 85 Q79 78 30 101 Z'));
    });
    if (kind === 'tesla') return canvas(768,112,g => {
        // Separate strokes keep widely spaced parking letters legible at an angle.
        const strokes = ['M0 10H112 M56 10V112','M0 10H112 M0 56H112 M0 102H112',
            'M112 10H10V56H102V102H0','M10 0V102H112','M0 10H112 M10 112V56H102V112'];
        g.strokeStyle = '#fff';
        g.lineWidth = 20;
        for (const stroke of strokes) {
            g.stroke(new Path2D(stroke));
            g.translate(164,0);
        }
    });
    if (kind === 'riservato') return canvas(768, 144, g => {
        g.fillStyle = '#fff';
        g.font = '900 158px sans-serif';
        g.textAlign = 'center';
        g.fillText('RISERVATO', 384, 129, 750);
    });
    return canvas(512, 336, g => {
        g.strokeStyle = '#fff';
        g.lineWidth = 16;
        g.lineCap = g.lineJoin = 'round';
        const symbol = new Path2D('M67 279 H24 V210 L92 188 L135 130 H246 L305 187 L380 206 V279 H339 M137 279 H268 M278 156 C315 61 396 184 441 96 M402 52 H481 V64 Q481 96 441 96 Q402 96 402 64 Z M421 52 V15 M462 52 V15');
        for (const x of [102,304]) {
            symbol.moveTo(x+35,279);
            symbol.arc(x,279,35,0,2*Math.PI);
        }
        g.stroke(symbol);
    });
}

// Same nominal cell pitch as the native permeable grid. One continuous
// surface across the row, with a column of red inserts aligned to each post.
function parkingGrid(geometry, posts, facing) {
    const along = side(facing), { position, uv } = geometry.attributes;
    const points = Array.from({ length: position.count }, (_, i) =>
        new T.Vector2(position.getX(i), position.getZ(i)));
    const u = points.map(p => p.dot(along)), start = Math.min(...u);
    const rows = 8, pitch = 0.273;
    const columns = Math.ceil((Math.max(...u) - start) / pitch);
    // A changed outline must not allocate an unbounded texture.
    if (!columns || columns > 512) return null;
    const cell = Math.min(24, Math.floor(4096 / columns));
    const inserts = new Set(posts.map(p => Math.floor((p.at.dot(along) - start) / pitch)));
    points.forEach((p, i) => uv.setXY(i, (u[i] - start) / (columns * pitch), p.dot(facing) / (rows * 0.28)));
    const map = canvas(columns * cell, rows * cell, (g, w, h) => {
        const r = random('pavers');
        g.fillStyle = '#b8b5a9';
        g.fillRect(0, 0, w, h);
        for (let x = 0; x < columns; x++) for (let y = 0; y < rows; y++) {
            const red = inserts.has(x);
            g.fillStyle = red ? '#b96450' : r() < 0.5 ? '#716c52' : '#797c54';
            g.beginPath();
            g.roundRect(x * cell + cell/6, y * cell + cell/6, cell*2/3, cell*2/3, cell/12);
            g.fill();
        }
        for (let i = 0; i < w * h / 5; i++) {
            g.fillStyle = r() < 0.5 ? '#0002' : '#fff2';
            g.fillRect(r() * w, r() * h, 1, 1);
        }
    });
    map.colorSpace = T.SRGBColorSpace;
    return new T.MeshStandardMaterial({
        map, color: "#a29e97", bumpMap: map, bumpScale: .035, roughness: 0.95, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -12,
    });
}

// Alternating half courses interlock along the narrow waist of each double-T.
function doubleT(g, w, h, r) {
    const dx = w/24, dy = h/16;
    const border = [[-.6,0],[.6,0],[.6,.18],[.4,.32],[.4,.68],[.6,.82],
        [.6,1],[-.6,1],[-.6,.82],[-.4,.68],[-.4,.32],[-.6,.18]];
    g.lineJoin = 'round';
    g.strokeStyle = '#686862';
    g.lineWidth = 1.5;
    for (let i=0;i<=24;i++) for (let j=-1;j<16;j++) {
        const y = j+(i%2)/2, v = 158+Math.floor(28*r());
        g.fillStyle = 'rgb('+v+','+(v-3)+','+(v-9)+')';
        g.beginPath();
        for (const [u,t] of border) g.lineTo((i+u)*dx,(y+t)*dy);
        g.closePath();
        g.fill();
        g.stroke();
    }
}

// Continuous paving on the observed axis, with herringbone as the default.
function blockPaving(geometry, facing, interlocking=false) {
    const {position,uv} = geometry.attributes;
    const along = side(facing);
    for (let i=0;i<position.count;i++) {
        const p = new T.Vector2(position.getX(i),position.getZ(i));
        uv.setXY(i,p.dot(along)/(interlocking ? 3.3 : 3.2),p.dot(facing)/3.2);
    }
    const map = canvas(1024,1024,(g,w,h) => {
        const r = random('block paving');
        g.fillStyle='#625e55';
        g.fillRect(0,0,w,h);
        if (interlocking) doubleT(g,w,h,r);
        else for (let x=-1;x<32;x++) for (let y=-1;y<32;y++) {
            const index = (x+y+4)%4;
            if (index%2) continue;
            const v = 125+Math.floor(r()*31);
            g.fillStyle='rgb('+v+','+(v-5)+','+(v-16)+')';
            g.beginPath();
            g.roundRect(32*x+1,32*y+1,index ? 30 : 62,index ? 62 : 30,2);
            g.fill();
            g.strokeStyle='#fff4';
            g.stroke();
        }
        for (let i=0;i<w*h/5;i++) {
            g.fillStyle=r()<.5?'#0002':'#fff2';
            g.fillRect(w*r(),h*r(),1,1);
        }
    });
    map.colorSpace = T.SRGBColorSpace;
    return new T.MeshStandardMaterial({map,bumpMap:map,bumpScale:.012,roughness:.9,
        polygonOffset:true,polygonOffsetFactor:-4,polygonOffsetUnits:-16});
}

export class SiteScene {
    constructor(element, asset = name => name) {
        this.asset = asset;
        this.renderer = new T.WebGLRenderer({ canvas: element, antialias: true, powerPreference: 'high-performance' });
        this.renderer.toneMapping = T.ACESFilmicToneMapping;
        this.renderer.shadowMap.enabled = true;
        // Geometry and sun are stationary while orbiting.
        this.renderer.shadowMap.autoUpdate = false;
        this.renderer.shadowMap.type = T.PCFShadowMap;
        this.scene = new T.Scene();
        this.scene.fog = new T.FogExp2('#fff', 0.0021);
        this.camera = new T.PerspectiveCamera(38, 1, 0.1, 1500);
        this.sun = new T.DirectionalLight();
        this.sun.castShadow = true;
        const resolution = Math.min(this.renderer.capabilities.maxTextureSize, innerWidth < 800 ? 2048 : 4096);
        this.sun.shadow.mapSize.set(resolution, resolution);
        this.sun.shadow.normalBias = 0.025;
        this.sun.shadow.radius = 3.5;
        this.scene.add(this.sun, this.sun.target);
        this.controls = new OrbitControls(this.camera, element);
        Object.assign(this.controls, {
            maxPolarAngle: 1.535, minDistance: 1.6, maxDistance: 70, enableDamping: false, screenSpacePanning: false,
        });
        this.controls.addEventListener('change', () => this.paint());
        this.skies = {};
        this.marker = null;
        this.time = 'day';
        this.inset = { left: 0, bottom: 0 };
        addEventListener('resize', () => this.site && this.resize());
    }

    paint() {
        if (this.queued) return;
        this.queued = requestAnimationFrame(() => {
            this.queued = 0;
            if (!this.site) return;
            // Stay above the paving while panning.
            this.controls.target.y = Math.max(0.3, Math.min(6, this.controls.target.y));
            this.render();
        });
    }

    render() {
        // An eye-level near plane loses depth precision high above a large lot.
        // Preserve centimetre-scale separation between asphalt, paint and islands.
        const near = T.MathUtils.clamp((this.camera.position.y - 10) / 15, .1, 10);
        if (this.camera.near !== near) {
            this.camera.near = near;
            this.camera.updateProjectionMatrix();
        }
        if (this.marker) {
            const height = 2 * this.camera.position.distanceTo(this.marker.position)
                * Math.tan(radians(this.camera.fov / 2)) * .08;
            this.marker.scale.set(height * 128 / 180, height, 1);
        }
        this.renderer.render(this.scene, this.camera);
    }

    resize() {
        const w = innerWidth, h = innerHeight, { left, bottom } = this.inset;
        this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
        this.renderer.setSize(w, h, false);
        this.camera.aspect = w / h;
        // Centre the view in the area that the panel leaves free.
        this.camera.setViewOffset(w, h, -left / 2, bottom / 2, w, h);
        this.paint();
    }

    load() {
        return this.loading ??= (async () => {
            const images = new T.TextureLoader(), models = new GLTFLoader();
            const map = async (name, colour) => {
                const t = await images.loadAsync(this.asset(`scans/${name}.jpg`));
                t.wrapS = t.wrapT = T.RepeatWrapping;
                t.anisotropy = 16;
                if (colour) t.colorSpace = T.SRGBColorSpace;
                return t;
            };
            const model = async name => {
                const { scene } = await models.loadAsync(this.asset(`models/${name}.glb`));
                const parts = [];
                scene.updateMatrixWorld(true);
                scene.traverse(o => {
                    if (o.isMesh) parts.push({ material: o.material, geometry: o.geometry.clone().applyMatrix4(o.matrixWorld) });
                });
                return parts;
            };
            this.loadModel = model;
            const [asphalt, bumps, concrete, joints, grass, hoop, slab, leaf, mask] = await Promise.all([
                map('asphalt', true), map('asphalt-normal'), map('concrete', true), map('concrete-normal'),
                map('grass', true), model('hoop'), model('slab'), map('shrub-diff'), map('shrub-alpha'),
            ]);
            this.models = { hoop, slab };
            this.surfaces(asphalt, bumps, concrete, joints, grass, leaf.image, mask.image);
            leaf.dispose(); mask.dispose();
        })();
    }

    surfaces(asphalt, bumps, concrete, joints, grass, leaf, mask) {
        // World-space mapping. A second, larger sample breaks up visible repeats.
        const ground = (options, metres, layer) => {
            const m = new T.MeshStandardMaterial({ ...options, polygonOffset: true, polygonOffsetFactor: -layer, polygonOffsetUnits: -layer * 4 });
            m.onBeforeCompile = shader => {
                shader.vertexShader = shader.vertexShader.replace('#include <uv_vertex>', `#include <uv_vertex>
                    vec2 place = (modelMatrix * vec4(position, 1.)).xz / ${metres.toFixed(2)};
                    #ifdef USE_MAP
                    vMapUv = place;
                    #endif
                    #ifdef USE_NORMALMAP
                    vNormalMapUv = place;
                    #endif`);
                shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', `
                    vec3 near = texture2D(map, vMapUv).rgb;
                    vec3 wide = texture2D(map, vMapUv.yx * .173 + .37).rgb, broad = texture2D(map, vMapUv * .031 + .11).rgb;
                    diffuseColor.rgb *= near * mix(vec3(1.), (wide / .36) * .55 + (broad / .36) * .45, .45);`);
            };
            m.customProgramCacheKey = () => 'ground' + metres;
            return m;
        };
        const bump = new T.Vector2(0.8, 0.8);
        this.makeGravel = grey => ground({map:aggregate(grey),normalMap:bumps,
            normalScale:new T.Vector2(1.4,1.4),roughness:1},1.9,4);
        const lawn = { map:grass, color:new T.Color(1.5,2.1,1.15), roughness:1 };
        this.ground = {
            base: new T.MeshStandardMaterial({ color: '#c1bfb8', roughness: 1 }),
            grass: ground(lawn,3.2,0),
            // At shallow angles the asphalt slope bias can exceed the curb
            // height. Raised islands belong above the lot in the same layers.
            island: ground(lawn,3.2,4),
            concrete: ground({map:concrete,color:new T.Color(1.25,1.25,1.22),roughness:.87},2.5,4),
            artificialTurf: ground({...lawn,color:new T.Color(.95,3.9,1.8)},1.4,4),
            road: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#b9babb', roughness: 0.9 }, 3, 2),
            redAsphalt: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#c47160', roughness: 0.9 }, 3, 4),
            darkAsphalt: ground({map:asphalt,normalMap:bumps,normalScale:bump,color:'#58595b',roughness:.84},3,4),
            greenAsphalt: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#58a87e', roughness: 0.9 }, 3, 4),
            blueAsphalt: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#4a91cc', roughness: 0.9 }, 3, 4),
            path: ground({ map: concrete, normalMap: joints, normalScale: bump, color: new T.Color(1.15, 1.2, 1.3), roughness: 0.85 }, 1.8, 1),
            lot: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#878b91', roughness: 0.71 }, 3, 3),
        };
        const worn = canvas(512, 512, (g, w, h) => {
            g.fillStyle = '#fff'; g.fillRect(0, 0, w, h);
            const r = random('paint');
            for (let i = 0; i < 5200; i++) {
                g.fillStyle = `rgba(0,0,0,${r() * 0.4})`;
                g.beginPath(); g.arc(r() * w, r() * h, r() ** 5 * 4 + 0.4, 0, 7); g.fill();
            }
        });
        this.paintwork = new T.MeshStandardMaterial({
            color: '#dadad4', alphaMap: worn, transparent: true, roughness: 0.7, depthWrite: false,
            polygonOffset: true, polygonOffsetFactor: -5, polygonOffsetUnits: -24,
        });
        this.finishes = finishes(canvas, random, leaf, mask);
        this.wall = this.finishes.wall;
        this.blue = this.paintwork.clone();
        this.blue.color.set('#3a72ac');
        this.red = this.paintwork.clone();
        this.red.color.set('#b43934');
        this.green = this.paintwork.clone();
        this.green.color.set('#24945a');
        this.accessible = this.paintwork.clone();
        this.accessible.color.set('#edc24b');
        this.dividerBlocks = new T.MeshStandardMaterial({
            color:'#adaeab', roughness:.94, polygonOffset:true, polygonOffsetFactor:-5, polygonOffsetUnits:-24,
        });
        this.darkBlocks = this.dividerBlocks.clone();
        this.darkBlocks.color.set('#484948');
        this.redBlocks = this.dividerBlocks.clone();
        this.redBlocks.color.set('#a14d3c');
        this.roof = this.finishes.roof;
        const trees = canvas(4096, 256, (g, w, h) => {
            const r = random('trees');
            for (let pass = 0; pass < 3; pass++) for (let x = -20; x < w + 20; x += 5 + r() * 9) {
                const top = h * (0.5 - 0.1 * pass) * (0.55 + 0.45 * Math.sin(x * 2 * Math.PI / w * 7) ** 2) * (0.7 + r() * 0.5);
                const tone = 30 + pass * 9 + r() * 16;
                g.fillStyle = `rgb(${tone * 0.95},${tone * 1.16},${tone * 0.72})`;
                for (let i = 0; i < 16; i++) { g.beginPath(); g.arc(x + (r() - 0.5) * 26, h - top * r() ** 0.5, 3 + r() * 9, 0, 7); g.fill(); }
                g.fillRect(x - 12, h - top * 0.55, 24, h);
            }
        });
        trees.wrapT = T.ClampToEdgeWrapping;
        trees.colorSpace = T.SRGBColorSpace;
        this.horizon = new T.MeshStandardMaterial({ map: trees, alphaTest: 0.4, side: T.DoubleSide, roughness: 1, color: '#c9d2bd' });
    }

    async sky(time) {
        if (!this.skies[time]) {
            const sky = await new HDRLoader().setDataType(T.FloatType).loadAsync(this.asset(`scans/${time}.hdr`));
            sky.mapping = T.EquirectangularReflectionMapping;
            const { data, width, height } = sky.image, soft = new Float32Array(data);
            let best = 0, at = 0;
            for (let i = 0; i < data.length; i += 4) {
                const l = data[i] + data[i + 1] + data[i + 2];
                if (l > best) { best = l; at = i / 4; }
                // The directional light replaces the disc, so that it can cast shadows.
                const k = Math.min(1, 18 / (l || 1));
                for (let c = 0; c < 3; c++) soft[i + c] = data[i + c] * k;
            }
            const u = (at % width + 0.5) / width, v = (Math.floor(at / width) + 0.5) / height;
            const clamped = new T.DataTexture(soft, width, height, T.RGBAFormat, T.FloatType, T.EquirectangularReflectionMapping);
            clamped.flipY = sky.flipY;
            clamped.colorSpace = T.LinearSRGBColorSpace;
            clamped.needsUpdate = true;
            const pmrem = new T.PMREMGenerator(this.renderer);
            const environment = pmrem.fromEquirectangular(clamped).texture;
            clamped.dispose(); pmrem.dispose();
            this.skies[time] = { sky, environment, azimuth: (u - 0.5) * 2 * Math.PI, elevation: Math.max(radians(9), (0.5 - v) * Math.PI) };
        }
        return this.skies[time];
    }

    async light(time) {
        const look = TIMES[this.time = time], { sky, environment, azimuth, elevation } = await this.sky(time);
        if (this.time !== time || !this.site) return;
        // Turn the sky so that the sun comes over the shoulder by day and sets in view at dusk.
        const wanted = Math.atan2(this.facing.y, this.facing.x) + this.angle + Math.sign(this.angle) * look.turn, turn = azimuth - wanted;
        this.scene.background = sky;
        this.scene.environment = environment;
        this.scene.backgroundRotation.y = this.scene.environmentRotation.y = turn;
        this.renderer.toneMappingExposure = look.exposure;
        this.scene.fog.color.set(look.fog);
        for (const lamp of this.lamps ?? []) lamp.intensity = time === 'dusk' ? 320 : 0;
        this.finishes.lamp.material.emissiveIntensity = time === 'dusk' ? 5 : 0;
        this.finishes.glass.material.emissive.set(time === 'dusk' ? '#885533' : '#000000');
        this.sun.color.set(look.tint);
        this.sun.intensity = look.sun;
        this.renderer.shadowMap.needsUpdate = true;
        const flat = Math.cos(elevation);
        this.sun.position.copy(this.sun.target.position)
            .add(new T.Vector3(Math.cos(wanted) * flat, Math.sin(elevation), Math.sin(wanted) * flat).multiplyScalar(90));
        for (const parts of [this.models.hoop, this.models.slab]) for (const { material } of parts) if (material.name === 'wordmark') {
            material.emissive.set('#ff0410');
            material.emissiveIntensity = look.lamps === 1 ? 5 : 0;
        }
        this.paint();
    }

    add(geometry, material, { cast = false, receive = true } = {}) {
        const mesh = new T.Mesh(geometry, material);
        mesh.castShadow = cast;
        mesh.receiveShadow = receive;
        this.group.add(mesh);
        return mesh;
    }

    instances(parts, matrices) {
        for (const { geometry, material } of parts) {
            const mesh = new T.InstancedMesh(geometry, material, matrices.length);
            matrices.forEach((m, i) => mesh.setMatrixAt(i, m));
            mesh.castShadow = !material.transparent;
            mesh.receiveShadow = true;
            mesh.frustumCulled = false;
            mesh.userData.shared = true;
            this.group.add(mesh);
        }
    }

    // Flat quads on the ground, each given by four corners in order.
    quads(list, y, material, fitTexture = false) {
        if (!list.length) return;
        const position = [], uv = [], index = [];
        list.forEach((quad, n) => {
            quad.forEach(p => { position.push(p.x, y, p.y); });
            const w = quad[0].distanceTo(quad[1]), h = quad[1].distanceTo(quad[2]);
            const from = n * 0.37;
            if (fitTexture) uv.push(0,0, 1,0, 1,1, 0,1);
            else uv.push(from, from, from + w / 2, from, from + w / 2, from + h / 2, from, from + h / 2);
            index.push(4 * n, 4 * n + 1, 4 * n + 2, 4 * n, 4 * n + 2, 4 * n + 3);
        });
        const g = new T.BufferGeometry();
        g.setAttribute('position', new T.Float32BufferAttribute(position, 3));
        g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
        g.setAttribute('normal', new T.Float32BufferAttribute(position.map((_, i) => i % 3 === 1 ? 1 : 0), 3));
        g.setIndex(index);
        // Either winding must face up.
        const a = new T.Vector2().subVectors(list[0][1], list[0][0]), b = new T.Vector2().subVectors(list[0][2], list[0][1]);
        if (a.cross(b) > 0) for (let i = 0; i < index.length; i += 3) [index[i], index[i + 1]] = [index[i + 1], index[i]];
        g.setIndex(index);
        const mesh = this.add(g, material);
        mesh.renderOrder = material.transparent ? 1 : 0;
    }

    rectangle(centre, f, width, length) {
        const s = side(f);
        return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) =>
            centre.clone().addScaledVector(s, a * width / 2).addScaledVector(f, b * length / 2));
    }

    clear() {
        this.marker = null;
        if (!this.group) return;
        this.group.traverse(o => {
            if (o.isInstancedMesh) o.dispose();
            else if (o.isMesh) o.geometry.dispose();
        });
        for (const material of this.paving) {
            material.map.dispose();
            material.dispose();
        }
        this.scene.remove(this.group);
    }

    async open(site, surroundings) {
        const request = this.request = {};
        await this.load();
        if (request !== this.request) return false;
        this.clear();
        this.site = site;
        this.paving = [];
        this.group = new T.Group();
        this.scene.add(this.group);
        // Centre the landscape on the mapped footprint, independent of ring order.
        const origin = site.posts?.[0] ?? new T.Box2().setFromPoints(
            surroundings.frame.map(p => new T.Vector2(...p))).getCenter(new T.Vector2()).toArray();
        const [lat0, lon0] = origin, east = 111320 * Math.cos(radians(lat0));
        const local = site.metric ? ([x,z]) => new T.Vector2(x,z)
            : ([lat, lon]) => new T.Vector2((lon - lon0) * east, (lat0 - lat) * 111132);
        this.detail = new Detail();
        this.rng = random(site.id);
        const buildings = surroundings.buildings.map(b => ({ ...b, ring: b.ring.map(local) })).filter(b => b.ring.length > 2);
        // Map headings point at the bay. Ground photos mostly show a V4 with its
        // wide panel to the bay and the reader a quarter turn to the left.
        // Reviewed pairs and survey scenes already carry the model heading.
        const derived = !site.metric && !site.pairs;
        const posts = (site.posts ?? []).map(([lat, lon, turn],i) => {
            const slab = Boolean(site.slabs ? site.slabs[i] : site.v4);
            return {at:local([lat, lon]), turn:derived && slab ? turn-90 : turn, slab,
                footing:surroundings.footings?.[i]};
        });
        const bays = (site.bays ?? []).map(b => b.map(local));
        this.posts = posts;
        if (!posts.length && site.at) {
            const at = local(site.at);
            const marker = new T.Sprite(this.pinMaterial ??= stationPin());
            marker.center.set(.5, 0);
            marker.position.set(at.x, .02, at.y);
            marker.renderOrder = 10;
            this.group.add(marker);
            this.marker = marker;
        }
        this.area = (surroundings.frame ?? []).map(local);
        this.facing = ahead(site.posts?.[0]?.[2] ?? 0);
        // Frame paired slabs from the open part of the bays. The cable face
        // determines the model rotation independently of the camera.
        if (site.pairs && bays.length) {
            const centre = new T.Box2().setFromPoints(bays.flat()).getCenter(new T.Vector2());
            const span = posts.map(q => q.at.dot(this.facing));
            const middle = (Math.min(...span) + Math.max(...span)) / 2;
            if (this.facing.dot(centre) < middle) this.facing.negate();
        }
        const parking = (site.parkingLots ?? surroundings.parking ?? []).map(r => r.map(local));
        this.lay(site.outline?.map(local), bays, surroundings.roads.map(r => ({ ...r, line: r.line.map(local) })), parking);
        this.surfacePatches(surroundings.surfaces,local);
        this.parkingMarks(surroundings,local);
        const lamps = (surroundings.lights ?? []).map(local);
        for (const point of lamps) this.detail.light(point);
        // Bound the GPU cost on busy sites. The remaining lamps have luminous lenses.
        this.lamps = lamps.sort((a,b)=>a.lengthSq()-b.lengthSq()).slice(0,4).map(p => {
            const lamp = new T.PointLight('#ffdfa4',0,15,2);
            lamp.position.set(p.x,5.8,p.y);
            this.group.add(lamp);
            return lamp;
        });
        for (const {line,height} of surroundings.rooflights ?? [])
            this.detail.roof(local(line[0]), local(line[1]), height);
        this.build(buildings, posts, bays);
        if (posts.length) this.stand(posts);
        for (const { line, fence, kind, height } of surroundings.edges ?? [])
            this.detail.edge(...line.map(local), fence || kind === 'fence', kind, height);
        for (const {line,color} of surroundings.wheelStops ?? [])
            this.detail.wheelStop(...line.map(local),color === 'yellow');
        for (const [i,j] of site.pairs ?? [])
            if (!posts[i].footing && !posts[j].footing) this.detail.plinth(posts[i].at,posts[j].at);
        for (const post of posts) this.detail.post(post, post.slab);
        this.woods((surroundings.woods ?? []).map(r => r.map(local)), buildings, bays,
            (surroundings.trees ?? []).map(local));
        this.detail.finish(this);
        this.detail = null;
        this.frame(bays);
        this.carCount = 0;
        if (!site.metric && (site.parkingSpaces?.length || surroundings.parkingSpaces?.length)) {
            const places = this.parked((site.parkingSpaces ?? surroundings.parkingSpaces).map(r=>r.map(local)),buildings);
            if (places.length) {
                const model = await (this.car ??= this.loadModel('model3').catch(() => null));
                if (request !== this.request) return false;
                if (model) {
                    this.instances(model,places);
                    this.instances([this.finishes.shade],places.map(m => m.clone().scale(new T.Vector3(3.6,1,7))));
                    this.carCount = places.length;
                }
            }
        }
        this.overview = { eye: this.camera.position.clone(), aim: this.controls.target.clone() };
        this.resize();
        await this.light(this.time);
        // Compile before the fade, so that the first frame does not stall it.
        this.render();
        return request === this.request;
    }

    lay(outline, bays, roads, parking) {
        // Huge coplanar triangles clipped against the frustum can cut across
        // an entire parking row. Keep the background in smaller ground panels.
        const field = new T.PlaneGeometry(1600, 1600, 50, 50).rotateX(-Math.PI / 2);
        this.add(field, outline || !this.posts.length || parking.some(r => inside(this.posts[0].at,r)) ? this.ground.grass : this.ground.road);
        for (const ring of parking) {
            const shape = new T.Shape(ring.map(p => new T.Vector2(p.x,-p.y)));
            this.add(new T.ShapeGeometry(shape).rotateX(-Math.PI/2),this.ground.road);
        }
        const ring = new T.CylinderGeometry(300, 300, 21, 96, 1, true);
        ring.attributes.uv.array.forEach((v, i, a) => { if (i % 2 === 0) a[i] = v * 2; });
        const trees = this.add(ring, this.horizon, { receive: false });
        trees.position.y = 9.5;
        for (const { line, kind } of roads) {
            const half = (WIDTHS[kind] ?? 5) / 2, strip = [], centre = [];
            for (let i = 1; i < line.length; i++) {
                const a = line[i - 1], b = line[i], d = b.clone().sub(a), length = d.length();
                if (length < 0.1) continue;
                d.divideScalar(length);
                const s = side(d).multiplyScalar(half), e = d.clone().multiplyScalar(Math.min(half * 0.5, 1.5));
                strip.push([a.clone().sub(s).sub(e), a.clone().add(s).sub(e), b.clone().add(s).add(e), b.clone().sub(s).add(e)].reverse());
                if (half >= 3.5) for (let t = 1; t < length - 3; t += 9)
                    centre.push(this.rectangle(a.clone().addScaledVector(d, t + 1.5), d, 0.13, 3));
            }
            for (const q of strip) this.quads([q], 0, kind === 'path' ? this.ground.path : this.ground.road);
            for (const q of centre) this.quads([q], 0, this.paintwork);
        }
        if (outline) {
            const shape = new T.Shape(outline.map(p => new T.Vector2(p.x, -p.y)));
            const surface = new T.ShapeGeometry(shape).rotateX(-Math.PI / 2);
            let grid;
            if (this.site.blockPaving) grid = blockPaving(surface,this.facing);
            else if (this.site.pavers) {
                const axis = this.site.paverBearing;
                grid = parkingGrid(surface, this.posts, axis === undefined ? this.facing : ahead(axis));
            }
            if (grid) this.paving.push(grid);
            this.add(surface, grid ?? this.ground.lot);
        } else {
            for (const bay of bays) this.quads([bay], 0, this.ground.lot);
        }
    }

    // Batch disconnected patches of the same finish into one texture and draw.
    // A reviewed grass grid has no automatic red inserts beneath the chargers.
    surfacePatches(patches,local) {
        const groups = new Map();
        for (const {ring,material,bearing} of patches ?? []) {
            const key = material + '/' + (bearing ?? '');
            if (!groups.has(key)) groups.set(key,{finish:material,bearing,shapes:[]});
            groups.get(key).shapes.push(new T.Shape(ring.map(local).map(p => new T.Vector2(p.x,-p.y))));
        }
        for (const {finish,bearing,shapes} of groups.values()) {
            const geometry = new T.ShapeGeometry(shapes).rotateX(-Math.PI/2);
            if (finish === 'gravel' || finish === 'greyGravel')
                this.ground[finish] ??= this.makeGravel(finish === 'greyGravel');
            if (finish === 'poolWater') this.ground.poolWater ??= poolWater();
            if (['redAsphalt','darkAsphalt','greenAsphalt','blueAsphalt','gravel','greyGravel','concrete','artificialTurf','poolWater'].includes(finish)) {
                this.add(geometry,this.ground[finish]);
                continue;
            }
            const axis = bearing === undefined ? this.facing : ahead(bearing);
            const mat = finish === 'grassGrid' ? parkingGrid(geometry,[],axis)
                : blockPaving(geometry,axis,finish === 'interlocking' || finish === 'darkInterlocking');
            if (!mat) {
                geometry.dispose();
                continue;
            }
            if (finish === 'darkPaving' || finish === 'darkInterlocking') mat.color.set('#8b8d91');
            mat.polygonOffsetFactor = -4;
            mat.polygonOffsetUnits = -18;
            this.paving.push(mat);
            this.add(geometry,mat);
        }
    }

    // Keep ordinary spaces, islands and circulation markings separate from charger evidence.
    parkingMarks(surroundings,local) {
        const groups = new Map();
        this.markEnds = this.site.blockPaving || this.site.pavers ? (this.site.outline ?? []).map(local) : [];
        for (const {ring,material} of surroundings.surfaces ?? [])
            if (material !== 'poolWater') this.markEnds.push(...ring.map(local));
        for (const {line} of surroundings.wheelStops ?? []) this.markEnds.push(...line.map(local));
        const dividers = new Map();
        const ordinary = this.site.parkingSpaces ?? surroundings.parkingSpaces ?? [];
        const replacesDividers = surroundings.markings?.length && surroundings.retainMappedParking !== true;
        const charging = this.site.blockPaving || this.site.pavers || this.site.paint?.length || replacesDividers ? [] : this.site.bays ?? [];
        const surface = [];
        // Only the long sides of actual OSM polygons. Preserve gaps and open aisles.
        for (const [spaces,charger] of [[ordinary,false],[charging,true]]) for (const corners of spaces) {
            if (corners.length !== 4) continue;
            const ring = corners.map(local);
            const lengths = ring.map((a,i) => a.distanceTo(ring[(i+1)%4]));
            const start = lengths[0] > lengths[1] ? 0 : 1;
            if (Math.min(...lengths)<1.5 || Math.max(...lengths)>8 || lengths[start]<3.5
                || lengths[1-start]>4.2) continue;
            if (!charger) surface.push(T.ShapeUtils.area(ring)>0 ? [...ring].reverse() : ring);
            for (const i of [start,start+2]) {
                const line = [corners[i],corners[(i+1)%4]];
                const key = line.map(p=>p.join(',')).sort().join('/');
                const a = ring[i], b = ring[(i+1)%4];
                this.markEnds.push(a,b);
                // Individual charger polygons may describe only the occupied width.
                // Two independent long sides across a gap are not two painted stripes.
                const draw = !charger || dividers.has(key);
                dividers.set(key,{ a,b,draw });
            }
        }
        const stripes = [];
        for (const {a,b,draw} of dividers.values()) {
            if (!draw) continue;
            const direction = b.clone().sub(a).normalize();
            for (const [lo,hi] of visibleRuns(a,b,this.posts)) {
                const mid = a.clone().addScaledVector(direction,(lo+hi)/2);
                stripes.push(this.rectangle(mid,direction,.09,hi-lo));
            }
        }
        groups.set(this.paintwork,stripes);
        this.quads(surface,0,this.ground.lot);
        const stripe = (line, material, width) => {
            const [a,b] = line.map(local), direction = b.clone().sub(a);
            const length = direction.length();
            if (length < .02) return;
            this.markEnds.push(a,b);
            if (!material) return; // A measured edge can be unpainted.
            if (!groups.has(material)) groups.set(material,[]);
            const blocks = groups.get(material);
            const pavers = material === this.dividerBlocks || material === this.redBlocks || material === this.darkBlocks;
            const count = pavers ? Math.max(1,Math.round(length/.2)) : 1;
            const pitch = length/count;
            direction.normalize();
            for (let i=0; i<count; i++) {
                const mid = a.clone().addScaledVector(direction,(i+.5)*pitch);
                blocks.push(this.rectangle(mid,direction,width,pitch-(pavers ? .007 : 0)));
            }
        };
        const colors = {white:this.paintwork, yellow:this.accessible, blue:this.blue, red:this.red, green:this.green,
            greyPavers:this.dividerBlocks, redPavers:this.redBlocks, darkPavers:this.darkBlocks};
        for (const [line, accessible, style = 'paint'] of this.site.paint ?? []) {
            if (style === 'paint') stripe(line,accessible ? this.accessible : this.paintwork,.105);
            else stripe(line,colors[style],.11);
        }
        for (const {line,color,width} of surroundings.markings ?? []) stripe(line,colors[color],width);
        for (const [material,quads] of groups) this.quads(quads,.008,material);
        const symbols = new Map();
        for (const {kind,color='white',line} of surroundings.stencils ?? []) {
            const key = kind + '/' + color;
            if (!symbols.has(key)) symbols.set(key,{kind,color,lines:[]});
            symbols.get(key).lines.push(line);
        }
        for (const {kind,color,lines} of symbols.values()) {
            const material = colors[color].clone();
            material.map = stencilTexture(kind);
            this.paving.push(material);
            const {width,height} = material.map.image;
            const marks = [];
            for (const line of lines) {
                const [a,b] = line.map(local);
                this.markEnds.push(a,b);
                const span = a.distanceTo(b);
                const forward = side(a.clone().sub(b)).normalize();
                marks.push(this.rectangle(a.clone().lerp(b,.5),forward,span,span*height/width));
            }
            this.quads(marks,.008,material,true);
        }
        for (const points of surroundings.islands ?? []) {
            const ring = points.map(local);
            const shape = new T.Shape(ring.map(p => new T.Vector2(p.x,-p.y)));
            this.add(new T.ShapeGeometry(shape).rotateX(-Math.PI/2),this.ground.island).position.y = .13;
            ring.forEach((a,i) => this.detail.edge(a,ring[(i+1)%ring.length],false));
        }
    }

    limits(margin) {
        const scale = Math.tan(radians(this.camera.fov / 2)) * margin / innerHeight;
        return { width:scale*(innerWidth-this.inset.left), height:scale*(innerHeight-this.inset.bottom) };
    }

    postExtents() {
        return this.posts.flatMap(({at,footing}) => {
            const width = Math.max(.55,(footing?.width ?? 0)/2,(footing?.depth ?? 0)/2);
            return [-1,1].flatMap(x => [-1,1].map(z =>
                new T.Vector3(at.x+x*width,2+(footing?.height ?? 0),at.y+z*width)))
                .concat(new T.Vector3(at.x,0,at.y));
        });
    }

    parkingView() {
        const marks = this.markEnds.map(p => new T.Vector3(p.x,0,p.y));
        const points = [...marks,...this.postExtents()];
        if (!points.length) return this.viewpoint(false);
        const bounds = new T.Box3().setFromPoints(points);
        const aim = bounds.getCenter(new T.Vector3()), span = bounds.getSize(new T.Vector3());
        const limits = this.limits(.78);
        const rotate = (span.z > span.x) === (limits.width > limits.height);
        const back = new T.Vector3(rotate ? .09 : 0,1,rotate ? 0 : .09).normalize();
        aim.y = .3;
        const distance = fitDistance(points,aim,back,limits,9);
        this.controls.maxDistance = Math.max(this.controls.maxDistance,distance*1.4);
        this.controls.target.copy(aim);
        this.camera.position.copy(aim).addScaledVector(back,distance);
        this.controls.update();
        this.paint();
    }

    build(buildings, posts, bays) {
        this.obstacles = [];
        const centres = bays.map(b => b.reduce((m, p) => m.add(p), new T.Vector2()).divideScalar(b.length));
        this.facades = [];
        for (const { ring, height, base, kind, wallColour, roofColour, ridge } of buildings) {
            const area = Math.abs(T.ShapeUtils.area(ring));
            const cabinet = kind === 'power_cabinet';
            if (area < (cabinet ? .12 : 6)) continue;
            // Canopies and overhanging storeys are generalised to one footprint. Keep the bays open.
            const covers = [...posts.map(p => p.at), ...centres].some(p => inside(p, ring));
            if (cabinet && covers) continue;
            const over = ['roof','canopy'].includes(kind) || covers;
            const pitch = over ? null : ridge;
            const low = over ? Math.max(base, 4.2) : base;
            const top = cabinet ? height : Math.max(height - (pitch?.[1] ?? 0), low + (over ? 0.35 : 2.6));
            if (over && low > 0) {
                const middle = new T.Box2().setFromPoints(ring).getCenter(new T.Vector2());
                const supports = [];
                for (const vertex of ring) {
                    const p = vertex.clone().lerp(middle,.08);
                    if (!inside(p,ring) || supports.some(q=>q.distanceTo(p)<2.5)
                        || posts.some(q=>q.at.distanceTo(p)<.8) || bays.some(b=>inside(p,b))) continue;
                    this.detail.support(p,low);
                    supports.push(p);
                }
            }
            const position = [], uv = [];
            const outward = T.ShapeUtils.area(ring) > 0 ? -1 : 1;
            ring.forEach((a, i) => {
                const b = ring[(i + 1) % ring.length];
                this.detail.wall(a,b,low,top,outward,over,this.rng,kind);
                if (!over && !cabinet && a.distanceTo(b)>4)
                    this.facades.push({a,b,height:top});
                for (const [p, y] of [[a, low], [b, low], [b, top], [a, low], [b, top], [a, top]])
                {
                    position.push(p.x, y, p.y);
                    uv.push(p === a ? 0 : a.distanceTo(b)/5, y/5);
                }
            });
            const g = new T.BufferGeometry();
            g.setAttribute('position', new T.Float32BufferAttribute(position, 3));
            g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
            g.computeVertexNormals();
            const baseTone = ['casino','industrial','service','warehouse'].includes(kind) ? '#58595d'
                : kind === 'hotel' ? '#ccbda5' : '#b6b4af';
            tint(g,wallColour,cabinet ? '#c8c9ca' : baseTone);
            this.obstacles.push(this.add(g, this.wall, { cast: true }));
            for (const y of over ? [low, top] : [top]) {
                const lid = roofGeometry(ring,pitch);
                tint(lid,roofColour,pitch ? '#804e38' : '#858581');
                if (pitch && !pitch[2]) tint(lid,wallColour,baseTone,lid.groups[1].start);
                const roof = this.add(lid,pitch ? [this.roof,this.wall] : this.roof,{cast:true});
                roof.position.y = y;
                roof.updateMatrixWorld();
                this.obstacles.push(roof);
            }
        }
    }

    woods(rings, buildings, bays, mapped) {
        // Use only mapped woodland as a planting area. Individual trees are illustrative.
        const trees = [];
        const reach = this.area.length ? 150 : 85;
        const step = this.area.length ? 7 : 5;
        for (const ring of rings) {
            const bounds = new T.Box2().setFromPoints(ring);
            for (let x=Math.max(-reach,bounds.min.x);x<Math.min(reach,bounds.max.x);x+=step)
                for (let z=Math.max(-reach,bounds.min.y);z<Math.min(reach,bounds.max.y);z+=step) {
                    const p=new T.Vector2(x+this.rng()*4,z+this.rng()*4);
                    if (!inside(p,ring) || trees.some(q=>p.distanceToSquared(q)<9) || mapped.some(q=>p.distanceToSquared(q)<9)
                        || this.posts.some(q=>p.distanceTo(q.at)<4)
                        || buildings.some(b=>inside(p,b.ring)) || bays.some(b=>inside(p,b))) continue;
                    trees.push(p);
                }
        }
        const center = new T.Box2().setFromPoints(this.posts.length ? this.posts.map(p => p.at) : this.area).getCenter(new T.Vector2());
        this.trees = mapped.filter(p => p.distanceTo(center)<180).slice(0,170);
        const budget = 170 - this.trees.length;
        // In an area overview, sample all the woods instead of stopping on a visible arc.
        if (this.area.length && trees.length > budget) {
            for (let i=0; i<budget; i++) this.trees.push(trees[Math.floor(i*trees.length/budget)]);
        } else {
            trees.sort((a,b)=>a.distanceToSquared(center)-b.distanceToSquared(center));
            this.trees.push(...trees.slice(0,budget));
        }
        this.crowns = this.trees.map(p => {
            const wild = !mapped.includes(p);
            const h = wild ? 6+this.rng()*9 : 4+this.rng()*4;
            const radius = this.detail.tree(p,h,this.rng,wild);
            return new T.Sphere(new T.Vector3(p.x,h*.68,p.y),radius*1.34);
        });
    }

    // Keep the row in front of a nearby facade where possible. Check actual
    // posts instead of one ray to a point between the row and the building.
    siteView() {
        if (!this.facades.length) return this.viewpoint(false);
        const targets = this.posts.length ? this.posts.map(p => new T.Vector3(p.at.x,1.15,p.at.y))
            : this.area.map(p => new T.Vector3(p.x,0,p.y));
        if (!targets.length) return this.viewpoint(false);
        const center = new T.Box3().setFromPoints(targets).getCenter(new T.Vector3());
        const candidates = this.facades.map(({a,b,height}) => {
            const midpoint = a.clone().lerp(b,.5);
            const wall = new T.Vector3(midpoint.x,center.y,midpoint.y);
            const score = Math.min(30,a.distanceTo(b))*Math.min(10,height)/(20+wall.distanceToSquared(center));
            return {wall,score};
        }).sort((a,b) => b.score-a.score);
        const towards = candidates[0].wall.clone().sub(center);
        if (!towards.lengthSq()) towards.set(0,0,1);
        const radius = Math.max(8,...targets.map(p => p.distanceTo(center)));
        const aim = center.clone().addScaledVector(towards,Math.min(.18,radius*.2/towards.length()));
        aim.y = Math.min(3.5,1.6+radius*.07);
        const back = towards.normalize().negate();
        const points = this.posts.length ? this.postExtents() : targets;
        const limits = this.limits(.76);
        const ray = new T.Raycaster();
        let best = null, fewest = targets.length;
        search: for (const rise of [.3,.52,.83]) {
            for (const angle of [.86,-.86,.45,-.45,0,1.2,-1.2,1.55,-1.55,1.96,-1.96,2.5,-2.5,Math.PI]) {
                const d = back.clone().applyAxisAngle(UP,angle).setY(rise).normalize();
                const distance = fitDistance(points,aim,d,limits,Math.max(18,radius*1.55));
                const eye = aim.clone().addScaledVector(d,distance);
                let blocked = 0;
                for (const target of targets) {
                    if (obscured(ray,eye,target,this.crowns,this.obstacles) && ++blocked >= fewest) break;
                }
                if (blocked >= fewest) continue;
                best = eye;
                fewest = blocked;
                if (!blocked) break search;
            }
        }
        if (!best) return this.viewpoint(false);
        this.controls.maxDistance = Math.max(this.controls.maxDistance,best.distanceTo(aim)*1.4);
        this.camera.position.copy(best);
        this.controls.target.copy(aim);
        this.controls.update();
        this.paint();
    }

    viewpoint(ground) {
        if (!this.site || !this.overview) return;
        if (!this.posts.length) ground = false;
        if (!ground) {
            this.camera.position.copy(this.overview.eye);
            this.controls.target.copy(this.overview.aim);
        } else {
            const bearing = this.site.aisleBearing ?? this.site.paverBearing;
            const p = this.posts[0], f = bearing === undefined ? this.facing : ahead(bearing);
            const along = side(f);
            // Aim into the row from its end, allowing more distance on narrow screens.
            const offsets = this.posts.slice(1).map(q => q.at.clone().sub(p.at))
                .filter(d => Math.abs(d.dot(f)) < 1.5 && Math.abs(d.dot(along)) > 1)
                .sort((a,b) => a.lengthSq() - b.lengthSq());
            if (offsets[0]?.dot(along) < 0) along.negate();
            const depth = Math.max(1, Math.min(2, 1 / this.camera.aspect));
            const ray = new T.Raycaster();
            for (const offset of offsets.length ? [-4.5, -3, 0, 3] : [2.4, -2.4, 0]) {
                const center = p.at.clone().addScaledVector(along, offset < -2.5 ? 2 + depth : 0);
                const aim = new T.Vector3(center.x, 1.05, center.y);
                const from = p.at.clone().addScaledVector(f, 3.2).addScaledVector(along, offset * (1 + 1.5 * (depth - 1)));
                const eye = new T.Vector3(from.x, 1.6, from.y);
                ray.far = eye.distanceTo(aim);
                ray.set(aim,eye.clone().sub(aim).normalize());
                if (ray.intersectObjects(this.obstacles,false).length) continue;
                this.camera.position.copy(eye);
                this.controls.target.copy(aim);
                break;
            }
        }
        this.controls.update();
        this.paint();
    }

    // Illustrative vehicles are restricted to full-size, mapped ordinary spaces.
    parked(spaces, buildings) {
        const occupied = [], matrices = [];
        const focus = new T.Vector2(this.controls.target.x,this.controls.target.z);
        for (const ring of spaces.sort((a,b)=>a[0].distanceToSquared(focus)-b[0].distanceToSquared(focus))) {
            const edges = ring.map((a,i) => ring[(i+1)%4].clone().sub(a));
            const long = edges[0].length() > edges[1].length() ? 0 : 1;
            const length = edges[long].length(), width = edges[1-long].length();
            if (length < 4.8 || length > 6.8 || width < 2.25 || width > 3.5) continue;
            const p = ring.reduce((sum,q)=>sum.add(q),new T.Vector2()).multiplyScalar(.25);
            if (p.distanceTo(focus)>60 || occupied.some(q=>q.distanceTo(p)<5)
                || this.posts.some(q=>q.at.distanceTo(p)<3) || this.trees.some(q=>q.distanceTo(p)<2.7)
                || buildings.some(b=>inside(p,b.ring)) || this.rng()>.48) continue;
            const d = edges[long].normalize();
            const footprint = this.rectangle(p,d,2.1,4.74);
            if (footprint.some(q=>!inside(q,ring))) continue;
            occupied.push(p);
            const turn = Math.atan2(-d.x,-d.y) + (this.rng()<.5 ? Math.PI : 0);
            matrices.push(new T.Matrix4().makeRotationY(turn).setPosition(p.x,.012,p.y));
            if (matrices.length === 4) break;
        }
        return matrices;
    }

    stand(posts) {
        const one = new T.Vector3(1, 1, 1);
        for (const name of ['hoop','slab']) {
            const some = posts.filter(p => Boolean(p.slab) === (name === 'slab'));
            if (some.length) this.instances(this.models[name], some.map(p =>
                new T.Matrix4().compose(new T.Vector3(p.at.x, p.footing?.height ?? 0, p.at.y), spin(p.turn), one)));
        }
    }

    frame(bays) {
        const bases = this.posts.map(p => new T.Vector3(p.at.x, 0, p.at.y));
        const points = [...this.area.map(p => new T.Vector3(p.x, 0, p.y)), ...bases,
            ...bases.map((p,i) => p.clone().setY(2+(this.posts[i].footing?.height ?? 0))),
            ...bays.flat().map(p => new T.Vector3(p.x, 0, p.y)),
            ...(this.site.paint ?? []).flatMap(([line]) => line.map(([x,z]) => new T.Vector3(x,0,z)))];
        const bounds = new T.Box3().setFromPoints(points), focus = bounds.getCenter(new T.Vector3());
        // Fit all mapped corners in the space above or beside the details panel.
        const limits = this.limits(.85);
        const ray = new T.Raycaster();
        let best = Infinity;
        search: for (const rise of [0.8, 1.6, 3]) for (const angle of [-1, 1, -0.55, 0.55, 2.15, -2.15]) {
            const d = this.facing.clone().rotateAround(new T.Vector2(), angle);
            const back = new T.Vector3(d.x, rise, d.y).normalize();
            const distance = fitDistance(points,focus,back,limits,this.posts.length ? 9 : 56);
            const eye = focus.clone().addScaledVector(back, distance);
            let blocked = 0;
            for (const point of points) {
                const to = eye.clone().sub(point);
                ray.far = to.length();
                ray.set(point, to.normalize());
                if (ray.intersectObjects(this.obstacles, false).length && ++blocked >= best) break;
            }
            if (blocked < best) {
                best = blocked;
                this.angle = angle;
                this.camera.position.copy(eye);
                this.controls.maxDistance = Math.max(70, distance * 1.5);
                if (!blocked) break search;
            }
        }
        this.controls.target.copy(focus);
        this.controls.update();
        const reach = Math.max(44, bounds.getSize(new T.Vector3()).length() / 2 + 16);
        this.sun.target.position.copy(focus);
        this.sun.target.updateMatrixWorld();
        Object.assign(this.sun.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, near: 1, far: 220 });
        this.sun.shadow.camera.updateProjectionMatrix();
    }

    close() {
        this.request = null;
        this.site = null;
        this.clear();
        this.group = null;
    }
}
