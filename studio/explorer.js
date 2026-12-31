// Public Supercharger map. OSM text is untrusted, so it only ever reaches textContent.
import * as maplibre from './maplibre/maplibre-gl.mjs';
import { Chargers } from './chargers.js';

const $ = id => document.getElementById(id);
const still = matchMedia('(prefers-reduced-motion:reduce)').matches;
const narrow = matchMedia('(max-width:760px)');
const EUROPE = [[-11, 35.5], [30, 61]];
const LISTED = 80;
const plain = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const lngLat = site => [site.at[1], site.at[0]];
const title = site => site.name ?? 'Supercharger';
const facts = site => [site.stalls && `${site.stalls} stalls`, site.kw && `${site.kw} kW`]
    .filter(Boolean).join(' · ');

function el(tag, text, props = {}) {
    const node = Object.assign(document.createElement(tag), props);
    if (text != null) node.textContent = text;
    return node;
}
const padding = () => narrow.matches
    ? { top: 70, left: 20, right: 20, bottom: innerHeight * 0.45 }
    : { top: 40, left: 390, right: 60, bottom: 40 };

const map = new maplibre.Map({
    container: 'map', style: 'https://tiles.openfreemap.org/styles/positron',
    bounds: EUROPE, fitBoundsOptions: { padding: padding() }, maxZoom: 22, maxPitch: 80,
    attributionControl: false,
});
// The panel covers the lower edge on a phone, so keep the credits above it.
map.addControl(new maplibre.AttributionControl({ compact: true }), narrow.matches ? 'top-left' : 'bottom-right');
map.addControl(new maplibre.NavigationControl(), 'top-right');
map.addControl(new maplibre.GeolocateControl({ fitBoundsOptions: { maxZoom: 9 } }), 'top-right');

const chargers = new Chargers(maplibre);
let sites = [], shown = [];
const byId = new Map();
const collection = features => ({ type: 'FeatureCollection', features });
const point = (at, properties) => ({
    type: 'Feature', properties, geometry: { type: 'Point', coordinates: [at[1], at[0]] },
});

function addLayers() {
    map.addSource('sites', {
        type: 'geojson', data: collection([]), cluster: true, clusterRadius: 38, clusterMaxZoom: 9,
        attribution: 'Sites © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, <a href="sites.json">ODbL data</a>',
    });
    map.addSource('bays', {
        type: 'geojson',
        data: collection(sites.flatMap(s => (s.bays ?? []).map(bay => ({
            type: 'Feature', properties: {},
            geometry: { type: 'Polygon', coordinates: [[...bay, bay[0]].map(([a, b]) => [b, a])] },
        })))),
    });
    map.addSource('posts', {
        type: 'geojson',
        data: collection(sites.flatMap(s => (s.posts ?? []).map(p => point(p, { id: s.id })))),
    });
    // Mapped bays, then buildings and posts in 3D beneath the pins.
    map.addLayer({
        id: 'bays', type: 'fill', source: 'bays', minzoom: 16,
        paint: { 'fill-color': '#c9cfd3', 'fill-opacity': 0.8 },
    });
    map.addLayer({
        id: 'lines', type: 'line', source: 'bays', minzoom: 16,
        paint: { 'line-color': '#fff', 'line-width': ['interpolate', ['exponential', 2], ['zoom'], 16, 0.5, 21, 6] },
    });
    map.addLayer({
        id: 'blocks', type: 'fill-extrusion', source: 'openmaptiles', 'source-layer': 'building', minzoom: 15,
        paint: {
            'fill-extrusion-color': '#dfe2e3', 'fill-extrusion-opacity': 0.4,
            'fill-extrusion-height': ['coalesce', ['get', 'render_height'], 4],
            'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0],
        },
    });
    map.addLayer(chargers);
    map.addLayer({
        id: 'clusters', type: 'circle', source: 'sites', filter: ['has', 'point_count'],
        paint: {
            'circle-color': '#1c2327', 'circle-stroke-color': '#fff', 'circle-stroke-width': 2,
            'circle-radius': ['step', ['get', 'point_count'], 14, 10, 18, 50, 23],
        },
    });
    map.addLayer({
        id: 'counts', type: 'symbol', source: 'sites', filter: ['has', 'point_count'],
        layout: {
            'text-field': ['get', 'point_count_abbreviated'], 'text-size': 12,
            'text-font': ['Noto Sans Bold'], 'text-allow-overlap': true,
        },
        paint: { 'text-color': '#fff' },
    });
    map.addLayer({
        id: 'pins', type: 'circle', source: 'sites', filter: ['!', ['has', 'point_count']],
        paint: {
            'circle-color': '#d3222c', 'circle-stroke-color': '#fff', 'circle-stroke-width': 2,
            'circle-radius': ['interpolate', ['linear'], ['coalesce', ['get', 'stalls'], 4], 4, 6, 40, 12],
            // Step aside for the 3D posts.
            'circle-opacity': ['step', ['zoom'], 1, 18, 0],
            'circle-stroke-opacity': ['step', ['zoom'], 1, 18, 0],
        },
    });
    map.addLayer({
        id: 'posts', type: 'circle', source: 'posts', minzoom: 16, maxzoom: 18,
        paint: {
            'circle-color': '#fff', 'circle-stroke-color': '#d3222c', 'circle-stroke-width': 3,
            'circle-radius': ['interpolate', ['linear'], ['zoom'], 16, 2, 18, 5],
        },
    });
    map.on('click', 'clusters', async e => {
        const f = e.features[0];
        const zoom = await map.getSource('sites').getClusterExpansionZoom(f.properties.cluster_id);
        map.easeTo({ center: f.geometry.coordinates, zoom: zoom + 0.3 });
    });
    for (const layer of ['pins', 'posts'])
        map.on('click', layer, e => { location.hash = e.features[0].properties.id; });
    for (const layer of ['clusters', 'pins', 'posts']) {
        map.on('mouseenter', layer, () => { map.getCanvas().style.cursor = 'pointer'; });
        map.on('mouseleave', layer, () => { map.getCanvas().style.cursor = ''; });
    }
}

