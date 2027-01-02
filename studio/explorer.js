// Public Supercharger map. OSM text is untrusted, so it only ever reaches textContent.
import * as maplibre from './maplibre/maplibre-gl.mjs';

const $ = id => document.getElementById(id);
const still = matchMedia('(prefers-reduced-motion:reduce)').matches;
const narrow = matchMedia('(max-width:760px)');
const localFeed = $('inventory');
const WORLD = [[-170, -49], [180, 72]];
const LISTED = 80;
const plain = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const lngLat = site => [site.at[1], site.at[0]];
const title = site => site.name ?? 'Supercharger';
const facts = site => [site.closed ? 'Check access' : site.posts?.length && '3D', site.stalls && `${site.stalls} ${site.stalls === 1 ? 'stall' : 'stalls'}`, site.kw && `${site.kw} kW`]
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
    bounds: WORLD, fitBoundsOptions: { padding: padding() }, minZoom: -2, maxZoom: 20,
    // Fit all continents on tall phones without forcing a full-height Mercator square.
    transformConstrain: (center, zoom) => ({
        center: new maplibre.LngLat(center.lng, Math.max(-85, Math.min(85, center.lat))),
        zoom: Math.max(-2, Math.min(20, zoom)),
    }),
    renderWorldCopies: false, attributionControl: false,
});
// The panel covers the lower edge on a phone, so keep the credits above it.
map.addControl(new maplibre.AttributionControl({ compact: true }), narrow.matches ? 'top-left' : 'bottom-right');
map.addControl(new maplibre.NavigationControl(), 'top-right');
map.addControl(new maplibre.GeolocateControl({ fitBoundsOptions: { maxZoom: 9 } }), 'top-right');

let sites = [], shown = [];
const byId = new Map();
const collection = features => ({ type: 'FeatureCollection', features });
const point = (at, properties) => ({
    type: 'Feature', properties, geometry: { type: 'Point', coordinates: [at[1], at[0]] },
});

function addLayers() {
    map.addLayer({
        id: 'area-buildings', type: 'fill-extrusion', source: 'openmaptiles',
        'source-layer': 'building', minzoom: 14, layout: { visibility: 'none' },
        paint: {
            'fill-extrusion-color': '#c7c6c1', 'fill-extrusion-opacity': .82,
            'fill-extrusion-height': ['coalesce', ['get', 'render_height'], 5],
            'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0],
        },
    });
    map.addSource('sites', {
        type: 'geojson', data: collection([]), cluster: true, clusterRadius: 38, clusterMaxZoom: 9,
        attribution: localFeed ? 'Sites: Supercharge.info · private snapshot' : 'Sites © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, <a href="sites.json">ODbL data</a>',
    });
    map.addSource('outlines', {
        type: 'geojson',
        data: collection(sites.filter(s => s.outline).map(s => ({
            type: 'Feature', properties: {},
            geometry: { type: 'Polygon', coordinates: [s.outline.map(([a, b]) => [b, a])] },
        }))),
    });
    map.addLayer({
        id: 'outlines', type: 'line', source: 'outlines', minzoom: 16,
        paint: { 'line-color': '#d3222c', 'line-width': 2 },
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
    map.addLayer({
        id: 'bays', type: 'fill', source: 'bays', minzoom: 16,
        paint: { 'fill-color': '#c9cfd3', 'fill-opacity': 0.8 },
    });
    map.addLayer({
        id: 'lines', type: 'line', source: 'bays', minzoom: 16,
        paint: { 'line-color': '#65747c', 'line-width': 1, 'line-dasharray': [3, 3] },
    });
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
            // Step aside for the individual posts.
            'circle-opacity': ['step', ['zoom'], 1, 18, ['case', ['get', 'mapped'], 0, 1]],
            'circle-stroke-opacity': ['step', ['zoom'], 1, 18, ['case', ['get', 'mapped'], 0, 1]],
        },
    });
    map.addLayer({
        id: 'posts', type: 'circle', source: 'posts', minzoom: 16,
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
        point(s.at, { id: s.id, stalls: s.stalls, mapped: Boolean(s.posts?.length) }))));
    if (move) {
        map.stop();
        map.setPadding({ top: 0, left: 0, right: 0, bottom: 0 });
        const bounds = shown.reduce((b, s) => b.extend(lngLat(s)), new maplibre.LngLatBounds());
        const all = !region && !words.length;
        if (shown.length) map.fitBounds(all ? WORLD : bounds, { padding: padding(), maxZoom: 12, duration: 800, animate: !still });
    }
    list();
}

