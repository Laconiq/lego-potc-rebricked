// Neutral PC icon, authored in 512 px portrait space. The native DDS and the
// HD pack are made from the same artwork by teague_art.py.
const { createCanvas, Path2D, loadImage } = require('../build/teague/node_modules/@napi-rs/canvas')
const fs = require('node:fs')
const root = (process.env.TEAGUE_ART || 'captures/teague') + '/'
const page = createCanvas(1024, 1024)
const c = page.getContext('2d')
c.scale(2, 2)

function gradient(x, y, u, v, ...colors) {
  const g = c.createLinearGradient(x,y,u,v)
  colors.forEach((color,i) => g.addColorStop(i/(colors.length-1),color))
  return g
}
function fill(color,d) {
  c.fillStyle = color
  c.fill(new Path2D(d))
}
function oval(color,x,y,a,b) {
  c.fillStyle = color
  c.beginPath()
  c.ellipse(x,y,a,b,0,0,Math.PI*2)
  c.fill()
}
function pair(draw) {
  for (const right of [false,true]) {
    c.save()
    if (right) { c.translate(512,0); c.scale(-1,1) }
    draw(right)
    c.restore()
  }
}

function hair() {
  pair(right => {
    const dark = right ? '#131117' : '#28272a'
    fill(gradient(73,0,185,0,dark,right?'#373338':'#5d6163','#15141a','#242226'),
      'M100 156 L176 180 Q157 228 179 334 L201 449 L100 455 L51 288 Z')
    fill(right?'#201e20':'#777979','M145 174 L107 342 L93 376 L109 269 L112 263 Z')
    fill(gradient(124,0,183,0,'#1c1c20',right?'#3d3a37':'#555459','#151518'),
      'M155 175 Q149 289 128 372 L143 428 L193 450 Q187 368 169 288 Q165 221 180 179 Z')
    fill(right?'#504842':'#92918c','M153 224 Q149 304 174 392 L180 430 L169 417 L145 312 Z')
    fill('#131319','M86 350 Q78 294 108 213 L90 317 L115 251 L110 336 L95 395 Z')
    if (!right) fill('#ccc9b8','M110 239 L117 212 L113 244 L103 269 Z M142 322 L149 277 L146 315 Z')
  })
  for (const [x,y,r] of [[367,220,15],[371,255,16],[376,302,22],[380,347,15]]) {
    oval('#110f12',x,y,r+3,r+5)
    oval(gradient(x-3,y-r,x+4,y+r,'#57504a','#312c27','#151313'),x,y,r,r+2)
    oval('#92866c',x-4,y-r*.63,4,3)
  }
  fill('#827151','M356 273 L386 267 L386 277 L358 283 Z')
}

function goatee() {
  fill(gradient(236,351,270,356,'#27211e','#908276','#534237','#251c16'),
    'M234 325 L277 326 L269 352 L267 366 L271 382 L253 418 L240 402 L244 370 Z')
  fill('#baa995','M241 334 L255 340 L247 366 Z M248 381 L258 383 L251 404 Z')
  fill(gradient(238,0,271,0,'#6b361b','#ffdd75','#c58233','#6f3c14'),'M239 365 L271 367 L269 382 L240 381 Z')
  fill('#ffefbb','M242 367 L255 368 L249 370 L243 377 Z')
}

