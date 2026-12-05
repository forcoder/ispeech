#!/usr/bin/env python3
"""VOCA-885 发布后真实 Chrome 巡检：本产品唯一联网面 api.agentai0.com。"""
import json, os
from playwright.sync_api import sync_playwright

URLS = [
    ("/", "http://api.agentai0.com/"),
    ("/api/v1/health", "http://api.agentai0.com/api/v1/health"),
    ("/api/v1/platform/status", "http://api.agentai0.com/api/v1/platform/status"),
    ("/api/auth/login", "http://api.agentai0.com/api/auth/login"),
    ("/api/sync/all", "http://api.agentai0.com/api/sync/all"),
    ("/api/ai/generate", "http://api.agentai0.com/api/ai/generate"),
]
out = {"chrome_version": None, "pages": []}
with sync_playwright() as p:
    # Chrome 需要可写的 macOS 临时目录才能建 ProcessSingleton，否则 exit 21。
    import tempfile
    prof = tempfile.mkdtemp(prefix="patrol885-")
    # 用 persistent context 承载 user-data-dir（launch 不接受该参数）。
    ctx0 = p.chromium.launch_persistent_context(prof, channel="chrome", headless=True,
                          args=["--no-first-run", "--no-default-browser-check",
                                "--disable-dev-shm-usage"])
    out["chrome_version"] = ctx0.browser.version if ctx0.browser else None
    ctx = ctx0
    for name, url in URLS:
        pg = ctx.new_page()
        rec = {"path": name, "url": url, "console_errors": [], "pageerrors": [], "responses_4xx_5xx": []}
        pg.on("response", lambda r: rec["responses_4xx_5xx"].append(f"{r.status} {r.url}") if r.status >= 400 else None)
        pg.on("console", lambda m: rec["console_errors"].append(f"{m.type}: {m.text}"[:160]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: rec["pageerrors"].append(str(e)[:160]))
        try:
            resp = pg.goto(url, wait_until="domcontentloaded", timeout=25000)
            rec["status"] = resp.status if resp else None
        except Exception as e:
            rec["status"] = None
            rec["goto_error"] = str(e)[:200]
        try:
            rec["body_len"] = pg.evaluate("document.body ? document.body.innerText.length : 0")
            rec["title"] = pg.title()
            rec["body_snippet"] = pg.evaluate("document.body ? document.body.innerText.slice(0,120) : ''")
        except Exception as e:
            rec["body_len"] = 0
            rec["eval_error"] = str(e)[:150]
        shot = os.path.join("shots", (name.strip("/").replace("/", "_") or "_") + ".png")
        try:
            pg.screenshot(path=shot, full_page=True)
        except Exception as e:
            rec["shot_error"] = str(e)[:120]
        rec["shot"] = shot
        out["pages"].append(rec)
        pg.close()
    ctx0.close()
print(json.dumps(out, ensure_ascii=False, indent=2))
