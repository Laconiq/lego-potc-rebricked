// E3 print plates in the original 256-unit torso, hip and leg UV layouts.
const { createCanvas, Path2D } = require('../build/teague/node_modules/@napi-rs/canvas')
const fs = require('node:fs')
const ink = '#22161c', red = '#912131', velvet = '#5c1827', gold = '#c19150', light = '#ffdb88'
const vest = '#4b2723', linen = '#ffeac5', blue = '#385765', leather = '#46281f'
let sheet, c
function begin(color, h=256) {
  sheet = createCanvas(1024, h*4)
  c = sheet.getContext('2d')
  c.scale(4,4)
  c.lineJoin = c.lineCap = 'round'
  rect(0,0,256,h,color)
}
function save(name) {
  fs.writeFileSync((process.env.TEAGUE_ART || 'captures/teague')+'/'+name+'.png', sheet.toBuffer('image/png'))
}
function draw(d, fill, edge=ink, w=4) {
  const p = new Path2D(d)
  if (fill) { c.fillStyle = fill; c.fill(p) }
  if (edge) { c.strokeStyle = edge; c.lineWidth = w; c.stroke(p) }
}
function rect(x,y,w,h,color) { c.fillStyle=color; c.fillRect(x,y,w,h) }
function bead(x,y,r,color) {
  c.fillStyle=ink
  c.beginPath(); c.arc(x,y,r+1.6,0,7); c.fill()
  c.fillStyle=color
  c.beginPath(); c.arc(x,y,r,0,7); c.fill()
  c.fillStyle=light
  c.beginPath(); c.arc(x-r*.28,y-r*.31,r*.37,0,7); c.fill()
}
function pair(fn) {
  for (const flip of [false,true]) {
    c.save()
    if (flip) {c.translate(256,0);c.scale(-1,1)}
    fn(flip)
    c.restore()
  }
}
function braid(x,y,s) {
  c.save(); c.translate(x,y); c.scale(s,s)
  draw('M1 43 C1 27 24 24 17 10 Q12 2 6 8 C1 13 10 18 11 12 M5 32 Q-4 22 2 17 Q2 24 10 24 M10 30 Q18 28 20 21',null,gold,3.8)
  draw('M0 43 Q4 34 11 32 Q10 42 0 43',light,null)
  c.restore()
}
function buckle(x,y,w,h,angle) {
  c.save(); c.translate(x,y); c.rotate(angle); c.scale(w/42,h/38)
  const frame='M-17 -18 H17 Q25 -18 21 -10 L20 11 Q25 18 16 18 H-16 Q-24 18 -20 11 V-11 Q-24 -18 -17 -18 Z'
  draw(frame,leather,ink,10); draw(frame,null,gold,5)
  draw('M-16 -19 H15 M-21 -10 V10 M-19 -5 L-3 -5 M-19 6 H-3',null,light,3)
  bead(20,0,3,gold)
  c.restore()
}
function belt(front) {
  draw('M25 159 Q130 181 230 151 L239 237 L19 244 Z',blue)
  for(const [dy,col] of [[0,gold],[7,velvet],[14,'#73868a']]){
    c.save(); c.translate(0,dy);draw('M32 165 Q135 188 230 157',null,col,3);c.restore()
  }
  draw('M23 197 Q147 201 239 168 L244 213 Q138 236 27 238 Z','#301e1c')
  draw('M37 203 Q144 207 231 176 M42 230 Q178 221 239 206',null,'#895135',3)
  if(front) {
    buckle(126,211,45,38,-.1)
    for(const x of [165,179,193]) bead(x,214-(x-150)*.17,2.4,'#734532')
  }
}
function bandolier() {
  draw('M35 5 L84 5 Q110 80 222 155 L198 189 Q92 125 35 5',leather)
  draw('M72 12 Q104 90 207 157 M48 19 Q91 104 194 176',null,'#946345',3)
}
begin(red)
draw('M51 0 H201 L191 189 H53 Z',vest)
pair(() => {
  for(let i=0;i<3;i++) braid(78,57+39*i,.89)
  draw('M20 5 H64 Q87 90 77 161 L56 249 H0 Z',red)
  draw('M55 8 Q77 108 53 239',null,velvet,30)
  draw('M63 9 Q91 99 57 241',null,gold,4)
  for(let i=0;i<5;i++) braid([39,45,47,43,35][i],21+43*i,.96)
  for(let i=0;i<4;i++) bead([71,75,72,65][i],69+44*i,5.4,gold)
})
draw('M81 0 H186 L169 66 L174 76 L158 88 L160 99 L145 110 L147 124 L127 144 L103 117 L107 106 L90 95 L95 87 L80 68 L84 55 Z',linen)
draw('M95 0 L159 0 Q151 62 126 78 L108 60 Z','#dc996e')
pair(()=>draw('M94 42 L104 92 L108 78 L122 119 M84 60 L91 75',null,'#b38969',3))
draw('M94 9 Q117 155 163 16 M86 13 Q116 206 175 20',null,ink,3)
for(let i=-5;i<=5;i++) bead(128+i*5.6,102-i*i*1.52,3,i%2 ? blue : '#a83725')
bead(128,115,9,gold); bead(128,115,4,'#28636b')
bandolier()
buckle(96,87,38,34,-.6)
draw('M112 88 Q155 184 176 78',null,ink,3)
for(let i=-4;i<=4;i++) bead(151+i*6,133-i*i*1.6,3,i%2 ? '#f5e6ca' : blue)
bead(151,145,8,gold); bead(151,145,4,'#28717a')
belt(true)
save('body_teague_front')

