// Metres, +Y up, -Z north. Detail is illustrative and never changes the survey.
import * as T from 'three';

const up = new T.Vector3(0, 1, 0);
const box = (x, y, z, width, height, depth, turn = 0) => new T.Matrix4().compose(
    new T.Vector3(x, y, z), new T.Quaternion().setFromAxisAngle(up, turn), new T.Vector3(width, height, depth));

export function finishes(canvas, random) {
    const material = (color, roughness = 0.86, metallic = 0) =>
        new T.MeshStandardMaterial({ color, roughness, metalness: metallic });
    const boxGeo = new T.BoxGeometry();
    const block = m => ({ geometry: boxGeo, material: m });
    const stucco = canvas(512, 512, (g,w,h) => {
        const r = random('plaster');
        g.fillStyle = '#edeae3'; g.fillRect(0,0,w,h);
        for (let i=0; i<1400; i++) {
            g.fillStyle = r() < .5 ? '#49372405' : '#ffffff08';
            g.fillRect(w*r(), 0, 1+r()*6, h);
        }
        for (let i=0; i<75000; i++) {
            g.fillStyle = r() < .5 ? '#46352418' : '#ffffff31';
            g.fillRect(w*r(), h*r(), 1, 1);
        }
        for (const x of [0,128,256,384]) {
            g.fillStyle = '#29242935'; g.fillRect(x,0,1,h);
            g.fillStyle = '#ffffff99'; g.fillRect(x+1,0,1,h);
        }
    });
    stucco.colorSpace = T.SRGBColorSpace;
    const shade = canvas(128,128,g => {
        const gradient = g.createRadialGradient(64,64,0,64,64,64);
        for (const [t,c] of [[0,'#140e0bd9'],[.28,'#140e0b80'],[.56,'#140e0b26'],[1,'#140e0b00']])
            gradient.addColorStop(t,c);
        g.fillStyle = gradient; g.fillRect(0,0,128,128);
    });
    const foliage = canvas(256,256,g => {
        const r = random('bough');
        for (let i=0;i<42;i++) {
            const t=r()*Math.PI*2, d=r()**.58*94;
            const x=128+Math.cos(t)*d, y=128+Math.sin(t)*d;
            g.strokeStyle='#3b311a';g.lineWidth=2;
            g.beginPath();g.moveTo(128,128);g.lineTo(x,y);g.stroke();
            for(let j=0;j<46;j++){
                const a=r()*6.28, b=r()**.6*28, l=32+r()*38-y/10;
                g.fillStyle='hsl('+(75+r()*28)+' 38% '+l+'%)';
                g.beginPath();g.ellipse(x+Math.cos(a)*b,y+Math.sin(a)*b,3+r()*2,6+r()*6,a,0,6.29);g.fill();
            }
        }
    });
    foliage.colorSpace=T.SRGBColorSpace;
    const leaves = new T.MeshStandardMaterial({ map:foliage, color:'#97ab6a', alphaTest:.43,
        alphaToCoverage:true, side:T.DoubleSide, roughness:1 });
    return {
        wall: new T.MeshStandardMaterial({map:stucco,roughness:.93,side:T.DoubleSide}),
        trim:block(material('#adaea9',.55,.22)), footing:block(material('#8e8981')),
        reveal:block(material('#384144',.52,.33)), glass:block(material('#354453',.17,.64)),
        shade:{geometry:new T.PlaneGeometry().rotateX(-Math.PI/2),
            material:new T.MeshBasicMaterial({map:shade,transparent:true,depthWrite:false,
                polygonOffset:true,polygonOffsetFactor:-6,polygonOffsetUnits:-32})},
        bark:{geometry:new T.CylinderGeometry(.055,.19,1,7),material:material('#584430')},
        leaves:{geometry:new T.PlaneGeometry(),material:leaves},
    };
}

// Batch sills, recessed glass, flashings and foundation courses by material.
export class Detail {
    constructor() { this.parts = new Map(); }

