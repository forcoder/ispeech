#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 ④ AC-3.7 / 3.12 清基线复跑（vc13 / 1.6，MRR-W29 真机）。

## 上一轮 ④ 判 fail 的真因（不是功能缺陷）

`klqt` 在**用户词库**里被前几轮复跑污染成了三条带不同次数的条目：

```
五笔｜klqt → 中国银行 ×13     weight = 120+13*10 = 250, +USER_BOOST(100000)
五笔｜klqt → 喂猪   ×4      weight = 160,         +100000
五笔｜klqt → 喂猫   ×1      weight = 130,         +100000
```

`CandidateRanking.comparator` 同档同码时按 **weight 降序**（`LookupEngine.kt:76`），
于是「学到的词」排在 index 2——这是权重规则的正确结果，不是 AC-3.7 的回归。
AC-3.7 的前提是「已学「喂猫」、同码只有系统词库那两条」，所以必须先把用户词库里的
`中国银行` / `喂猪` 两条测试残留删掉（正是 AC-3.10 已验过的单条删除路径），
让同码两条回到系统词库（`wubi86.dict:klqt 中国银行 62857 / 喂猪 54507`），
再连拼学出 `喂猫`，此时 index 0 应当是 `喂猫`、原两条仍在候选里。

用法: python3 scripts/qa/voca657/ac37_clean_baseline.py <outdir>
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
OUT = sys.argv[1] if len(sys.argv) > 1 else "qa-evidence/voca657-vc13-final"
ENTRY = re.compile(r"^(拼音|五笔)｜(\S+?) → (\S+) ×(\d+)$")

DROP = {("klqt", "中国银行"), ("klqt", "喂猪")}   # 只清这两条测试残留


def sh(*a, timeout=45):
    r = subprocess.run([ADB, "-s", S] + [str(x) for x in a],
                       capture_output=True, timeout=timeout)
    return (r.stdout or b"").decode("utf-8", "replace")


def dump():
    sh("shell", "uiautomator", "dump", "/sdcard/_d.xml")
    return sh("shell", "cat", "/sdcard/_d.xml")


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


def T(n):
    return (n.get("text") or "").strip()


def log(*a):
    print(*a, flush=True)


def open_dict_page():
    sh("shell", "am", "start", "-n", PKG + "/com.ispeech.settings.MainActivity")
    time.sleep(2.4)
    for _ in range(3):
        ns = nodes(dump())
        if any("中文输入法" == T(n) for n in ns):
            break
        hit = [n for n in ns if T(n) == "键盘与输入"]
        if hit and hit[0].get("_c"):
            sh("shell", "input", "tap", str(hit[0]["_c"][0]), str(hit[0]["_c"][1]))
            time.sleep(2.2)
        else:
            time.sleep(1.4)
    # 滚到用户词库区
    for _ in range(12):
        sh("shell", "input", "swipe", "800", "700", "800", "2200", "220")
        time.sleep(0.5)
    time.sleep(0.6)


def dict_entries():
    open_dict_page()
    seen, order = set(), []
    for _ in range(14):
        for n in nodes(dump()):
            t = T(n)
            m = ENTRY.match(t)
            if m and t not in seen:
                seen.add(t)
                order.append(t)
        sh("shell", "input", "swipe", "800", "2200", "800", "900", "300")
        time.sleep(0.9)
    return order


def delete_row(code, text, shot_prefix):
    """逐屏找目标行，按行文字 y 中心挑最近的「删除」并即时点击（不缓存坐标）。"""
    for page in range(14):
        xml = dump()
        items = [(T(n), n.get("_c")) for n in nodes(xml) if T(n) and n.get("_c")]
        rows = [c for t, c in items if ENTRY.match(t) and code in t and text in t]
        dels = [c for t, c in items if t == "删除"]
        if rows:
            if not dels:
                sh("shell", "input", "swipe", "800", "2200", "800", "900", "300")
                time.sleep(0.9)
                continue
            ry = rows[0][1]
            best = min(dels, key=lambda c: abs(c[1] - ry))
            sh("shell", "screencap", "-p", "/sdcard/_b.png")
            subprocess.run([ADB, "-s", S, "pull", "/sdcard/_b.png",
                            os.path.join(OUT, "%s-before.png" % shot_prefix)], capture_output=True)
            sh("shell", "input", "tap", str(best[0]), str(best[1]))
            time.sleep(1.8)
            after = [T(n) for n in nodes(dump())]
            gone = not any(ENTRY.match(t) and code in t and text in t for t in after)
            sh("shell", "screencap", "-p", "/sdcard/_a.png")
            subprocess.run([ADB, "-s", S, "pull", "/sdcard/_a.png",
                            os.path.join(OUT, "%s-after.png" % shot_prefix)], capture_output=True)
            return bool(gone)
        sh("shell", "input", "swipe", "800", "2200", "800", "900", "300")
        time.sleep(0.9)
    return False


