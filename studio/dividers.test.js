import { strict as assert } from 'node:assert';
import test from 'node:test';
import { Vector2 } from 'three';
import { visibleRuns } from './dividers.js';
import { Detail } from './landscape.js';

const a = new Vector2(0,0), b = new Vector2(5,0);
const post = (x,y=0) => ({at:new Vector2(x,y)});

test('only intersecting bases interrupt paint, independent of post order',()=>{
    assert.deepEqual(visibleRuns(a,b,[post(1,1),post(-2)],true),[[0,5]]);
    const pair = [post(1),post(3)];
    assert.deepEqual(visibleRuns(a,b,pair,true),visibleRuns(a,b,pair.reverse(),true));
    for (const [lo,hi] of visibleRuns(a,b,pair,true)) {
        assert(lo < hi && lo >= 0 && hi <= 5);
        for (const {at} of pair) assert(hi <= at.x-.55 || lo >= at.x+.55);
    }
    assert.equal(visibleRuns(a,b,pair,true).length,3);
});

test('overlaps, endpoints and short fragments leave no residual slivers',()=>{
    assert.deepEqual(visibleRuns(a,b,[post(0),post(.5),post(4.4)],true),[[.5+.55,4.4-.55]]);
    assert.deepEqual(visibleRuns(b,b,[],true),[]);
    assert.equal(visibleRuns(a,b,[post(2,.59)],false).length,2);
    assert.deepEqual(visibleRuns(a,b,[post(2,.59)],true),[[0,5]]);
});

test('an observed raised pad follows its post and interrupts the paint',()=>{
    const base = {...post(2,.7),turn:90,footing:{width:1.4,depth:.6,height:.18}};
    assert.equal(visibleRuns(a,b,[base],false).length,2);
    const detail = new Detail();
    detail.post(base,false);
    const [pad] = detail.parts.get('footing');
    const e = pad.elements;
    assert.deepEqual(e.slice(12,15),[2,.09,.7]);
    assert.equal(e[5],.18);
    assert.equal(Math.abs(e[2]),1.4);
    assert.equal(Math.abs(e[8]),.6);
});
