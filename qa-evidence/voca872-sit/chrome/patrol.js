// VOCA-872 发布后真实 Chrome 巡检（node playwright，channel=chrome）。
// 与 patrol.py 同口径：本产品唯一联网面 api.agentai0.com 六端点。
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const URLS = [
  ['/', 'http://api.agentai0.com/'],
  ['/api/v1/health', 'http://api.agentai0.com/api/v1/health'],
  ['/api/v1/platform/status', 'http://api.agentai0.com/api/v1/platform/status'],
  ['/api/auth/login', 'http://api.agentai0.com/api/auth/login'],
  ['/api/sync/all', 'http://api.agentai0.com/api/sync/all'],
  ['/api/ai/generate', 'http://api.agentai0.com/api/ai/generate'],
];

(async () => {
  const out = { chrome_version: null, pages: [] };
  // 本机 Chrome 158 默认开启 HTTPS-First 升级，会把 http://api.agentai0.com 的明文探测
  // 在客户端直接拦成 ERR_BLOCKED_BY_CLIENT（实测）。关掉升级特性后按交付基线用明文访问。
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: ['--disable-features=HttpsFirstModeV2,HttpsUpgrades,HttpsFirstBalancedModeAutoEnable'],
  });
  out.chrome_version = browser.version();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  for (const [name, url] of URLS) {
    const pg = await ctx.newPage();
    const rec = { path: name, url, status: null, console_errors: [], pageerrors: [], responses_4xx_5xx: [] };
    pg.on('response', r => { if (r.status() >= 400) rec.responses_4xx_5xx.push(`${r.status()} ${r.url()}`); });
    pg.on('console', m => { if (m.type() === 'error') rec.console_errors.push(`error: ${m.text()}`.slice(0, 160)); });
    pg.on('pageerror', e => rec.pageerrors.push(String(e).slice(0, 160)));
    try {
      const resp = await pg.goto(url, { waitUntil: 'domcontentloaded', timeout: 25000 });
      rec.status = resp ? resp.status() : null;
    } catch (e) { rec.goto_error = String(e).slice(0, 200); }
    try {
      rec.body_len = await pg.evaluate(() => document.body ? document.body.innerText.length : 0);
      rec.title = await pg.title();
      rec.body_snippet = await pg.evaluate(() => document.body ? document.body.innerText.slice(0, 120) : '');
      rec.menu_items = await pg.evaluate(() => Array.from(document.querySelectorAll('header a, nav a, [role="navigation"] a'))
        .filter(a => a.offsetParent !== null)
        .map(a => ({ text: (a.innerText || '').trim().slice(0, 40), href: a.getAttribute('href') }))
        .filter(x => x.text));
    } catch (e) { rec.eval_error = String(e).slice(0, 150); }
    const shot = path.join('shots', (name.replace(/^\/|\/$/g, '').replace(/\//g, '_') || '_') + '.png');
    try { await pg.screenshot({ path: shot, fullPage: true }); } catch (e) { rec.shot_error = String(e).slice(0, 120); }
    rec.shot = shot;
    out.pages.push(rec);
    await pg.close();
  }
  await browser.close();
  fs.writeFileSync('patrol.json', JSON.stringify(out, null, 2) + '\n');
  console.log(`chrome ${out.chrome_version}`);
  for (const p of out.pages) console.log(`${p.path} status=${p.status} body_len=${p.body_len} pageerrors=${p.pageerrors.length} console=${p.console_errors.length} 4xx=${p.responses_4xx_5xx.length} menu=${(p.menu_items||[]).length}`);
})().catch(e => { console.error(e); process.exit(1); });
