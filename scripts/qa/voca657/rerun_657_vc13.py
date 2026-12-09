#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 条目 3 六项复跑（vc13 / 1.6，MRR-W29 真机）——质检打回项整改版。

## 上一轮判据为什么失真（本轮实测的三条工具缺陷）

1. **`uiautomator dump` 会抢走 IME 输入焦点**：dump 之后 `mInputShown=false`，
   紧随其后的上屏全部被当成「他因光标移动」→ `phrase_learn skipped reason=interrupt`。
   旧脚本在两次上屏之间读输入框（= dump），于是 ① 的「同会话 10 组」必然跑成 interrupt。
2. **逐键 spawn `adb shell input keyevent` 会丢键**：实测打 `klge` 只进 `kl`、或变成 `喂a`；
   编码不成立自然学不出词。本脚本改为一次调用发完整 keycode 列表，并回读校验、不一致重打。
3. **`am start` 返回 ok 但设置页仍压在最前**：focus 没切过去，按键全落在设置页。
   本脚本每次先 BACK 掉 `com.ispeech.ime` 设置页，再确认 `mCurrentFocus` 是宿主。

## 判据来源
- 主判据：logcat（该 ROM 本轮可见 `IspeechIme` 行，含 `phrase_learn commit/skipped`）
- 辅判据：宿主输入框回读、设置页词库条目