def host():
    for _ in range(8):
        f = sh("shell", "dumpsys", "window").split("mCurrentFocus=")[-1].split("\n")[0]
        if "com.ispeech.ime" in f:
            sh("shell", "input", "keyevent", "4")
            time.sleep(1.1)
            continue
        sh("shell", "am", "force-stop", "com.huawei.contacts")
        sh("shell", "am", "start", "-a", "android.intent.action.INSERT",
           "-t", "vnd.android.cursor.dir/contact")
        time.sleep(3.0)
        if "ContactEditor" in sh("shell", "dumpsys", "window").split("mCurrentFocus=")[-1].split("\n")[0]:
            sh("shell", "input", "tap", "845", "699")
            time.sleep(1.8)
            return True
        sh("shell", "input", "keyevent", "4")
        time.sleep(0.8)
    return False


def type_only(s):
    sh("shell", "input", "keyevent", " ".join(str(CODE[c]) for c in s))
    time.sleep(0.9)


def pick(idx=0):
    sh("shell", "input", "keyevent", str(8 + idx))
    time.sleep(0.9)


def field_text():
    for _ in range(3):
        eds = [n for n in nodes(dump()) if n.get("class", "").endswith("EditText")]
        foc = [n for n in eds if n.get("focused") == "true"]
        for n in (foc or eds):
            t = T(n)
            if t:
                return t
        time.sleep(0.6)
    return ""


def main():
    os.makedirs(OUT, exist_ok=True)
    R = {"serial": S, "steps": []}

    before = dict_entries()
    R["N_before"] = len(before)
    R["klqt_before"] = [e for e in before if "klqt" in e]
    log("N_before=%d klqt=%s" % (len(before), R["klqt_before"]))

    # 1) 清掉用户词库里的测试残留（AC-3.10 已验过的单条删除路径）
    R["deleted"] = {}
    for code, text in sorted(DROP):
        open_dict_page()
        ok = delete_row(code, text, "ac37-%s" % text)
        R["deleted"]["%s→%s" % (code, text)] = ok
        log("delete %s→%s = %s" % (code, text, ok))

    after = dict_entries()
    R["N_after_delete"] = len(after)
    R["klqt_after_delete"] = [e for e in after if "klqt" in e]
    log("N_after=%d klqt=%s" % (len(after), R["klqt_after_delete"]))

    # 2) 连拼学出「喂猫」：喂 klge + 猫 qtal
    if not host():
        R["learn"] = "host fail"
    else:
        sh("shell", "logcat", "-c")
        type_only("klge")
        pick(0)
        type_only("qtal")
        pick(0)
        time.sleep(1.2)
        lg = [l for l in sh("shell", "logcat", "-d", "-v", "time").splitlines()
              if "phrase_learn" in l]
        R["learn_log"] = lg
        R["learn_field"] = field_text()
        log("learn:", lg)

    # 3) 新输入框 klqt：逐 index 上屏回读候选序 + index0 截图
    seq = []
    for idx in range(4):
        if not host():
            break
        type_only("klqt")
        if idx == 0:
            sh("shell", "screencap", "-p", "/sdcard/_c.png")
            subprocess.run([ADB, "-s", S, "pull", "/sdcard/_c.png",
                            os.path.join(OUT, "ac37-klqt-cand0.png")], capture_output=True)
        pick(idx)
        t = field_text()
        if not t or t == "klqt":
            break
        seq.append(t)
    R["cand_seq"] = seq
    R["cand0_is_learned"] = bool(seq) and seq[0] == "喂猫"
    R["originals_present"] = ("中国银行" in seq) and ("喂猪" in seq)
    R["verdict"] = "pass" if (R["cand0_is_learned"] and R["originals_present"]) else "fail"
    json.dump(R, open(os.path.join(OUT, "ac37.json"), "w"), ensure_ascii=False, indent=1)
    log(json.dumps(R, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())