function list() {
    const bounds = map.getBounds(), centre = map.getCenter();
    const open = document.body.classList.contains('open');
    const visible = open ? [...shown] : shown.filter(s => bounds.contains(lngLat(s)));
    visible.sort((a, b) => centre.distanceTo(new maplibre.LngLat(...lngLat(a)))
        - centre.distanceTo(new maplibre.LngLat(...lngLat(b))));
    const stalls = visible.reduce((n, s) => n + (s.stalls ?? 0), 0);
    if (open) visible.splice(12);
    $('count').textContent = open ? 'Nearest sites' : shown.length
        ? `${visible.length} ${visible.length === 1 ? 'site' : 'sites'} in view, ${stalls.toLocaleString('en')} stalls`
            + (visible.length > LISTED ? `. Nearest ${LISTED} listed` : '')
        : 'No matching sites';
    $('list').hidden = !visible.length;
    $('list').replaceChildren(...visible.slice(0, LISTED).map(s => {
        const button = el('button', null, { type: 'button', onclick: () => { location.hash = s.id; } });
        button.append(el('b', title(s).replace(/ · Tesla Supercharger$|(?<=\S) Supercharger$/, '')), el('small', facts(s)), el('small', s.region));
        const item = el('li');
        item.append(button);
        return item;
    }));
}

function link(text, href) {
    return el('a', text, { href, target: '_blank', rel: 'noopener noreferrer' });
}

function reviewDetails(panel, site) {
    for (const old of panel.querySelectorAll('.review')) old.remove();
    const notes = [['Inventory notes', site.inventoryReview], ['Survey notes', site.surveyReview]];
    for (const review of site.candidateReviews ?? [])
        notes.push(['Unresolved OSM candidate · ' + review.osm, review]);
    for (const [title, review] of notes) {
        if (!review) continue;
        const section = el('details', null, { className:'review' });
        const status = review.status === 'stale' ? ' · needs recheck'
            : review.status === 'layout on hold' ? ' · layout on hold'
            : review.status === 'count conflict' ? ` · ${review.reported} reported, ${site.stalls} listed` : '';
        section.append(el('summary', title + status));
        if (review.osm) {
            section.append(el('p', review.issues.length ? review.issues.join(' · ') : 'Competing station references'));
            section.append(link('OpenStreetMap', 'https://www.openstreetmap.org/' + review.osm), ' ');
        }
        if (review.reason) section.append(el('p', review.reason));
        for (const url of review.links ?? []) {
            if (URL.canParse(url) && new URL(url).protocol === 'https:') {
                section.append(link(new URL(url).hostname.replace(/^www\./, ''), url), ' ');
            }
        }
        section.append(el('p', review.note ?? 'Recheck the source record before using these observations.'));
        panel.append(section);
    }
}

