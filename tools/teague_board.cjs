// Assemble unretouched PC crops from the two private scenes and the portrait review.
const fs = require('node:fs')
const { createCanvas, loadImage } = require('../build/teague/node_modules/@napi-rs/canvas')
const root = 'captures/teague/'
const gold = '#eaca88', white = '#fff6e3', mute = '#abc4ca'

async function assemble() {
  const page = createCanvas(2080, 1700)
  const c = page.getContext('2d')
  const box = (x, y, w, h, color) => {
    c.fillStyle = color
    c.fillRect(x, y, w, h)
  }
  const label = (value, x, y, size = 23, color = mute, face = '"Segoe UI"') => {
    c.fillStyle = color
    c.font = 'bold ' + size + 'px ' + face
    c.fillText(value, x, y)
  }
  async function crop(path, x, y, w, h, cx, cy, width) {
    const shot = await loadImage(root + path + '.png')
    const height = width * h / w
    c.drawImage(shot, cx - width/2, cy - height/2, width, height, x, y, w, h)
  }
  box(0, 0, page.width, page.height, '#10212b')
  label('Captain Teague', 44, 80, 60, white, 'Georgia')
  label('PC     /     AT WORLD’S END                                      162    •    MODEL REVIEW', 1180, 70, 24, gold)
  box(44, 109, 1992, 2, '#57737b')
  for (const [i, id] of ['E2', 'E3'].entries()) {
    const x = 44 + 1012*i, game = 'game/' + id + '-', port = 'guitar/' + id + '-'
    const rev = JSON.parse(fs.readFileSync(root + game.slice(0, -1) + '.json')).revision
    label(id, x, 176, 46, gold, 'Georgia')
    label(i ? 'Barred feathers · embroidered frock coat' : 'Plain tricorne · original outfit', x + 84, 173, 32, white)
    label('PORT ROYAL     /     FRONT', x, 226)
    label('THREE-QUARTER', x + 402, 226)
    label('BACK', x + 704, 226)
    await crop(game + 'full', x, 246, 390, 386, 800, 450, 906)
    await crop(game + 'turn', x + 402, 246, 290, 386, 800, 450, 676)
    await crop(game + 'rear', x + 704, 246, 276, 386, 800, 450, 642)
    label('HUB     /     WALK', x, 684)
    label('GUITAR ATTACK', x + 402, 684)
    await crop(port + 'walk-04', x, 704, 390, 448, 832, 450, 760)
    await crop(port + (i ? 'attack-06' : 'attack-07'), x + 402, 704, 578, 448, 620, 450, 1128)
    label('PORTRAIT     /     512 PX', x, 1206)
    label('SELECTION', x + 354, 1206)
    label('HUD', x + 804, 1206)
    box(x, 1226, 980, 334, '#233946')
    const file = '../portraits/' + (i ? '' : 'before-') + 'portraits-teague_brethren'
    await crop(file, x + 4, 1226, 334, 334, 256, 256, 512)
    await crop(port + 'grid', x + 354, 1226, 426, 334, 800, 270, 384)
    await crop(port + 'hud', x + 804, 1252, 152, 152, 73, 72, 96)
    await crop(port + 'hud', x + 832, 1432, 96, 96, 73, 72, 96)
    label('PATCH    ' + rev.slice(0, 12), x, 1605, 21, gold, 'Consolas')
  }
  label('Courtyard test rig above. Player one in the private hub below. Both tests use Teague’s own guitar and original moves.', 44, 1660, 25, white)
  fs.writeFileSync(root + 'final.png', page.toBuffer('image/png'))

  box(0, 0, page.width, page.height, '#10212b')
  label('Captain Teague', 44, 80, 60, white, 'Georgia')
  label('E3     /     COSTUME AND HEADGEAR', 1430, 70, 27, gold)
  box(44, 109, 1992, 2, '#57737b')
  for (const [i, id] of ['E3','swap'].entries()) {
    const x = 44 + 1006*i
    label(i ? 'BLUECOAT HAT     /     SAME HEAD AND BEARD' : 'TEAGUE     /     BARRED FEATHERS', x, 165, 25, gold)
    await crop('game/' + id + '-icon', x, 189, 986, 565, 800, 450, 1568)
    label(i ? 'BACK     /     COAT SEAMS AND CROSS BELT' : 'FRONT     /     CHAINS, SASH AND BELT', x, 808)
    await crop('game/E3-' + (i ? 'seams' : 'chest'), x, 832, 986, 395, 800, 459, 1030)
  }
  for (const [i, file] of ['body_teague_front','body_teague_back','hips_teague','leg_teague'].entries()) {
    const src = await loadImage(root + file + '.png')
    const h = src.height * 370 / src.width
    c.drawImage(src, 105 + i*500, 1270+(370-h)/2, 370,h)
  }
  fs.writeFileSync(root + 'costume.png', page.toBuffer('image/png'))

  const sheet = createCanvas(1920, 1640)
  const g = sheet.getContext('2d')
  g.fillStyle = '#10212b'
  g.fillRect(0, 0, sheet.width, sheet.height)
  g.fillStyle = gold
  g.font = 'bold 32px Georgia'
  g.fillText('E3    /    Captain Teague      •      Port Royal and private hub', 24, 49)
  const poses = ['left', 'above', 'right', 'bust'].map(v => 'game/E3-' + v)
  for (const [kind, count] of [['walk', 7], ['attack', 15]]) {
    for (let j = 0; j < count; j++) poses.push('guitar/E3-' + kind + '-' + String(j).padStart(2, '0'))
  }
  for (const [j, path] of poses.entries()) {
    const src = await loadImage(root + path + '.png')
    const x = (j%4)*480, y = 76 + Math.floor(j/4)*222
    g.drawImage(src, 0, 0, 1600, 900, x + 6, y, 373, 210)
    g.font = 'bold 17px Consolas'
    g.fillText(path.split('E3-')[1], x + 389, y + 113)
  }
  fs.writeFileSync(root + 'angles.png', sheet.toBuffer('image/png'))
}
assemble().catch(error => { console.error(error); process.exitCode = 1 })
