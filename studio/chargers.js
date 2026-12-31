// Draw Supercharger posts in 3D on the map, as one MapLibre custom layer.
import * as T from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const SPACING = 2.9;

// A stand-in row for sites whose posts are not mapped: the right count, an assumed arrangement.
export function estimate(site) {
    const count = site.stalls ?? 0, turn = (site.axis ?? 90) + 90;
    // Beyond a dozen, two rows back to back are more typical than one long one.
    const ranks = count > 12 ? 2 : 1, length = Math.ceil(count / ranks);
    return Array.from({ length: count }, (_, i) => {
        const rank = Math.floor(i / length), along = (i % length - (length - 1) / 2) * SPACING;
        const a = (turn - 90) * Math.PI / 180, b = turn * Math.PI / 180;
        const out = ranks === 1 ? 0 : rank ? -0.8 : 0.8;
        return {
            east: along * Math.sin(a) + out * Math.sin(b),
            north: along * Math.cos(a) + out * Math.cos(b), turn: rank ? turn + 180 : turn,
        };
    });
}

export class Chargers {
    id = 'chargers';
    type = 'custom';
    renderingMode = '3d';

    constructor(maplibre) {
        this.maplibre = maplibre;
        this.scene = new T.Scene();
        this.camera = new T.Camera();
        this.group = new T.Group();
        const sun = new T.DirectionalLight('#fff6e8', 4.2);
        sun.position.set(-3, 5, 2);
        this.scene.add(this.group, sun, new T.HemisphereLight('#ffffff', '#c4c5c2', 3.2));
        const loader = new GLTFLoader();
        const load = async name => {
            const { scene } = await loader.loadAsync(`posts/${name}.glb`);
            const parts = [];
            scene.updateMatrixWorld(true);
            scene.traverse(o => {
                if (!o.isMesh) return;
                // Without an environment map, metals would render black.
                o.material.metalness = Math.min(o.material.metalness, 0.25);
                const ghost = o.material.clone();
                Object.assign(ghost, { transparent: true, opacity: 0.42 });
                parts.push({ geometry: o.geometry.clone().applyMatrix4(o.matrixWorld), solid: o.material, ghost });
            });
            return parts;
        };
        this.models = Promise.all([load('hoop'), load('slab')]);
    }

    onAdd(map, gl) {
        this.map = map;
        this.renderer = new T.WebGLRenderer({ canvas: map.getCanvas(), context: gl, antialias: true });
        this.renderer.autoClear = false;
    }

    async show(site) {
        const request = this.request = {};
        const models = await this.models;
        if (request !== this.request) return;
        for (const mesh of this.group.children) mesh.dispose();
        this.group.clear();
        this.origin = null;
        if (site) {
            const { MercatorCoordinate } = this.maplibre;
            this.origin = MercatorCoordinate.fromLngLat([site.at[1], site.at[0]], 0);
            const metre = this.origin.meterInMercatorCoordinateUnits();
            const places = site.posts?.map(([lat, lon, turn]) => {
                const p = MercatorCoordinate.fromLngLat([lon, lat], 0);
                return { east: (p.x - this.origin.x) / metre, north: (this.origin.y - p.y) / metre, turn };
            }) ?? estimate(site);
            const up = new T.Vector3(0, 1, 0), one = new T.Vector3(1, 1, 1);
            // The GLB faces -Z, which is north here. Bearings run clockwise.
            const matrices = places.map(p => new T.Matrix4().compose(new T.Vector3(p.east, 0, -p.north),
                new T.Quaternion().setFromAxisAngle(up, -p.turn * Math.PI / 180), one));
            for (const part of models[site.v4 ? 1 : 0]) {
                const mesh = new T.InstancedMesh(part.geometry, site.posts ? part.solid : part.ghost, places.length);
                matrices.forEach((m, i) => mesh.setMatrixAt(i, m));
                mesh.frustumCulled = false;
                this.group.add(mesh);
            }
        }
        this.map?.triggerRepaint();
    }

    render(gl, args) {
        if (!this.origin) return;
        const { x, y } = this.origin, s = this.origin.meterInMercatorCoordinateUnits();
        // three: X east, Y up, Z south. Mercator: X east, Y south, Z up.
        const place = new T.Matrix4().set(s, 0, 0, x, 0, 0, s, y, 0, s, 0, 0, 0, 0, 0, 1);
        this.camera.projectionMatrix.fromArray(args.defaultProjectionData.mainMatrix).multiply(place);
        this.camera.projectionMatrixInverse.copy(this.camera.projectionMatrix).invert();
        this.renderer.resetState();
        // Generalised building outlines often cover the posts. Keep the posts on top.
        this.renderer.clearDepth();
        this.renderer.render(this.scene, this.camera);
    }
}
