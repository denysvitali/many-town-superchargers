import { SiteScene } from './scene.js';

const find = selector => document.querySelector(selector);
const { sites, assets } = JSON.parse(find('#data').textContent);
find('#data').remove();
const urls = {};
const resolve = file => urls[file] ??= URL.createObjectURL(new Blob([
    Uint8Array.from(atob(assets[file]), c => c.charCodeAt(0))
], {type:file.endsWith('.jpg') ? 'image/jpeg' : 'application/octet-stream'}));
const selector = find('select'), view = find('#view'), light = find('#light');
for (const {site} of sites) {
    const label = [...new Set([site.region,site.name,site.id])].join(' · ');
    selector.add(new Option(label, site.slug));
}
if (location.hash) {
    selector.value = location.hash.slice(1);
    if (selector.selectedIndex < 0) {
        find('output').textContent = 'This site has no 3D preview in this survey.';
    }
}
const buildings = find('#buildings'), lot = find('#lot');
let stage, eye = false;
async function show(change) {
    lot.disabled = buildings.disabled = selector.disabled = view.disabled = light.disabled = true;
    find('output').textContent = 'Loading 3D…';
    try {
        stage ??= new SiteScene(find('canvas'), resolve);
        const {site,context} = sites.find(s => s.site.slug === selector.value);
        if (change) {
            await stage.open(site, context);
            lot.hidden = !stage.markEnds.length && !stage.posts.length;
            lot.textContent = stage.markEnds.length ? 'Parking lot' : 'Overhead';
            buildings.hidden = !context.buildings.length;
            if (!eye && !buildings.hidden) stage.siteView();
            else stage.viewpoint(eye);
        } else await stage.light(stage.time === 'day' ? 'dusk' : 'day');
        light.textContent = stage.time === 'day' ? 'Dusk' : 'Day';
        find('footer').textContent = site.posts.length + ' posts · Approximate layout · Illustrative finishes and surroundings · '
            + site.source + ' · © OpenStreetMap contributors · Poly Haven';
        find('output').textContent = '';
    } catch (error) {
        console.error(error);
        find('output').textContent = 'Unable to render this scene. Check WebGL support.';
    } finally {
        lot.disabled = buildings.disabled = selector.disabled = view.disabled = light.disabled = false;
    }
}
lot.onclick = buildings.onclick = event => {
    if (event.currentTarget === lot) stage.parkingView();
    else stage.siteView();
    eye = false;
    view.textContent = 'Eye level';
};
view.onclick = () => {
    stage.viewpoint(eye = !eye);
    view.textContent = eye ? 'Overview' : 'Eye level';
};
selector.onchange = () => {
    if (selector.value) {
        history.replaceState(null, '', '#' + selector.value);
        show(true);
    }
};
light.onclick = () => show(false);
if (selector.value) show(true);
else lot.disabled = buildings.disabled = view.disabled = light.disabled = true;
