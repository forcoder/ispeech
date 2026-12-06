// VOCA-930 SIT 发布巡检（真实 Google Chrome，channel: 'chrome'）
// 本单交付是 Android 输入法（无 Web 前端面），后端 = 应用内 csBaby 同步 / AI 建议所依赖的
// api.agentai0.com。故 Chrome 段巡检后端可达性与方法契约，界面段由 run_patrol.sh（adb+uiautomator）覆盖。
const { chromium } = require('/Users/cookie/.bun/install/cache/playwright-core/1.58.2@@@1')
const fs = require('node:fs')
const path = require('node:path')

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
  const browser = await chromium.launch({
    headless: true,
    channel: 'chrome',
    // 本机策略会把明文 http 升级成 https 并前端拦截（ERR_BLOCKED_BY_CLIENT）；
    // 关掉升级/安全浏览后与 curl 读数一致（已实测 http://neverssl.com/ 同现象）。
    args: ['--no-first-run', '--no-default-browser-check', '--disable-features=HttpsUpgrades,HttpsFirstBalancedModeAutoEnable,HttpsFirstModeV2'],
  })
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
      row.bodyLen = (await page.evaluate(() => document.body.innerText.trim().length))
      row.head = (await page.evaluate(() => document.body.innerText.trim().slice(0, 160)))
      row.rendered = row.bodyLen > 0
    } catch (e) {
      row.error = String(e).slice(0, 160)
      row.rendered = false
    }
    row.consoleErrs = consoleErrs
    row.pageErrs = pageErrs
    row.http4xx5xx = http4xx5xx
    const shot = path.join(OUT, 'shots', (r.path === '/' ? '_root' : r.path.replace(/\W+/g, '_')) + '.png')
    try { await page.screenshot({ path: shot, fullPage: false }); row.shot = shot } catch {}
    rows.push(row)
    await page.close()
  }
  const result = {
    base: BASE,
    ranAt: new Date().toISOString(),
    browser: `Google Chrome ${browser.version()} (channel chrome, headless)`,
    rows,
  }
  fs.writeFileSync(path.join(OUT, 'patrol.json'), JSON.stringify(result, null, 2))
  await browser.close()
  for (const r of rows) {
    console.log(`${String(r.http ?? 'ERR').padEnd(4)} ${r.name.padEnd(6)} bodyLen=${String(r.bodyLen ?? 0).padEnd(4)} pageErr=${r.pageErrs.length}  ${r.http4xx5xx.join(',')}`)
  }
})().catch(e => { console.error('FATAL', String(e).slice(0, 400)); process.exit(1) })