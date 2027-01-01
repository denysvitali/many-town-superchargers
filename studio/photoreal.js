import { SiteScene } from './scene.js';

const find = selector => document.querySelector(selector);
const { sites, assets } = JSON.parse(find('#data').textContent);
find('#data').remove();
const urls = {};
const resolve = file => urls[file] ??= URL.createObjectURL(new Blob([
    Uint8Array.from(atob(assets[file]), c => c.charCodeAt(0))
], {type:file.endsWith('.jpg') ? 'image/jpeg' : 'application/octet-stream'}));
const selector = find('select'), view = find('#view'), light = find('#light');
for (const {site} of sites) selector.add(new Option(site.name));
let stage, eye = true;
async function show(change) {
    selector.disabled = view.disabled = light.disabled = true;
    find('output').textContent = 'Loading 3D…';
    try {
        stage ??= new SiteScene(find('canvas'), resolve);
        const {site,context} = sites[selector.selectedIndex];
        if (change) {
            await stage.open(site, context);
            stage.viewpoint(eye);
        } else await stage.light(stage.time === 'day' ? 'dusk' : 'day');
        light.textContent = stage.time === 'day' ? 'Dusk' : 'Day';
        find('footer').textContent = site.posts.length + ' posts · Approximate layout · Illustrative finishes and surroundings · '
            + site.source + ' · © OpenStreetMap contributors · Poly Haven';
        find('output').textContent = '';
    } catch (error) {
        console.error(error);
        find('output').textContent = 'Unable to render this scene. Check WebGL support.';
    } finally {
        selector.disabled = view.disabled = light.disabled = false;
    }
}
view.onclick = () => {
    stage.viewpoint(eye = !eye);
    view.textContent = eye ? 'Overview' : 'Eye level';
};
selector.onchange = () => show(true);
light.onclick = () => show(false);
show(true);