    put(name, transform) {
        if(!this.parts.has(name)) this.parts.set(name, []);
        this.parts.get(name).push(transform);
    }

    wall(a, b, low, high, outward, canopy, r) {
        const length=a.distanceTo(b);
        if(length<.35 || length>170 || a.length()>105 || this.parts.get('glass')?.length>1200)return;
        const x=(b.x-a.x)/length, z=(b.y-a.y)/length;
        const at = (name, t, y, w, h, d, offset) =>
            this.put(name, box(a.x+x*t-z*offset*outward,y,a.y+z*t+x*offset*outward,w,h,d,-Math.atan2(z,x)));
        at('trim',length/2,high,length+.06,.16,.26,0);
        if(canopy)return;
        at('footing',length/2,low+.16,length,.32,.09,0);
        if(high-low<4 || length<3.5)return;
        const floors=Math.min(10, Math.max(1,Math.round((high-low)/3.5)));
        const n=Math.min(28,Math.floor(length/3.3)), step=length/n;
        for(let j=0;j<floors;j++) for(let i=0;i<n;i++){
            const t=(i+.5)*step, y=low+1.68+(high-low)*j/floors;
            if(y+1>high || (j===0 && r()<.15)) continue;
            const w=Math.min(2.3,step*.61);
            at('reveal',t,y,w,1.57,.10,.042);
            at('glass',t,y,w-.16,1.4,.02,.096);
            at('trim',t,y,.052,1.47,.045,.12);
            at('trim',t,y-.8,w+.14,.078,.23,.085);
            at('trim',t,y+.79,w+.1,.058,.2,.07);
        }
    }

    tree(p, h, r) {
        const radius=h*(.22+r()*.12);
        this.put('bark',box(p.x,h*.37,p.y,h/10,h*.74,h/10));
        this.put('shade',box(p.x,.007,p.y,radius*3,1,radius*3));
        // Low understory breaks up the line of bare trunks.
        for (let i=0; i<6; i++) {
            const a=i*2.4, w=2+r()*2;
            this.put('leaves',box(p.x+Math.cos(a),w*.27,p.y+Math.sin(a),w,w,1,a));
        }
        for(let i=0;i<26;i++){
            const a=i*2.4, v=2*r()-1, d=radius*Math.sqrt(1-v*v)*(.5+.5*r());
            const width=radius*(.78+r()*.56);
            const m=box(p.x+Math.cos(a)*d,h*.68+v*radius,p.y+Math.sin(a)*d,width,width,1,a);
            m.multiply(new T.Matrix4().makeRotationX((r()-.5)*2.3));
            this.put('leaves',m);
        }
    }

    edge(a, b, fence) {
        const length = a.distanceTo(b);
        if (length < .1 || length > 200) return;
        const angle = -Math.atan2(b.y-a.y, b.x-a.x);
        const n = Math.ceil(length/2.5);
        const part = (name, t, y, w, h, d) => {
            const p = a.clone().lerp(b,t);
            this.put(name, box(p.x,y,p.y,w,h,d,angle));
        };
        for (let i=0; i<n; i++)
            part('footing',(i+.5)/n,.1,length/n-.008,.2,.24);
        if (!fence) return;
        for (let i=0; i<=n; i++) part('reveal',i/n,1,.065,2,.065);
        for (let i=1; i<=19; i++) part('reveal',.5,.2+i*.09,length,.009,.009);
        for (let i=0; i<n*20; i++) part('reveal',i/(n*20),1.06,.009,1.72,.009);
    }

    post(p, slab) {
        const turn=-p.turn*Math.PI/180;
        this.put('shade',box(p.at.x,.009,p.at.y,slab?1.45:2.1,1,slab?1.95:1.35,turn));
        this.put('footing',box(p.at.x,.013,p.at.y,slab ? .49 : 1,.026,slab ? .86 : .48,turn));
    }

    finish(stage) {
        for (const [name, matrices] of this.parts) stage.instances([stage.finishes[name]],matrices);
    }
}
