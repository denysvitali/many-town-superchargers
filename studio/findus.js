// Local inspection only. Deliberately absent from the Pages build.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const { scenes, templates } = JSON.parse(document.querySelector('#data').textContent);
const menu = document.querySelector('select'), note = document.querySelector('p');
const renderer = new T.WebGLRenderer({ antialias: true });
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFShadowMap;
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
document.body.append(renderer.domElement);
const camera = new T.PerspectiveCamera(42, 1, 0.05, 3000);
const controls = new OrbitControls(camera, renderer.domElement);
controls.maxPolarAngle = Math.PI / 2 - 0.01;
const scene = new T.Scene();
scene.background = new T.Color(0xe4ebf1);
const sun = new T.DirectionalLight(0xfff6e4, 2.5);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.normalBias = 0.008;
scene.add(sun.target);
scene.add(sun, new T.HemisphereLight(0xffffff, 0xa9b0c4, 2));
const tile = document.createElement('canvas');
tile.width = tile.height = 128;
const ink = tile.getContext('2d');
ink.fillStyle = '#828f96';
ink.fillRect(0, 0, 128, 128);
ink.strokeStyle = '#66767e';
ink.lineWidth = 3;
ink.strokeRect(0, 0, 128, 128);
const grid = new T.CanvasTexture(tile);
grid.colorSpace = T.SRGBColorSpace;
grid.wrapS = grid.wrapT = T.RepeatWrapping;
grid.repeat.set(4000, 4000);
grid.anisotropy = 4;
const ground = new T.Mesh(new T.PlaneGeometry(4000, 4000),
    new T.MeshStandardMaterial({ map: grid, roughness: 1 }));
ground.rotation.x = -Math.PI / 2;
ground.position.y = -0.02;
ground.receiveShadow = true;
scene.add(ground);

const draw = () => renderer.render(scene, camera);
controls.addEventListener('change', draw);
function resize() {
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
    draw();
}
window.addEventListener('resize', resize);
resize();

const loader = new GLTFLoader();
let model, request = 0;
async function open(site) {
    const token = ++request;
    note.textContent = 'Loading…';
    const doc = templates[site.evidence.model];
    doc.nodes = site.nodes;
    doc.scenes[0].nodes = site.nodes.map((_, i) => i);
    const { scene: next } = await loader.parseAsync(JSON.stringify(doc), '');
    if (model && token === request) scene.remove(model);
    const retired = token === request ? model : next;
    retired?.traverse(obj => {
        obj.geometry?.dispose();
        obj.material?.dispose();
    });
    if (token !== request) return;
    model = next;
    model.traverse(obj => { if (obj.isMesh) obj.castShadow = true; });
    for (const [[[x,z],[u,v]], accessible, style] of site.evidence.paint ?? []) {
        if (style === 'unpainted') continue;
        const color = style === 'redPavers' ? 0xa14d3c : style === 'greyPavers' ? 0xadaeab
            : accessible ? 0xffcc44 : 0xffffff;
        const strip = new T.Mesh(new T.PlaneGeometry(Math.hypot(u-x, v-z), 0.11),
            new T.MeshStandardMaterial({color}));
        strip.position.set((x+u)/2, -0.01, (z+v)/2);
        strip.rotation.order = 'YXZ';
        strip.rotation.set(-Math.PI/2, -Math.atan2(v-z,u-x), 0);
        strip.receiveShadow = true;
        model.add(strip);
    }
    scene.add(model);
    const bounds = new T.Box3().setFromObject(model);
    const radius = bounds.getBoundingSphere(new T.Sphere()).radius;
    bounds.getCenter(controls.target);

    const extent = radius + 5;
    sun.target.position.copy(controls.target);
    sun.position.copy(controls.target).addScaledVector(new T.Vector3(0.7, 1, 0.4), extent * 2);
    Object.assign(sun.shadow.camera, { left: -extent, right: extent, top: extent,
        bottom: -extent, far: extent * 5 });
    sun.shadow.camera.updateProjectionMatrix();
    const distance = radius * 3.5 / Math.min(1.65, camera.aspect);
    const direction = new T.Vector3(0.65, 0.63, -1);
    const first = model.children[0];
    if (first) direction.applyQuaternion(first.quaternion);
    camera.position.copy(controls.target).addScaledVector(direction.normalize(), distance);
    controls.update();
    const e = site.evidence;
    note.textContent = [site.count + ' stalls', '1 m grid', e.positions,
        (e.model === 'slab' ? 'V4' : 'V2/V3') + ' (' + e.hardware + ')',
        ...e.review, e.attribution].filter(Boolean).join(' · ');
    for (const [i, url] of (e.photo?.photos || []).entries()) {
        if (!url.startsWith('https://forum.supercharge.info/uploads/')) continue;
        const link = document.createElement('a');
        link.href = url;
        link.target = '_blank';
        link.rel = 'noreferrer';
        link.textContent = 'Photo ' + (i + 1);
        note.append(' · ', link);
    }
    draw();
}
async function start() {
    const available = scenes.sort((a,b) =>
        Number(!!b.evidence.photo) - Number(!!a.evidence.photo));
    if (!available.length) throw Error('No renderable sites. Check index.json.');
    for (const s of available) menu.add(new Option(s.name || s.slug));
    menu.onchange = () => open(available[menu.selectedIndex]).catch(failed);
    menu.selectedIndex = Math.max(0, available.findIndex(s => s.slug === location.hash.slice(1)));
    menu.onchange();
}
function failed(error) { note.textContent = error.message; }
start().catch(failed);
