import { Reflector } from 'three/addons/objects/Reflector.js';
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
    // Photograph both cars in one room. Reflect the softboxes and overhead
    // diffusion through the same prefiltered probe on every material.
    const studio=new T.Scene();
    const room=new T.Mesh(new T.BoxGeometry(2,2,2),new T.ShaderMaterial({
        side:T.BackSide, toneMapped:false,
        vertexShader:`
            varying vec3 ray;
            void main(){
                ray=position;
                gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
            }
        `,
        fragmentShader:`
            varying vec3 ray;
            float card(vec2 p, vec2 extent, float blur){
                vec2 a=smoothstep(-blur,blur,extent-abs(p));
                return a.x*a.y;
            }
            float softbox(vec3 d, vec3 direction, vec2 size){
                vec3 n=normalize(direction);
                if(dot(n,d)<=0.)return 0.;
                vec3 r=normalize(cross(n,vec3(0.,1.,0.)));
                vec3 u=cross(r,n);
                vec2 p=vec2(dot(d,r),dot(d,u))/(max(.01,dot(n,d))*size);
                vec2 a=abs(p);
                float box=max(max(a.x,a.y),.705*(a.x+a.y));
                return (1.-smoothstep(.8,1.,box))*(1.-.55*box);
            }
            void main(){
                vec3 d=normalize(ray);
                vec3 cool=vec3(.875,.95,1.05),warm=vec3(1.,.965,.93);
                vec3 light=vec3(.015);
                // Matte backdrop from one wall down to the floor. Separate
                // lamps wash the two ends, leaving a darker centre.
                vec2 wall=vec2(d.x*.844-d.z*.536,d.y)/max(d.z*.844+d.x*.536,.001);
                float sweep=card(wall-vec2(.05,.22),vec2(1.15,1.),.09);
                float v=1.-smoothstep(.03,.72,abs(wall.y));
                light+=sweep*(.41+.23*v)*mix(warm,cool,smoothstep(-1.,1.,wall.x));
                float lamps=exp(-4.*pow(abs(abs(wall.x)-.68),2.)-2.*wall.y*wall.y);
                light+=cool*sweep*lamps*.85;
                // Floor bounce and a skylight.
                light+=warm*.285*smoothstep(.085,.6,-d.y);
                light+=cool*softbox(d,vec3(.16,1.,-.55),vec2(1.05,.54))*1.9;
                // Raised softboxes and a pair of strip lights.
                light+=warm*softbox(d,vec3(-1.,.58,-.62),vec2(.35,.24))*7.9;
                light+=cool*softbox(d,vec3(1.,.37,-.84),vec2(.36,.28))*11.;
                vec2 side=d.zy/max(.01,abs(d.x));
                if(d.x<0.){
                    light+=cool*card(side-vec2(.25,.48),vec2(1.75,.14),.056)*2.5;
                    light+=warm*card(side-vec2(-.2,.14),vec2(2.2,.02),.017)*4.8;
                }else{
                    light+=cool*card(side-vec2(.2,.63),vec2(2.,.13),.12)*2.5;
                }
                gl_FragColor=vec4(light,1.);
            }
        `,
    }));
    studio.add(room);
    const pmrem=new T.PMREMGenerator(renderer);
    scene.environment=pmrem.fromScene(studio,0,.02,10).texture;
    scene.environmentIntensity=.985;
    room.geometry.dispose();room.material.dispose();pmrem.dispose();

    keyLight=new T.DirectionalLight(0xfffcf6,1.32);
    keyLight.position.set(2.9,5.5,-4.9);
    keyLight.castShadow=true;
    Object.assign(keyLight.shadow.camera,{left:-3.3,right:3.3,top:3.3,bottom:-3.3,near:.3,far:14});
    keyLight.shadow.mapSize.set(1024,1024);
    keyLight.shadow.normalBias=.005;
    keyLight.shadow.bias=-.00018;
    keyLight.shadow.radius=5;
    scene.add(keyLight);
    const rim=new T.DirectionalLight(0xf3f8ff,.42);
    rim.position.set(-1.8,2.4,4.8);
    scene.add(rim);
}
// Move highlights along the panels as the camera orbits, as on a real
// vehicle standing a few metres from the studio walls.
function stageMaterial(material){
    const glass=['rear_screen','sunroof','windscreen','side_screen'].includes(material.name);
    if(glass)material.side=T.DoubleSide;
    material.customProgramCacheKey=()=>glass?'glass':'body';
    material.onBeforeCompile=shader=>{
        const probe=T.ShaderChunk.envmap_physical_pars_fragment.replace(
            'reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );',
            `reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );
            vec3 local = cameraPosition -
                (vec4(vViewPosition,0.)*viewMatrix).xyz - vec3(0.,1.,0.);
            vec3 extent=vec3(3.3,2.9,4.3);
            vec3 dist=(extent-local*sign(reflectVec))/max(abs(reflectVec),vec3(.0001));
            float hit=min(dist.x,min(dist.y,dist.z));
            reflectVec=normalize(reflectVec*hit+local*(1.-roughness));`);
        shader.fragmentShader=shader.fragmentShader.replace('#include <envmap_physical_pars_fragment>',probe);
        // The ground blocks overhead reflections on the underside of
        // the tyres, even with the wheels lifted away from the body.
        if(!glass){
            shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
                float h=cameraPosition.y-(vec4(vViewPosition,0.)*viewMatrix).y;
                outgoingLight*=.18+.82*smoothstep(-.025,.16,h);
                #include <opaque_fragment>
            `);
            return;
        }
        // Keep the far pane visible and preserve reflections on the near one.
        shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
            float cosTheta=saturate(dot(normal,geometryViewDir));
            float opticalPath=inversesqrt(.55+.45*cosTheta*cosTheta);
            float fresnel=.0415+.9585*pow(1.-cosTheta,5.);
            float through=pow(1.-diffuseColor.a,opticalPath)*(1.-fresnel);
            diffuseColor.a=1.-through*sqrt(through);
            outgoingLight=totalDiffuse*.11+reflectedLight.indirectSpecular*
                (gl_FrontFacing ? .74 : .055)/diffuseColor.a;
            #include <opaque_fragment>
        `);
    };
}
function floorReflection(){
    // A low-resolution mirror, deliberately defocused away from the
    // contact patches. This pass is shared between all three finishes.
    const floor=new Reflector(new T.PlaneGeometry(10,12),{
        textureWidth:384,textureHeight:256,multisample:0,
        shader:{
            ...Reflector.ReflectorShader,
            vertexShader:`
                uniform mat4 textureMatrix;
                varying vec4 image;
                varying vec2 ground;
                void main(){
                    image=textureMatrix*vec4(position,1.);
                    ground=position.xy;
                    gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
                }
            `,
            fragmentShader:`
                uniform sampler2D tDiffuse;
                varying vec4 image;
                varying vec2 ground;
                void main(){
                    vec2 uv=image.xy/image.w;
                    float d=length(max(abs(ground)-vec2(.86,2.04),vec2(0.)));
                    vec3 ray=cameraPosition-vec3(ground.x,0.,-ground.y);
                    float cosTheta=clamp(normalize(ray).y,0.,1.);
                    float amount=(.045+.41*pow(1.-cosTheta,3.5))*(1.-smoothstep(.1,2.,d));
                    float lod=1.65+2.85*smoothstep(.04,1.4,d);
                    vec2 tap=exp2(lod)*.55/vec2(textureSize(tDiffuse,0));
                    vec4 reflected=(textureLod(tDiffuse,uv+tap,lod)+
                        textureLod(tDiffuse,uv-tap,lod)+
                        textureLod(tDiffuse,uv+vec2(tap.x,-tap.y),lod)+
                        textureLod(tDiffuse,uv+vec2(-tap.x,tap.y),lod))*.25;
                    gl_FragColor=vec4(reflected.rgb,amount);
                    #include <tonemapping_fragment>
                    #include <colorspace_fragment>
                }
            `,
        },
    });
    const rt=floor.getRenderTarget();
    rt.texture.generateMipmaps=true;
    rt.texture.minFilter=T.LinearMipmapLinearFilter;
    floor.material.transparent=true;
    floor.material.depthWrite=false;
    floor.renderOrder=-3;
    floor.rotation.x=-Math.PI/2;
    scene.add(floor);
}
function backdrop(){
    // Use the same backdrop in the canvas, PNGs and full-screen views.
    const c=document.createElement('canvas');c.width=972;c.height=972;
    const ctx=c.getContext('2d');
    const grad=ctx.createLinearGradient(0,0,0,c.height);
    for(const [p,color] of [[0,'#eff1f4'],[.27,'#d5dbe1'],[.47,'#afb6c0'],[.56,'#a7b0ba'],[.77,'#b9bfc6'],[1,'#e1e4e7']])grad.addColorStop(p,color);
    ctx.fillStyle=grad;ctx.fillRect(0,0,c.width,c.height);
    const shine=ctx.createRadialGradient(390,440,0,390,440,530);
    shine.addColorStop(0,'rgba(255,255,255,.72)');shine.addColorStop(1,'rgba(255,255,255,0)');
    ctx.fillStyle=shine;ctx.fillRect(0,0,c.width,c.height);
    const px=ctx.getImageData(0,0,c.width,c.height);
    let seed=314159;
    for(let i=0;i<px.data.length;i+=4){
        seed=(Math.imul(seed,1664525)+1013904223)>>>0;
        const n=(seed/4294967296-.5)*4;
        for(let k=0;k<3;k++)px.data[i+k]+=n;
    }
    ctx.putImageData(px,0,0);
    const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;
    scene.background=tex;
}
function undercarriage(car){
    const wheels=car.children.filter(o=>o.name.startsWith('Wheel_')).map(o=>o.position);
    const shoulder=Math.max(...wheels.map(w=>Math.abs(w.x)))+.074;
    const overhang=Math.max(...wheels.map(w=>Math.abs(w.z)))+.74;
    const c=document.createElement('canvas');
    c.width=512;c.height=768;
    const g=c.getContext('2d');
    const pixels=g.createImageData(c.width,c.height);
    // Approximate the fraction of sky occluded by the chassis. Near the
    // silhouette this is a half-plane seen from the floor at height h.
    function sky(distance,h){
        return .5+.5*distance/Math.sqrt(distance*distance+h*h);
    }
    let i=0;
    for(let row=0;row<c.height;row++){
        const z=(row+.5-c.height/2)/88;
        for(let column=0;column<c.width;column++){
            const x=(column+.5-c.width/2)/88;
            // Rounded corners and a broad directional penumbra.
            const dx=Math.max(0,Math.abs(x)-shoulder+.52);
            const dz=Math.max(0,Math.abs(z)-overhang+.52);
            const d=Math.sqrt(dx*dx+dz*dz)-.52;
            const broad=Math.sqrt((x+.18)**2+(.53*z-.15)**2)-.98;
            let light=(.107+.893*sky(d,.225))*(.59+.41*sky(broad,.61));
            for(const w of wheels){
                const a=(x-w.x)**2,b=(z-w.z)**2;
                if(a+b>.9)continue;
                light*=1-.61*Math.exp(-a*13-b*6);
                light*=1-.95*Math.exp(-a*47-b*29);
            }
            pixels.data[i++]=7;pixels.data[i++]=10;pixels.data[i++]=14;
            pixels.data[i++]=255*(1-light)*Math.min(1,Math.max(0,2-d));
        }
    }
    g.putImageData(pixels,0,0);
    const tex=new T.CanvasTexture(c);
    tex.colorSpace=T.SRGBColorSpace;
    const plane=new T.Mesh(new T.PlaneGeometry(c.width/88,c.height/88),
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
        stageMaterial(o.material);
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
    overview:[35.15,4.13,5.56],
    front:[0,6,10.8],
    side:[90,4,12.6],
    rear:[180,7,10.8],
    port:[117,9,1.48],
};
function framing(name){
    const portrait=innerWidth<=650 && innerHeight>innerWidth;
    const [az,el,d]=name==='overview' && portrait?[32,7,6.1]:layouts[name];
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
    renderer.setPixelRatio(Math.min(2,Math.max(1.5,devicePixelRatio),Math.sqrt(4200000/(w*h))));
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
    renderer.toneMappingExposure=1.01;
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
    backdrop();lights();floorReflection();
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