function filter(move) {
    const words = plain($('search').value).split(/\s+/).filter(Boolean);
    const region = $('region').value;
    shown = sites.filter(s => (!region || s.region === region) && words.every(w => s.text.includes(w)));
    map.getSource('sites')?.setData(collection(shown.map(s =>
        point(s.at, { id: s.id, stalls: s.stalls }))));
    if (move) {
        const bounds = shown.reduce((b, s) => b.extend(lngLat(s)), new maplibre.LngLatBounds());
        const all = !region && !words.length;
        if (shown.length) map.fitBounds(all ? EUROPE : bounds, { padding: padding(), maxZoom: 12, animate: !still });
    }
    list();
}

function list() {
    const bounds = map.getBounds(), centre = map.getCenter();
    // A tilted camera sees to the horizon, so list the nearest sites instead.
    const tilted = map.getPitch() > 30;
    const visible = tilted ? [...shown] : shown.filter(s => bounds.contains(lngLat(s)));
    visible.sort((a, b) => centre.distanceTo(new maplibre.LngLat(...lngLat(a)))
        - centre.distanceTo(new maplibre.LngLat(...lngLat(b))));
    const stalls = visible.reduce((n, s) => n + (s.stalls ?? 0), 0);
    if (tilted) visible.splice(12);
    $('count').textContent = tilted ? 'Nearest sites' : shown.length
        ? `${visible.length} ${visible.length === 1 ? 'site' : 'sites'} in view, ${stalls.toLocaleString('en')} stalls`
            + (visible.length > LISTED ? `. Nearest ${LISTED} listed` : '')
        : 'No matching sites';
    $('list').hidden = !visible.length;
    $('list').replaceChildren(...visible.slice(0, LISTED).map(s => {
        const button = el('button', null, { type: 'button', onclick: () => { location.hash = s.id; } });
        button.append(el('b', title(s).replace(/(?<=\S) Supercharger$/, '')), el('small', facts(s)), el('small', s.region));
        const item = el('li');
        item.append(button);
        return item;
    }));
}

function link(text, href) {
    return el('a', text, { href, target: '_blank', rel: 'noopener noreferrer' });
}

