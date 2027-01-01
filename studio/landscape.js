// Metres, +Y up, -Z north. Detail is illustrative and never changes the survey.
import * as T from 'three';

const up = new T.Vector3(0, 1, 0);
const box = (x, y, z, width, height, depth, turn = 0) => new T.Matrix4().compose(
    new T.Vector3(x, y, z), new T.Quaternion().setFromAxisAngle(up, turn), new T.Vector3(width, height, depth));

// Rounded ends on a precast hoop pad. The instance supplies its measured extents.
export function roundedFooting() {
    const outline = new T.Shape();
    outline.absarc(.25,0,.25,-Math.PI/2,Math.PI/2);
    outline.absarc(-.25,0,.25,Math.PI/2,1.5*Math.PI);
    outline.closePath();
    return new T.ExtrudeGeometry(outline,{depth:1,bevelEnabled:false,curveSegments:6})
        .translate(0,0,-.5).scale(1,2,1).rotateX(-Math.PI/2);
}

export function finishes(canvas, random, leaf, mask) {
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
    // Make a branch atlas once from individual scanned leaves. Keep the fine
    // silhouettes in the colour pass and in the directional shadow map.
    const atlas = canvas(1024,1024,g => {
        g.drawImage(leaf,0,0);
        const pixels = g.getImageData(0,0,1024,1024);
        g.drawImage(mask,0,0);
        const alpha = g.getImageData(0,0,1024,1024);
        for (let i=0;i<pixels.data.length;i+=4) pixels.data[i+3] = alpha.data[i];
        g.putImageData(pixels,0,0);
    });
    const foliage = canvas(1024,1024,g => {
        const r = random('bough');
        for (let i=0;i<66;i++) {
            const a = i*2.4, length = 95+340*Math.sqrt(r());
            const x = 512+Math.cos(a)*length, y = 512+Math.sin(a)*length;
            g.strokeStyle='#433425';
            g.lineWidth=2.2;
            g.beginPath();g.moveTo(512,512);g.lineTo(x,y);g.stroke();
            for (let j=0;j<28;j++) {
                const t = r()*Math.PI*2, d = Math.sqrt(r())*78, size = 17+30*r();
                g.save();
                g.translate(x+Math.cos(t)*d,y+Math.sin(t)*d);
                g.rotate(t+1.57);
                g.drawImage(atlas.image,312,120,215,245,-size*.43,-size,size*.86,size);
                g.restore();
            }
        }
        g.globalCompositeOperation='source-atop';
        const shadow = g.createLinearGradient(0,0,0,1024);
        shadow.addColorStop(0,'#24442711');
        shadow.addColorStop(1,'#0b2014bb');
        g.fillStyle=shadow;g.fillRect(0,0,1024,1024);
    });
    atlas.dispose();
    foliage.colorSpace=T.SRGBColorSpace;
    const leaves = new T.MeshStandardMaterial({map:foliage,color:'#a2b584',alphaTest:.46,
        alphaToCoverage:true,side:T.DoubleSide,roughness:.9});
    const panel = (map, scale) => new T.MeshStandardMaterial({
        map, vertexColors:true, bumpMap:map, bumpScale:scale, roughness:.84, side:T.DoubleSide,
    });
    const roofing = canvas(512,512,(g,w,h) => {
        const r=random('roofing');
        g.fillStyle='#e8e8e6'; g.fillRect(0,0,w,h);
        for (let i=0;i<52000;i++) {
            g.fillStyle = r()<.5 ? '#56483a38' : '#ffffff88';
            g.fillRect(w*r(),h*r(),2,2);
        }
        for (let x=0;x<w;x+=128) {
            g.fillStyle='#24262c77'; g.fillRect(x,0,2,h);
            g.fillStyle='#fff9'; g.fillRect(x+2,0,2,h);
        }
    });
    roofing.colorSpace = T.SRGBColorSpace;
    roofing.repeat.set(.25,.25);
    // Recess shadows, a roller blind and reflections from the HDR environment.
    const panes = canvas(256,256,(g,w,h) => {
        const glass = g.createLinearGradient(0,0,0,h);
        for (const [t,c] of [[0,'#20292d'],[.16,'#7896aa'],[.6,'#476273'],[.68,'#3c5361'],[1,'#1b262e']])
            glass.addColorStop(t,c);
        g.fillStyle = glass;
        g.fillRect(0,0,w,h);
        for (let y=10; y<80; y+=5) {
            g.fillStyle='#a0a8a955'; g.fillRect(0,y,w,2);
            g.fillStyle='#131f2433'; g.fillRect(0,y+2,w,1);
        }
        for (const x of [0,244]) {
            g.fillStyle='#131a2188'; g.fillRect(x,0,12,h);
        }
    });
    panes.colorSpace = T.SRGBColorSpace;
    const glass = new T.MeshStandardMaterial({map:panes,roughness:.12,metalness:.62,envMapIntensity:2.2});
    const wallShade = canvas(64,64,g => {
        const gradient = g.createLinearGradient(0,0,0,64);
        gradient.addColorStop(0,'#180e0300');
        gradient.addColorStop(.5,'#180e0399');
        gradient.addColorStop(1,'#180e0300');
        g.fillStyle=gradient;
        g.fillRect(0,0,64,64);
    });
    const lamp = material('#fff5df');
    lamp.emissive.set('#ffd393');
    return {
        wall:panel(stucco,.016), roof:panel(roofing,.025),
        lamp:block(lamp), shadowGlass:block(material('#182433',.23,.42)),
        metal:block(material('#81878a',.43,.6)), bronze:block(material('#876247',.48,.48)),
        ledge:block(material('#d5d0c6',.85)),
        rubber:block(material('#28282a',.94)), reflector:block(material('#ecb225',.62)),
        trim:block(material('#adaea9',.55,.22)), footing:block(material('#8e8981')),
        roundedFooting:{geometry:roundedFooting(),material:material('#9e9b91')},
        timber:block(material('#926847')), stained:block(material('#504036')),
        reveal:block(material('#384144',.52,.33)), glass:block(glass),
        skirt:{geometry:new T.PlaneGeometry().rotateX(-Math.PI/2),
            material:new T.MeshBasicMaterial({map:wallShade,transparent:true,depthWrite:false})},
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

    wall(a, b, low, high, outward, canopy, r, kind) {
        const length = a.distanceTo(b);
        if (length < .35 || length > 180 || a.length() > 140 || (this.parts.get('trim')?.length ?? 0) > 5000) return;
        const x = (b.x-a.x)/length, z = (b.y-a.y)/length;
        const at = (name, t, y, w, h, d, offset = 0) =>
            this.put(name, box(a.x+x*t-z*offset*outward,y,a.y+z*t+x*offset*outward,w,h,d,-Math.atan2(z,x)));
        at('trim',length/2,high,length+.06,.16,.26);
        if (canopy) return;
        if (!low) at('skirt',length/2,.012,length,1,1.4);
        at('footing',length/2,low+.16,length,.32,.09);
        if (kind === 'power_cabinet') {
            const doors = Math.ceil(length/1.1);
            for (let i=0;i<doors;i++) {
                const w = length/doors, t = (i+.5)*w;
                at('trim',t,high*.51,w-.03,high*.84,.034,.022);
                at('reveal',t-w*.34,high*.5,.028,.16,.048,.049);
                for (let j=0;j<7;j++) at('reveal',t,high*.74+.03*j,w*.76,.015,.02,.045);
            }
            return;
        }
        if (length < 3.5) return;
        at('metal',.18,(high+low)/2,.095,high-low,.11,.09);
        at('reveal',length/2,high-.23,length,.07,.16);
        const lobby = ['hotel','office','retail','commercial'].includes(kind);
        const service = ['casino','service','industrial','warehouse','garage','garages'].includes(kind) || high-low < 4;
        if (service) {
            // Ventilated cladding and louvres on opaque service walls.
            const bays = Math.ceil(length/2.2);
            for (let i=1; i<bays; i++)
                at('metal',length*i/bays,(high+low)/2,.042,high-low,.085,.04);
            if (length > 5 && high-low > 2.5) {
                const t = length*1.5/bays;
                at('reveal',t,low+1.45,1.3,1.7,.15,.06);
                for (let i=0; i<15; i++) at('metal',t,low+.68+i*.11,1.2,.045,.17,.1);
            }
            return;
        }
        const floors = Math.min(12, Math.max(1,Math.floor((high-low)/3.05)));
        const n = Math.min(36,Math.floor(length/(lobby ? 2.5 : 3.3))), step=length/n;
        for (let j=0; j<floors; j++) {
            const floor = low+(high-low)*j/floors;
            const storefront = !j && lobby;
            if (j) at('ledge',length/2,floor,length,.15,.28);
            for (let i=0; i<n; i++) {
                const t = (i+.5)*step;
                const w = storefront ? step-.04 : Math.min(2.5,step*.68);
                const h = storefront ? 2.73 : 1.65;
                const y = floor+(storefront ? 1.4 : 1.78);
                at('reveal',t,y,w,h,.13,.05);
                at(r()<.35 ? 'shadowGlass' : 'glass',t,y,w-.14,h-.14,.025,.115);
                at('trim',t,y,.047,h,.05,.14);
                at('trim',t,y-h/2,w+.07,.078,.24,.085);
                at('trim',t,y+h/2,w+.07,.058,.21,.07);
                if (storefront || lobby) at('bronze',i*step,floor+1.5,.12,3,.34,.16);
            }
            if (storefront) at('metal',length/2,floor+2.9,length,.14,1.25,.6);
        }
    }

    roof(a,b,height) {
        // Rooflight on a measured line, aligned to the roof instead of world axes.
        const span = a.distanceTo(b);
        if (span < .2 || span > 20) return;
        const p = a.clone().lerp(b,.5), angle = -Math.atan2(b.y-a.y,b.x-a.x);
        this.put('metal',box(p.x,height+.12,p.y,span,.24,1.1,angle));
        this.put('ledge',box(p.x,height+.29,p.y,span-.1,.13,.98,angle));
    }

    light(p) {
        this.put('footing',box(p.x,.25,p.y,.3,.5,.3));
        this.put('metal',box(p.x,3,p.y,.095,6,.095));
        this.put('reveal',box(p.x,6,p.y,.68,.12,.38));
        this.put('lamp',box(p.x,5.93,p.y,.65,.03,.35));
    }

    support(p,h) {
        this.put('metal',box(p.x,h/2,p.y,.19,h,.19));
        this.put('footing',box(p.x,.19,p.y,.36,.38,.36));
    }

    tree(p, h, r, woodland) {
        const radius=h*(.22+r()*.12);
        this.put('bark',box(p.x,h*.37,p.y,h/10,h*.74,h/10));
        this.put('shade',box(p.x,.007,p.y,radius*3,1,radius*3));
        // Low understory breaks up the line of bare trunks.
        for (let i=0; woodland && i<6; i++) {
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
        return radius;
    }

    edge(a, b, fence, kind, height) {
        const length = a.distanceTo(b);
        if (length < .1 || length > 200) return;
        const angle = -Math.atan2(b.y-a.y, b.x-a.x);
        const n = Math.ceil(length/2.5);
        const part = (name, t, y, w, h, d) => {
            const p = a.clone().lerp(b,t);
            this.put(name, box(p.x,y,p.y,w,h,d,angle));
        };
        if (kind === 'timberRail' || kind === 'timberScreen') {
            const screen = kind === 'timberScreen', h = screen ? 1.92 : .9;
            const finish = screen ? 'stained' : 'timber';
            for (let i=0; i<=n; i++) part(finish,i/n,h/2,.12,h,.12);
            if (screen) {
                for (let i=0; i<13; i++) part(finish,.5,.107+i*.144,length,.139,.04);
            } else {
                for (const y of [.36,.765]) part(finish,.5,y,length,.125,.066);
            }
            return;
        }
        if (kind === 'hedge') {
            const count = Math.ceil(length/.55);
            for (let i=0; i<count; i++) part('leaves', (i+.5)/count,.55,1.5,1.8,1);
            return;
        }
        if (kind === 'wall') {
            const h = height ?? 1.095;
            part('footing',.5,(h-.055)/2,length,h-.055,.26);
            part('trim',.5,h-.0275,length,.055,.32);
            return;
        }
        const kerb = height ?? .2;
        for (let i=0; i<n; i++)
            part('footing',(i+.5)/n,kerb/2,length/n-.008,kerb,.24);
        if (!fence) return;
        for (let i=0; i<=n; i++) part('reveal',i/n,1,.065,2,.065);
        for (let i=1; i<=19; i++) part('reveal',.5,.2+i*.09,length,.009,.009);
        for (let i=0; i<n*20; i++) part('reveal',i/(n*20),1.06,.009,1.72,.009);
    }

    plinth(a,b) {
        const mid = a.clone().lerp(b,.5);
        this.put('ledge',box(mid.x,.016,mid.y,a.distanceTo(b)+.92,.032,.65,-Math.atan2(b.y-a.y,b.x-a.x)));
    }

    wheelStop(a,b,yellow) {
        const length = a.distanceTo(b);
        const angle = -Math.atan2(b.y-a.y,b.x-a.x);
        const mid = a.clone().lerp(b,.5);
        this.put('rubber',box(mid.x,.055,mid.y,length,.11,.16,angle));
        this.put('rubber',box(mid.x,.125,mid.y,length-.04,.035,.115,angle));
        for (const u of [.16,.5,.84]) {
            const p = a.clone().lerp(b,u);
            this.put(yellow ? 'reflector' : 'ledge',box(p.x,.082,p.y,length*.13,.066,.163,angle));
        }
    }

    post(p, slab) {
        const turn=-p.turn*Math.PI/180;
        this.put('shade',box(p.at.x,.009,p.at.y,slab?1.45:2.1,1,slab?1.95:1.35,turn));
        const {width,depth,height} = p.footing ?? {width:slab ? .49 : 1, depth:slab ? .86 : .48, height:.026};
        this.put(p.footing?.rounded ? 'roundedFooting' : 'footing',
            box(p.at.x,height/2,p.at.y,width,height,depth,turn));
    }

    finish(stage) {
        for (const [name, matrices] of this.parts) stage.instances([stage.finishes[name]],matrices);
    }
}
