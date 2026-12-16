// Rendu indépendant de la résolution dans un Canvas hors écran.
const fs = require('node:fs');
const { chromium } = require(process.env.PW_CORE || require.resolve('playwright-core',{paths:['build',__dirname]}));
const out = 'extracted/ui/controls/';
const layout = JSON.parse(fs.readFileSync(out + 'slots.json', 'utf8'));

const languages = require('./guides.json');
async function render({spec, dual, art, text}) {
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    const atlas = !!spec;
    const W = atlas ? spec.width : 1920, H = atlas ? spec.height : 1080;
    canvas.width = atlas ? W*4 : 4096;
    canvas.height = atlas ? H*4 : 4096;
    ctx.scale(canvas.width/W, canvas.height/H);
    const box = (x,y,w,h,r=0) => {const p = new Path2D(); p.roundRect(x,y,w,h,r); return p;};
    function paint(path, fill, border, lw=1) {
        const p = typeof path === 'string' ? new Path2D(path) : path;
        if (fill) {ctx.fillStyle = fill; ctx.fill(p);}
        if (border) {ctx.lineWidth = lw; ctx.strokeStyle = border; ctx.stroke(p);}
    }
    function word(s,x,y,size,color,weight=700,face='Segoe UI',align='center',max=1800) {
        ctx.fillStyle = color;
        ctx.font = weight+' '+size+'px "'+face+'"';
        ctx.textAlign = align;
        ctx.textBaseline = 'alphabetic';
        const m = ctx.measureText(s);
        ctx.fillText(s,x,y+(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2,max);
    }
    const dark = '#11141a', white = '#faffff';
    // Pictogrammes Kenney Input Prompts (CC0) : les lettres et symboles sont évidés dans le SVG.
    // On remplit ces trous en sombre et on ajoute un liseré, pour rester lisible sur tout décor.
    const names = dual ?
        ['playstation_button_color_cross','playstation_button_color_circle','playstation_button_color_square',
         'playstation_button_color_triangle','playstation_trigger_l1','playstation_trigger_r1',
         'playstation_trigger_l2','playstation_trigger_r2','playstation_dpad_down','playstation_dpad_right',
         'playstation_dpad_left','playstation_dpad_up','playstation5_button_create','playstation5_button_options'] :
        ['xbox_button_color_a','xbox_button_color_b','xbox_button_color_x','xbox_button_color_y',
         'xbox_lb','xbox_rb','xbox_lt','xbox_rt','xbox_dpad_down','xbox_dpad_right',
         'xbox_dpad_left','xbox_dpad_up','xbox_button_view','xbox_button_menu'];
    const sticks = dual ? ['playstation_stick_l','playstation_stick_r'] : ['xbox_stick_l','xbox_stick_r'];
    const prepared = {};
    function prepare(name) {
        if (prepared[name]) return prepared[name];
        const im = window.icons[name];
        if (!im) throw Error('Pictogramme manquant : '+name);
        const S = 512, edge = Math.round(S*.035), T = S+2*edge;
        const t = document.createElement('canvas');
        t.width = t.height = S;
        const c = t.getContext('2d', {willReadFrequently:true});
        c.drawImage(im,0,0,S,S);
        const d = c.getImageData(0,0,S,S), a = d.data;
        // Pixels transparents reliés au bord : l'extérieur. Les autres sont des trous à boucher.
        const outside = new Uint8Array(S*S), stack = [];
        for (let i=0;i<S;i++) stack.push(i,(S-1)*S+i,i*S,i*S+S-1);
        while (stack.length) {
            const p = stack.pop();
            if (outside[p] || a[p*4+3] >= 128) continue;
            outside[p] = 1;
            const px = p%S;
            if (px>0) stack.push(p-1);
            if (px<S-1) stack.push(p+1);
            if (p>=S) stack.push(p-S);
            if (p<S*S-S) stack.push(p+S);
        }
        const base = [0x11,0x14,0x1a];
        let x0=S, y0=S, x1=-1, y1=-1;
        for (let p=0;p<S*S;p++) {
            if (outside[p]) continue;
            const k = a[p*4+3]/255;
            for (let j=0;j<3;j++) a[p*4+j] = a[p*4+j]*k + base[j]*(1-k);
            a[p*4+3] = 255;
            const px = p%S, py = (p/S)|0;
            if (px<x0) x0=px; if (px>x1) x1=px; if (py<y0) y0=py; if (py>y1) y1=py;
        }
        if (x1<0) throw Error('Pictogramme vide : '+name);
        c.putImageData(d,0,0);
        const sil = document.createElement('canvas');
        sil.width = sil.height = S;
        const sc = sil.getContext('2d');
        sc.drawImage(t,0,0);
        sc.globalCompositeOperation = 'source-in';
        sc.fillStyle = dark;
        sc.fillRect(0,0,S,S);
        const o = document.createElement('canvas');
        o.width = o.height = T;
        const oc = o.getContext('2d');
        for (let k=0;k<24;k++) {
            const r = k*Math.PI/12;
            oc.drawImage(sil,edge+Math.cos(r)*edge,edge+Math.sin(r)*edge);
        }
        oc.drawImage(t,edge,edge);
        return prepared[name] = {image:o, x:x0, y:y0, w:x1-x0+1+2*edge, h:y1-y0+1+2*edge};
    }
    // Pictogramme centré dans la boîte, proportions conservées.
    function icon(name,x,y,w,h,fill=.96) {
        const p = prepare(name);
        const k = Math.min(w*fill/p.w, h*fill/p.h);
        const dw = p.w*k, dh = p.h*k;
        ctx.imageSmoothingQuality = 'high';
        ctx.drawImage(p.image,p.x,p.y,p.w,p.h,x+(w-dw)/2,y+(h-dh)/2,dw,dh);
    }
    const glyph = (i,x,y,w,h) => icon(names[i],x,y,w,h);
    if (atlas) {
        spec.cells.forEach(([x,y,w,h],j)=>{
            ctx.save();
            ctx.clip(box(x,y,w,h));
            if (j<14) glyph(j,x,y,w,h);
            // Cases techniques des planches PC et PS3.
            else if (j===14 && spec.width===256)
                paint(box(x,y+(w===20?15:11),w,w===20?12:19),white);
            else if (j===15) word('PlayStation',x+w/2,y+h/2,19.5,white,600,'Segoe UI','center',w-1);
            ctx.restore();
        });
        if (spec.width===512) paint(box(218,173,40,24),'#000');
        return canvas.toDataURL();
    }

    const image = new Image();
    image.src = art;
    await image.decode();
    // Calage sur le fond du DDS des commandes (788 points concordants).
    // Le jeu étire la texture carrée sur toute la largeur de l'écran.
    const bg = window.quay, scale = bg.naturalWidth/1920;
    ctx.imageSmoothingQuality='high';
    ctx.drawImage(bg,59*scale,353.4*scale,966*scale,557.4*scale,0,0,W,H);
    paint(box(0,0,W,H),'rgba(0,0,0,0.62)');
    const green='#a1f46c';
    function caption(s,x,y,size,color=green,align='center',max=1700) {
        ctx.save();
        ctx.font='bold '+size+'px Arial';
        if (!s || ctx.measureText(s).width > max * 1.36)
            throw Error('Libellé à raccourcir : '+s);
        ctx.textAlign=align;
        ctx.textBaseline='middle';
        ctx.lineWidth=Math.max(5,size*.175);
        ctx.strokeStyle='#090907';
        ctx.shadowColor='#000d';
        ctx.shadowBlur=10;
        ctx.shadowOffsetY=5;
        ctx.strokeText(s,x,y,max);
        ctx.shadowColor='transparent';
        ctx.fillStyle=color;
        ctx.fillText(s,x,y,max);
        ctx.restore();
    }
    ctx.save();
    ctx.shadowColor='#050403d9'; ctx.shadowBlur=35; ctx.shadowOffsetY=19;
    ctx.drawImage(image,554,282,812,541.33);
    ctx.restore();

    const left=98, right=1404;
    text.left[2]=[text.left[2],dual?'Options':'Menu'];
    for (let i=0;i<4;i++) {
        const y=432+106*i;
        if (i<2) icon(sticks[i],left,y-40,79,79);
        if (i===2) glyph(13,left,y-34,80,68);
        if (i===3) {
            // Épaules puis gâchettes, sans chevauchement ni répétition en texte.
            for(let j=0;j<4;j++) {
                const cx=left+39+(j%2?36:-36), cy=y+(j<2?-24:24);
                glyph(4+j,cx-32,cy-22,64,44);
            }
        }
        glyph(i,right,y-39,78,78);
        for (const [x,rows] of [[left+126,text.left],[right+100,text.right]]) {
            const [label,sub]=rows[i];
            caption(label,x,y-17,37,green,'left',308);
            caption(sub,x,y+22,27,'#fffbed','left',308);
        }
    }
    const [interact,key] = dual ? text.symbols : ['B','Y'];
    caption(text.tips[0].replace('{B}',interact),960,890,35);
    caption(text.tips[1].replace('{Y}',key),960,940,35);
    return canvas.toDataURL();
}

(async()=>{
    const browser = await chromium.launch({channel:process.env.CHROME_CHANNEL||'chrome',headless:true});
    try {
        const page=await browser.newPage();
        const hd='build/controls-background-x4.png', original='build/controls-background.jpg';
        const file=fs.existsSync(hd)?hd:original;
        if(!fs.existsSync(file)) throw Error('Exécuter tools/setup_controls.ps1 pour récupérer le fond.');
        await page.evaluate(async src=>{
            window.quay=new Image();
            window.quay.src=src;
            await window.quay.decode();
            if(window.quay.width/window.quay.height!==16/9) throw Error('Format du fond incorrect');
        },'data:image/'+(file===hd?'png':'jpeg')+';base64,'+fs.readFileSync(file,'base64'));
        const icons={};
        const kenney='build/kenney-input-prompts/';
        if(!fs.existsSync(kenney+'License.txt')) throw Error('Exécuter tools/setup_controls.ps1 pour récupérer les pictogrammes.');
        for(const file of fs.readdirSync(kenney)) if(file.endsWith('.svg'))
            icons[file.slice(0,-4)]='data:image/svg+xml;base64,'+fs.readFileSync(kenney+file,'base64');
        await page.evaluate(async icons=>{
            window.icons={};
            for(const [name,src] of Object.entries(icons)) {
                const image=new Image(512,512);
                image.src=src;
                await image.decode();
                window.icons[name]=image;
            }
        },icons);
        async function save(name,params) {
            const data=await page.evaluate(render,params);
            fs.writeFileSync(out+name+'.png',Buffer.from(data.split(',')[1],'base64'));
        }
        for (const dual of [false,true]) {
            const prefix = dual?'dual':'xbox';
            for(const key of ['360','onlive','ps3']) {
                if (key==='ps3' && !dual) continue;
                await save(prefix+'-'+key,{dual,spec:layout[key]});
            }
            const art='data:image/png;base64,'+fs.readFileSync('assets/controls/'+prefix+'.png','base64');
            for (const [code,text] of Object.entries(languages)) {
                await save(prefix+'-'+code,{dual,art,text});
            }
        }
    } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
