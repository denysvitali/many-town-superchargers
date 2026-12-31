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
const scene = new T.Scene(), camera = new T.PerspectiveCamera(30,1,.05,90);
let renderer, controls, keyLight, refiner, current, selected='highland-white', paint=selected, view='overview';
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
// The studio in metres: a room standing on the floor at y=0, seen by the
// probe from its centre. Reflections, bounce light and backdrop share it.
const ROOM=`
    const vec3 roomLow=vec3(-5.,0.,-6.5), roomHigh=vec3(5.,4.4,6.5), probeAt=vec3(0.,1.,0.);
    vec3 roomHit(vec3 at, vec3 ray){
        vec3 inside=clamp(at,roomLow+.01,roomHigh-.01);
        vec3 dist=(mix(roomLow,roomHigh,step(0.,ray))-inside)/(sign(ray)*max(abs(ray),vec3(.0001)));
        return inside+ray*min(dist.x,min(dist.y,dist.z));
    }
`;
function lights(){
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
            ${ROOM}
            float card(vec2 p, vec2 extent, float blur){
                vec2 a=smoothstep(-blur,blur,extent-abs(p));
                return a.x*a.y;
            }
            void main(){
                vec3 p=roomHit(probeAt,normalize(ray));
                vec3 light;
                if(p.y>roomHigh.y-.01){
                    // Two long softboxes run the length of the car, with a
                    // dim diffuser between them for the bonnet and roof.
                    light=vec3(.1)+vec3(.42)*card(p.xz,vec2(1.1,4.6),.5);
                    light+=vec3(1.,.995,.98)*8.*card(vec2(abs(p.x)-1.75,p.z),vec2(.24,4.7),.06);
                }else if(p.y<.01){
                    light=vec3(.56,.555,.545)*mix(1.,.62,smoothstep(1.2,4.5,length(p.xz*vec2(1.,.7))));
                }else{
                    // Pale walls under a dark ceiling line.
                    light=vec3(.86,.87,.885)*mix(.5,1.,smoothstep(0.,1.2,p.y))*mix(1.,.13,smoothstep(1.2,2.5,p.y));
                    if(abs(p.x)>4.99)light+=vec3(.97,.985,1.)*.5*card(p.zy-vec2(-.4,1.9),vec2(4.6,.3),.12);
                    else light+=vec3(.98,.99,1.)*3.2*card(vec2(abs(p.x)-3.,p.y-1.9),vec2(.6,1.),.12);
                }
                gl_FragColor=vec4(light,1.);
            }
        `,
    }));
    studio.add(room);
    const pmrem=new T.PMREMGenerator(renderer);
    scene.environment=pmrem.fromScene(studio,0,.02,10).texture;
    room.geometry.dispose();room.material.dispose();pmrem.dispose();

    keyLight=new T.DirectionalLight(0xfffcf8,.85);
    keyLight.castShadow=true;
    Object.assign(keyLight.shadow.camera,{left:-3,right:3,top:3,bottom:-3,near:.3,far:14});
    keyLight.shadow.mapSize.set(2048,2048);
    keyLight.shadow.normalBias=.006;
    keyLight.shadow.bias=-.0002;
    keyLight.shadow.radius=3;
    scene.add(keyLight);
    const rim=new T.DirectionalLight(0xf6f9ff,.5);
    rim.position.set(2.4,3.2,5);
    scene.add(rim);
}
function stageMaterial(material,stage){
    const glass=material.transparent;
    if(glass){
        material.side=T.DoubleSide;
        material.depthWrite=false;
    }
    // A display clips far below a real lamp. Keep red and orange saturated.
    const {r,b}=material.emissive;
    if(r>2*b)material.emissiveIntensity=Math.min(material.emissiveIntensity,1.05);
    material.customProgramCacheKey=()=>glass?'glass':'body';
    material.onBeforeCompile=shader=>{
        Object.assign(shader.uniforms,stage);
        shader.vertexShader=shader.vertexShader
            .replace('#include <common>','#include <common>\nattribute vec2 occlusion;varying vec2 vOcclusion;')
            .replace('#include <begin_vertex>','#include <begin_vertex>\nvOcclusion=occlusion;');
        // Trace each reflection to the room wall, so highlights travel along
        // the panels as the camera orbits, and darken those landing in the
        // car's own shadow.
        const probe=T.ShaderChunk.envmap_physical_pars_fragment
            .replace('reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );',`
                reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );
                vec3 at=cameraPosition-(vec4(vViewPosition,0.)*viewMatrix).xyz;
                vec3 hit=roomHit(at,reflectVec);
                float ground=texture2D(floorShade,floorUV(hit.xz)).r;
                float grounded=mix(1.,ground,smoothstep(.25,0.,hit.y));
                reflectVec=normalize(mix(hit-probeAt,reflectVec*length(hit-probeAt),roughness*roughness));`)
            .replace('return envMapColor.rgb * envMapIntensity;','return envMapColor.rgb * envMapIntensity * grounded;');
        shader.fragmentShader=shader.fragmentShader
            .replace('#include <common>',`#include <common>
                uniform sampler2D floorShade;uniform float capMix;
                varying vec2 vOcclusion;
                ${ROOM}${FLOOR}`)
            .replace('#include <envmap_physical_pars_fragment>',probe);
        if(!glass){
            shader.fragmentShader=shader.fragmentShader.replace('#include <aomap_fragment>',`
                float open=mix(vOcclusion.x,vOcclusion.y,capMix);
                reflectedLight.indirectDiffuse*=open;
                float facing=saturate(dot(geometryNormal,geometryViewDir));
                reflectedLight.indirectSpecular*=computeSpecularOcclusion(facing,open,material.roughness);
                #ifdef USE_CLEARCOAT
                    clearcoatSpecularIndirect*=computeSpecularOcclusion(facing,open,material.clearcoatRoughness);
                #endif
            `);
            return;
        }
        // Tinted panes: absorb along the refracted path, reflect by Fresnel.
        shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
            float cosTheta=saturate(dot(normal,geometryViewDir));
            float fresnel=.042+.958*pow(1.-cosTheta,5.);
            float through=pow(1.-diffuseColor.a,inversesqrt(.56+.44*cosTheta*cosTheta))*(1.-fresnel);
            vec3 shine=getIBLRadiance(geometryViewDir,normal,.03)*fresnel+reflectedLight.directSpecular;
            shine*=gl_FrontFacing?1.:.06;
            diffuseColor.a=1.-through;
            outgoingLight=(shine+diffuseColor.rgb*.12*(1.-through))/diffuseColor.a;
            #include <opaque_fragment>
        `);
    };
}
// Sky occlusion, gathered once on the GPU when a car loads: a depth map from
// each direction tests every vertex and a grid of floor points.
const FLOOR=`
    const vec2 floorSize=vec2(7.,10.);
    vec2 floorUV(vec2 p){return p/floorSize+.5;}
`;
const baked=new Map();
function bake(model,key){
    // Both paints of a car share one mesh, and so one bake.
    const known=baked.get(key);
    if(known){
        let i=0;
        model.traverse(o=>{if(o.isMesh)o.geometry=known.shapes[i++];});
        return known;
    }
    const count=72,span=2.75,resolution=1024;
    const meshes=[],shapes=[],solid=[];
    let total=0;
    model.traverse(o=>{
        if(!o.isMesh)return;
        // Matching wheels share their geometry but not their surroundings.
        const own=new T.BufferGeometry();
        own.setIndex(o.geometry.index);
        for(const [key,value] of Object.entries(o.geometry.attributes))own.setAttribute(key,value);
        const n=own.attributes.position.count;
        own.setAttribute('occlusion',new T.BufferAttribute(new Float32Array(n*2).fill(1),2));
        o.geometry=own;
        meshes.push({start:total,n});
        shapes.push(own);
        // The nearly opaque roof shades the cabin. Clear panes do not.
        if(!o.material.transparent||o.material.opacity>.6)for(const i of own.index.array)solid.push(total+i);
        total+=n;
    });
    const depth=new T.WebGLRenderTarget(resolution,resolution);
    depth.depthTexture=new T.DepthTexture(resolution,resolution,T.UnsignedIntType);
    const eye=new T.OrthographicCamera(-span,span,span,-span,.1,2*span+.1);
    const floorTarget=()=>new T.WebGLRenderTarget(280,400,{type:T.HalfFloatType,depthBuffer:false});
    const blend={blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor,
        blendSrcAlpha:T.OneFactor,blendDstAlpha:T.OneFactor,depthTest:false,depthWrite:false,toneMapped:false};
    const uniforms={sky:{value:0},share:{value:0},shadow:{value:depth.depthTexture},toLight:{value:new T.Matrix4()},ray:{value:new V()},ground:{value:null}};
    const visibility=`
        uniform highp sampler2D shadow;uniform sampler2D ground;
        uniform mat4 toLight;uniform vec3 ray;uniform float sky;
        ${FLOOR}
        float visible(vec3 p){
            vec3 c=(toLight*vec4(p,1.)).xyz*.5+.5;
            float sum=0.;
            for(int i=0;i<4;i++){
                vec2 o=vec2(float(i&1),float(i>>1))-.5;
                sum+=step(c.z-.0012,textureLod(shadow,c.xy+o*1.4/${resolution}.,0.).r);
            }
            return sum*.25;
        }
        // Widen each direction into a cone on the floor, or the few of them
        // print a ring of separate shadows around the car.
        float softly(vec3 p, float turn){
            vec3 c=(toLight*vec4(p,1.)).xyz*.5+.5;
            float gap=0.,blockers=0.,sum=0.;
            for(int pass=0;pass<2;pass++){
                float reach=pass==0?.09:clamp(.27*gap/max(blockers,1.),.0015,.12);
                for(int i=0;i<16;i++){
                    float a=float(i)*2.4+turn;
                    float z=textureLod(shadow,c.xy+reach*sqrt((float(i)+.5)/16.)*vec2(cos(a),sin(a)),0.).r;
                    float hit=step(z,min(c.z,1.)-.0012);
                    if(pass==0){gap+=hit*(c.z-z);blockers+=hit;}else sum+=1.-hit;
                }
                if(blockers==0.)return 1.;
            }
            return sum/16.;
        }
        // Mostly overhead light. Rays below the horizon return the bounce
        // from whatever light reached the floor there.
        float radiance(vec3 p){
            if(ray.y>0.)return sky;
            return sky*textureLod(ground,floorUV(p.xz-ray.xz*p.y/min(ray.y,-.04)),0.).r;
        }
    `;
    const floorPass=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({...blend,uniforms,
        vertexShader:'varying vec2 at;void main(){at=uv;gl_Position=vec4(position.xy,0.,1.);}',
        fragmentShader:`varying vec2 at;${visibility}
            uniform float share;
            void main(){
                vec2 p=(at-.5)*floorSize;
                gl_FragColor=vec4(softly(vec3(p.x,.001,p.y),6.283*fract(sin(dot(p,vec2(12.9898,78.233)))*43758.55))*share);
            }`,
    }));
    floorPass.frustumCulled=false;
    const width=512,height=Math.ceil(total/width);
    const grid=()=>new T.DataTexture(new Float32Array(width*height*4),width,height,T.RGBAFormat,T.FloatType);
    const position=grid(),normal=grid();
    const shell=new T.BufferGeometry();
    shell.setAttribute('position',new T.InterleavedBufferAttribute(new T.InterleavedBuffer(position.image.data,4),3,0));
    shell.setIndex(solid);
    const caster=new T.Mesh(shell,new T.MeshBasicMaterial({side:T.DoubleSide,colorWrite:false}));
    caster.frustumCulled=false;
    Object.assign(uniforms,{position:{value:position},direction:{value:normal}});
    const vertexPass=new T.Mesh(floorPass.geometry,new T.ShaderMaterial({...blend,uniforms,
        vertexShader:'void main(){gl_Position=vec4(position.xy,0.,1.);}',
        fragmentShader:`uniform highp sampler2D position,direction;${visibility}
            void main(){
                ivec2 cell=ivec2(gl_FragCoord.xy);
                vec3 n=texelFetch(direction,cell,0).xyz;
                float w=dot(n,ray)/${count}.;
                if(w<=0.)discard;
                vec3 p=texelFetch(position,cell,0).xyz;
                gl_FragColor=vec4(w*visible(p+n*.007)*radiance(p),w*sky,0.,1.);
            }`,
    }));
    vertexPass.frustumCulled=false;
    const directions=[];
    let sum=0;
    const {smoothstep}=T.MathUtils,sky=y=>y>0?.45+1.9*smoothstep(y,.5,.95):.5;
    // Grazing rays would streak across the whole floor.
    const onFloor=y=>y>0?y*sky(y)*smoothstep(y,.12,.4):0;
    for(let i=0;i<count;i++){
        const y=1-(2*i+1)/count,r=Math.sqrt(1-y*y),a=i*2.399963;
        directions.push(new V(r*Math.cos(a),y,r*Math.sin(a)));
        sum+=onFloor(y);
    }
    const clear=new T.Color(),center=new V(0,.72,0);
    function gather(channel,posed){
        posed.updateMatrixWorld(true);
        const placed=[];
        posed.traverse(o=>{if(o.isMesh)placed.push(o);});
        const v=new V(),turn=new T.Matrix3();
        for(const [index,{start,n}] of meshes.entries()){
            const mesh=placed[index];
            turn.getNormalMatrix(mesh.matrixWorld);
            const p=mesh.geometry.attributes.position,q=mesh.geometry.attributes.normal;
            for(let i=0;i<n;i++){
                v.fromBufferAttribute(p,i).applyMatrix4(mesh.matrixWorld).toArray(position.image.data,4*(start+i));
                v.fromBufferAttribute(q,i).applyMatrix3(turn).normalize().toArray(normal.image.data,4*(start+i));
            }
        }
        position.needsUpdate=normal.needsUpdate=shell.attributes.position.data.needsUpdate=true;
        const target=new T.WebGLRenderTarget(width,height,{type:T.HalfFloatType,depthBuffer:false});
        const floor=floorTarget();
        const {autoClear}=renderer,alpha=renderer.getClearAlpha(),shadows=renderer.shadowMap.enabled;
        renderer.getClearColor(clear);
        renderer.setClearColor(0,0);
        renderer.shadowMap.enabled=false;
        for(const t of [target,floor]){renderer.setRenderTarget(t);renderer.clear();}
        // Upward directions come first, so the floor is lit before it bounces.
        for(const ray of directions){
            eye.position.copy(center).addScaledVector(ray,span+.05);
            eye.up.set(0,Math.abs(ray.y)>.9?0:1,Math.abs(ray.y)>.9?1:0);
            eye.lookAt(center);eye.updateMatrixWorld();
            renderer.autoClear=true;
            renderer.setRenderTarget(depth);
            renderer.render(caster,eye);
            uniforms.ray.value.copy(ray);
            uniforms.sky.value=sky(ray.y);
            uniforms.share.value=onFloor(ray.y)/sum;
            uniforms.toLight.value.multiplyMatrices(eye.projectionMatrix,eye.matrixWorldInverse);
            uniforms.ground.value=ray.y>0?null:floor.texture;
            renderer.autoClear=false;
            if(ray.y>0){
                renderer.setRenderTarget(floor);
                renderer.render(floorPass,eye);
            }
            renderer.setRenderTarget(target);
            renderer.render(vertexPass,eye);
        }
        const raw=new Uint16Array(width*height*4),half=T.DataUtils.fromHalfFloat;
        renderer.readRenderTargetPixels(target,0,0,width,height,raw);
        for(const [index,{start,n}] of meshes.entries()){
            const out=shapes[index].attributes.occlusion;
            for(let i=0;i<n;i++){
                const k=4*(start+i),lit=half(raw[k]),full=half(raw[k+1]);
                out.array[2*i+channel]=full?Math.min(1,lit/full):1;
            }
            out.needsUpdate=true;
        }
        renderer.setRenderTarget(null);
        renderer.setClearColor(clear,alpha);
        renderer.shadowMap.enabled=shadows;
        renderer.autoClear=autoClear;
        target.dispose();
        return floor;
    }
    const result={shapes,floor:gather(0,model).texture,opened:false,open(posed){
        result.opened=true;
        gather(1,posed).dispose();
        for(const item of [depth,shell,caster.material,position,normal,vertexPass.material,floorPass.material,floorPass.geometry])item.dispose();
    }};
    baked.set(key,result);
    return result;
}
const flat=(size,shader)=>{
    const plane=new T.Mesh(new T.PlaneGeometry(...size),shader);
    plane.rotation.x=-Math.PI/2;
    plane.layers.set(1);
    return plane;
};
function contactShadow(texture){
    const plane=flat([7,10],new T.ShaderMaterial({
        transparent:true,depthWrite:false,toneMapped:false,uniforms:{shade:{value:texture}},
        vertexShader:`varying vec2 at;
            void main(){at=vec2(uv.x,1.-uv.y);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
        fragmentShader:`varying vec2 at;uniform sampler2D shade;
            void main(){
                vec2 e=1.-smoothstep(.22,.5,abs(at-.5));
                float light=texture2D(shade,at).r;
                gl_FragColor=vec4(vec3(.012,.012,.013),(1.-pow(light,1.15))*e.x*e.y);
                #include <colorspace_fragment>
            }`,
    }));
    plane.renderOrder=-2;
    return plane;
}
function floorReflection(){
    // Car only, on a polished floor that scatters with distance.
    const floor=new Reflector(new T.PlaneGeometry(6,8.4),{
        textureWidth:640,textureHeight:400,multisample:0,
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
                    float amount=(.04+.32*pow(1.-cosTheta,4.))*(1.-smoothstep(.1,2.2,d));
                    if(amount<.002)discard;
                    float lod=1.3+2.6*smoothstep(0.,1.2,d);
                    vec2 tap=exp2(lod)*.55/vec2(textureSize(tDiffuse,0));
                    vec4 reflected=vec4(0.);
                    for(int i=0;i<4;i++)
                        reflected+=textureLod(tDiffuse,uv+tap*(vec2(float(i&1),float(i>>1))*2.-1.),lod)*.25;
                    gl_FragColor=vec4(reflected.rgb/max(reflected.a,.001),amount*reflected.a);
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
    floor.renderOrder=-1;
    floor.rotation.x=-Math.PI/2;
    floor.layers.set(1);
    floor.getReflectionCamera(camera).layers.set(0);
    scene.add(floor);
}
function backdrop(){
    // A seamless cyclorama, fixed to the floor rather than the screen. The
    // mirror pass skips it through its layer.
    const dome=new T.Mesh(new T.SphereGeometry(40,48,24),new T.ShaderMaterial({
        side:T.BackSide,depthWrite:false,depthTest:false,toneMapped:false,
        vertexShader:'varying vec3 at;void main(){at=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
        fragmentShader:`
            varying vec3 at;
            float grain(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x*p.y);}
            void main(){
                vec3 ray=normalize(at-cameraPosition);
                float reach=ray.y<0.?length(cameraPosition.xz+ray.xz*cameraPosition.y/-ray.y):1e4;
                float pool=exp(-reach*reach/90.);
                float sweep=smoothstep(4.,26.,reach);
                vec3 ground=mix(vec3(.69,.696,.705),vec3(.75,.753,.757),pool);
                vec3 wall=mix(vec3(.7,.707,.717),vec3(.92,.926,.935),smoothstep(-.03,.24,ray.y));
                gl_FragColor=vec4(mix(ground,wall,sweep)+(grain(gl_FragCoord.xy)-.5)/200.,1.);
            }`,
    }));
    dome.layers.set(1);
    dome.renderOrder=-9;
    dome.frustumCulled=false;
    scene.add(dome);
}
// While the camera rests, average frames with a shifted pixel grid and key
// light. This antialiases hairline gaps and gives an area light's penumbra.
function refinement(){
    const frames=16,budget=1200;
    const shot=new T.FramebufferTexture(1,1),size=new T.Vector2();
    let sum,count=0,since=0,reached=1,aimed=-1,fence=null;
    const gl=renderer.getContext();
    const full=new T.PlaneGeometry(2,2),eye=new T.OrthographicCamera();
    const quad=(map,options)=>{
        const mesh=new T.Mesh(full,new T.ShaderMaterial({
            uniforms:{map:{value:map},gain:{value:1}},depthTest:false,depthWrite:false,toneMapped:false,...options,
            vertexShader:'varying vec2 at;void main(){at=uv;gl_Position=vec4(position.xy,0.,1.);}',
            fragmentShader:'varying vec2 at;uniform sampler2D map;uniform float gain;void main(){gl_FragColor=vec4(texture2D(map,at).rgb*gain,1.);}',
        }));
        mesh.frustumCulled=false;
        return mesh;
    };
    const add=quad(shot,{blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor});
    const show=quad(null,{});
    const halton=(i,base)=>{
        let f=1,r=0;
        for(;i>0;i=Math.floor(i/base)){f/=base;r+=f*(i%base);}
        return r;
    };
    function aim(i){
        if(i===aimed)return;
        aimed=i;
        const r=.55*Math.sqrt(i/frames),a=i*2.399963;
        keyLight.position.set(-2.3+r*Math.cos(a),5.6,-2.7+r*Math.sin(a));
        renderer.shadowMap.needsUpdate=true;
    }
    function sample(){
        renderer.getDrawingBufferSize(size);
        if(!sum||sum.width!==size.x||sum.height!==size.y){
            sum?.dispose();shot.dispose();
            shot.image.width=size.x;shot.image.height=size.y;
            sum=new T.WebGLRenderTarget(size.x,size.y,{type:T.HalfFloatType,depthBuffer:false,
                minFilter:T.NearestFilter,magFilter:T.NearestFilter});
            show.material.uniforms.map.value=sum.texture;
        }
        aim(count);
        if(count)camera.setViewOffset(size.x,size.y,halton(count,2)-.5,halton(count,3)-.5,size.x,size.y);
        renderer.render(scene,camera);
        camera.clearViewOffset();
        renderer.copyFramebufferToTexture(shot);
        renderer.autoClear=count===0;
        renderer.setRenderTarget(sum);
        renderer.render(add,eye);
        renderer.setRenderTarget(null);
        renderer.autoClear=true;
        show.material.uniforms.gain.value=1/++count;
        renderer.render(show,eye);
    }
    return {
        reset(){count=0;aim(0);},
        // Slow renderers run out of time first and keep fewer frames.
        // Waiting for the GPU keeps a slow one from queueing stale frames.
        step(now){
            if(fence){
                if(gl.clientWaitSync(fence,0,0)===gl.TIMEOUT_EXPIRED)return true;
                gl.deleteSync(fence);
                fence=null;
            }
            if(count===frames||(count&&now-since>budget))return false;
            if(!count)since=now;
            sample();
            reached=count;
            fence=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0);
            gl.flush();
            return true;
        },
        // Exports block the page, so match what this machine did in time.
        finish(){
            count=0;
            while(count<reached)sample();
        },
    };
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
    const samples=[],stage={floorShade:{value:null},capMix:{value:0}};
    model.traverse(o=>{
        if(!o.isMesh)return;
        o.castShadow=o.receiveShadow=!o.material.transparent;
        stageMaterial(o.material,stage);
        const a=o.geometry.attributes.position;
        const step=Math.max(1,Math.floor(a.count/95));
        for(let i=0;i<a.count;i+=step)samples.push(new V().fromBufferAttribute(a,i).applyMatrix4(o.matrixWorld));
    });
    const cap=capPose(model.getObjectByName('Charge_Cap_Spatial'));
    const occlusion=bake(model,files.files[name][1]);
    stage.floorShade.value=occlusion.floor;
    const entry={model,cap,samples,shade:contactShadow(occlusion.floor),setCap(t){
        // The port only sees the room once its cap has moved.
        if(t>0&&!occlusion.opened){
            cap(1);
            occlusion.open(model);
        }
        stage.capMix.value=t;
        cap(t);
    }};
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
    refiner?.reset();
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
        current.setCap(capAngle*capAngle*(3-2*capAngle));
        renderer.shadowMap.needsUpdate=true;
    }
    const span=2*camera.position.distanceTo(controls.target)*Math.tan(camera.fov*rad/2);
    document.body.classList.toggle('inspect',view==='port'||(userZoom&&(span<2.8||span*camera.aspect<3.5)));
    if(pose || (current?.cap && capAngle!==target)){
        renderer.render(scene,camera);
        request();
    }else if(refiner.step(now)){
        pending=requestAnimationFrame(render);
    }else if(current)setBusy(false);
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
    if(current.cap)current.setCap(capAngle*capAngle*(3-2*capAngle));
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
    refiner.finish();
    const filename=selected+'-'+view+'.png';
    canvas.toBlob(blob=>{if(blob)save(blob,filename)},'image/png');
    renderer.setPixelRatio(scale);renderer.setSize(w,h,false);
    request();
}
async function init(){
    renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:false,powerPreference:'high-performance'});
    renderer.toneMapping=T.NeutralToneMapping;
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
    refiner=refinement();
    camera.layers.enable(1);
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
