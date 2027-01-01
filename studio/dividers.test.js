import { strict as assert } from 'node:assert';
import test from 'node:test';
import { Vector2 } from 'three';
import { visibleRuns } from './dividers.js';
import { Detail, roundedFooting } from './landscape.js';

const a = new Vector2(0,0), b = new Vector2(5,0);
const post = (x,y=0,slab=true) => ({at:new Vector2(x,y),slab});

test('round-ended precast pads keep the surveyed width, depth and height',()=>{
    const geometry = roundedFooting();
    const detail = new Detail();
    detail.post({...post(4,6),turn:90,footing:{width:1.08,depth:.5,height:.14,rounded:true}},false);
    const [placement] = detail.parts.get('roundedFooting');
    geometry.applyMatrix4(placement);
    geometry.computeBoundingBox();
    const {min,max} = geometry.boundingBox;
    const bounds = [...min.toArray(),...max.toArray()].map(n=>Math.round(n*100));
    assert.deepEqual(bounds,[375,0,546,425,14,654]);
    assert.equal(detail.parts.has('footing'),false);
});

test('only intersecting bases interrupt paint, independent of post order',()=>{
    assert.deepEqual(visibleRuns(a,b,[post(1,1),post(-2)]),[[0,5]]);
    const pair = [post(1),post(3)];
    assert.deepEqual(visibleRuns(a,b,pair),visibleRuns(a,b,pair.reverse()));
    for (const [lo,hi] of visibleRuns(a,b,pair)) {
        assert(lo < hi && lo >= 0 && hi <= 5);
        for (const {at} of pair) assert(hi <= at.x-.55 || lo >= at.x+.55);
    }
    assert.equal(visibleRuns(a,b,pair).length,3);
});

test('hoops and slabs on one stripe each use their own clearance',()=>{
    assert.equal(visibleRuns(a,b,[post(1,.59),post(4,.59,false)]).length,2);
    assert(visibleRuns(a,b,[post(1,.59),post(4,.59,false)])[0][1] > 3);
});

test('overlaps, endpoints and short fragments leave no residual slivers',()=>{
    assert.deepEqual(visibleRuns(a,b,[post(0),post(.5),post(4.4)]),[[.5+.55,4.4-.55]]);
    assert.deepEqual(visibleRuns(b,b,[]),[]);
    assert.equal(visibleRuns(a,b,[post(2,.59,false)]).length,2);
    assert.deepEqual(visibleRuns(a,b,[post(2,.59)]),[[0,5]]);
});

test('an observed raised pad follows its post and interrupts the paint',()=>{
    const base = {...post(2,.7),turn:90,footing:{width:1.4,depth:.6,height:.18}};
    assert.equal(visibleRuns(a,b,[base]).length,2);
    const detail = new Detail();
    detail.post(base,false);
    const [pad] = detail.parts.get('footing');
    const e = pad.elements;
    assert.deepEqual(e.slice(12,15),[2,.09,.7]);
    assert.equal(e[5],.18);
    assert.equal(Math.abs(e[2]),1.4);
    assert.equal(Math.abs(e[8]),.6);
});

test('wooden boundaries follow the surveyed segment without an automatic kerb',()=>{
    const detail = new Detail();
    detail.edge(a,b,false,'timberRail');
    detail.edge(b,a,false,'timberScreen');
    assert.deepEqual([...detail.parts.keys()],['timber','stained']);
    const rails = detail.parts.get('timber');
    assert.equal(rails.length,5);
    assert.deepEqual(rails.map(m=>m.elements[12]),[0,2.5,5,2.5,2.5]);
    const screen = detail.parts.get('stained');
    assert.equal(screen.length,16);
    assert.equal(screen[0].elements[12],5);
    assert.equal(screen.at(-1).elements[12],2.5);
});

