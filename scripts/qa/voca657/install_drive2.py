#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""真机装包驱动 v2：HarmonyOS「纯净模式/ICP 备案」确认页要点两次且中间必须校验状态。

上一版失败原因（2026-12-08 实测）：直接按 bounds 中心点「已了解…」文本框，
checked 仍是 false，随后点「继续安装」只关掉了页面，pm 报
INSTALL_FAILED_ABORTED / Session was abandoned —— 等于没装。

本版：
  1. 起 pm install 后每 2s dump 一次；
  2. 见到「已了解…」行 → 点该行最左侧（勾选框位置），**再 dump 校验 checked=true**，
     没勾上就换 y 偏移重试点，最多 6 次；
  3. 确认勾上后才点「继续安装」，点完校验版本号是否真的变了；
  4. 版本没变就报「未装成」，绝不把「点了按钮」当「装成了」。
用法：install_drive2.py <serial> <apk> [budget_s]
"""
import os
import re
import subprocess
import sys
import time

ADB = os.environ.get("ADB", "/opt/homebrew/share/android-commandlinetools/platform-tools/adb")
PKG = "com.ispeech.ime"
HERE = os.path.dirname(os.path.abspath(__file__))


def sh(serial, *args, timeout=30):
    try:
        r = subprocess.run([ADB, "-s", serial] + [str(a) for a in args],
                           capture_output=True, timeout=timeout)
        return (r.stdout or b"").decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return ""


def dump(serial):
    sh(serial, "shell", "uiautomator", "dump", "/sdcard/_d2.xml")
    return sh(serial, "shell", "cat", "/sdcard/_d2.xml")


def nodes(xml):
    out = []
    for m in re.finditer(r"<node\b([^>]*)/?>", xml):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', m.group(1)))
        mm = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", a.get("bounds", ""))
        if mm:
            x1, y1, x2, y2 = map(int, mm.groups())
            a.update(_b=(x1, y1, x2, y2), _c=((x1 + x2) // 2, (y1 + y2) // 2))
        out.append(a)
    return out


def txt(n):
    return (n.get("text") or "").strip()


def ver(serial):
    d = sh(serial, "shell", "dumpsys", "package", PKG)
    m = re.search(r"lastUpdateTime=(\S+ \S+)", d)
    v = re.search(r"versionName=(\S+)", d)
    return (v.group(1) if v else "?"), (m.group(1) if m else "?")


def tap(serial, x, y):
    sh(serial, "shell", "input", "tap", str(int(x)), str(int(y)))


def main():
    serial, apk = sys.argv[1], sys.argv[2]
    budget = int(sys.argv[3]) if len(sys.argv) > 3 else 180
    remote = "/data/local/tmp/voca657_install.apk"
    sh(serial, "push", apk, remote, timeout=240)
    before = ver(serial)
    print("before:", before, flush=True)

    log = os.path.join(HERE, ".install_drive2.log")
    with open(log, "w") as fh:
        proc = subprocess.Popen([ADB, "-s", serial, "shell", "pm", "install", "-r", "-t", remote],
                                stdout=fh, stderr=subprocess.STDOUT)

    t0 = time.time()
    acked = False
    tries = 0
    while time.time() - t0 < budget:
        time.sleep(2)
        xml = dump(serial)
        ns = nodes(xml)

        # 第一页：「风险提示」→ 继续安装
        risk = [n for n in ns if txt(n) == "继续安装" and n.get("_c")]
        ack_row = [n for n in ns if txt(n).startswith("已了解") and n.get("_b")]

        if ack_row:
            r = ack_row[0]
            x1, y1, x2, y2 = r["_b"]
            cy = (y1 + y2) // 2
            if r.get("checked") == "true":
                acked = True
            elif tries < 6:
                # 勾选框在行左端；依次试几个横坐标与纵向微调
                cand = [(x1 + 40, cy), (x1 + 25, cy), (x1 + 60, y1 + 12),
                        (x1 + 40, y1 + 18), (x1 + 40, y2 - 14)]
                px, py = cand[tries % len(cand)]
                tries += 1
                print("ack tap #%d (%d,%d) row=%s" % (tries, px, py, r["_b"]), flush=True)
                tap(serial, px, py)
                time.sleep(1.5)
                continue
            # 已勾上 → 点页底继续安装（取最靠下的那个）
            if acked and risk:
                risk.sort(key=lambda n: n["_c"][1])
                x, y = risk[-1]["_c"]
                print("continue-install tap (%d,%d)" % (x, y), flush=True)
                tap(serial, x, y)
                time.sleep(4)
                if ver(serial) != before:
                    break
                acked = False
                tries = 0
                continue
            continue

        if risk and not ack_row:
            # 单纯的风险提示页，无勾选框
            risk.sort(key=lambda n: n["_c"][1])
            x, y = risk[-1]["_c"]
            print("risk-page continue tap (%d,%d)" % (x, y), flush=True)
            tap(serial, x, y)
            time.sleep(3)
            continue

        if proc.poll() is not None:
            break
        if ver(serial) != before:
            break

    try:
        proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        proc.kill()
    pm = open(log).read().strip()
    print("pm:", pm, flush=True)
    after = ver(serial)
    print("after:", after, flush=True)
    sh(serial, "shell", "rm", "-f", remote)
    ok = after != before
    print("INSTALLED" if ok else "NOT_INSTALLED", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())