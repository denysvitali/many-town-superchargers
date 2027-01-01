import { strict as assert } from 'node:assert';
import test from 'node:test';
import * as T from 'three';
import { fitDistance, obscured } from './framing.js';

const origin = new T.Vector3();

test('parking and street views frame the near post tops as well as the far row', () => {
    const points = [-12,12].flatMap(x => [-4,4].flatMap(z => [0,2.4].map(y=>new T.Vector3(x,y,z))));
    const aim = new T.Vector3(1.5,.3,-1);
    for (const aspect of [.45,1,1.95]) for (const rise of [.3,1,10]) {
        const camera = new T.PerspectiveCamera(38,aspect,.1,1500);
        const back = new T.Vector3(.5,rise,1).normalize();
        const height = Math.tan(19*Math.PI/180)*.78;
        const distance = fitDistance(points,aim,back,{height,width:height*aspect},9);
        camera.position.copy(aim).addScaledVector(back,distance);
        camera.lookAt(aim);
        camera.updateMatrixWorld();
        const frame = points.map(p => p.clone().project(camera));
        assert(frame.every(p => Math.abs(p.x)<.781 && Math.abs(p.y)<.781 && Math.abs(p.z)<1));
        assert(frame.some(p => Math.abs(p.x)>.779 || Math.abs(p.y)>.779));
    }
    assert.equal(fitDistance([origin],origin,new T.Vector3(0,0,1),{width:1,height:1},9),9);
});

test('only obstacles between the camera and the selected post occlude it', () => {
    const ray = new T.Raycaster(), eye = new T.Vector3(0,4,10);
    const tree = (y,z) => new T.Sphere(new T.Vector3(0,y,z),1.3);
    for (const crown of [tree(0,-4),tree(0,8),tree(5,12),tree(8,5)])
        assert.equal(obscured(ray,eye,origin,[crown],[]),false);
    assert(obscured(ray,eye,origin,[tree(2,5)],[]));
    const roof = new T.Mesh(new T.BoxGeometry(8,.2,4),new T.MeshBasicMaterial());
    roof.position.set(0,2,5);
    roof.updateMatrixWorld();
    assert(obscured(ray,eye,origin,[],[roof]));
    assert.equal(obscured(ray,eye,new T.Vector3(0,0,8),[],[roof]),false);
    assert.equal(obscured(ray,eye,new T.Vector3(16,0,0),[],[roof]),false);
});
