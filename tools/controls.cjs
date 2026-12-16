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
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    const disk = (x,y,r) => {const p = new Path2D(); p.arc(x,y,r,0,Math.PI*2); return p;};
    const box = (x,y,w,h,r=0) => {const p = new Path2D(); p.roundRect(x,y,w,h,r); return p;};
    function paint(path, fill, border, lw=1) {
        const p = typeof path === 'string' ? new Path2D(path) : path;
        if (fill) {ctx.fillStyle = fill; ctx.fill(p);}
        if (border) {ctx.lineWidth = lw; ctx.strokeStyle = border; ctx.stroke(p);}
    }
    function gradient(g, colors) {
        colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v));
        return g;
    }
    const vertical = (y,h,...colors) => gradient(ctx.createLinearGradient(0,y,0,y+h),colors);
    function word(s,x,y,size,color,weight=700,face='Segoe UI',align='center',max=1800) {
        ctx.fillStyle = color;
        ctx.font = weight+' '+size+'px "'+face+'"';
        ctx.textAlign = align;
        ctx.textBaseline = 'alphabetic';
        const m = ctx.measureText(s);
        ctx.fillText(s,x,y+(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2,max);
    }
    function locate(x,y,w,h,fn) {
        ctx.save();
        ctx.translate(x,y);
        ctx.scale(w/100,h/100);
        fn();
        ctx.restore();
    }
    const dark = '#090e15', white = '#faffff', ice = '#78daff';
    const shell = () => vertical(-48,96,'#727880','#393d45','#20232a','#0d0f15');
    function face(i) {
        paint(disk(0,0,49),vertical(-49,98,'#a8b1c0','#3d424c','#050609'),dark,2);
        paint(disk(0,-1,44),dual ?
            vertical(-45,90,'#ffffff','#eff2f8','#ccd3df','#abb4c5') :
            vertical(-45,90,'#565b65','#21242c','#070910','#1a1c24'),dark,2);
        paint('M-34 -20 Q-10 -52 28 -28 Q-5 -39 -34 -20Z','#ffffff85');
        if (dual) {
            const glyph = ['M-19 -19L19 19 M19 -19L-19 19', disk(0,-1,23),
                box(-20,-21,40,40,1), 'M0 -26L26 18H-26Z'][i];
            paint(glyph,null,'#252933',7.4);
        } else {
            const colour = ['#9cea39','#ff554b','#42c1ff','#ffd83c'][i];
            word('ABXY'[i],0,1,69,colour,700,'Arial','center',59);
        }
    }
    function shoulder(i) {
        const trigger = i>=6;
        ctx.save();
        if (i%2) ctx.scale(-1,1);
        const shape = trigger ? 'M-48 31 Q-42 -46 -17 -46 H25 Q45 -46 45 -25 V33 Q45 47 31 47 H-31 Q-49 47 -48 31 Z' :
            'M-48 13 Q-48 -32 -26 -44 Q-17 -49 38 -44 Q48 -43 48 -28 V32 Q48 46 37 46 H-34 Q-48 46 -48 31 Z';
        paint(shape,shell(),dark,3.8);
        paint('M-38 -18 Q-33 -40 -16 -40 L38 -38',null,'#ffffff8a',3);
        ctx.restore();
        word((dual ? ['L1','R1','L2','R2'] : ['LB','RB','LT','RT'])[i-4],0,2,
            trigger ? 51 : 63,white,700,'Arial','center',trigger ? 77 : 67);
    }
    function direction(i) {
        if (!dual) {
            paint('M-19 -48H19L47 -20V20L19 48H-19L-47 20V-20Z',shell(),dark,3);
            paint('M-18 -45L0 0L-45 -19 M45 -19L0 0L18 -45 M45 19L0 0L18 45 M-45 19L0 0L-18 45',
                '#30343e','#191c24',1);
        }
        ctx.save();
        ctx.rotate([2,1,-1,0][i-8]*Math.PI/2);
        for (let k=0;k<4;k++) {
            const cap = 'M-16 -42 Q-16 -48 -10 -48H10 Q16 -48 16 -42V-22L0 -7L-16 -22Z';
            paint(cap,k===0 ? vertical(-48,41,'#c8f6ff','#39c7ff','#0083e0') : shell(),dark,2.4);
            paint('M-9 -29L0 -39L9 -29Z',k===0 ? '#032840':'#b8bfca');
            ctx.rotate(Math.PI/2);
        }
        ctx.restore();
    }
    function system(start) {
        paint(box(-48,-42,96,84,38),shell(),dark,3.6);
        paint('M-32 -28 Q-14 -42 29 -30',null,'#ffffff6b',2.4);
        if (start) paint('M-23 -17H23 M-23 0H23 M-23 17H23',null,white,6);
        else if (dual) paint('M-17 8L-26 -10 M0 3V-19 M17 8L26 -10',null,white,6);
        else {
            paint(box(-24,-18,33,23,1),null,white,5);
            paint(box(-7,-5,33,23,1),'#222732',white,5);
        }
    }
    function glyph(i,x,y,w,h) {
        const cx=x+w/2, cy=y+h/2;
        const d=Math.min(w,h)*.965;
        if (i<4) locate(cx,cy,d,d,()=>face(i));
        else if (i<8) locate(cx,cy,w*.97,Math.min(h*.9,w*(i<6?.61:1.04)),()=>shoulder(i));
        else if (i<12) locate(cx,cy,d,d,()=>direction(i));
        else if (i<14) locate(cx,cy,Math.min(w*.98,h*1.35),h*.91,()=>system(i===13));
    }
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
        const stick=(side)=>{
            paint(disk(0,0,48),shell(),dark,3);
            paint(disk(0,0,39),'#161c23','#9eabb0',2.4);
            paint(disk(0,0,32),'#252c36','#3e4754',2);
            word(side,0,0,49,white);
        };
        if (i<2) locate(left+39,y,79,79,()=>stick(i?'R':'L'));
        if (i===2) glyph(13,left,y-34,80,68);
        if (i===3) {
            // Épaules puis gâchettes, sans chevauchement ni répétition en texte.
            for(let j=0;j<4;j++) {
                const cx=left+39+(j%2?36:-36), cy=y+(j<2?-24:24);
                locate(cx,cy,64,40,()=>shoulder(4+j));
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
