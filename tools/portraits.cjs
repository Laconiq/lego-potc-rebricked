// Reproject the same transparent print plates used on the PC models.
// Keep every pixel outside the ink intact, including RGB under transparent edges.
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const root = path.resolve(__dirname, '..')
const layouts = require('../assets/portraits/layouts.json')
const approvals = path.join(root, 'assets/portraits/approved.json')
const out = path.join(root, 'captures/portraits')
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'))
const sha = data => createHash('sha256').update(data).digest('hex')
const digest = object => sha(JSON.stringify(object))

function project(base, ink, [file, left, top, width, height, degrees, light], [dx, dy]) {
    if (![left, top, width, height, degrees, light, dx, dy].every(Number.isFinite) ||
        width <= 0 || height <= 0 || light <= 0) throw Error('Invalid portrait projection: ' + file)
    const angle = degrees * Math.PI / 180
    const c = Math.cos(angle), s = Math.sin(angle)
    let count = 0
    // Four samples per axis in portrait space. Rotate around the centre of the plate.
    for (let y = 0; y < base.height; ++y) {
        for (let x = 0; x < base.width; ++x) {
            const i = (y * base.width + x) * 4
            if (base.data[i + 3] < 240) continue
            let a = 0, r = 0, g = 0, b = 0
            for (let v = 0; v < 4; ++v) for (let u = 0; u < 4; ++u) {
                const px = x + (u + .5) / 4 - left - dx - width / 2
                const py = y + (v + .5) / 4 - top - dy - height / 2
                const sx = Math.floor(((c * px + s * py) / width + .5) * ink.width)
                const sy = Math.floor(((c * py - s * px) / height + .5) * ink.height)
                if (sx < 0 || sx >= ink.width || sy < 0 || sy >= ink.height) continue
                const j = (sy * ink.width + sx) * 4
                const alpha = ink.data[j + 3] / (255 * 16)
                a += alpha
                r += ink.data[j] * alpha
                g += ink.data[j + 1] * alpha
                b += ink.data[j + 2] * alpha
            }
            if (!a) continue
            // Retain a little of the original shading, including the highlight on Jack's left brim.
            const gain = light * (.83 + Math.min(.38, base.data[i + 1] / 430))
            for (const [k, color] of [r, g, b].entries())
                base.data[i + k] = Math.min(255, Math.round(base.data[i + k] * (1 - .93 * a) + .93 * color * gain))
            count++
        }
    }
    if (!count) throw Error('Empty print on portrait: ' + file)
}

function render(batch, name, layout, approved) {
    const { PNG } = require(require.resolve('pngjs', { paths: [path.join(root, 'build/portraits')] }))
    const file = 'portraits-' + name + '.png'
    // A standalone drawing replaces the whole icon. Its old comparison shot stays in the lab.
    const original = approved && layout.cutout ? null : fs.readFileSync(layout.baseline ? path.join(root, layout.baseline) : path.join(batch, file))
    const image = PNG.sync.read(layout.cutout ? fs.readFileSync(path.join(root, layout.cutout)) : original)
    if (image.width !== 512 || image.height !== 512) throw Error('Unexpected size: ' + file)
    const inputs = {}
    const offset = layout.offsets?.[name] || [0, 0]
    for (const plate of layout.plates) {
        const bytes = fs.readFileSync(path.join(root, 'assets', plate[0]))
        inputs['assets/' + plate[0]] = sha(bytes)
        project(image, PNG.sync.read(bytes), plate, offset)
    }
    for (const source of layout.sources || []) inputs[source] = sha(fs.readFileSync(path.join(root, source)))
    const result = PNG.sync.write(image)
    const proof = { base: original ? sha(original) : approved.base, inputs, png: sha(result) }
    const revision = digest([file, layout.plates, offset, proof])
    return { file, original, result, proof: { revision, ...proof } }
}

