// A rendered view of one Supercharger site. Posts, bays, buildings and roads come from
// OpenStreetMap. Paving, parked cars, facades and the horizon are dressing.
import * as T from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';

const SPACING = 2.9, BAY = [2.7, 5], KERB = 0.11, UP = new T.Vector3(0, 1, 0);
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

// The right number of posts in an assumed arrangement, where OSM has no positions.
function estimate(site) {
    const count = site.stalls ?? 0, turn = (site.axis ?? 90) + 90, f = ahead(turn), s = side(f);
    const ranks = count > 12 ? 2 : 1, length = Math.ceil(count / ranks);
    return Array.from({ length: count }, (_, i) => {
        const back = i >= length, along = (i % length - (length - 1) / 2) * SPACING;
        const at = s.clone().multiplyScalar(along).addScaledVector(f, ranks === 1 ? 0 : back ? -0.7 : 0.7);
        return { at, turn: back ? turn + 180 : turn };
    });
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

export class SiteScene {
    constructor(element) {
        this.renderer = new T.WebGLRenderer({ canvas: element, antialias: true, powerPreference: 'high-performance' });
        this.renderer.toneMapping = T.ACESFilmicToneMapping;
        this.renderer.shadowMap.enabled = true;
        this.renderer.shadowMap.type = T.PCFSoftShadowMap;
        this.scene = new T.Scene();
        this.scene.fog = new T.FogExp2('#fff', 0.0021);
        this.camera = new T.PerspectiveCamera(38, 1, 0.1, 1500);
        this.sun = new T.DirectionalLight();
        this.sun.castShadow = true;
        this.sun.shadow.mapSize.set(4096, 4096);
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
                const t = await images.loadAsync(`scans/${name}.jpg`);
                t.wrapS = t.wrapT = T.RepeatWrapping;
                t.anisotropy = 16;
                if (colour) t.colorSpace = T.SRGBColorSpace;
                return t;
            };
            const model = async name => {
                const { scene } = await models.loadAsync(`models/${name}.glb`);
                const parts = [];
                scene.updateMatrixWorld(true);
                scene.traverse(o => {
                    if (o.isMesh) parts.push({ material: o.material, geometry: o.geometry.clone().applyMatrix4(o.matrixWorld) });
                });
                return parts;
            };
            const [asphalt, bumps, concrete, joints, grass, hoop, slab, white, grey] = await Promise.all([
                map('asphalt', true), map('asphalt-normal'), map('concrete', true), map('concrete-normal'),
                map('grass', true), model('hoop'), model('slab'), model('highland-white'), model('model3'),
            ]);
            this.models = { hoop, slab, cars: [white, grey] };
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
            grass: ground({ map: grass, color: new T.Color(1.5, 2.1, 1.15), roughness: 1 }, 3.2, 0),
            road: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#b9babb', roughness: 0.9 }, 3, 2),
            path: ground({ map: concrete, normalMap: joints, normalScale: bump, color: new T.Color(1.15, 1.2, 1.3), roughness: 0.85 }, 1.8, 1),
            lot: ground({ map: asphalt, normalMap: bumps, normalScale: bump, color: '#9fa1a4', roughness: 0.88 }, 3, 3),
            kerb: ground({ map: concrete, normalMap: joints, normalScale: bump, color: new T.Color(1.25, 1.34, 1.5), roughness: 0.85 }, 1.5, 0),
        };
        this.kerbside = new T.MeshStandardMaterial({ color: '#a5a49f', roughness: 0.9 });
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
        const soft = canvas(128, 256, (g, w, h) => {
            g.filter = 'blur(13px)'; g.fillStyle = '#fff'; g.fillRect(26, 28, w - 52, h - 56);
        });
        this.contact = new T.MeshBasicMaterial({
            color: '#000', alphaMap: soft, transparent: true, opacity: 0.72, depthWrite: false, toneMapped: false,
            polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -30,
        });
        const facade = (wall, glass, panel) => {
            const r = random(wall), colour = canvas(512, 512, (g, w, h) => {
                g.fillStyle = wall; g.fillRect(0, 0, w, h);
                for (let i = 0; i < 9000; i++) { g.fillStyle = `rgba(${r() > 0.5 ? '255,255,255' : '0,0,0'},.035)`; g.fillRect(r() * w, r() * h, 3, 3); }
                if (panel) for (let x = 0; x < w; x += 16) { g.fillStyle = 'rgba(0,0,0,.13)'; g.fillRect(x, 0, 5, h); g.fillStyle = 'rgba(255,255,255,.12)'; g.fillRect(x + 6, 0, 4, h); }
                else for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) {
                    const x = 62 + i * 256, y = 66 + j * 256;
                    g.fillStyle = 'rgba(0,0,0,.2)'; g.fillRect(x - 7, y - 7, 146, 138);
                    g.fillStyle = '#3c4043'; g.fillRect(x - 4, y - 4, 140, 132);
                    const shade = g.createLinearGradient(0, y, 0, y + 124);
                    shade.addColorStop(0, '#1b2126'); shade.addColorStop(1, glass);
                    g.fillStyle = shade; g.fillRect(x, y, 63, 124); g.fillRect(x + 69, y, 63, 124);
                    g.fillStyle = 'rgba(255,255,255,.35)'; g.fillRect(x - 10, y + 130, 152, 6);
                }
            });
            colour.colorSpace = T.SRGBColorSpace;
            // Roughness in green, metalness in blue. Panes reflect the sky.
            const gloss = panel ? null : canvas(512, 512, (g, w, h) => {
                g.fillStyle = 'rgb(0,225,0)'; g.fillRect(0, 0, w, h);
                g.fillStyle = 'rgb(0,18,150)';
                for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { g.fillRect(62 + i * 256, 66 + j * 256, 63, 124); g.fillRect(131 + i * 256, 66 + j * 256, 63, 124); }
            });
            const lit = panel ? null : canvas(1024, 1024, (g, w, h) => {
                g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
                for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) if (r() < 0.3) {
                    g.fillStyle = ['#ffcf8a', '#ffe0b0', '#ffbf70'][Math.floor(r() * 3)];
                    g.fillRect(62 + i * 256, 66 + j * 256, 63, 124); g.fillRect(131 + i * 256, 66 + j * 256, 63, 124);
                }
            });
            if (lit) { lit.colorSpace = T.SRGBColorSpace; lit.repeat.set(0.5, 0.5); }
            return new T.MeshStandardMaterial({
                emissiveMap: lit, emissive: lit ? '#ffffff' : '#000000', emissiveIntensity: 0,
                map: colour, roughnessMap: gloss, metalnessMap: gloss, metalness: gloss ? 1 : 0.15, roughness: gloss ? 1 : 0.55,
                side: T.DoubleSide,
            });
        };
        this.walls = [facade('#d9d4c8', '#4c5860'), facade('#c3b6a3', '#414c54'), facade('#e6e5e1', '#55626b')];
        this.shed = facade('#aeb4b8', '', true);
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
            const sky = await new HDRLoader().setDataType(T.FloatType).loadAsync(`scans/${time}.hdr`);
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
        this.sun.color.set(look.tint);
        this.sun.intensity = look.sun;
        const flat = Math.cos(elevation);
        this.sun.position.copy(this.sun.target.position)
            .add(new T.Vector3(Math.cos(wanted) * flat, Math.sin(elevation), Math.sin(wanted) * flat).multiplyScalar(90));
        for (const parts of [this.models.hoop, this.models.slab]) for (const { material } of parts) if (material.name === 'wordmark') {
            material.emissive.set('#ff0410');
            material.emissiveIntensity = look.lamps === 1 ? 5 : 0;
        }
        for (const parts of this.models.cars) for (const { material } of parts) if (material.emissiveIntensity && material.emissive.getHex()) {
            material.userData.full ??= material.emissiveIntensity;
            material.emissiveIntensity = material.userData.full * look.lamps;
        }
        // Some windows are lit in the evening.
        for (const wall of this.walls) wall.emissiveIntensity = look.lamps === 1 ? 2.6 : 0;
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
            const fit = material === this.contact ? [1, 1] : [w / 2, h / 2], from = material === this.contact ? 0 : n * 0.37;
            uv.push(from, from, from + fit[0], from, from + fit[0], from + fit[1], from, from + fit[1]);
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
        const [lat0, lon0] = site.at, east = 111320 * Math.cos(radians(lat0));
        const local = ([lat, lon]) => new T.Vector2((lon - lon0) * east, (lat0 - lat) * 111132);
        const buildings = surroundings.buildings.map(b => ({ ...b, ring: b.ring.map(local) })).filter(b => b.ring.length > 2);
        let posts = site.posts?.map(([lat, lon, turn]) => ({ at: local([lat, lon]), turn })) ?? estimate(site);
        let bays = (site.bays ?? []).map(b => b.map(local));
        if (!bays.length) {
            // Without mapped bays the facing is a guess. Prefer the side without buildings.
            const bay = p => p.at.clone().addScaledVector(ahead(p.turn), 0.7 + BAY[1] / 2);
            const blocked = list => list.filter(p => buildings.some(b => inside(bay(p), b.ring))).length;
            const other = posts.map(p => ({ ...p, turn: p.turn + 180 }));
            if (blocked(other) < blocked(posts)) posts = other;
            bays = posts.map(p => this.rectangle(bay(p), ahead(p.turn), ...BAY));
        }
        this.posts = posts;
        this.facing = posts.length ? ahead(posts[0].turn) : new T.Vector2(0, 1);
        this.lay(posts, bays, surroundings.roads.map(r => ({ ...r, line: r.line.map(local) })));
        this.build(buildings, posts, bays);
        this.stand(site, posts);
        this.frame();
        this.park(site, posts, bays);
        this.resize();
        await this.light(this.time);
        // Compile before the fade, so that the first frame does not stall it.
        this.renderer.render(this.scene, this.camera);
        return request === this.request;
    }

    lay(posts, bays, roads) {
        const field = new T.PlaneGeometry(1600, 1600).rotateX(-Math.PI / 2);
        this.add(field, this.ground.grass);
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
        if (!posts.length) return;
        const f = this.facing, s = side(f), all = [...posts.map(p => p.at), ...bays.flat()];
        const range = d => [Math.min(...all.map(p => p.dot(d))), Math.max(...all.map(p => p.dot(d)))];
        const [u0, u1] = range(s), [v0, v1] = range(f), back = posts.some(p => ahead(p.turn).dot(f) < -0.5) ? 9 : 2.2;
        const corner = (u, v) => s.clone().multiplyScalar(u).addScaledVector(f, v);
        this.quads([[corner(u0 - 7, v0 - back), corner(u1 + 7, v0 - back), corner(u1 + 7, v1 + 9), corner(u0 - 7, v1 + 9)]], 0, this.ground.lot);
        // Wheel-worn lines along both long sides of each bay, closed at the post.
        const lines = [];
        for (const bay of bays) {
            const sides = bay.map((p, i) => [p, bay[(i + 1) % bay.length]]).sort((a, b) => b[0].distanceTo(b[1]) - a[0].distanceTo(a[1]));
            for (const [a, b] of sides.slice(0, 2)) {
                const d = b.clone().sub(a);
                lines.push(this.rectangle(a.clone().add(b).multiplyScalar(0.5), d.clone().normalize(), 0.11, d.length()));
            }
        }
        for (const q of lines) this.quads([q], 0, this.paintwork);
        // A raised kerb carries the posts.
        posts.forEach((p, i) => {
            const box = new T.BoxGeometry(SPACING + 0.35, KERB, 1.15);
            const edge = this.kerbside, m = this.add(box, [edge, edge, this.ground.kerb, edge, edge, edge], { cast: true });
            m.position.set(p.at.x, KERB / 2 - 0.002 * (i % 2), p.at.y).addScaledVector(new T.Vector3(ahead(p.turn).x, 0, ahead(p.turn).y), -0.12);
            m.quaternion.copy(spin(p.turn));
        });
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
            const position = [], uv = [], sheds = area > 700 && top < 13;
            let run = 0;
            ring.forEach((a, i) => {
                const b = ring[(i + 1) % ring.length], length = a.distanceTo(b), cells = sheds ? length / 6 : Math.max(1, Math.round(length / 3.3)) / 2;
                for (const [p, y, u] of [[a, low, 0], [b, low, 1], [b, top, 1], [a, low, 0], [b, top, 1], [a, top, 0]]) {
                    position.push(p.x, y, p.y);
                    uv.push(run + u * cells, (y - low) / (sheds ? 6 : 6.4));
                }
                run += Math.ceil(cells);
            });
            const g = new T.BufferGeometry();
            g.setAttribute('position', new T.Float32BufferAttribute(position, 3));
            g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
            g.computeVertexNormals();
            this.obstacles.push(this.add(g, sheds || over && top < 6 ? this.shed : this.walls[Math.floor(area) % 3], { cast: true }));
            for (const y of over ? [low, top] : [top]) {
                const lid = new T.ShapeGeometry(new T.Shape(ring.map(p => new T.Vector2(p.x, -p.y)))).rotateX(-Math.PI / 2);
                this.add(lid, this.roof, { cast: true }).position.y = y;
            }
        }
    }

    stand(site, posts) {
        const one = new T.Vector3(1, 1, 1);
        this.instances(this.models[site.v4 ? 'slab' : 'hoop'], posts.map(p =>
            new T.Matrix4().compose(new T.Vector3(p.at.x, KERB, p.at.y), spin(p.turn), one)));
    }

    park(site, posts, bays) {
        const r = random(site.id), groups = [[], []], shade = [], one = new T.Vector3(1, 1, 1);
        const limit = innerWidth < 760 ? 3 : 6;
        const eye = new T.Vector2(this.camera.position.x, this.camera.position.z), sorted = bays.map(bay => {
            const centre = bay.reduce((m, p) => m.add(p), new T.Vector2()).divideScalar(bay.length);
            const post = posts.reduce((a, b) => a.at.distanceTo(centre) < b.at.distanceTo(centre) ? a : b);
            return { centre, post };
        }).sort((a, b) => a.centre.distanceTo(eye) - b.centre.distanceTo(eye));
        let parked = 0;
        sorted.forEach(({ centre, post }, i) => {
            // Leave the nearest bays free, so that the posts are in view.
            if (i < Math.min(3, sorted.length - 1) || parked >= limit || r() > 0.55) return;
            // The charge port is at the rear left, so cars back in.
            const turn = post.turn, at = centre.clone().addScaledVector(ahead(turn), 0.15 + (r() - 0.5) * 0.3);
            groups[r() < 0.5 ? 0 : 1].push(new T.Matrix4().compose(new T.Vector3(at.x, 0, at.y), spin(turn + (r() - 0.5) * 2.4), one));
            shade.push(this.rectangle(at, ahead(turn), 2.35, 5.3));
            parked++;
        });
        groups.forEach((matrices, i) => { if (matrices.length) this.instances(this.models.cars[i], matrices); });
        for (const q of shade) this.quads([q], 0, this.contact);
    }

    frame() {
        const f = this.facing, s = side(f), list = this.posts.filter(p => ahead(p.turn).dot(f) > 0.5)
            .sort((a, b) => a.at.dot(s) - b.at.dot(s)).slice(0, 5);
        const middle = list.reduce((m, p) => m.add(p.at), new T.Vector2()).divideScalar(list.length || 1);
        const focus = new T.Vector3(middle.x, 1.02, middle.y).addScaledVector(new T.Vector3(f.x, 0, f.y), 0.6);
        const narrow = innerWidth < 760, span = Math.max(4, list.length * SPACING);
        const ray = new T.Raycaster();
        let view;
        this.angle = null;
        search: for (const scale of [1, 0.8, 0.62]) for (const angle of [-0.62, -0.35, -0.95, 0.3, 0.7]) {
            const d = f.clone().rotateAround(new T.Vector2(), angle), reach = (narrow ? 1.25 : 0.72) * span * scale + 3.4;
            const eye = new T.Vector3(focus.x + d.x * reach, 1.72, focus.z + d.y * reach);
            view ??= eye;
            this.angle ??= angle;
            const to = eye.clone().sub(focus);
            ray.set(focus, to.clone().normalize());
            ray.far = to.length() + 1;
            if (!ray.intersectObjects(this.obstacles, false).length) { view = eye; this.angle = angle; break search; }
        }
        this.camera.position.copy(view);
        this.controls.target.copy(focus);
        this.controls.update();
        const reach = Math.min(60, Math.max(16, this.posts.length * SPACING * 0.7 + 8));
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
