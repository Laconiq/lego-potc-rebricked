// Local face studies. Rasterize the beard UV at 4x before encoding the PC alpha mask.
const { createCanvas, Path2D, loadImage } = require('../build/teague/node_modules/@napi-rs/canvas')
const fs = require('node:fs')
const art = process.env.TEAGUE_ART || 'captures/teague'
fs.mkdirSync(art, { recursive: true })
if (process.argv.includes('--board')) {
  board().catch(error => { console.error(error); process.exitCode = 1 })
} else if (process.argv.includes('--portrait')) {
  Promise.all(['E2','E3'].map(portrait)).catch(error => { console.error(error); process.exitCode = 1 })
} else {
  for (const name of ['D', 'E']) draw(name)
  leather()
}

async function portrait(id) {
  // Fit the whole brim, including the long barred feather, despite idle head turns.
  const maskImage = await loadImage('captures/teague/game/' + id + '-matte.png')
  const bounds = createCanvas(1600, 450).getContext('2d')
  bounds.drawImage(maskImage, 0, 0)
  const pixels = bounds.getImageData(0, 0, 1600, 450).data
  let left = 1600, right = 0, top = 450
  for (let i = 0; i < pixels.length; i += 4) {
    if (pixels[i] < 100) continue
    const x = (i / 4) % 1600
    left = Math.min(left, x)
    right = Math.max(right, x)
    top = Math.min(top, Math.floor(i / 6400))
  }
  const size = Math.max(800, right - left + 36)
  if (size > 960 || top === 450) throw Error('Check portrait matte')
  const y0 = Math.min(900-size, top-28)
  const plate = createCanvas(size, size)
  const c = plate.getContext('2d')
  const read = async pass => {
    const image = pass === 'matte' ? maskImage : await loadImage('captures/teague/game/' + id + '-' + pass + '.png')
    c.drawImage(image, Math.round((size-left-right)/2), -y0)
    return c.getImageData(0, 0, size, size)
  }
  const rgb = await read('icon')
  const mask = (await read('matte')).data
  for (let i = 0; i < mask.length; i += 4) {
    const x = (i / 4) % size - size/2, y = Math.floor(i / (size*4))
    rgb.data[i + 3] = 255 * Math.min(1, mask[i] / 212, (size * .951 - y - x*x/1200) / 2)
    for (let k = i; k < i + 3; k++) rgb.data[k] = 255 * (rgb.data[k] / 255) ** .76
  }
  c.putImageData(rgb, 0, 0)
  const canvas = createCanvas(512, 512)
  const ctx = canvas.getContext('2d')
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(plate, 0, 0, 512, 512)
  fs.writeFileSync('captures/teague/' + id + '-cutout.png', canvas.toBuffer('image/png'))
}

function leather() {
  const canvas = createCanvas(1024, 768)
  const c = canvas.getContext('2d')
  c.scale(4, 4)
  c.translate(128, 92)
  let seed = 162
  const rand = () => (seed = seed * 16807 % 2147483647) / 2147483647
  c.fillStyle = '#ad794640'
  c.fillRect(-120, -62, 240, 59)
  // Broken grain and the pair of leather ties through the front fold.
  for (let i = 0; i < 7200; i++) {
    c.fillStyle = rand() > .58 ? '#c6955848' : '#361e1560'
    c.fillRect(rand()*226 - 113, -58 + rand()*54, rand()*1.8 + .2, rand()*.5 + .18)
  }
  c.lineCap = 'round'
  for (const x of [-21, 21]) {
    for (const y of [-32, -23]) {
      c.fillStyle = '#301c12'
      c.beginPath()
      c.arc(x, y, 3.3, 0, 7)
      c.fill()
      c.fillStyle = '#ffcb74'
      c.beginPath()
      c.arc(x, y, 2.45, 0, 7)
      c.fill()
    }
    for (const [w, color] of [[3.5, '#432219'], [1.8, '#ffcb7a']]) {
      c.strokeStyle = color
      c.lineWidth = w
      c.beginPath()
      c.moveTo(x, -32)
      c.lineTo(x, -23)
      c.stroke()
    }
  }
  fs.writeFileSync(art + '/leather.png', canvas.toBuffer('image/png'))
  // Match the projected quill ridges on the three moulded plumes.
  for (const [dx, dy, bend, width] of [[97,59,-4,11],[88,17,7,9],[69,-25,9,8]]) {
    c.save()
    c.lineCap = 'butt'
    for (let j = 0; j < 20; j++) {
      const t = j/20, arch = Math.sin(t*Math.PI)
      const x = 16 + dx*t, y = -43 - dy*t - bend*arch
      const w = width*arch**.7
      c.strokeStyle = j%3 ? '#f6d79ad9' : '#261e18ef'
      c.lineWidth = dx/20+1
      c.beginPath()
      c.moveTo(x-w*.27,y-w*.78)
      c.lineTo(x+2,y)
      c.lineTo(x+w*.28,y+w*.78)
      c.stroke()
    }
    c.strokeStyle = '#fff2bd'
    c.lineWidth = 1.4
    c.beginPath()
    c.moveTo(16,-43)
    c.quadraticCurveTo(16+dx/2,-43-dy/2-2*bend,16+dx,-43-dy)
    c.stroke()
    c.restore()
  }
  fs.writeFileSync(art + '/plumes.png', canvas.toBuffer('image/png'))
}