function review(checkout, votes, study) {
    const source = path.join(checkout, 'extracted/ui')
    const batch = path.join(source, 'realesrgan-x4plus-anime')
    const catalog = read(path.join(source, 'manifest.json')).filter(e => e.group === 'Portraits' && !e.empty)
    const rows = [], pending = new Map(), approved = read(approvals)
    const decisions = votes && read(votes)
    fs.mkdirSync(out, { recursive: true })
    for (const [group, layout] of Object.entries(layouts)) {
        if (layout.study ? group !== study : study) continue
        const [shot, ...crop] = layout.reference
        const src = path.join(layout.study ? root : checkout, 'captures', shot)
        if (!votes) fs.copyFileSync(src, path.join(out, group + '.png'))
        for (const [name, variant] of Object.entries(layout.variants)) {
            const { file, original, result, proof } = render(batch, name, layout)
            if (study && catalog.some(e => e.file === file)) throw Error('Study must use a new portrait')
            const item = catalog.find(e => e.file === (study ? 'portraits-' + layout.study + '.png' : file))
            const same = item && catalog.filter(e => e.sha256 === item.sha256)
            if (!item || same[0] !== item || pending.has(file)) throw Error('Missing, duplicate or aliased ' + file)
            pending.set(file, proof)
            if (votes) continue
            fs.writeFileSync(path.join(out, 'before-' + file), original)
            fs.writeFileSync(path.join(out, file), result)
            const aliases = study ? [] : same.slice(1).map(e => e.name)
            const hud = ['before', 'after'].map(side => proof.revision + '-' + side + '.png')
            rows.push({ group, file, variant, aliases, crop, title: layout.title, detail: layout.detail,
                hud: hud.every(f => fs.existsSync(path.join(out, f))) ? hud : null,
                revision: proof.revision, approved: approved[file]?.revision === proof.revision })
        }
    }
    if (votes) {
        const seen = new Set()
        for (const { file, revision, vote } of decisions) {
            if (seen.has(file) || !pending.has(file) || pending.get(file).revision !== revision)
                throw Error('Invalid or stale vote for ' + file)
            seen.add(file)
            if (vote === 'yes') approved[file] = pending.get(file)
            else if (['revise', 'no'].includes(vote) && approved[file]?.revision === revision) delete approved[file]
        }
        fs.writeFileSync(approvals, JSON.stringify(approved, null, 2) + '\n')
        return
    }
    const key = digest(rows.map(row => row.revision).sort())
    const selection = ['before', 'after'].map(side => key + '-selection-' + side + '.png')
    const html = fs.readFileSync(path.join(__dirname, 'portrait_review.html'), 'utf8')
        .replace('/*SELECTION*/', JSON.stringify(selection.every(f => fs.existsSync(path.join(out, f))) ? selection : null))
    fs.writeFileSync(path.join(out, 'proofs.json'), JSON.stringify(Object.fromEntries(pending), null, 2))
    fs.writeFileSync(path.join(out, 'index.html'), html.replace('/*ROWS*/', () => JSON.stringify(rows).replaceAll('<', '\\u003c')))
    console.log(rows.length, 'portraits in', out, '\nSelection capture key:', key)
}

function build(batch, dest) {
    const approved = read(approvals)
    for (const [file, expected] of Object.entries(approved)) {
        const name = file.slice(10, -4)
        const layout = Object.values(layouts).find(l => Object.hasOwn(l.variants, name))
        if (!layout) throw Error('Missing portrait layout for ' + file)
        const rendered = render(batch, name, layout, expected)
        if (rendered.file !== file || rendered.proof.revision !== expected.revision)
            throw Error('Review changed portrait before packing: ' + file)
        fs.writeFileSync(path.join(dest, file), rendered.result)
    }
}

module.exports = { build }
if (require.main === module) {
    const [, , action, checkout = root, votes] = process.argv
    if (action === 'review') review(checkout, null, votes === '--teague' ? 'teague' : null)
    else if (action === 'approve' && votes) review(checkout, votes, process.argv[5] === '--teague' ? 'teague' : null)
    else throw Error('Use review [source checkout] or approve <source checkout> <votes.json>')
}