begin(red)
pair(()=>{
  draw('M24 28 Q65 62 49 137 L20 236 H65 Q88 177 72 97 L53 44 Z',velvet)
  draw('M56 31 Q107 104 71 225',null,gold,4)
  for(let i=0;i<3;i++) braid(51,63+38*i,.9)
})
draw('M128 19 L128 187',null,velvet,5)
draw('M35 18 Q128 101 217 18 L200 0 H56 Z',velvet,gold,4)
c.save(); c.translate(256,0); c.scale(-1,1); bandolier(); c.restore()
belt(false)
pair(()=>{ draw('M33 140 L61 146 L73 241 H28 Z',red); braid(43,174,1); bead(51,161,6,gold) })
save('body_teague_back')

begin('#403833',128)
rect(0,0,256,42,blue)
for (const y of [6,17,28,37]) rect(0,y,256,3,y===17 ? gold : red)
pair(()=>{rect(0,0,62,42,red);rect(53,0,5,42,gold);bead(34,22,6,gold)})
draw('M86 1 L157 1 L147 23 L100 30 Z',leather)
save('hips_teague')

begin('#302929')
rect(0,0,256,128,'#63534a')
pair(flip=>{
  draw('M21 0 H103 L99 42 L77 59 L56 109 H10 Z',vest)
  draw('M0 0 H55 L49 113 L3 124 Z',red)
  draw('M56 0 L50 112',null,gold,4)
  braid(27,22,1); braid(22,65,1)
  draw('M64 30 L72 37 L83 26 M62 52 L66 56 L75 47',null,gold,3)
  if(flip) {
    draw('M53 0 H89 L68 109 L49 132 L39 112 Z',blue)
    draw('M59 3 L45 115 M79 0 L56 113',null,gold,3)
    draw('M68 4 L51 110',null,red,5)
  }
  draw('M0 126 L121 117 L119 157 L99 164 L17 161 L0 166 Z','#3a2b27')
  draw('M0 134 L118 124 M16 153 L94 156 M28 173 L82 180',null,'#856348',4)
  draw('M0 182 H121 V196 H0 Z',ink)
  buckle(44,144,21,15,0)
})
for (const x of [42,108,173]) {c.fillStyle='#160f0c'; c.beginPath(); c.arc(x,217,20,0,7);c.fill()}
save('leg_teague')