function hat() {
  // The wide corners extend beyond the circular crop just like the captain icons.
  fill('#0e0a09','M5 133 Q123 58 208 49 Q257 44 311 60 Q407 89 501 150 L491 188 Q476 206 422 201 L331 179 L154 183 Q45 221 12 179 Z')
  fill(gradient(150,0,374,0,'#553824','#a57440','#43240e','#211509'),
    'M117 93 Q136 32 198 30 Q311 9 362 43 L400 100 Z')
  fill('#ffe2a0','M159 45 Q196 27 282 26 L209 35 Z')
  fill(gradient(34,68,470,124,'#41290e','#725024','#3e270c','#231505','#160e08'),
    'M5 133 Q123 58 208 49 Q257 44 311 60 Q407 89 501 150 L499 186 Q340 162 215 174 Q87 188 16 171 Z')
  fill('#bd925b','M5 134 Q110 65 205 49 Q261 37 353 74 Q276 49 223 53 Q143 56 5 140 Z')
  fill('#f9daa4','M33 114 L95 82 L116 78 L72 98 Z M167 60 Q230 36 265 52 L218 51 Z')
  fill('#aa7648','M21 142 L64 119 L52 139 L28 149 Z M77 117 Q109 93 164 83 L117 100 Z')
  fill('#dcb57d','M19 150 L37 139 L30 149 Z M100 115 L137 102 L132 109 Z')
  fill('#987542','M76 143 Q135 112 173 119 L136 123 Z M179 121 L191 120 L184 126 Z')
  fill('#130d09','M10 163 Q203 192 329 156 L463 168 Q281 198 10 173 Z')
  for (const x of [203,303]) {
    for (const y of [100,121]) {
      oval('#986736',x,y+3,9,9)
      oval('#170e08',x,y,9,9)
    }
    fill('#29180b','M'+(x-5)+' 98 h10 v26 h-10 Z')
    fill('#bd844a','M'+(x-4)+' 99 l4 -2 v21 l-4 4 Z')
  }
  // Three barred quills sweep up the wearer's left side.
  for (const [angle,length,w] of [[.32,118,14],[-.08,142,16],[-.435,161,21]]) {
    c.save()
    c.translate(340,92)
    c.rotate(angle)
    c.scale(length/160,w/16)
    const shape = 'M0 0 Q33 -24 68 -14 L63 -9 Q96 -20 137 -9 L160 -14 Q149 2 122 9 L107 6 L112 11 Q72 21 54 12 L60 9 Q29 17 0 0'
    fill(gradient(0,-14,0,16,'#e1c184','#99764d','#4c351d'),shape)
    c.clip(new Path2D(shape))
    for (let x=15;x<156;x+=35)
      fill('#352516','M'+x+' 0 l11 -23 h15 l-9 23 l10 22 h-14 Z')
    fill('#c9a46e','M0 0 L139 -4 L67 2 Z')
    c.restore()
  }
  oval('#211409',340,93,15,13)
  oval('#805329',340,91,11,10)
  oval('#e3be80',337,87,5,4)
}

async function render() {
  const beard = await loadImage(root+'E.png')
  const coat = await loadImage(root+'body_teague_front.png')
  c.save()
  c.beginPath()
  c.arc(256,254,191,0,2*Math.PI)
  c.clip()
  fill('#191618','M55 175 H444 V382 H55 Z')
  fill(gradient(166,0,344,0,'#86573a','#f7b578','#75452c','#482b1f'),'M178 319 H334 V395 H178 Z')
  c.drawImage(coat,0,80,1024,245,80,387,352,93)
  fill(gradient(0,346,0,394,'#160d0aec','#37201191','#351d1000'),'M177 328 H335 V394 H177 Z')
  const head = 'M136 170 H376 V317 Q375 352 342 355 Q259 361 169 355 Q136 353 136 314 Z'
  fill(gradient(151,252,355,263,'#eca16c','#ffdaab','#ffbe89','#dc9062','#8a5638'),head)
  c.save()
  c.clip(new Path2D(head))
  c.drawImage(beard,130,136,252,222)
  // Widen the silver part of the print to survive the four-pixel DXT blocks.
  pair(() => {
    fill('#686667','M203 286 Q211 261 253 267 Q249 278 229 279 L210 286 L214 281 Z')
    fill('#ddd9ce','M211 277 Q222 265 250 268 L239 272 L224 274 L229 271 Z')
  })
  pair(() => {
    fill('#413631','M177 224 Q187 195 210 203 L245 217 L242 226 Q211 212 177 224')
    fill('#85776c','M181 218 Q190 197 207 204 L229 214 L203 209 Z')
    fill('#2b2021','M191 239 Q210 221 236 232 L243 236 Q205 225 191 251 Z')
    oval('#161318',221.5,245,16,17)
  })
  fill('#241716','M220 295 H292 Q293 302 287 302 H225 Q219 302 220 295')
  fill(gradient(0,319,0,355,'#20121100','#2819138f','#2b1d17cc'),head)
  fill(gradient(191,212,340,247,'#2a181534','#331b1395','#261512a8'),
    'M120 144 H390 V361 L324 317 Q310 223 218 220 L120 245 Z')
  pair(right => oval(right ? '#dac6a8' : '#fff9dc',224,240,5.5,6.1))
  c.restore()
  hair()
  goatee()
  fill(gradient(138,174,373,188,'#203740','#427281','#142830','#080f12'),
    'M154 177 Q238 160 356 174 L359 208 Q249 188 152 209 Z')
  fill('#263d41','M160 205 Q211 182 332 196 Q215 189 160 205')
  c.restore()
  hat()
  fs.writeFileSync(root+'lineup/master.png',page.toBuffer('image/png'))
}
render().catch(error => { console.error(error); process.exitCode = 1 })