function draw(name) {
  const fine = name === 'D'
  const canvas = createCanvas(1024, 1024)
  const c = canvas.getContext('2d')
  c.scale(4, 4)
  const ink = '#302927', smoke = '#625955', ash = '#98918a', pearl = '#d6d1c5'
  function fill(color, d) {
    c.fillStyle = color
    c.fill(new Path2D(d))
  }
  for (const flip of [false, true]) {
    c.save()
    if (flip) { c.translate(256, 0); c.scale(-1, 1) }
    // Eye sockets, lower lids and the crow's feet sit outside the moving pupils.
    fill(fine ? smoke : ink, 'M73 105 Q87 93 109 101 L110 104 Q89 99 81 107 L86 119 Q93 124 104 121 L108 125 Q86 130 76 117 L81 117 Z')
    fill(smoke, 'M81 125 Q96 132 108 129 Q96 136 81 125')
    fill('#b67752', 'M78 115 L61 110 L73 117 L59 121 L75 120 L65 130 Z M75 132 Q68 138 67 147 Q73 138 81 135 Z')
    // Taper the whiskers toward the mouth, leaving a gap for the dynamic lip line.
    if (fine) {
      fill(smoke, 'M9 102 L32 125 L28 118 Q41 126 41 163 L47 153 Q47 179 60 193 L58 180 Q72 202 87 203 L84 194 Q101 212 112 209 L110 201 L128 198 L130 249 L105 244 L96 248 L73 232 L74 240 Q41 228 24 198 L23 208 Q7 184 9 102')
      fill(ash, 'M19 140 L34 164 L34 153 Q46 191 64 207 L54 192 Q83 219 93 214 L89 207 L111 222 L120 210 L117 236 L91 225 L93 232 Q54 218 46 206 L49 216 Q24 188 19 140')
      fill(pearl, 'M32 177 Q47 202 67 212 L51 207 L56 213 Q37 199 32 177 M94 216 L111 224 L108 232 Z')
      fill(ink, 'M129 153 Q118 145 100 152 Q78 157 74 188 L82 180 L80 195 Q91 172 110 169 Q126 166 129 153')
      fill(ash, 'M127 154 Q107 146 90 164 L100 161 L85 176 Q97 167 111 165 Q122 163 127 154')
      fill(pearl, 'M119 154 Q105 153 97 160 L109 157 L104 161 Z')
    } else {
      fill(ink, 'M18 97 L39 129 L39 114 L53 151 L52 139 Q58 152 57 178 L65 166 Q66 200 95 205 L89 193 Q112 206 130 201 L130 250 L113 244 L103 249 L79 239 L81 246 Q52 237 42 213 L43 224 Q18 211 18 174 L12 186 Z')
      fill(ash, 'M24 128 L43 158 L43 144 Q56 187 68 200 L67 192 Q77 210 103 215 L98 207 L117 216 L111 241 L89 226 L93 235 Q61 220 54 205 L57 218 Q34 198 24 128')
      fill(pearl, 'M32 158 L49 186 L44 165 Q56 198 75 213 L55 202 L57 210 Q40 195 32 158 M78 210 L108 224 L105 233 Z')
      fill(ink, 'M130 151 Q113 139 87 151 Q64 164 69 190 L78 178 L77 192 Q88 173 110 171 Q126 170 130 151')
      fill(ash, 'M128 153 Q93 137 76 174 L87 166 L83 175 Q93 166 109 166 Q124 165 128 153')
      fill(pearl, 'M121 153 Q102 146 88 160 L102 155 L95 162 Z')
    }
    c.restore()
  }
  fill(smoke, 'M112 198 Q128 194 144 198 L139 217 L143 226 L128 249 L113 226 L117 217 Z')
  fill(ash, 'M117 200 L139 200 L126 210 Z M122 222 L136 222 L129 238 Z')
  fill('#dda748', 'M118 211 L138 211 L137 219 L119 219 Z')
  fs.writeFileSync(art + '/' + name + '.png', canvas.toBuffer('image/png'))
}

async function board() {
  const canvas = createCanvas(1936, 1560)
  const ctx = canvas.getContext('2d')
  const root = 'captures/teague'
  ctx.fillStyle = '#101c23'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  const gold = '#eaca88'
  const white = '#f7f1e5'
  function text(value, x, y, font, color = white) {
    ctx.fillStyle = color
    ctx.font = font
    ctx.fillText(value, x, y)
  }
  text('Captain Teague', 44, 75, 'bold 56px Georgia')
  text('PORT ROYAL    /    PC     •     HEAD STUDIES     /     162', 1290, 66, 'bold 24px "Segoe UI"', gold)
  const titles = ['Gibbs · current stand-in', 'Claret scarf · short beard', 'Blue scarf · bound goatee']
  for (const [i, id] of Array.from('CDE').entries()) {
    const x = 44 + 622 * i
    const proof = JSON.parse(fs.readFileSync(root + '/game/' + id + '.json'))
    text(id, x, 146, 'bold 40px Georgia', gold)
    text(titles[i], x + 53, 144, 'bold 30px "Segoe UI"')
    for (const [pose, y, size, h, top] of [
      ['front', 174, 880, 446, 206], ['side', 629, 920, 432, 199], ['bust', 1070, 1296, 360, 0]
    ]) {
      const shot = await loadImage(root + '/game/' + id + '-' + pose + '.png')
      ctx.drawImage(shot, (1600 - size) / 2, top, size, size * h / 604, x, y, 604, h)
    }
    text(proof.revision.slice(0, 12), x, 1465, '20px Consolas', gold)
  }
  text('Courtyard test rig   /   Fixed cameras, separate idle poses.   Face, three-quarter view and bust.   HUD and selection portraits pending.', 44, 1520, '25px "Segoe UI"')
  fs.writeFileSync(root + '/comparison.png', canvas.toBuffer('image/png'))
}
