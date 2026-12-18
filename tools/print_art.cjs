// Author flat RGBA prints in the model's normalized local frame. No lighting in the ink.
const fs = require('node:fs')
const path = require('node:path')
const root = path.resolve(__dirname, '..')
const { createCanvas, loadImage, Path2D } = require(require.resolve('@napi-rs/canvas', {
    paths: [path.join(root, 'build/atelier-objets')]
}))
const out = path.join(root, 'captures/atelier-objets')
const gold='#e8b650', pale='#ffe39a', bronze='#996126', dark='#38251e', ink='#20212b',
    teal='#14545a', bone='#f9ebce', blue='#1e4673', red='#932f26', iron='#495063'
let ctx, atlas, ratio
function box(x,y,w,h,c) {
    ctx.fillStyle=c
    ctx.fillRect(x,y,w,h)
}
function bar(y,h,c) { box(0,y,1000,h,c) }
function pathInk(d,c,w=0) {
    const p=new Path2D(d)
    if(w) {ctx.strokeStyle=c;ctx.lineWidth=w;ctx.stroke(p)}
    else {ctx.fillStyle=c;ctx.fill(p)}
}
function line(x,y,b,t,c,w) {pathInk(`M${x} ${y}L${b} ${t}`,c,w)}
function disc(x,y,r,c,width=0) {
    ctx.beginPath()
    ctx.ellipse(x,y,r,r*ratio,0,0,Math.PI*2)
    if(width){ctx.strokeStyle=c;ctx.lineWidth=width;ctx.stroke()}
    else {ctx.fillStyle=c;ctx.fill()}
}
function local(x,y,r,action) {
    ctx.save()
    ctx.translate(x,y)
    ctx.scale(r/100,r*ratio/100)
    const old=ratio
    ratio=1
    action()
    ratio=old
    ctx.restore()
}
// The four materials occupy equal quadrants. Keep the cut between them outside the sample.
function grain(q,opacity=1,x=0,y=0,w=1000,h=1000,vertical=false) {
    const d=atlas.width/2
    ctx.save()
    ctx.globalAlpha=opacity
    ctx.translate(x,y)
    if(vertical){ctx.translate(w,0);ctx.rotate(Math.PI/2);[w,h]=[h,w]}
    ctx.drawImage(atlas,q%2*d+6,Math.floor(q/2)*d+6,d-12,d-12,0,0,w,h)
    ctx.restore()
}
function base(c,q=1,a=.25,v=false) {bar(0,1000,c);grain(q,a,0,0,1000,1000,v)}
function rim(y,h,c=gold) {
    bar(y,h,dark); bar(y+h*.09,h*.79,c); bar(y+h*.14,h*.12,pale);bar(y+h*.71,h*.12,bronze)
}
function seam(y,c=bone) {
    for(let i=0;i<1000;i+=32)line(i,y,i+15,y,c,4)
}
function frieze(y,h,step,c,fill) {
    for(let i=500-12*step;i<1000;i+=step){
        pathInk(`M${i-step/2} ${y} l${step/2} ${-h} l${step/2} ${h} l${-step/2} ${h} Z`,c,5)
        disc(i,y,step*.095,fill)
    }
}
function compass(x,y,r,c=gold,shade=dark) {
    local(x,y,r,()=>{
        disc(0,0,96,c,2);disc(0,0,76,c,1.8)
        for(let i=0;i<32;i++){
            line(0,80,0,i%4?85:93,c,2)
            ctx.rotate(Math.PI/16)
        }
        for(const z of [62,89]){
            for(let i=0;i<4;i++){
                pathInk(`M0 0 L-14 -14 L0 -${z} L14 -14Z`,c)
                pathInk(`M0 0 L0 -${z} L12 -14Z`,shade)
                ctx.rotate(Math.PI/2)
            }
            ctx.rotate(Math.PI/4)
        }
        disc(0,0,10,c);disc(0,0,5,shade)
    })
}
function anchor(x,y,r,c) {
    local(x,y,r,()=>{
        disc(0,-68,14,c,8);line(0,-53,0,69,c,13);line(-44,-36,44,-36,c,11)
        pathInk('M-65 12 Q0 125 65 12',c,12)
        pathInk('M-73 -3L-78 34L-40 16ZM73 -3L78 34L40 16ZM-14 66L0 82L14 66Z',c)
    })
}
function blossom(x,y,r,c) {
    local(x,y,r,()=>{
        for(let i=0;i<8;i++){
            pathInk('M0 -12Q-44 -62 0 -95Q44 -62 0 -12',c)
            line(0,-20,0,-58,bone,3)
            ctx.rotate(Math.PI/4)
        }
        disc(0,0,21,c);disc(0,0,12,bone);disc(0,0,6,c)
    })
}
function plates() {
    switch (this.name) {
    case 'seagull': {
        // Idle profile above, paired Fly wing islands below.
        const pearl='#b1c2cd91', silver='#879babac', grey='#495f72cc', white='#f9fbfdcf'
        ratio=1
        pathInk('M0 50H137L145 84L137 118H0Z','#f3ba4c88')
        pathInk('M24 82Q83 85 138 88Q91 93 24 82Z','#b5682abb')
        pathInk('M32 79Q42 95 56 93L52 100H31Z','#df7031bb')
        disc(202,83,15,'#cb963c')
        disc(202,83,12,'#1c2633')
        disc(198,79,3.8,'#fff')
        pathInk('M411 179Q525 222 644 174L949 184V252Q823 216 692 240Q511 279 411 179Z',pearl)
        for(let i=0;i<4;i++) {
            const x=526+i*69
            pathInk(`M${x} 208q41 25 103 20q-58 15 -103 -20Z`,silver)
        }
        // Keep the leading edge and the roots white. Taper the markings into the primaries.
        pathInk('M172 707Q304 814 404 767Q533 825 659 763Q766 801 818 735L899 814V945H497Q265 899 172 707Z',pearl)
        for(let i=0;i<7;i++) {
            const x=210+i*81, y=764+i*4
            pathInk(`M${x} ${y}q51 108 148 174q-89 -38 -148 -174Z`,i>4?grey:silver)
            pathInk(`M${x-32} ${y-30}q25 36 67 44q-39 2 -67 -44Z`,pearl)
            pathInk(`M${x-13} ${y+44}q35 73 97 117q-51 -24 -97 -117Z`,white)
        }
        pathInk('M764 718Q837 788 850 879Q847 827 785 797L886 946H920V716Z',grey)
        disc(840,898,16,white)
        break
    }
    case 'hipflask':
        base('#48251c',2,.52)
        disc(500,567,404,dark);disc(500,567,393,'#8e4226')
        grain(2,.38);disc(500,567,370,bronze,9)
        for(let i=0;i<60;i++){
            const t=i*Math.PI/30
            const pt=a=>[500+348*Math.cos(a),567+348*ratio*Math.sin(a)]
            line(...pt(t),...pt(t+.052),bone,5)
        }
        disc(500,567,267,dark);disc(500,567,253,teal)
        compass(500,567,233,pale,bronze)
        rim(0,142);bar(56,30,dark);bar(64,12,gold)
        break
    case 'goldcup':
        base('#c37d1b',1,.65)
        bar(76,286,teal);grain(1,.1)
        for(const y of [26,67,349,402,471,754,857,958])rim(y,22)
        frieze(218,102,140,gold,pale)
        frieze(218,54,140,pale,red)
        for(let i=15;i<1000;i+=62)disc(i,913,13,bronze)
        break
    case 'gobletwood':
        base('#4e291c',0,.48,true)
        for(let i=20;i<1000;i+=121)box(i,0,6,412,'#422614')
        rim(36,25);rim(344,37);rim(445,22);rim(775,32);rim(921,35)
        disc(500,202,165,dark);disc(500,202,150,gold,8);anchor(500,202,123,pale)
        break
    case 'woodenglass':
        base('#532b1e',0,.6)
        for(const y of [40,390,490,772,924])rim(y,23,bronze)
        bar(125,185,red);frieze(217,70,164,bone,gold);seam(138);seam(296)
        break
    case 'telescope':
        base('#92602b',1,.77)
        bar(168,312,'#889397');grain(1,.18,0,168,1000,312)
        for(let i=0;i<22;i++)box(386,207+11*i,i%5?50:108,2,ink)
        bar(480,328,'#372421');grain(2,.4,0,480,1000,328)
        seam(537);seam(753);compass(540,645,211)
        for(const y of [30,110,153,463,783,928])rim(y,32)
        break
    case 'smallbarrel':
    case 'rumbarrel': {
        const rum=this.name==='rumbarrel'
        base(rum?'#42271b':'#96512b',0,rum?.49:.61,true)
        for(const x of [51,140,270,423,584,738,865,950]){
            box(x,0,8,1000,dark);box(x+9,0,3,1000,'#e1a16c')
        }
        for(const [y,h] of (rum?[[19,144],[460,83],[824,88]]:[[105,95],[404,98],[811,94]])){
            bar(y,h,ink);bar(y+6,h-13,rum?'#493324':iron);grain(1,.12,0,y,1000,h)
            bar(y+8,4,rum?gold:'#82959a')
            for(let i=78;i<1000;i+=139){disc(i,y+h*.52,13,ink);disc(i-2,y+h*.5,9,rum?gold:'#a9aba3')}
        }
        if(rum){disc(500,310,159,dark);disc(500,310,142,bone,6);anchor(500,310,115,bone)}
        else {bar(601,74,'#973e26');bar(603,5,bone);bar(666,5,bone)}
        break
    }
    case 'rowingboat_1':
        base('#65381f',0,.58)
        for(let i=0;i<4;i++){
            const y=561+i*120
            const curve=`M0 ${y} Q820 ${y+28} 1030 ${y-402}`
            pathInk(curve,'#492416',10)
            pathInk(curve,'#e39d56',3)
        }
        pathInk('M0 384 Q772 447 988 37 L1024 211 Q825 587 0 527Z',teal)
        for(const [y,w,c] of [[393,10,gold],[525,16,bone],[531,5,bronze]]){
            pathInk(`M0 ${y} Q810 ${y+51} 1010 ${y-370}`,c,w)
        }
        for(let i=38;i<941;i+=55)disc(i,459+45*i/1000-320*(i/1000)**5,3.8,gold)
        break
    case 'teagueguitar':
        base('#704022',0,.68)
        box(478,341,334,330,dark)
        for(let j=0;j<10;j++)box(501+j*30,368,3,275,gold)
        box(108,340,36,320,dark);box(132,364,8,272,bone)
        disc(333,500,118,dark);disc(333,500,109,bone,6);disc(333,500,97,gold,4)
        disc(333,500,84,ink);blossom(333,500,80,bronze)
        box(799,0,201,1000,dark);grain(0,.35,799,0,201,1000)
        for(let i=0;i<4;i++){
            let y=418+i*55,x=842+Math.floor(i/2)*86,t=i%2?666:334
            line(126,y,820,y,bone,3);line(820,y,x,t,bone,3)
            disc(x,t,14,gold);disc(x,t,8,dark)
        }
        break
    case 'crossbow':
        base('#4b2518',0,.55)
        box(442,0,116,815,'#71391b');grain(0,.47,442,0,116,815,true)
        for(let side of [-1,1]){
            let x=500+side*44
            line(x,52,x,693,bone,6)
            for(let j=0;j<4;j++)pathInk(`M500 ${320+j*78}l32 27l-32 26l-32 -26Z`,gold,5)
            for(let i=0;i<6;i++)line(500+side*(358+i*10),474+i*8,500+side*(285+i*10),594+i*8,bone,7)
        }
        bar(794,206,iron);grain(1,.17,0,794,1000,206)
        disc(500,370,48,dark);disc(500,370,32,gold);disc(500,370,16,bronze)
        for(const y of [70,98,684,705])box(425,y,150,12,gold)
        break
    case 'teapot':
    case 'mug':
    case 'smallbowl': {
        const pot=this.name==='teapot', bowl=this.name==='smallbowl'
        base('#f6efdb',1,.045)
        const x=pot?442:bowl?500:307
        for(const y of (pot?[91,188,216,773,914]:bowl?[32,77,313,380,666,890]:[54,102,697,750,912])){
            bar(y,17,blue);bar(y+22,6,bronze)
        }
        if(bowl)frieze(200,88,103,blue,bronze)
        else{
            local(x,452,136,()=>{
                for(const sign of [-1,1]){
                    ctx.save();ctx.scale(sign,1)
                    pathInk('M-3 96 Q-105 86 -91 -44 Q-82 -128 -16 -68',blue,4)
                    for(let i=0;i<6;i++){
                        pathInk('M-82 -6Q-75 -41 -45 -37Q-50 -9 -82 -6',blue)
                        ctx.rotate(Math.PI/3)
                    }
                    ctx.restore()
                }
                blossom(0,0,49,blue)
            })
            if(pot){
                bar(0,90,blue);rim(120,12)
                pathInk('M722 0L1000 0L1000 1000L548 1000L644 725L711 305Z','#f6efdb')
            }else box(565,0,435,1000,'#f6efdb')
        }
        break
    }
    case 'cup':
        base('#465466',1,.13)
        box(0,58,592,665,teal);grain(0,.19,0,58,592,665,true)
        for(const y of [65,124,633,704,887])box(0,y,593,16,gold)
        anchor(304,405,126,bone)
        break
    case 'chair':
        base('#361c13',0,.54,true)
        for(const y of [33,377,556,910])rim(y,28,bronze)
        bar(485,83,red);grain(2,.31,0,485,1000,83)
        seam(524);blossom(496,110,62,gold)
        for(const x of [126,500,871]){disc(x,401,33,bronze);disc(x,401,18,gold)}
        break
    case 'harp':
        base('#5b2b1d',0,.47)
        for(const y of [85,253,644,805,928])box(0,y,187,24,gold)
        box(30,311,114,311,teal)
        for(let i=0;i<5;i++)blossom(87,344+i*60,35,gold)
        for(let i=0;i<4;i++)box(257+99*i,149+i*i*6,34,608-85*i-i*i*6,gold)
        pathInk('M278 852L790 431',gold,9)
        break
    case 'candlestick':
        base('#6c4228',1,.6)
        for(const y of [96,323,454,532,809,953])rim(y,35)
        bar(576,218,teal);grain(1,.13,0,576,1000,218)
        frieze(688,69,99,gold,bone)
        break
    case 'keynormal':
    case 'daveykey': {
        const deep=this.name==='daveykey'
        base(deep?'#295456':'#5a4a39',1,deep?.34:.53)
        if(deep){
            box(314,0,302,650,'#497372')
            grain(1,.32,314,0,302,650,true)
            for(const x of [330,583])box(x,45,17,516,gold)
            for(let j=0;j<4;j++)pathInk(`M451 ${278+j*61}l45 25l-45 26l-45 -26Z`,pale,5)
            for(const y of [137,544,607,934])rim(y,25)
        }else{
            for(const y of [110,256,316,356,401,550,902])rim(y,22,bronze)
            box(481,138,20,110,ink);box(475,445,29,79,gold)
        }
        break
    }
    case 'dagger':
    case 'swordnorrington':
    case 'guardspear': {
        const dagger=this.name==='dagger', spear=this.name==='guardspear'
        const end=dagger?570:spear?307:720
        base('#9dacb7',1,.105)
        if(spear)pathInk('M497 5L445 246L516 288L551 231Z',iron)
        else if(dagger){
            pathInk('M271 548L285 277Q335 133 682 42Q382 181 385 292L388 548Z',iron)
            line(655,190,655,523,bone,12)
        }else{
            pathInk('M377 701Q379 95 962 16Q457 174 456 708Z',iron)
            pathInk('M478 673 Q507 265 795 126',pale,7)
            compass(549,615,84,bronze,ink)
        }
        bar(end,1000-end,spear?'#724125':dark);grain(spear?0:2,.53,0,end,1000,1000-end,true)
        rim(end-18,54)
        if(spear){
            for(let i=0;i<7;i++)bar(356+i*14,7,bone)
            rim(925,28,bronze)
        }else{
            for(let i=0;i<6;i++)line(238,end+57+i*39,782,end+89+i*39,gold,6)
            rim(925,49)
            if(!dagger)box(0,737,358,263,bronze)
        }
        break
    }
    case 'tools_0':
    case 'tools_1':
    case 'tools_2':
    case 'tools_3': {
        const id=Number(this.name.slice(-1)),top=[196,424,219,483][id]
        base(id===0?'#68391c':'#58616c',id===0?0:1,id===0?.52:.16)
        if(id===0)for(const x of [82,849])box(x,0,67,193,iron)
        if(id===2)box(0,0,115,217,'#a4aebb')
        bar(top,1000-top,dark);grain(id===1?2:0,.74,0,top,1000,1000-top,true)
        if(id===3){bar(top,1000-top,red);grain(2,.28,0,top,1000,1000-top)}
        rim(top,43,bronze);rim(912,38,bronze)
        for(let i=0;i<4;i++)bar(top+57+i*18,7,id===3?dark:bone)
        if(id!==0){disc(500,837,48,dark);disc(500,837,32,gold)}
        break
    }
    case 'oilcan_1':
        base('#596572',1,.22)
        box(238,372,440,530,red);grain(1,.14,238,372,440,530)
        for(const y of [376,745,891])box(250,y,420,21,bronze)
        disc(467,563,76,bone);disc(467,563,64,red,4)
        pathInk('M467 474 Q389 618 468 630 Q545 615 467 474',ink)
        break
    case 'chickenleg':
        base('#a3441b',2,.16)
        pathInk('M-15 427Q305 647 257 1001L-14 1020Z',bone)
        for(let i=0;i<4;i++){
            const x=400+112*i
            pathInk(`M${x} ${370-57*i}q81 48 110 190`,'#753117',23)
        }
        break
    case 'tableround':
        base('#48251a',0,.55)
        disc(500,500,451,bronze,12);disc(500,500,420,pale,4)
        compass(500,500,370,pale,dark)
        break
    case 'tablesquare':
        base('#57291a',0,.55,true)
        for(let i=0;i<5;i++){box(103+198*i,0,6,1000,dark);box(111+198*i,0,3,1000,bronze)}
        bar(237,526,teal);grain(3,.16,0,237,1000,526)
        for(const y of [255,738]){bar(y,7,gold);seam(y+14)}
        compass(500,506,248,pale,teal)
        break
    case 'trumpet':
        base('#b57321',1,.78)
        for(const x of [44,247,299,771,911]){
            box(x,0,31,535,bronze);box(x+7,0,10,535,pale)
        }
        box(418,0,275,394,red);grain(2,.4,418,0,275,394)
        for(let i=0;i<5;i++)line(432+i*51,131,482+i*51,366,gold,7)
        break
    case 'pan':
        base('#333641',1,.095)
        disc(333,500,279,'#635248',7);disc(333,500,241,'#545463',3)
        box(683,0,317,1000,dark);grain(0,.62,683,0,317,1000)
        for(const x of [692,922]){box(x,0,29,1000,bronze);disc(x+14,500,9,gold)}
        break
    case 'ladder':
        base('#733c23',0,.42)
        for(const x of [0,846]){
            grain(0,.66,x,0,154,1000,true)
            for(let i=0;i<12;i++){
                let y=68+76*i
                box(x,y,154,18,dark);box(x,y+3,154,12,bronze);disc(x+76,y+8,18,gold)
            }
        }
        break
    case 'hatnorrington':
    case 'hattricorner': {
        const officer=this.name==='hatnorrington'
        const d='M55 635 Q108 45 255 290 L460 760 M540 760 Q726 210 823 273 Q913 323 943 679'
        pathInk(d,officer?gold:bronze,32)
        pathInk(d,officer?bone:gold,8)
        if(officer)blossom(279,658,58,gold)
        else anchor(719,650,80,gold)
        break
    }
    case 'hatbigpirate':
        base('#3e2019',2,.32)
        pathInk('M347 166Q494 467 685 153',bronze,37)
        pathInk('M347 166Q494 467 685 153',pale,9)
        for(const [x,y] of [[347,166],[685,153]]){
            disc(x,y,30,bronze);disc(x,y,22,gold);disc(x,y,12,pale)
        }
        break
    case 'hatbicorner':
        base('#1b1b20',3,.24)
        pathInk('M79 848L209 732L326 212L500 78L687 212L795 732L921 848',gold,28)
        pathInk('M88 881L222 773L348 243L500 115L668 243L780 773L912 881',bronze,14)
        local(435,468,94,()=>{
            for(let i=0;i<18;i++){
                pathInk('M0 0L-26 -80L0 -107L26 -80Z',i%2?red:'#b94328')
                ctx.rotate(Math.PI/9)
            }
            disc(0,0,43,gold);disc(0,0,29,bronze);disc(0,0,21,pale)
        })
        break
    case 'apple':
        ctx.translate(1000,1000);ctx.rotate(Math.PI)
        base('#b62016',1,.075)
        pathInk('M0 563L205 489L377 538L321 796L151 946H0Z','#704025')
        pathInk('M386 554Q620 605 698 532L1000 548V1000H363L335 731Z','#306928')
        pathInk('M428 565Q601 631 933 934M604 666L761 659M641 711L672 843M761 790L878 801','#abc64a',12)
        for(let i=0;i<34;i++)disc(295+(i*83)%513,135+(i*67)%235,3+i%4,'#f99e56')
        break
    case 'carrot':
        base('#ea681c',0,.12)
        pathInk('M0 0H1000V263L746 249L498 308L249 249L0 263Z','#3b8529')
        pathInk('M0 0L502 182L996 0M500 180V260','#90be3a',23)
        for(let i=0;i<7;i++){
            const x=i%2?879-i*29:75+i*26,y=361+86*i
            line(x,y,x+(i%2?-1:1)*(119+29*(i%3)),y-6,'#a13e12',17)
            line(x,y+14,x+(i%2?-105:105),y+9,'#ffb13f',7)
        }
        break
    case 'tools_4':
        base('#744226',0,.62,true)
        bar(0,242,iron);grain(1,.17,0,0,1000,242)
        pathInk('M0 0H137L174 272H0Z','#bbc5ca')
        rim(253,37);rim(790,32);bar(822,178,dark);grain(2,.31,0,822,1000,178)
        for(const x of [558,865])disc(x,119,42,bronze)
        break
    case 'tools_5':
    case 'tools_6': {
        const open=this.name==='tools_5'
        base('#7d8893',1,.13)
        bar(557,443,open?teal:red);grain(2,.23,0,557,1000,443)
        rim(536,34);rim(919,34)
        for(const y of [627,866]){disc(500,y,54,ink);disc(500,y,40,gold)}
        frieze(742,51,265,bone,gold)
        break
    }
    case 'tools_7':
        base('#6c7880',1,.1)
        rim(391,87);bar(478,522,'#77331f');grain(0,.39,0,478,1000,522,true)
        for (const x of [184,491,798])box(x,550,31,348,'#401f18')
        rim(926,29)
        break
    case 'goldweapons_1':
        base('#e7aa3d',1,.54,true)
        box(403,327,194,673,teal);grain(2,.13,403,327,194,673)
        for(const y of [309,348,704,879,962])rim(y,22)
        frieze(796,41,108,gold,bone)
        disc(500,205,69,bronze);disc(500,205,54,teal);disc(500,205,36,'#55ccbc')
        break
    case 'daveypipe':
        base('#6e301d',0,.44,true)
        pathInk('M481 0H1000V1000L458 619Z','#26242c')
        line(447,499,750,767,bronze,58);line(452,499,750,767,pale,11)
        box(0,534,448,47,bronze);box(0,545,448,9,pale)
        compass(238,747,106,gold)
        break
    case 'hookhand':
        base('#8b959d',1,.18)
        bar(0,613,'#b78239');grain(1,.48,0,0,1000,613)
        bar(105,234,teal);rim(54,58);rim(323,49);rim(463,62)
        frieze(222,72,168,gold,pale)
        pathInk('M0 795Q540 1130 852 779L963 765Q872 1094 0 1000Z','#d4d7d4')
        break
    case 'rowingboat_0':
        base('#965630',0,.65)
        box(60,0,90,1000,teal);box(99,0,11,1000,bone)
        box(437,0,96,1000,dark);grain(2,.43,437,0,96,1000)
        for(const x of [428,530,882,908])box(x,0,8,1000,bronze)
        compass(247,500,40,bone)
        break
    default: throw Error('No artwork for '+this.name)
    }
}
async function author() {
    atlas=await loadImage(path.join(root,'assets/print-lab/materials.png'))
    const names=process.argv.slice(2)
    for(const m of JSON.parse(fs.readFileSync(path.join(out,'measurements.json')))) {
        if(names.length && !names.includes(m.name))continue
        const dims=m.bounds[1].map((x,i)=>x-m.bounds[0][i])
        const [w,h]=[...m.axes.toLowerCase()].map(axis=>dims['xyz'.indexOf(axis)])
        ratio=w/h
        const c=createCanvas(1024,768)
        ctx=c.getContext('2d')
        ctx.scale(1.024,.768)
        ctx.lineJoin='round'
        plates.call(m)
        fs.writeFileSync(path.join(out,'prints',m.name+'.png'),c.toBuffer('image/png'))
    }
}
author().catch(e=>{console.error(e);process.exitCode=1})