function show() {
    if (map.getLayoutProperty('area-buildings','visibility') === 'visible') {
        map.setLayoutProperty('area-buildings','visibility','none');
        map.jumpTo({ pitch: 0, bearing: 0 });
    }
    const site = byId.get(decodeURIComponent(location.hash.slice(1)));
    $('site').hidden = !site;
    document.body.classList.toggle('open', Boolean(site));
    if (!site) {
        scene?.close();
        delete document.body.dataset.scene;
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
    const posts = site.posts?.length ?? 0, bays = site.bays?.length ?? 0;
    const counts = [posts && `${posts} ${posts === 1 ? 'post' : 'posts'}`, bays && `${bays} ${bays === 1 ? 'bay' : 'bays'}`]
        .filter(Boolean).join(' and ');
    $('note').textContent = localFeed ? site.status + ' · Supercharge.info snapshot' : posts
        ? site.pairs ? `OpenStreetMap shows ${counts}. Site photos show paired V4 chargers on block paving. Spacing and finishes are approximate.`
        : `OpenStreetMap shows ${counts}. Hardware, facing and finishes are approximate.${(site.parkingSpaces || (bays && !site.pavers)) ? ' Lines show mapped space boundaries.' : ''}`
        : `OpenStreetMap shows ${counts || (site.outline ? 'the station boundary' : 'the station location')}. Individual post locations are missing.`;
    const [lat, lon] = site.at;
    panel.querySelector('.links').replaceChildren(
        link('Directions', `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`),
        ...(site.web ? [link('Tesla', site.web)] : []),
        ...(localFeed && site.preview ? [link('Survey preview', 'photoreal.html#' + site.preview)] : []),
        ...(!localFeed ? [link('OpenStreetMap', `https://www.openstreetmap.org/${site.id}`)] : []),
    );
    if (localFeed) {
        reviewDetails(panel, site);
        panel.scrollTop = 0;
    }
    const inset = narrow.matches
        ? { top: 140, left: 20, right: 20, bottom: innerHeight - panel.getBoundingClientRect().top + 12 }
        : padding();
    function showMap() {
        const points = [...(site.posts ?? []), ...(site.bays ?? []).flat(), ...(site.outline ?? [])];
        map.jumpTo({ center: [lon, lat], zoom: 17, padding: inset });
        if (!points.length) return;
        const bounds = points.reduce((b, [y, x]) => b.extend([x, y]), new maplibre.LngLatBounds());
        // The camera padding already reserves the panel and map controls.
        map.fitBounds(bounds, { padding: 30, maxZoom: 20, animate: false });
    }
    if (site.closed || (!posts && !site.scenery)) {
        scene?.close();
        delete document.body.dataset.scene;
        showMap();
        if (site.closed) {
            $('note').textContent = 'OpenStreetMap lists this station as closed to the public. Check access before travelling.';
            return;
        }
        const area = el('button', '3D area', { type:'button' });
        panel.querySelector('.links').prepend(area);
        area.onclick = () => {
            const tilt = map.getLayoutProperty('area-buildings','visibility') !== 'visible';
            map.setLayoutProperty('area-buildings','visibility', tilt ? 'visible' : 'none');
            map.easeTo({ center:[lon,lat], pitch:tilt ? 60 : 0, bearing:tilt ? -25 : 0,
                zoom:tilt ? 17 : 16, duration:still ? 0 : 550 });
            area.textContent = tilt ? 'Flat map' : '3D area';
        };
        return;
    }
    const toggle = el('button', posts ? 'Show map' : '3D area', {type:'button',hidden:Boolean(posts)});
    panel.querySelector('.links').prepend(toggle);
    toggle.onclick = () => {
        if (!posts && scene?.site !== site) {
            toggle.disabled = true;
            render(site,Promise.resolve(),toggle).finally(() => toggle.disabled = false);
            return;
        }
        const useMap = document.body.dataset.scene === 'on';
        document.body.dataset.scene = useMap ? 'map' : 'on';
        toggle.textContent = useMap ? (posts ? 'Show 3D' : '3D area') : 'Show map';
        if (useMap) showMap();
    };
    if (!posts) {
        scene?.close();
        delete document.body.dataset.scene;
        showMap();
        return;
    }
    // Register first: tiles for the new view are only requested by the move itself.
    const settled = Promise.race([map.once('idle'), new Promise(done => { setTimeout(done, 9000); })]);
    map.jumpTo({ center: [lon, lat], zoom: 16, padding: padding() });
    map.triggerRepaint();
    render(site, settled, toggle);
}

// The map already holds the buildings and roads around the site in its vector tiles.
function surroundings([lat, lon]) {
    const near = ring => ring.some(([x, y]) => Math.abs(y - lat) < 0.0028 && Math.abs(x - lon) < 0.0042);
    const flip = ring => ring.map(([x, y]) => [y, x]);
    const features = layer => map.querySourceFeatures('openmaptiles', { sourceLayer: layer });
    const seen = new Set(), fresh = ring => {
        const key = ring.slice(0, 3).map(p => p.map(v => v.toFixed(6))).join();
        return !seen.has(key) && seen.add(key);
    };
    const buildings = features('building').flatMap(({ geometry: g, properties: p }) =>
        (g.type === 'MultiPolygon' ? g.coordinates : [g.coordinates]).map(([ring]) => ring.slice(0, -1))
            .filter(ring => near(ring) && fresh(ring))
            .map(ring => ({ ring: flip(ring), height: p.render_height ?? 5, base: p.render_min_height ?? 0, kind:p.subclass ?? p.class })));
    const roads = features('transportation').filter(f => f.geometry.type.endsWith('LineString') && f.properties.brunnel !== 'tunnel')
        .flatMap(({ geometry: g, properties: p }) => (g.type === 'LineString' ? [g.coordinates] : g.coordinates)
            .filter(line => near(line) && fresh(line) && !/rail|transit|ferry|aerialway|construction/.test(p.class))
            .map(line => ({ line: flip(line), kind: p.class })));
    const woods = features('landcover').filter(f=>f.properties.class === 'wood')
        .flatMap(({geometry:g}) => (g.type==='MultiPolygon' ? g.coordinates : [g.coordinates])
            .filter(p=>p.length===1 && near(p[0]) && fresh(p[0])).map(p=>flip(p[0])));
    const parking = features('landuse').filter(f => f.properties.class === 'parking')
        .flatMap(({geometry:g}) => (g.type==='MultiPolygon' ? g.coordinates : [g.coordinates])
            .filter(p=>p.length===1 && near(p[0]) && fresh(p[0])).map(p=>flip(p[0])));
    return { buildings, roads, woods, parking };
}

let scene;
async function render(site, settled, toggle) {
    const current = () => toggle.isConnected && decodeURIComponent(location.hash.slice(1)) === site.id;
    const stage = $('scene');
    document.body.dataset.scene = 'loading';
    try {
        const { SiteScene } = await import('./scene.js');
        await settled;
        if (!current()) return;
        scene ??= new SiteScene(stage);
        const panel = document.querySelector('aside').getBoundingClientRect();
        scene.inset = narrow.matches ? { left: 0, bottom: innerHeight - panel.top } : { left: panel.right, bottom: 0 };
        let context = surroundings(site.at);
        if (site.scenery) {
            try {
                const response = await fetch(site.scenery);
                if (!response.ok) throw new Error('Missing site scenery');
                const data = await response.json();
                if (!current()) return;
                for (const key of ['roads','buildings','parking','woods'])
                    if (!data[key].length) delete data[key];
                context = {...context,...data};
            } catch (error) {
                if (!current()) return;
                if (!site.posts?.length) throw error;
            }
        }
        if (await scene.open(site, context) && current()) {
            toggle.textContent = 'Show map';
            if (!site.posts?.length) $('note').textContent += ' The red pin marks the station; nearby mapped features have approximate finishes.';
            if (scene.carCount) $('note').textContent += ' Parked cars are illustrative.';
            document.body.dataset.scene = 'on';
            toggle.hidden = false;
            const camera = el('button', site.posts?.length ? 'Eye level' : 'Overview', {type:'button'});
            camera.onclick = () => {
                const low = camera.textContent === 'Eye level';
                if (document.body.dataset.scene !== 'on') toggle.click();
                scene.viewpoint(low);
                camera.textContent = low || !site.posts?.length ? 'Overview' : 'Eye level';
            };
            toggle.after(camera);
            if (scene.markEnds.length) {
                const lot = el('button', 'Parking lot', {type:'button'});
                lot.onclick = () => {
                    if (document.body.dataset.scene !== 'on') toggle.click();
                    scene.parkingView();
                    camera.textContent = site.posts?.length ? 'Eye level' : 'Overview';
                };
                camera.after(lot);
            }
            if (scene.facades.length) {
                const buildings = el('button', 'Site view', {type:'button'});
                buildings.onclick = () => {
                    if (document.body.dataset.scene !== 'on') toggle.click();
                    scene.siteView();
                    camera.textContent = site.posts?.length ? 'Eye level' : 'Overview';
                };
                camera.after(buildings);
            }
        }
    } catch (error) {
        console.error(error);
        if (!current()) return;
        delete document.body.dataset.scene;
        $('note').textContent = 'The 3D scene could not load. It needs WebGL 2.';
    }
}

async function start() {
    const [data] = await Promise.all([
        localFeed ? JSON.parse(localFeed.textContent) : fetch('sites.json').then(response => {
            if (!response.ok) throw new Error(`sites.json ${response.status}`);
            return response.json();
        }), map.once('load'),
    ]);
    sites = data.sites;
    for (const s of sites) {
        if (!localFeed && /^(?:(?:Mo-Su|24\/7) )?(?:off|closed)$/i.test(s.hours?.trim())) {
            // Keep the station marker. Some private installations still operate.
            s.closed = true;
            delete s.posts;
        }
        s.text = plain([s.name, s.address, s.region, s.countryCode, s.countryCode === 'US' && 'USA'].filter(Boolean).join(' '));
        byId.set(s.id, s);
    }
    const regions = Map.groupBy ? Map.groupBy(sites, s => s.region)
        : sites.reduce((m, s) => m.set(s.region, [...(m.get(s.region) ?? []), s]), new Map());
    for (const [name, group] of [...regions].sort(([a], [b]) => a.localeCompare(b)))
        $('region').append(el('option', `${name} (${group.length})`, { value: name }));
    $('region').options[0].textContent = `World · ${sites.length.toLocaleString('en')}`;
    addLayers();
    filter(false);
    map.on('moveend', list);
    show();
    addEventListener('hashchange', show);
    let timer;
    $('region').onchange = () => { clearTimeout(timer); filter(true); };
    let mobile = narrow.matches;
    map.on('resize', () => {
        if (mobile === narrow.matches) return;
        mobile = narrow.matches;
        if (!location.hash) filter(true);
    });
    $('search').oninput = () => { clearTimeout(timer); timer = setTimeout(filter, 250, true); };
    document.querySelector('form').onsubmit = e => { e.preventDefault(); filter(true); };
    for (const button of document.querySelectorAll('#time button')) button.onclick = () => {
        for (const other of document.querySelectorAll('#time button')) other.setAttribute('aria-pressed', other === button);
        scene?.light(button.value).catch(console.error);
    };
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
