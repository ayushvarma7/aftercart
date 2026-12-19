// Renders the walkthrough frame by frame: node video/walkthrough/render.mjs <html> <outDir> [fps] [workers]
// The page exposes window.seek(t) and window.TOTAL; every frame is a deterministic screenshot.
import { createRequire } from 'node:module'
import path from 'node:path'
import fs from 'node:fs'
import { pathToFileURL } from 'node:url'

const require = createRequire(import.meta.url)
const { chromium } = require(path.resolve(import.meta.dirname, '../../web/node_modules/playwright'))

const [html, outDir, fpsArg = '30', workersArg = '4', fromArg, toArg] = process.argv.slice(2)
const fps = Number(fpsArg)
const workers = Number(workersArg)
fs.mkdirSync(outDir, { recursive: true })

const browser = await chromium.launch()
const probe = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
await probe.goto(pathToFileURL(path.resolve(html)).href)
await probe.evaluate(() => document.fonts.ready)
const total = await probe.evaluate(() => window.TOTAL)
await probe.close()
const frames = Math.round(total * fps)
const a = fromArg ? Number(fromArg) : 0
const b = toArg ? Math.min(Number(toArg), frames) : frames
console.log(`total ${total}s, frames ${a}..${b}`)

async function worker(k) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(pathToFileURL(path.resolve(html)).href)
  await page.evaluate(() => document.fonts.ready)
  for (let f = a + k; f < b; f += workers) {
    await page.evaluate((t) => window.seek(t), f / fps)
    await page.screenshot({
      path: path.join(outDir, `f_${String(f).padStart(5, '0')}.jpg`),
      type: 'jpeg',
      quality: 92,
    })
    if (f % 300 === k) console.log('frame', f, '/', frames)
  }
  await page.close()
}
await Promise.all(Array.from({ length: workers }, (_, k) => worker(k)))
await browser.close()