function show() {
    const site = byId.get(decodeURIComponent(location.hash.slice(1)));
    $('site').hidden = !site;
    document.body.classList.toggle('open', Boolean(site));
    chargers.show(site).catch(error => {
        console.error(error);
        $('note').textContent = 'The 3D posts could not load.';
    });
    if (!site) {
        if (map.getPitch()) map.easeTo({ pitch: 0, bearing: 0, zoom: Math.min(map.getZoom(), 15), animate: !still });
        return;
    }
    const panel = $('site');
    panel.querySelector('h1').textContent = title(site);
    panel.querySelector('.meta').textContent = [site.address, site.region].filter(Boolean).join(', ');
    panel.querySelector('dl').replaceChildren(...[
        ['Stalls', site.stalls ?? '–'], ['Up to', site.kw ? `${site.kw} kW` : '–'], ['Hours', site.hours ?? '–'],
    ].map(([name, value]) => {
        const cell = el('div');
        cell.append(el('dt', name), el('dd', value));
        return cell;
    }));
    $('note').textContent = site.posts
        ? `3D posts stand where ${site.posts.length === site.stalls ? 'all' : site.posts.length} `
            + `${site.stalls ? `of the ${site.stalls} are` : 'are'} mapped.`
        : site.stalls
            ? 'Estimated layout, shown see-through. Only the number of posts is mapped, not where they stand.'
            : 'Neither the posts nor their number are mapped here.';
    $('note').textContent += site.v4 ? ' V4 hardware.' : ' Drawn as V2/V3, as the map has no hardware version.';
    // Frame the posts themselves, since an outline can reach well past them.
    const [lat, lon] = [0, 1].map(k => site.posts
        ? site.posts.reduce((sum, p) => sum + p[k], 0) / site.posts.length : site.at[k]);
    panel.querySelector('.links').replaceChildren(
        link('Directions', `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`),
        ...(site.web ? [link('Tesla', site.web)] : []),
        link('OpenStreetMap', `https://www.openstreetmap.org/${site.id}`),
    );
    // Look at the fronts of the posts, from the side where the cars park.
    const facing = site.posts?.[0][2] ?? (site.axis ?? 90) + 90;
    const spread = Math.max(6, ...(site.posts ?? []).map(([a, b]) =>
        Math.hypot((a - lat) * 111132, (b - lon) * 111320 * Math.cos(lat * Math.PI / 180))),
        site.posts ? 0 : Math.min(site.stalls ?? 1, 14) * 1.5);
    const zoom = Math.log2(78271.5 * Math.cos(lat * Math.PI / 180) * (narrow.matches ? 165 : 400) / spread);
    map.flyTo({
        center: [lon, lat], zoom: Math.min(21.5, zoom), pitch: 66, bearing: facing + 180 - 32,
        padding: padding(), animate: !still,
    });
}

async function start() {
    const [reply] = await Promise.all([fetch('sites.json'), map.once('load')]);
    if (!reply.ok) throw new Error(`sites.json ${reply.status}`);
    const data = await reply.json();
    sites = data.sites;
    for (const s of sites) {
        s.text = plain([s.name, s.address, s.region].filter(Boolean).join(' '));
        byId.set(s.id, s);
    }
    const regions = Map.groupBy ? Map.groupBy(sites, s => s.region)
        : sites.reduce((m, s) => m.set(s.region, [...(m.get(s.region) ?? []), s]), new Map());
    for (const [name, group] of [...regions].sort(([a], [b]) => a.localeCompare(b)))
        $('region').append(el('option', `${name} (${group.length})`, { value: name }));
    addLayers();
    filter(false);
    map.on('moveend', list);
    show();
    addEventListener('hashchange', show);
    $('region').onchange = () => filter(true);
    let timer;
    $('search').oninput = () => { clearTimeout(timer); timer = setTimeout(filter, 250, true); };
    document.querySelector('form').onsubmit = e => { e.preventDefault(); filter(true); };
    $('close').onclick = () => {
        history.replaceState(null, '', location.pathname + location.search);
        show();
    };
    document.body.dataset.ready = 'true';
}
start().catch(error => {
    console.error(error);
    $('count').textContent = 'The map could not load. Check your connection and reload.';
});
