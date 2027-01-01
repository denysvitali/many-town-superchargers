// Only mapped posts and bays enter the public scene.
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

// Same nominal cell pitch as the native permeable grid. One continuous
// surface across the row, with a column of red inserts aligned to each post.
function parkingGrid(geometry, posts, facing) {
    const along = side(facing), { position, uv } = geometry.attributes;
    const points = Array.from({ length: position.count }, (_, i) =>
        new T.Vector2(position.getX(i), position.getZ(i)));
    const u = points.map(p => p.dot(along)), start = Math.min(...u);
    const rows = 8, cell = 24, pitch = 0.273;
    const columns = Math.ceil((Math.max(...u) - start) / pitch);
    // A changed outline must not allocate an unbounded texture.
    if (!columns || columns * cell > 4096) return null;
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
            g.roundRect(x * cell + 4, y * cell + 4, 16, 16, 2);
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
        this.sun.shadow.radius = 2.5;
        this.scene.add(this.sun, this.sun.target);
        this.controls = new OrbitControls(this.camera, element);
        Object.assign(this.controls, {
            maxPolarAngle: 1.535, minDistance: 1.6, maxDistance: 70, enableDamping: false, screenSpacePanning: false,
        });
        this.controls.addEventListener('change', () => this.paint());
        this.skies = {};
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
            this.renderer.render(this.scene, this.camera);
        });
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
            const [asphalt, bumps, concrete, joints, grass, hoop, slab] = await Promise.all([
                map('asphalt', true), map('asphalt-normal'), map('concrete', true), map('concrete-normal'),
                map('grass', true), model('hoop'), model('slab'),
            ]);
            this.models = { hoop, slab };
            this.surfaces(asphalt, bumps, concrete, joints, grass);
        })();
    }

    surfaces(asphalt, bumps, concrete, joints, grass) {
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
        this.ground = {
            base: new T.MeshStandardMaterial({ color: '#c1bfb8', roughness: 1 }),
            grass: ground({ map: grass, color: new T.Color(1.5, 2.1, 1.15), roughness: 1 }, 3.2, 0),
            road: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#b9babb', roughness: 0.9 }, 3, 2),
            path: ground({ map: concrete, normalMap: joints, normalScale: bump, color: new T.Color(1.15, 1.2, 1.3), roughness: 0.85 }, 1.8, 1),
            lot: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#9fa1a4', roughness: 0.88 }, 3, 3),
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
        this.finishes = finishes(canvas, random);
        this.wall = this.finishes.wall;
        this.accessible = this.paintwork.clone();
        this.accessible.color.set('#edc24b');
        this.roof = new T.MeshStandardMaterial({ color: '#77756f', roughness: 0.95, side: T.DoubleSide });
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
    quads(list, y, material) {
        if (!list.length) return;
        const position = [], uv = [], index = [];
        list.forEach((quad, n) => {
            quad.forEach(p => { position.push(p.x, y, p.y); });
            const w = quad[0].distanceTo(quad[1]), h = quad[1].distanceTo(quad[2]);
            const from = n * 0.37;
            uv.push(from, from, from + w / 2, from, from + w / 2, from + h / 2, from, from + h / 2);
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
        if (!this.group) return;
        this.group.traverse(o => {
            if (o.isInstancedMesh) o.dispose();
            else if (o.isMesh) o.geometry.dispose();
        });
        this.grid?.map.dispose();
        this.grid?.dispose();
        this.grid = null;
        this.scene.remove(this.group);
    }

    async open(site, surroundings) {
        const request = this.request = {};
        await this.load();
        if (request !== this.request) return false;
        this.clear();
        this.site = site;
        this.group = new T.Group();
        this.scene.add(this.group);
        const [lat0, lon0] = site.posts[0], east = 111320 * Math.cos(radians(lat0));
        const local = site.metric ? ([x,z]) => new T.Vector2(x,z)
            : ([lat, lon]) => new T.Vector2((lon - lon0) * east, (lat0 - lat) * 111132);
        this.detail = new Detail();
        this.rng = random(site.id);
        const buildings = surroundings.buildings.map(b => ({ ...b, ring: b.ring.map(local) })).filter(b => b.ring.length > 2);
        const posts = site.posts.map(([lat, lon, turn]) => ({ at: local([lat, lon]), turn }));
        const bays = (site.bays ?? []).map(b => b.map(local));
        this.posts = posts;
        this.facing = ahead(posts[0].turn);
        this.lay(site.outline?.map(local), bays, surroundings.roads.map(r => ({ ...r, line: r.line.map(local) })));
        this.build(buildings, posts, bays);
        this.stand(site, posts);
        for (const { line, fence } of surroundings.edges ?? [])
            this.detail.edge(...line.map(local), fence);
        for (const post of posts) this.detail.post(post, site.v4);
        this.woods((surroundings.woods ?? []).map(r => r.map(local)), buildings, bays);
        this.detail.finish(this);
        this.detail = null;
        this.frame(bays);
        this.overview = { eye: this.camera.position.clone(), aim: this.controls.target.clone() };
        this.resize();
        await this.light(this.time);
        // Compile before the fade, so that the first frame does not stall it.
        this.renderer.render(this.scene, this.camera);
        return request === this.request;
    }

    lay(outline, bays, roads) {
        const field = new T.PlaneGeometry(1600, 1600).rotateX(-Math.PI / 2);
        this.add(field, outline ? this.ground.grass : this.ground.road);
        for (const [line, accessible] of this.site.paint ?? []) {
            const [a,b] = line.map(p => new T.Vector2(...p)), d=b.clone().sub(a);
            const length=d.length();
            const stripe=this.rectangle(a.lerp(b,.5),d.normalize(),.105,length);
            this.quads([stripe], .006, accessible ? this.accessible : this.paintwork);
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
            if (this.site.pavers) this.grid = parkingGrid(surface, this.posts, this.facing);
            this.add(surface, this.grid ?? this.ground.lot);
        } else {
            for (const bay of bays) this.quads([bay], 0, this.ground.lot);
        }
    }

    build(buildings, posts, bays) {
        this.obstacles = [];
        const centres = bays.map(b => b.reduce((m, p) => m.add(p), new T.Vector2()).divideScalar(b.length));
        for (const { ring, height, base } of buildings) {
            const area = Math.abs(T.ShapeUtils.area(ring));
            if (area < 6) continue;
            // Canopies and overhanging storeys are generalised to one footprint. Keep the bays open.
            const over = [...posts.map(p => p.at), ...centres].some(p => inside(p, ring));
            const low = over ? Math.max(base, 4.2) : base, top = Math.max(height, low + (over ? 0.35 : 2.6));
            const position = [], uv = [];
            const outward = T.ShapeUtils.area(ring) > 0 ? -1 : 1;
            ring.forEach((a, i) => {
                const b = ring[(i + 1) % ring.length];
                this.detail.wall(a,b,low,top,outward,over,this.rng);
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
            this.obstacles.push(this.add(g, this.wall, { cast: true }));
            for (const y of over ? [low, top] : [top]) {
                const lid = new T.ShapeGeometry(new T.Shape(ring.map(p => new T.Vector2(p.x, -p.y)))).rotateX(-Math.PI / 2);
                this.add(lid, this.roof, { cast: true }).position.y = y;
            }
        }
    }

    woods(rings, buildings, bays) {
        // Use only mapped woodland as a planting area. Individual trees are illustrative.
        const trees = [];
        for (const ring of rings) {
            const bounds = new T.Box2().setFromPoints(ring);
            for (let x=Math.max(-85,bounds.min.x);x<Math.min(85,bounds.max.x);x+=5)
                for (let z=Math.max(-85,bounds.min.y);z<Math.min(85,bounds.max.y);z+=5) {
                    const p=new T.Vector2(x+this.rng()*4,z+this.rng()*4);
                    if (!inside(p,ring) || trees.some(q=>p.distanceToSquared(q)<9)
                        || this.posts.some(q=>p.distanceTo(q.at)<4)
                        || buildings.some(b=>inside(p,b.ring)) || bays.some(b=>inside(p,b))) continue;
                    trees.push(p);
                }
        }
        for(const p of trees.sort((a,b)=>a.lengthSq()-b.lengthSq()).slice(0,96))
            this.detail.tree(p, 6+this.rng()*9, this.rng);
    }

    viewpoint(ground) {
        if (!this.site || !this.overview) return;
        if (!ground) {
            this.camera.position.copy(this.overview.eye);
            this.controls.target.copy(this.overview.aim);
        } else {
            const p = this.posts[0], f = ahead(p.turn), along = side(f);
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

    stand(site, posts) {
        const one = new T.Vector3(1, 1, 1);
        this.instances(this.models[site.v4 ? 'slab' : 'hoop'], posts.map(p =>
            new T.Matrix4().compose(new T.Vector3(p.at.x, 0, p.at.y), spin(p.turn), one)));
    }

    frame(bays) {
        const bases = this.posts.map(p => new T.Vector3(p.at.x, 0, p.at.y));
        const points = [...bases, ...bases.map(p => p.clone().setY(2)),
            ...bays.flat().map(p => new T.Vector3(p.x, 0, p.y)),
            ...(this.site.paint ?? []).flatMap(([line]) => line.map(([x,z]) => new T.Vector3(x,0,z)))];
        const bounds = new T.Box3().setFromPoints(points), focus = bounds.getCenter(new T.Vector3());
        // Fit all mapped corners in the space above or beside the details panel.
        const scale = Math.tan(radians(this.camera.fov / 2)) * 0.85 / innerHeight;
        const width = scale * (innerWidth - this.inset.left), height = scale * (innerHeight - this.inset.bottom);
        const ray = new T.Raycaster();
        let best = Infinity;
        search: for (const rise of [0.8, 1.6, 3]) for (const angle of [-1, 1, -0.55, 0.55, 2.15, -2.15]) {
            const d = this.facing.clone().rotateAround(new T.Vector2(), angle);
            const back = new T.Vector3(d.x, rise, d.y).normalize();
            const right = new T.Vector3().crossVectors(UP, back).normalize();
            const up = new T.Vector3().crossVectors(back, right);
            let distance = 9;
            for (const point of points) {
                const delta = point.clone().sub(focus);
                distance = Math.max(distance, delta.dot(back) +
                    Math.max(Math.abs(delta.dot(right)) / width, Math.abs(delta.dot(up)) / height));
            }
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
        const reach = Math.max(16, bounds.getSize(new T.Vector3()).length() / 2 + 8);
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
