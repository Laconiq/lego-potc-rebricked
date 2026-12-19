// Render the approved prints on the build machine. Keep game images out of the SVG sources.
// The compass uses its original background. The four icons use the HD batch.
const fs = require('node:fs')
const path = require('node:path')
const root = path.resolve(__dirname, '..')
const { chromium } = require(require.resolve('playwright', { paths: [path.join(root, 'build')] }))
const art = path.join(root, 'assets', 'props')
const source = path.join(root, 'extracted', 'ui')
const model = process.argv[2] || 'realesrgan-x4plus-anime'
const dest = path.join(source, model, 'prints')

async function build() {
    const browser = await chromium.launch({ channel: 'msedge', headless: true })
    try {
        const page = await browser.newPage()
        fs.mkdirSync(dest, { recursive: true })
        for (const file of fs.readdirSync(art).filter(f => f.endsWith('.svg'))) {
            const name = path.basename(file, '.svg') + '.png'
            let svg = fs.readFileSync(path.join(art, file), 'utf8')
            if (svg.includes('source.png')) {
                const batch = name === 'props-compass_base.png' ? 'original' : model
                const base = fs.readFileSync(path.join(source, batch, name), 'base64')
                svg = svg.replaceAll('source.png', 'data:image/png;base64,' + base)
            }
            const png = await page.evaluate(async data => {
                const image = new Image()
                image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(data)
                await image.decode()
                const canvas = document.createElement('canvas')
                canvas.width = image.naturalWidth
                canvas.height = image.naturalHeight
                canvas.getContext('2d').drawImage(image, 0, 0)
                return canvas.toDataURL().split(',')[1]
            }, svg)
            fs.writeFileSync(path.join(dest, name), Buffer.from(png, 'base64'))
        }
        require('node:child_process').execFileSync('python', ['-B', 'tools/teague_art.py'], { cwd: root, stdio: 'inherit' })
        require('./portraits.cjs').build(path.join(source, model), dest)
    } finally {
        await browser.close()
    }
}

build().catch(error => {
    console.error(error)
    process.exitCode = 1
})
