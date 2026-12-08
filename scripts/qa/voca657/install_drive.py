#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""真机装包驱动：HarmonyOS 的「风险提示」+「ICP 备案」两段确认框必须按顺序点掉，
adb 直装会等不到确认而返回 INSTALL_FAILED_ABORTED: User rejected permissions。

本脚本把 pm install 放在后台、前台轮询 uiautomator dump，按文案点确认，
直到版本变化或超时。用法：install_drive.py <serial> <apk> [timeout_s]
"""
import os
import re
import subprocess
import sys
import time

ADB = os.environ.get("ADB", "/opt/homebrew/share/android-commandlinetools/platform-tools/adb")
PKG = "com.ispeech.ime"

# 确认按钮按优先级排列；最后一条必须在页面最底部（ICP 页要先把「已了解」勾上）
CONFIRM = ["继续安装", "安装", "确定", "同意", "仍要安装"]
ACK = ["已了解此应用未经检测", "已了解"]


def sh(serial, *args, timeout=30):
    try:
        r = subprocess.run([ADB, "-s", serial] + [str(a) for a in args],
                           capture_output=True, timeout=timeout)
        return (r.stdout or b"").decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return ""


def dump(serial):
    sh(serial, "shell", "uiautomator", "dump", "/sdcard/_drive.xml")
    return sh(serial, "shell", "cat", "/sdcard/_drive.xml")


def nodes(xml):
    out = []
    for m in re.finditer(r"<node\b([^>]*)/?>", xml):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', m.group(1)))
        b = a.get("bounds", "")
        mm = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", b)
        if mm:
            x1, y1, x2, y2 = map(int, mm.groups())
            a["_c"] = ((x1 + x2) // 2, (y1 + y2) // 2)
        out.append(a)
    return out


def txt(n):
    return (n.get("text") or "").strip()


def version(serial):
    d = sh(serial, "shell", "dumpsys", "package", PKG)
    vn = re.search(r"versionName=(\S+)", d)
    lu = re.search(r"lastUpdateTime=(\S+ \S+)", d)
    return (vn.group(1) if vn else "?"), (lu.group(1) if lu else "?")


def main():
    serial, apk = sys.argv[1], sys.argv[2]
    budget = int(sys.argv[3]) if len(sys.argv) > 3 else 300
    remote = "/data/local/tmp/" + os.path.basename(apk)
    print("push →", remote)
    sh(serial, "push", apk, remote, timeout=180)
    before = version(serial)
    print("before:", before)

    log = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".install_drive.log")
    with open(log, "w") as fh:
        proc = subprocess.Popen([ADB, "-s", serial, "shell", "pm", "install", "-r", "-t", remote],
                                stdout=fh, stderr=subprocess.STDOUT)

    t0 = time.time()
    tapped = []
    try:
        while time.time() - t0 < budget:
            time.sleep(3)
            xml = dump(serial)
            ns = nodes(xml)
            labels = [txt(n) for n in ns if txt(n)]
            # 1. 先勾「已了解…」（ICP 页的使能前提）
            ack = [n for n in ns if any(txt(n).startswith(a) for a in ACK) and n.get("_c")]
            if ack and not any(n.get("checked") == "true" for n in ack):
                x, y = ack[0]["_c"]
                print("round %.0fs ACK %r @%s" % (time.time() - t0, txt(ack[0])[:20], (x, y)))
                sh(serial, "shell", "input", "tap", str(x), str(y))
                time.sleep(2)
                continue
            # 2. 再点确认（同文案取最靠下的那个：ICP 页的真按钮在页底）
            cands = [n for n in ns if txt(n) in CONFIRM and n.get("_c")]
            if cands:
                cands.sort(key=lambda n: n["_c"][1])
                n = cands[-1]
                x, y = n["_c"]
                key = (txt(n), x, y)
                if key in tapped[-2:]:
                    # 同一按钮连点两次没进展 → 往下滑一屏再找
                    sh(serial, "shell", "input", "swipe", "800", "2000", "800", "900", "300")
                    time.sleep(2)
                    continue
                tapped.append(key)
                print("round %.0fs TAP %r @%s" % (time.time() - t0, txt(n), (x, y)))
                sh(serial, "shell", "input", "tap", str(x), str(y))
                time.sleep(3)
                continue
            if proc.poll() is not None:
                break
            if version(serial) != before:
                break
            # 页面里既有广告又有真按钮时，往下滑寻找页底按钮
            if any("ICP" in l or "备案" in l for l in labels):
                sh(serial, "shell", "input", "swipe", "800", "2100", "800", "1200", "300")
                time.sleep(1.5)
    finally:
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()

    print("pm:", open(log).read().strip())
    after = version(serial)
    print("after:", after)
    sh(serial, "shell", "rm", "-f", remote)
    return 0 if after != before else 1


if __name__ == "__main__":
    sys.exit(main())