test('the wall cap ends at the observed height and the base meets the ground',()=>{
    const detail = new Detail();
    detail.edge(a,b,false,'wall',3.2);
    const base = detail.parts.get('footing')[0].elements;
    const cap = detail.parts.get('trim')[0].elements;
    assert.equal(base[13]-base[5]/2,0);
    assert.ok(Math.abs(base[13]+base[5]/2-cap[13]+cap[5]/2)<1e-9);
    assert.equal(cap[13]+cap[5]/2,3.2);
});

test('a measured kerb stands on the ground at its own height',()=>{
    const detail = new Detail();
    detail.edge(a,b,false,'kerb',.06);
    const e = detail.parts.get('footing')[0].elements;
    assert.equal(e[5],.06);
    assert.equal(e[13],.03);
});

test('recorded paver dashes keep their own axes, widths and gaps', async()=>{
    const {SiteScene} = await import('./scene.js');
    const parts = new Map();
    const scene = Object.assign(Object.create(SiteScene.prototype),{
        paintwork:{},dividerBlocks:{},redBlocks:{},darkBlocks:{},ground:{},
        posts:[],site:{paint:[[[[0,0],[1,0]],false,'unpainted']]},
        quads(lines,y,material) { if (lines.length) parts.set(material,lines); },
    });
    scene.parkingMarks({markings:[
        {line:[[0,0],[0,.4]],color:'darkPavers',width:.16},
        {line:[[0,1],[0,1.2]],color:'darkPavers',width:.16},
        {line:[[0,0],[1,0]],color:'white',width:.1},
    ]},p=>new Vector2(...p));
    assert.equal(parts.size,2);
    assert.equal(parts.get(scene.paintwork).length,1);
    const blocks = parts.get(scene.darkBlocks);
    assert.equal(blocks.length,3);
    assert.equal(blocks[0][0].distanceTo(blocks[0][1]),.16);
    assert.ok(blocks[1].every(p=>p.y<.4));
    assert.ok(blocks[2].every(p=>p.y>1));
    assert.equal(scene.markEnds.length,8);
});

test('supplementary crossings can retain mapped dividers without overriding traced charging paint',async()=>{
    const {SiteScene} = await import('./scene.js');
    const scene = Object.assign(Object.create(SiteScene.prototype),{
        ground:{},posts:[],paintwork:{},site:{bays:[
            [[0,0],[2.5,0],[2.5,5],[0,5]],
            [[2.5,0],[5,0],[5,5],[2.5,5]],
        ]},
        quads(lines,y,material) { if (material===this.paintwork) this.stripes=lines.length; },
    });
    const extra = {markings:[{line:[[0,7],[5,7]],color:'white',width:.5}]};
    const local = p=>new Vector2(...p);
    scene.parkingMarks(extra,local);
    assert.equal(scene.stripes,1);
    extra.retainMappedParking = true;
    scene.parkingMarks(extra,local);
    assert.equal(scene.stripes,2);
    scene.site.paint = [[[[0,0],[1,0]],false,'unpainted']];
    scene.parkingMarks(extra,local);
    assert.equal(scene.stripes,1);
});

test('water at a neighbouring hotel cannot pull the parking camera off the lot',async()=>{
    const {SiteScene} = await import('./scene.js');
    const shapes = [];
    const scene = Object.assign(Object.create(SiteScene.prototype),{
        ground:{artificialTurf:{}},site:{},posts:[],paintwork:{},
        add(geometry,material) { shapes.push({geometry,material}); },
        quads(lines) { assert.equal(lines.length,0); },
    });
    const local = p=>new Vector2(...p);
    const surfaces = [
        {material:'poolWater',ring:[[41,2],[52,2],[52,7],[41,7]]},
        {material:'artificialTurf',ring:[[0,1],[12,1],[12,2],[0,2]]},
    ];
    scene.surfacePatches(surfaces,local);
    assert.equal(shapes.length,2);
    assert.equal(shapes[0].material.normalMap.image.width,128);
    assert.equal(shapes[1].material,scene.ground.artificialTurf);
    scene.parkingMarks({surfaces},local);
    assert.deepEqual(scene.markEnds,surfaces[1].ring.map(local));
});
