// Identical crops from the live PC screens. The game supplies both rings and backgrounds.
const fs = require('node:fs')
const { createCanvas, loadImage } = require('../build/teague/node_modules/@napi-rs/canvas')
const root = 'captures/teague/'
const hd = 'build/teague/catalog/extracted/ui/realesrgan-x4plus-anime/'
const cast = process.argv.slice(2)
const names = {
  JackSparrow_Captain: 'Jack Sparrow', MrGibbs: 'Mr. Gibbs', KingFerdinard: 'King Ferdinand',
  Teague_Brethren: 'Captain Teague', Hector_Brethren: 'Barbossa', Scarlett: 'Scarlett', Blackbeard: 'Blackbeard'
}
const gold = '#eaca88', white = '#fff6e3', mute = '#aac2c9', ink = '#10212b'
const page = createCanvas(2200, 1300)
const c = page.getContext('2d')
function box(x, y, w, h, color) {
  c.fillStyle = color
  c.fillRect(x, y, w, h)
}
function label(value, x, y, size, color = mute, center = false, font = 'Segoe UI') {
  c.fillStyle = color
  c.font = 'bold ' + size + 'px "' + font + '"'
  c.textAlign = center ? 'center' : 'left'
  c.fillText(value, x, y)
}
async function live(prefix, view, x, y) {
  const shot = await loadImage(root + prefix + '-' + view + '.png')
  if (view === 'grid') c.drawImage(shot, 712, 190, 176, 176, x - 88, y + 10, 176, 176)
  else c.drawImage(shot, 25, 24, 96, 96, x - 48, y, 96, 96)
}

async function assemble() {
  box(0, 0, page.width, page.height, ink)
  label('Captain Teague among the crew', 50, 76, 57, white, false, 'Georgia')
  label('PC     /     PORTRAITS                                        162     •     E4', 1460, 66, 24, gold)
  box(50, 106, 2100, 2, '#57737b')
  box(50, 222, 2100, 292, '#243c49')
  label('CHARACTER SELECT     /     IN GAME AT 1:1', 50, 559, 21, gold)
  label('HUD     /     IN GAME AT 1:1', 50, 837, 21, gold)
  for (const [i, id] of cast.entries()) {
    const x = 200 + 300*i
    const hero = id === 'Teague_Brethren'
    const restored = ['KingFerdinard', 'Scarlett'].includes(id)
    label(names[id], x, 161, 30, hero ? gold : white, true)
    label(hero ? 'NEW PORTRAIT' : restored ? 'RESTORED ROSTER' : 'ORIGINAL PC', x, 195, 17, mute, true)
    const image = await loadImage((hero ? 'captures/portraits/' : hd) + 'portraits-' + id.toLowerCase() + '.png')
    c.drawImage(image, x - 136, 232, 272, 272)
    await live('lineup/' + id, 'grid', x, 585)
    await live('lineup/' + id, 'hud', x, 863)
  }
  box(50, 992, 2100, 2, '#57737b')
  for (const [i, prefix] of ['guitar/E3', 'lineup/Teague_Brethren'].entries()) {
    const x = 50 + 678*i
    label(i ? 'E4' : 'E3', x, 1076, 43, gold, false, 'Georgia')
    label(i ? 'Frontal' : 'Idle pose', x, 1112, 22)
    const image = await loadImage(root + (i ? 'lineup/portrait' : 'E3-cutout') + '.png')
    box(x + 124, 1040, 196, 196, '#243c49')
    c.drawImage(image, x + 124, 1040, 196, 196)
    await live(prefix, 'grid', x + 432, 1040)
    await live(prefix, 'hud', x + 578, 1090)
  }
  label('Same model, new portrait', 1450, 1078, 36, white, false, 'Georgia')
  label('Neutral gaze and a tighter crop on the face.', 1450, 1131, 25)
  label('The collar now meets the rim below the beard.', 1450, 1170, 25)
  label('Private hub   /   1600 × 900   /   HD icons', 1450, 1222, 22, gold)
  fs.writeFileSync(root + 'lineup.png', page.toBuffer('image/png'))
}
assemble().catch(error => { console.error(error); process.exitCode = 1 })
