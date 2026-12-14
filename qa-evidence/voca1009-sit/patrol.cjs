// VOCA-1009 SIT 发布巡检：真实 Google Chrome（channel: 'chrome'）
// 本单交付是 Android 输入法（无 Web 前端面），后端 = 应用内 csBaby 同步 / AI 建议所依赖的 api.agentai0.com。
const { chromium } = require('/Users/cookie/.bun/install/cache/playwright-core/1.58.2@@@1')
const fs = require('node:fs'), path = require('node:path')
const BASE = process.env.PATROL_BASE || 'http://api.agentai0.com'
const OUT = process.env.PATROL_OUT || path.join(__dirname, 'chrome')
fs.mkdirSync(path.join(OUT, 'shots'), { recursive: true })
const ROUTES = [
  { path: '/', name: '后端根' },
  { path: '/api/v1/health', name: '健康检查' },
  { path: '/api/v1/platform/status', name: '平台状态' },
  { path: '/api/auth/login', name: '登录' },
  { path: '/api/sync/all', name: '同步' },
  { path: '/api/ai/generate', name: 'AI 生成' },
]
;(async () => {
  const browser = await chromium.launch({ headless: true, channel: 'chrome',
    args: ['--no-first-run','--no-default-browser-check','--disable-features=HttpsUpgrades,HttpsFirstBalancedModeAutoEnable,HttpsFirstModeV2'] })
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const rows = []
  for (const r of ROUTES) {
    const page = await ctx.newPage()
    const consoleErrs = [], pageErrs = [], http4xx5xx = []
    page.on('console', m => { if (m.type() === 'error') consoleErrs.push(m.text().slice(0, 140)) })
    page.on('pageerror', e => pageErrs.push(String(e).slice(0, 140)))
    page.on('response', x => { if (x.status() >= 400 && !x.url().includes('favicon')) http4xx5xx.push(`${x.status()} ${x.url().replace(BASE, '')}`) })
    const row = { name: r.name, path: r.path }
    try {
      const resp = await page.goto(BASE + r.path, { waitUntil: 'load', timeout: 30000 })
      row.http = resp ? resp.status() : null
      row.bodyLen = await page.evaluate(() => document.body.innerText.trim().length)
      row.head = await page.evaluate(() => document.body.innerText.trim().slice(0, 160))
    } catch (e) { row.error = String(e).slice(0, 160); row.bodyLen = null }
    row.consoleErrs = consoleErrs; row.pageErrs = pageErrs; row.http4xx5xx = http4xx5xx
    const shot = path.join(OUT, 'shots', (r.path === '/' ? '_root' : r.path.replace(/\W+/g, '_')) + '.png')
    try { await page.screenshot({ path: shot }); row.shot = shot } catch {}
    rows.push(row); await page.close()
  }
  fs.writeFileSync(path.join(OUT, 'patrol.json'), JSON.stringify({ base: BASE, ranAt: new Date().toISOString(), browser: `Google Chrome ${browser.version()} (channel chrome, headless)`, rows }, null, 2))
  await browser.close()
  console.log(JSON.stringify(rows.map(r => ({ path: r.path, http: r.http, bodyLen: r.bodyLen, pageErrs: r.pageErrs.length }))))
})()
