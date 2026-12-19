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
  for (const [i, id] of ['C', 'E2'].entries()) {
    const x = 44 + 1012*i, game = 'game/' + id + '-', port = 'motion/' + id + '-'
    const rev = JSON.parse(fs.readFileSync(root + game.slice(0, -1) + '.json')).revision
    label(id, x, 176, 46, gold, 'Georgia')
    label(i ? 'Folded leather · blue wrap · bound beard' : 'Gibbs · Barbossa’s hat and portrait', x + 84, 173, 32, white)
    label('PORT ROYAL     /     FRONT', x, 226)
    label('THREE-QUARTER', x + 402, 226)
    label('BACK', x + 704, 226)
    await crop(game + 'icon', x, 246, 390, 386, 800, 450, 900)
    await crop(game + 'side', x + 402, 246, 290, 386, 753, 450, 676)
    await crop(game + 'back', x + 704, 246, 276, 386, 800, 450, 642)
    label('HUB     /     WALK', x, 684)
    label('RAPIER ATTACK', x + 402, 684)
    await crop(port + 'walk-04', x, 704, 390, 448, 832, 450, 760)
    await crop(port + (i ? 'sword-07' : 'sword-05'), x + 402, 704, 578, 448, 792, 450, 1080)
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
  label('Courtyard test rig above. Player one in the private hub below. The combat fixture equips a rapier in place of the guitar.', 44, 1660, 25, white)
  fs.writeFileSync(root + 'final.png', page.toBuffer('image/png'))

  const sheet = createCanvas(1920, 1640)
  const g = sheet.getContext('2d')
  g.fillStyle = '#10212b'
  g.fillRect(0, 0, sheet.width, sheet.height)
  g.fillStyle = gold
  g.font = 'bold 32px Georgia'
  g.fillText('E2    /    Captain Teague      •      Port Royal and private hub', 24, 49)
  const poses = ['left', 'above', 'right', 'bust'].map(v => 'game/E2-' + v)
  for (const [kind, count] of [['walk', 7], ['sword', 15]]) {
    for (let j = 0; j < count; j++) poses.push('motion/E2-' + kind + '-' + String(j).padStart(2, '0'))
  }
  for (const [j, path] of poses.entries()) {
    const src = await loadImage(root + path + '.png')
    const x = (j%4)*480, y = 76 + Math.floor(j/4)*222
    g.drawImage(src, 0, 0, 1600, 900, x + 6, y, 373, 210)
    g.font = 'bold 17px Consolas'
    g.fillText(path.split('E2-')[1], x + 389, y + 113)
  }
  fs.writeFileSync(root + 'angles.png', sheet.toBuffer('image/png'))
}
assemble().catch(error => { console.error(error); process.exitCode = 1 })
