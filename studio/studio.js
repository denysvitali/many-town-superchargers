import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const $ = id => document.getElementById(id);
const V = T.Vector3, up = new V(0,1,0), rad = Math.PI/180;
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const canvas = $('scene'), status=$('status');
const files = JSON.parse($('assets').textContent);
$('assets').remove();
const colors = { 'highland-white': 'Pearl White', model3:'Graphite', cybercab:'Gold' };
const views = [...document.querySelectorAll('[data-view]')];
const objects = new Map(), loader = new GLTFLoader();
const scene = new T.Scene(), camera = new T.PerspectiveCamera(30,1,.035,90);
let renderer, controls, keyLight, current, selected='highland-white', paint=selected, view='overview';
let pose, capAngle=0, capOpen=false, pending=0, revision=0, userZoom=false;
let last=performance.now();
const reduced = () => motion.matches;
const pressed = (el,yes) => el.setAttribute('aria-pressed',String(yes));
const setBusy = state => document.body.dataset.ready = state ? 'false':'true';

function bytes(name) {
    const chunks = files.files[name].map(hash=>atob(files.parts[hash]));
    const result = new Uint8Array(chunks.reduce((len,s)=>len+s.length,0));
    let offset=0;
    for (const str of chunks) {
        for(let n=0;n<str.length;n++) result[offset++]=str.charCodeAt(n);
    }
    return result;
}
function save(blob,filename) {
    const a=document.createElement('a');
    a.download=filename;
    a.href=URL.createObjectURL(blob);
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
$('download').onclick=()=>save(new Blob([bytes(selected)],{type:'model/gltf-binary'}),selected+'.glb');
function error(e) {
    console.error(e);
    status.className='error';
    status.hidden=false;
    status.textContent='The 3D view needs WebGL 2. Open this file in a browser with graphics acceleration enabled. The GLB download is still available.';
    document.body.dataset.ready='error';
}
function lights(){
    // A dark lower sweep and broad reflected cards model a studio without
    // shipping an HDR map. The capture is prefiltered only once.
    const studio = new T.Scene();
    studio.background = new T.Color(.17,.185,.204);
    const panels=[];
    function panel(x,y,z,w,h,luma,warmth=0){
        const mesh=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({
            side:T.DoubleSide,toneMapped:false,color:new T.Color(luma*(1+warmth),luma,luma*(1-warmth))
        }));
        mesh.position.set(x,y,z);
        if(x===0 && z===0)mesh.rotation.x=-Math.PI/2;
        else mesh.lookAt(0,0,0);
        panels.push(mesh);
        studio.add(mesh);
    }
    panel(0,-3,0,55,52,.05,.02);
    panel(0,6,0,8,17,.75,-.02);
    panel(-5,4.1,0,12,2.15,3.8,.04);
    panel(6,3.5,0,12,1.3,5.2,-.045);
    panel(-6,1.45,0,14,.36,.82,-.04);
    panel(6,1.95,0,13,.24,.5,-.06);
    panel(0,5.8,-8,4.8,1.6,1.8,-.03);
    panel(0,3.9,7,6.3,1.95,2.3,.03);
    panel(-4,1,5,1.8,5,1.65,.06);

    const pmrem = new T.PMREMGenerator(renderer);
    const target=pmrem.fromScene(studio,.012,.02,90,{size:128});
    scene.environment=target.texture;
    scene.environmentIntensity=.86;
    for(const item of panels){item.geometry.dispose();item.material.dispose()}
    pmrem.dispose();

    keyLight=new T.DirectionalLight(0xfff5e9,1.08);
    keyLight.position.set(-2.6,5.8,-3.9);
    keyLight.castShadow=true;
    Object.assign(keyLight.shadow.camera,{left:-3.3,right:3.3,top:3.3,bottom:-3.3,near:.3,far:14});
    keyLight.shadow.mapSize.set(1024,1024);
    keyLight.shadow.normalBias=.0045;
    keyLight.shadow.bias=-.00018;
    keyLight.shadow.radius=4.5;
    scene.add(keyLight);
    const fill=new T.DirectionalLight(0xe0edff,.78);
    fill.position.set(1.5,2.1,4.8);
    scene.add(fill);
    const receiver=new T.Mesh(new T.PlaneGeometry(60,60),new T.ShadowMaterial({opacity:.072,color:0x19232e,depthWrite:false}));
    receiver.receiveShadow=true;
    receiver.rotation.x=-Math.PI/2;
    receiver.position.y=-.003;
    receiver.renderOrder=-3;
    scene.add(receiver);
}
function backdrop(){
    // Use the same backdrop in the canvas, PNGs and full-screen views.
    const c=document.createElement('canvas');c.width=972;c.height=972;
    const ctx=c.getContext('2d');
    const grad=ctx.createLinearGradient(0,0,0,c.height);
    for(const [p,color] of [[0,'#f4f5f6'],[.27,'#e8ebed'],[.47,'#d3d9dd'],[.56,'#c5ccd0'],[.77,'#d6dade'],[1,'#eef0f1']])grad.addColorStop(p,color);
    ctx.fillStyle=grad;ctx.fillRect(0,0,c.width,c.height);
    const shine=ctx.createRadialGradient(570,385,0,570,385,628);
    shine.addColorStop(0,'rgba(255,255,255,.72)');shine.addColorStop(1,'rgba(255,255,255,0)');
    ctx.fillStyle=shine;ctx.fillRect(0,0,c.width,c.height);
    const px=ctx.getImageData(0,0,c.width,c.height);
    let seed=314159;
    for(let i=0;i<px.data.length;i+=4){
        seed=(Math.imul(seed,1664525)+1013904223)>>>0;
        const n=(seed/4294967296-.5)*2;
        for(let k=0;k<3;k++)px.data[i+k]+=n;
    }
    ctx.putImageData(px,0,0);
    const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;
    scene.background=tex;
}
function undercarriage(car){
    const c=document.createElement('canvas');
    c.width=512;c.height=768;
    const g=c.getContext('2d');
    g.translate(c.width/2,c.height/2);g.scale(86,86);
    const wheels=car.children.filter(o=>o.name.startsWith('Wheel_'));
    const half=Math.max(...wheels.map(w=>Math.abs(w.position.z)))+.43;
    function oval(x,z,a,b,intensity,spread){
        g.save();g.translate(x,z);g.scale(a,b);
        const stops=g.createRadialGradient(0,0,0,0,0,1);
        stops.addColorStop(0,'rgba(12,18,24,'+intensity+')');
        stops.addColorStop(spread,'rgba(12,18,24,'+intensity*.8+')');
        stops.addColorStop(1,'rgba(12,18,24,0)');
        g.fillStyle=stops;g.fillRect(-1,-1,2,2);g.restore();
    }
    oval(.06,.13,1.98,half+1.62,.43,.33);
    oval(0,0,1.32,half+.96,.71,.55);
    oval(0,0,1.13,half+.48,.87,.65);
    for(const w of wheels){
        const {x,z}=w.position;
        oval(x,z,.415,.76,.64,.06);
        oval(x,z,.235,.37,.82,.17);
        oval(x,z,.16,.18,.97,.52);
    }
    const tex=new T.CanvasTexture(c);
    tex.colorSpace=T.SRGBColorSpace;
    const plane=new T.Mesh(new T.PlaneGeometry(c.width/86,c.height/86),
        new T.MeshBasicMaterial({map:tex,transparent:true,depthWrite:false,toneMapped:false}));
    plane.rotation.x=-Math.PI/2;
    plane.position.y=-.0015;
    plane.renderOrder=-2;
    return plane;
}
function capPose(node){
    if(!node)return null;
    const p0=node.position.clone(),q0=node.quaternion.clone(),s0=node.scale.clone();
    const p1=new V(),q1=new T.Quaternion(),s1=new V();
    new T.Matrix4().fromArray(node.userData.open.matrix).decompose(p1,q1,s1);
    // Recover the fixed hinge of the rigid transformation so that the
    // edge follows an arc rather than passing through the rear fender.
    const turn=q1.clone().multiply(q0.clone().invert()).normalize();
    const axis=new V(turn.x,turn.y,turn.z);
    const half=Math.atan2(axis.length(), turn.w);
    axis.normalize();
    const delta=p1.clone().sub(p0);
    const travel=axis.clone().multiplyScalar(axis.dot(delta));
    const center=p0.clone().lerp(p1,.5);
    if(Math.abs(Math.sin(half))>1e-5)center.addScaledVector(axis.clone().cross(delta),.5/Math.tan(half));
    const arm=p0.clone().sub(center);
    const partial=new T.Quaternion();
    return t=>{
        node.position.copy(arm).applyQuaternion(partial.identity().slerp(turn,t)).add(center).addScaledVector(travel,t);
        node.quaternion.slerpQuaternions(q0,q1,t);
        node.scale.lerpVectors(s0,s1,t);
        if(t===0 || t===1)node.position.copy(t?p1:p0);
    };
}
async function load(name){
    if(objects.has(name))return objects.get(name);
    const model=(await loader.parseAsync(bytes(name).buffer,'')).scene;
    model.updateMatrixWorld(true);
    const samples=[];
    model.traverse(o=>{
        if(!o.isMesh)return;
        o.castShadow=!o.material.transparent;
        o.receiveShadow=!o.material.transparent;
        if(o.material.transparent)o.material.depthWrite=false;
        const a=o.geometry.attributes.position;
        const step=Math.max(1,Math.floor(a.count/95));
        for(let i=0;i<a.count;i+=step)samples.push(new V().fromBufferAttribute(a,i).applyMatrix4(o.matrixWorld));
    });
    const cap=capPose(model.getObjectByName('Charge_Cap_Spatial'));
    const entry={model,cap,samples,shade:undercarriage(model)};
    objects.set(name,entry);
    return entry;
}
const layouts={
    overview:[52,12,8.4],
    front:[0,6,10.8],
    side:[90,4,12.6],
    rear:[180,7,10.8],
    port:[117,9,1.48],
};
function framing(name){
    const portrait=innerWidth<=650 && innerHeight>innerWidth;
    const [az,el,d]=name==='overview' && portrait?[35,15,7.95]:layouts[name];
    const dir=new V(-Math.sin(az*rad)*Math.cos(el*rad),Math.sin(el*rad),-Math.cos(az*rad)*Math.cos(el*rad));
    const right=up.clone().cross(dir).normalize(), vertical=dir.clone().cross(right);
    const center=new V(0,.72,0);
    let w,h;
    if(name==='port'){
        center.set(-.822,.920,1.963);
        w=.56;h=.43;
    }else{
        const v=new V();
        for(let pass=0;pass<3;pass++){
            let xmin=1e3,xmax=-1e3,ymin=1e3,ymax=-1e3;
            for(const p of current.samples){
                v.copy(p).sub(center);
                const factor=d/(d-v.dot(dir)),x=v.dot(right)*factor,y=v.dot(vertical)*factor;
                xmin=Math.min(xmin,x);xmax=Math.max(xmax,x);
                ymin=Math.min(ymin,y);ymax=Math.max(ymax,y);
            }
            w=xmax-xmin;h=ymax-ymin;
            center.addScaledVector(right,(xmin+xmax)*.47).addScaledVector(vertical,(ymin+ymax)*.47);
        }
    }
    const mobile=portrait;
    const fw=mobile ? .93 : innerWidth<900 ? .825 : .765;
    const fh=innerHeight<570 ? .59 : mobile ? .48 : .604;
    const height=Math.max(w/(camera.aspect*fw),h/fh);
    center.addScaledVector(vertical,-height*(mobile?.003:.014));
    const fov=2*Math.atan(height/(2*d))/rad;
    return {center,fov,offset:new T.Spherical().setFromVector3(dir.multiplyScalar(d))};
}
function applyCamera(p){
    controls.target.copy(p.center);
    camera.position.setFromSpherical(p.offset).add(controls.target);
    camera.fov=p.fov;
    camera.updateProjectionMatrix();
    controls.update();
}
function move(name,jump=false){
    if(!current)return;
    view=name;
    document.body.dataset.view=name;
    setBusy(true);
    userZoom=false;
    views.forEach(el=>pressed(el,el.dataset.view===name));
    const dest=framing(name);
    if(jump || reduced()){
        pose=null;
        applyCamera(dest);
    }else{
        const from=new T.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
        const angle=dest.offset.theta-from.theta;
        dest.offset.theta=from.theta+Math.atan2(Math.sin(angle),Math.cos(angle));
        pose={start:performance.now(),duration:name==='port'||from.radius<3?820:610,
            from:{center:controls.target.clone(),fov:camera.fov,offset:from},dest};
    }
    request();
}
function updateCamera(now){
    const {start,duration,from,dest}=pose;
    const t=Math.min(1,Math.max(0,(now-start)/duration));
    const k=t*t*(3-2*t);
    const lerp=(a,b)=>a+(b-a)*k;
    applyCamera({
        center:from.center.clone().lerp(dest.center,k),
        fov:lerp(from.fov,dest.fov),
        offset:new T.Spherical(lerp(from.offset.radius,dest.offset.radius),lerp(from.offset.phi,dest.offset.phi),lerp(from.offset.theta,dest.offset.theta)),
    });
    if(t===1)pose=null;
}
function request(){
    if(!pending)pending=requestAnimationFrame(render);
}
function render(now){
    pending=0;
    const dt=Math.max(0,(now-last)/1000);
    last=now;
    if(pose)updateCamera(now);
    const target=+capOpen;
    if(current?.cap && capAngle!==target){
        const step=reduced()?1:dt/.51;
        capAngle=target?Math.min(1,capAngle+step):Math.max(0,capAngle-step);
        current.cap(capAngle*capAngle*(3-2*capAngle));
        renderer.shadowMap.needsUpdate=true;
    }
    const span=2*camera.position.distanceTo(controls.target)*Math.tan(camera.fov*rad/2);
    document.body.classList.toggle('inspect',view==='port'||(userZoom&&(span<2.8||span*camera.aspect<3.5)));
    renderer.render(scene,camera);
    if(pose || (current?.cap && capAngle!==target))request();
    else if(current)setBusy(false);
}
function toggle(open=!capOpen){
    if(!current?.cap)return;
    last=performance.now();
    capOpen=open;
    $('cap').setAttribute('aria-checked',String(open));
    document.body.dataset.cap=open?'open':'closed';
    setBusy(true);
    request();
}
async function select(name){
    const serial=++revision;
    setBusy(true);
    const next=await load(name);
    if(serial!==revision)return;
    const cyber=name==='cybercab',same=current&&cyber===(selected==='cybercab');
    if(current)scene.remove(current.model,current.shade);
    selected=name;
    current=next;
    if(!cyber)paint=selected;
    scene.add(current.model,current.shade);
    current.cap?.(capAngle*capAngle*(3-2*capAngle));
    renderer.shadowMap.needsUpdate=true;
    pressed($('cc'),cyber);pressed($('m3'),!cyber);
    pressed($('pearl'),name==='highland-white');pressed($('graphite'),name==='model3');
    $('pearl').hidden=$('graphite').hidden=cyber;
    $('gold').hidden=!cyber;
    $('trim').textContent=cyber?'Prototype':'Highland';
    $('finish').textContent=colors[name];
    $('port').hidden=$('cap').hidden=!current.cap;
    if(!same)move(view==='port'&&!current.cap?'overview':view,true);
    document.body.dataset.model=name;
    document.title=(cyber?'Cybercab':'Model 3')+' · '+colors[name]+' · many-town';
    status.hidden=true;
    request();
}
function resize(){
    const w=canvas.clientWidth,h=canvas.clientHeight;
    renderer.setPixelRatio(Math.min(2,devicePixelRatio,Math.sqrt(4200000/(w*h))));
    renderer.setSize(w,h,false);
    const old=camera.aspect;
    camera.aspect=w/h;
    if(current&&!userZoom)move(view,true);
    else if(current)camera.fov=Math.min(100,2*Math.atan(Math.tan(camera.fov*rad/2)*Math.min(1,old)/Math.min(1,camera.aspect))/rad);
    camera.updateProjectionMatrix();
    request();
}
function manual(){
    pose=null;userZoom=true;
    views.forEach(el=>pressed(el,false));
}
function nudge(factor=1,h=0,v=0){
    manual();
    const orbit=new T.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    orbit.radius*=factor;
    orbit.theta+=h;orbit.phi+=v;
    camera.position.setFromSpherical(orbit).add(controls.target);
    controls.update();
}
function snapshot(){
    const scale=renderer.getPixelRatio();
    const w=canvas.clientWidth,h=canvas.clientHeight;
    renderer.setPixelRatio(Math.min(3,2560/Math.max(w,h)));
    renderer.setSize(w,h,false);
    renderer.render(scene,camera);
    const filename=selected+'-'+view+'.png';
    canvas.toBlob(blob=>{if(blob)save(blob,filename)},'image/png');
    renderer.setPixelRatio(scale);renderer.setSize(w,h,false);
    request();
}
async function init(){
    renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:false,powerPreference:'high-performance'});
    renderer.toneMapping=T.NeutralToneMapping;
    renderer.toneMappingExposure=1.12;
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.type=T.PCFShadowMap;
    renderer.shadowMap.autoUpdate=false;
    renderer.shadowMap.needsUpdate=true;
    camera.position.set(-5,2,-5);
    controls=new OrbitControls(camera,canvas);
    controls.minDistance=.32;controls.maxDistance=28;
    controls.maxPolarAngle=Math.PI/2-.015;
    controls.minPolarAngle=.02;
    controls.minTargetRadius=0;
    controls.maxTargetRadius=3.1;
    controls.zoomSpeed=1;
    controls.rotateSpeed=.63;
    controls.addEventListener('change',request);
    controls.addEventListener('start',manual);
    backdrop();lights();
    resize();
    window.addEventListener('resize',resize);
    canvas.addEventListener('webglcontextlost',e=>{
        e.preventDefault();
        status.textContent='Restoring graphics…';status.hidden=false;
    });
    canvas.addEventListener('webglcontextrestored',()=>location.reload());
    $('m3').onclick=()=>select(paint).catch(error);
    $('cc').onclick=()=>select('cybercab').catch(error);
    $('pearl').onclick=()=>select('highland-white').catch(error);
    $('graphite').onclick=()=>select('model3').catch(error);
    $('cap').onclick=()=>toggle();
    $('in').onclick=()=>nudge(.8);
    $('out').onclick=()=>nudge(1.25);
    $('reset').onclick=()=>move('overview');
    $('photo').onclick=snapshot;
    views.forEach(el=>el.onclick=()=>{
        const name=el.dataset.view;
        if(name==='port')toggle(true);
        move(name);
    });
    window.addEventListener('keydown',e=>{
        if(e.metaKey||e.altKey||e.ctrlKey)return;
        const step=10*rad;
        const keys={
            ArrowLeft:()=>nudge(1,-step),ArrowRight:()=>nudge(1,step),
            ArrowUp:()=>nudge(1,0,-step),ArrowDown:()=>nudge(1,0,step),
            '0':()=>move('overview'),'+':()=>nudge(.85),'=':()=>nudge(.85),'-':()=>nudge(1/.85)
        };
        if(keys[e.key]){e.preventDefault();keys[e.key]()}
    });
    await select(selected);
}
init().catch(error);