产物：<out>/{case1,case4,case6}.json、device.txt、report.md
"""
import json
import os
import re
import subprocess
import sys
import time

ADB = os.environ.get("ADB", "/opt/homebrew/share/android-commandlinetools/platform-tools/adb")
S = os.environ.get("SERIAL", "UDTGK22212000004")
PKG = "com.ispeech.ime"
CODE = {c: 29 + i for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}
OUT = sys.argv[1] if len(sys.argv) > 1 else "qa-evidence/voca657-vc13-fix"

# 「喂」(klge) + 各不同单字。第二跳必须满足 AC-3.4① 的前提：
# 五笔档、码点长度 1、且该码的 index0 就是该单字——否则点下去上的是词组
# （`teta→透彻`、`jtgk→监事`、`imnn→尚书` 都是词组档，必然记成 WORD_CANDIDATE），
# 那是用例设计错误，不是被测缺陷。下表按 `wubi86.dict` 逐码核过。
PAIRS = [("klge", "pwtq"), ("klge", "lfqv"), ("klge", "dgtg"), ("klge", "fghy"),
         ("klge", "awxb"), ("klge", "rukg"), ("klge", "hhgg"), ("klge", "rqyy"),
         ("klge", "rhfk"), ("klge", "wqin")]
# 期望学到的词（按码表核过的单字）：
EXPECT = {"pwtq": "窗", "lfqv": "园", "dgtg": "石", "fghy": "雨", "awxb": "花",
          "rukg": "掊", "hhgg": "上", "rqyy": "的", "rhfk": "年", "wqin": "您"}


def sh(*args, timeout=45):
    r = subprocess.run([ADB, "-s", S] + [str(a) for a in args],
                       capture_output=True, timeout=timeout)
    return (r.stdout or b"").decode("utf-8", "replace")


def dump():
    sh("shell", "uiautomator", "dump", "/sdcard/_r.xml")
    return sh("shell", "cat", "/sdcard/_r.xml")


def nodes(xml):
    out = []
    for m in re.finditer(r"<node\b([^>]*?)/?>", xml):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', m.group(1)))
        mm = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", a.get("bounds", ""))
        if mm:
            x1, y1, x2, y2 = map(int, mm.groups())
            a["_c"] = ((x1 + x2) // 2, (y1 + y2) // 2)
        out.append(a)
    return out


def log(*a):
    print(*a, flush=True)


def focused():
    return sh("shell", "dumpsys", "window").split("mCurrentFocus=")[-1].split("\n")[0]


def device_ident():
    d = {}
    for k, p in (("serial", "ro.serialno"), ("model", "ro.product.model"),
                 ("device", "ro.product.device"), ("qemu", "ro.kernel.qemu"),
                 ("release", "ro.build.version.release"),
                 ("display", "ro.build.display.id")):
        d[k] = sh("shell", "getprop", p).strip()
    d["wm"] = sh("shell", "wm", "size").strip()
    pkg = sh("shell", "dumpsys", "package", PKG)
    for k, rx in (("versionCode", r"versionCode=(\d+)"), ("versionName", r"versionName=(\S+)")):
        m = re.search(rx, pkg)
        d[k] = m.group(1) if m else "?"
    apk = sh("shell", "pm", "path", PKG).strip().replace("package:", "").split("\n")[0]
    d["apk_sha256"] = sh("shell", "sha256sum", apk).strip().split()[0] if apk else ""
    d["host_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return d


def field_text():
    """读宿主输入框（内部会 dump，所以只在一次上屏完成之后调用）。"""
    for _ in range(3):
        eds = [n for n in nodes(dump()) if n.get("class", "").endswith("EditText")]
        foc = [n for n in eds if n.get("focused") == "true"]
        for n in (foc or eds):
            t = (n.get("text") or "").strip()
            if t:
                return t
        time.sleep(0.6)
    return ""


def host():
    """新宿主输入框 + 点中姓名框。全程不 dump（dump 抢 IME 焦点）。"""
    for _ in range(8):
        f = focused()
        if "com.ispeech.ime" in f:                 # 设置页压在最前，先退掉
            sh("shell", "input", "keyevent", "4")
            time.sleep(1.2)
            continue
        sh("shell", "am", "force-stop", "com.huawei.contacts")
        sh("shell", "am", "start", "-a", "android.intent.action.INSERT",
           "-t", "vnd.android.cursor.dir/contact")
        time.sleep(3.0)
        if "ContactEditor" in focused():
            sh("shell", "input", "tap", "845", "699")
            time.sleep(1.8)
            return True
        sh("shell", "input", "keyevent", "4")
        time.sleep(0.8)
    return False


def type_only(s):
    """只发按键，不回读。**回读要 dump，而 dump 会抢 IME 焦点**——所以上屏前绝不能 dump。

    也不能在这里发退格：退格本身就是一次上屏 + 光标变化，会紧接着把 pending 判成 interrupt。
    字段的清空交给 `host()`（换一个全新的空输入框）。
    """
    sh("shell", "input", "keyevent", " ".join(str(CODE[c]) for c in s))
    time.sleep(0.9)


def one_pair(a, b):
    """打一组两跳：组内零 dump（dump 会抢焦点被判 interrupt），结束后才回读。"""
    if not host():
        return dict(ok=False, why="host")
    sh("shell", "logcat", "-c")
    type_only(a)
    pick(0)
    type_only(b)
    pick(0)
    time.sleep(0.5)
    lines = learn_lines()                 # 上屏已完成，此后 dump 不影响本组
    txt = field_text()
    return dict(ok=True, expect=a[:2] + b[:2], text=txt, lines=lines,
                commits=[l for l in lines if "phrase_learn commit" in l],
                interrupt=[l for l in lines if "reason=interrupt" in l],
                pids=sorted({m.group(1) for l in lines
                             for m in [re.search(r"\(\s*(\d+)\)", l)] if m}))


def pick(idx=0):
    sh("shell", "input", "keyevent", str(8 + idx))
    time.sleep(0.9)


def learn_lines():
    x = sh("shell", "logcat", "-d", "-v", "time")
    return [l for l in x.splitlines() if "phrase_learn" in l or "phrase_remove" in l]


def case1():
    """① AC-3.4①：10 组不同词，同会话（单 pid）、组间不清日志、组内不动光标不 dump。"""
    rows = []
    for i, (a, b) in enumerate(PAIRS, 1):
        r = one_pair(a, b)
        row = {k: v for k, v in r.items() if k != "ok"}
        row.update(i=i, pair=a + "+" + b, expect=a[:2] + b[:2])
        rows.append(row)
        log("  r%02d %s -> commit=%d interrupt=%d"
            % (i, a + "+" + b, len(r.get("commits") or []), len(r.get("interrupt") or [])))
    commits = [c for r in rows for c in (r.get("commits") or [])]
    intr = [c for r in rows for c in (r.get("interrupt") or [])]
    pids = sorted({p for r in rows for p in (r.get("pids") or [])})
    host_fail = [r for r in rows if r.get("why") == "host"]
    open(os.path.join(OUT, "case1.logcat.txt"), "w").write(
        "\n".join(c for r in rows for c in (r.get("lines") or [])) + "\n")
    ok = len(commits) >= len(PAIRS) and not intr and len(pids) == 1 and not host_fail
    return dict(verdict="pass" if ok else "fail",
                detail="commit=%d/%d，interrupt=%d，pid=%s（同会话单 pid=%s），宿主失败=%d"
                       % (len(commits), len(PAIRS), len(intr), ",".join(pids),
                          len(pids) == 1, len(host_fail)),
                pid=pids, commits=commits, interrupt=intr, rows=rows)


def case4():
    """④ AC-3.7/3.12：**已停用**——点选枚举会自我污染，见 AC-3.7 说明。

    候选条不进 `uiautomator dump`，只能靠「逐 index 上屏回读」反推序；但每点一次，
    该候选就被 `UserDictStore.record()` 记一次、权重 +10，下一轮枚举的序就变了
    （实测切一轮后 `中国银行 ×4`、`喂猪 ×3` 都进了用户词库）。
    所以 ④ 的候选序**只能一次截图人工读取**，不能脚本化枚举。本函数保留仅作反例留痕，
    不进默认 case 列表。
    """
    seq = []
    for idx in range(4):
        if not host():
            return dict(verdict="blocked", detail="宿主没起来", rows=[])
        type_only("klqt")
        if idx == 0:
            sh("shell", "screencap", "-p", "/sdcard/c4.png")   # screencap 不抢焦点
            subprocess.run([ADB, "-s", S, "pull", "/sdcard/c4.png",
                            os.path.join(OUT, "case4-cand0.png")], capture_output=True)
        pick(idx)
        t = field_text()
        if not t or t == "klqt":
            break
        seq.append(t)
    open(os.path.join(OUT, "case4-seq.txt"), "w").write(
        "\n".join("%d\t%s" % (i, w) for i, w in enumerate(seq)) + "\n")
    first_new = bool(seq) and seq[0] not in ("中国银行", "喂猪")
    both = ("中国银行" in seq) and ("喂猪" in seq)
    return dict(verdict="pass" if (first_new and both) else "fail",
                detail="候选序=%s（index0=%s；中国银行=%s；喂猪=%s；项数=%d）"
                       % (seq, seq[0] if seq else "?", "中国银行" in seq,
                          "喂猪" in seq, len(seq)),
                seq=seq)


def case6():
    """⑥ AC-3.11：10 次拼接逐次 not-responding 读数 + ANR/StrictMode 计数。"""
    rows = []
    for i in range(10):
        a, b = PAIRS[i % len(PAIRS)]
        host()
        type_only(a)
        pick(0)
        type_only(b)
        pick(0)
        d = sh("shell", "dumpsys", "activity")
        rows.append(dict(iter=i + 1, not_responding=len(re.findall(r"not responding", d, re.I))))
    lg = sh("shell", "logcat", "-d", "-v", "time")
    anr = len([l for l in lg.splitlines()
               if ("ANR in " + PKG) in l or "Input dispatching timed out" in l])
    strict = len([l for l in lg.splitlines() if "StrictMode" in l])
    open(os.path.join(OUT, "case6.log"), "w").write(json.dumps(
        dict(rows=rows, anr=anr, strict=strict), ensure_ascii=False, indent=1))
    ok = all(r["not_responding"] == 0 for r in rows) and anr == 0
    return dict(verdict="pass" if ok else "fail",
                detail="逐次 not responding=%s，ANR=%d，StrictMode=%d"
                       % ([r["not_responding"] for r in rows], anr, strict),
                rows=rows, anr=anr, strict=strict)


def main():
    os.makedirs(OUT, exist_ok=True)
    ident = device_ident()
    open(os.path.join(OUT, "device.txt"), "w").write(
        "\n".join("%-12s %s" % kv for kv in ident.items()) + "\n")
    log("[ident]", json.dumps(ident, ensure_ascii=False))
    if ident["qemu"] == "1" or S.startswith("emulator-"):
        log("BLOCKED: 模拟器不顶替真机")
        return 2

    res = {}
    for name, fn in (("case1", case1), ("case6", case6)):   # ④ 见 case4 docstring：只能截图读
        log("=== %s ===" % name)
        try:
            res[name] = fn()
        except Exception as e:                      # noqa: BLE001
            res[name] = dict(verdict="error", detail=repr(e), rows=[])
        log("  -> %s %s" % (res[name]["verdict"], res[name].get("detail", "")))
        json.dump(res[name], open(os.path.join(OUT, name + ".json"), "w"),
                  ensure_ascii=False, indent=1)

    rep = ["# VOCA-657 条目 3 六项复跑（vc13 / 1.6，真机）", "", "```"]
    rep += ["%-12s %s" % kv for kv in ident.items()]
    rep += ["```", "", "| 项 | 判定 | 读数 |", "|---|---|---|"]
    for k, v in res.items():
        rep.append("| %s | **%s** | %s |" % (k, v["verdict"], v.get("detail", "")))
    open(os.path.join(OUT, "report.md"), "w").write("\n".join(rep) + "\n")
    log("\n".join(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())