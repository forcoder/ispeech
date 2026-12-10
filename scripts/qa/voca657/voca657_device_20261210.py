#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 条目 3 剩余项真机取证（②/⑥/④/⑤ 清空探针）。

本轮与历轮的口径差异（先说清楚，避免又被判「引用错位」）：
- 设备 `UDTGK22212000004`（MRR-W29）走独立 adb server **5099**（默认 5037 只有 emulator）。
- 该 ROM 本轮 **logcat 可见** `IspeechIme` 行（`phrase_learn commit/skipped`），
  历轮「logcat 恒 0 条」的结论在本轮不成立，故 ② 以 logcat 为主判据、词库条目为辅。
- `uiautomator dump` 会抢 IME 焦点（dump 后 `mInputShown=false`，紧随的上屏被判 interrupt），
  所以**一次学习窗口内零 dump**，上屏完成后才取证。
- 底部边缘 swipe 会触发系统返回手势，滚动一律用内容区坐标（y 1700 → 900）。

产物：<out>/{device.txt,case2.*,case6.*,case4-*.*,dict-probe.txt,interference.txt}
"""
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o
import voca657_nav as v

S = os.environ.get("SERIAL", "UDTGK22212000004")
OUT = sys.argv[1] if len(sys.argv) > 1 else "qa-evidence/voca657-20261210-mrrw29"
PAIRS = [("klge", "pwtq"), ("klge", "lfqv"), ("klge", "dgtg"), ("klge", "fghy"),
         ("klge", "awxb"), ("klge", "rukg"), ("klge", "hhgg"), ("klge", "rqyy"),
         ("klge", "rhfk"), ("klge", "wqin")]
EXPECT = {"pwtq": "窗", "lfqv": "园", "dgtg": "石", "fghy": "雨", "awxb": "花",
          "rukg": "掊", "hhgg": "上", "rqyy": "的", "rhfk": "年", "wqin": "您"}


def log(*a):
    print(*a, flush=True)


def w(name, content):
    p = os.path.join(OUT, name)
    with open(p, "w") as f:
        f.write(content if isinstance(content, str) else json.dumps(
            content, ensure_ascii=False, indent=1))
    return p


def focus():
    return o.sh(S, "shell", "dumpsys", "window").split("mCurrentFocus=")[-1].split("\n")[0].strip()


def stable(tag):
    """没我的动作却换了窗口 ⇒ 别的 run 在抢设备，立即终止取证。"""
    seen = []
    for _ in range(5):
        seen.append(focus())
        time.sleep(0.4)
    bad = [f for f in seen if ("ContactEditor" not in f and "ispeech" not in f.lower())]
    if bad:
        w("interference.txt", "tag=%s\n%s\n" % (tag, "\n".join(seen)))
        return False
    return True


def host():
    """全新空输入框（换宿主 = 清空，不用退格——退格本身会产生一次 cursor 回调）。"""
    for _ in range(8):
        f = focus()
        if "com.ispeech.ime" in f:
            o.sh(S, "shell", "input", "keyevent", "4")
            time.sleep(1.0)
            continue
        o.sh(S, "shell", "am", "force-stop", "com.huawei.contacts")
        time.sleep(0.6)
        o.sh(S, "shell", "am", "start", "-a", "android.intent.action.INSERT",
             "-t", "vnd.android.cursor.dir/contact")
        time.sleep(2.8)
        edit = [n for n in o.nodes(o.dump(S))
                if (n.get("class") or "").endswith("EditText") and n.get("_c")]
        if "ContactEditor" in focus() and edit:
            o.tap(S, *edit[0]["_c"], wait=1.6)
            return edit[0]
        o.sh(S, "shell", "input", "keyevent", "4")
        time.sleep(0.8)
    return None


def keyseq(s):
    """一次调用发完整 keycode（逐键 spawn 会丢键，实测 `klge`→`喂a`）。"""
    o.sh(S, "shell", "input", "keyevent", " ".join(str(o.CODE[c]) for c in s))
    time.sleep(0.9)


def pick(idx=0):
    o.sh(S, "shell", "input", "keyevent", str(8 + idx))
    time.sleep(0.9)


def learn_log():
    x = o.sh(S, "shell", "logcat", "-d", "-v", "time")
    return [l for l in x.splitlines() if "phrase_learn" in l or "phrase_remove" in l]


def ident():
    d = {}
    for k, p in (("serial", "ro.serialno"), ("model", "ro.product.model"),
                 ("device", "ro.product.device"), ("qemu", "ro.kernel.qemu"),
                 ("release", "ro.build.version.release"), ("display", "ro.build.display.id"),
                 ("locale", "persist.sys.locale")):
        d[k] = o.sh(S, "shell", "getprop", p).strip()
    d["wm"] = o.sh(S, "shell", "wm", "size").strip()
    d["adb_server_port"] = os.environ.get("ANDROID_ADB_SERVER_PORT", "5037")
    pkg = o.sh(S, "shell", "dumpsys", "package", o.PKG)
    d["versionCode"] = (re.search(r"versionCode=(\d+)", pkg) or [None, "?"])[1]
    d["versionName"] = (re.search(r"versionName=(\S+)", pkg) or [None, "?"])[1]
    apk = o.sh(S, "shell", "pm", "path", o.PKG).strip().replace("package:", "").split("\n")[0]
    d["apk"] = apk
    d["apk_sha256"] = o.sh(S, "shell", "sha256sum", apk).strip().split()[0] if apk else "?"
    d["host_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    d["device_date"] = o.sh(S, "shell", "date").strip()
    return d


def case2():
    """② AC-3.4②：拼首字 → 等 ≥600ms → 移开宿主光标 → 拼第二个字 → skipped reason=interrupt、词库无新增。"""
    ed = host()
    if not ed:
        return dict(verdict="blocked", detail="宿主输入框没起来")
    if not stable("case2-start"):
        return dict(verdict="blocked", detail="interference: 设备被别的 run 抢走")
    x0, y0 = ed["_c"]
    o.sh(S, "shell", "logcat", "-c")
    keyseq("klge")            # 首字「喂」
    pick(0)                   # 上屏
    time.sleep(1.0)           # 越过 SELF_WRITE_GRACE_MILLIS = 300
    # 移开宿主光标：点输入框左侧（系统手势，等价「把光标移到别处」）
    o.sh(S, "shell", "input", "tap", str(int(x0 * 0.35)), str(y0))
    time.sleep(0.8)
    keyseq("pwtq")            # 第二字「窗」
    pick(0)
    time.sleep(0.6)
    lines = learn_log()
    w("case2.logcat.txt", "\n".join(lines) + "\n")
    intr = [l for l in lines if "reason=interrupt" in l]
    commit = [l for l in lines if "phrase_learn commit" in l]
    dis = [l for l in lines if "reason=disabled" in l]
    ok = bool(intr) and not commit
    return dict(verdict="pass" if ok else "fail",
                detail="interrupt=%d commit=%d disabled=%d（期望 interrupt≥1 且 commit=0）"
                       % (len(intr), len(commit), len(dis)),
                interrupt=intr, commit=commit, disabled=dis)


def case6(iters=10):
    """⑥ AC-3.11：同一会话连拼 10 次，逐次 raw `dumpsys activity | grep -i "not responding"`。"""
    ed = host()
    if not ed:
        return dict(verdict="blocked", detail="宿主输入框没起来")
    if not stable("case6-start"):
        return dict(verdict="blocked", detail="interference")
    o.sh(S, "shell", "logcat", "-c")
    raw, rows = [], []
    for i in range(iters):
        a, b = PAIRS[i % len(PAIRS)]
        keyseq(a)
        pick(0)
        keyseq(b)
        pick(0)
        time.sleep(0.3)
        d = o.sh(S, "shell", "dumpsys", "activity")
        hits = [l for l in d.splitlines() if "not responding" in l.lower()]
        raw.append("=== iter %02d (%s+%s) ===\n%s" % (
            i + 1, a, b, "\n".join(hits) if hits else "(no match: 0 行)"))
        rows.append(dict(iter=i + 1, pair=a + "+" + b, not_responding=len(hits)))
        log("  iter %02d not_responding=%d" % (i + 1, len(hits)))
    w("case6-notresponding-raw.txt", "\n\n".join(raw) + "\n")
    lg = o.sh(S, "shell", "logcat", "-d", "-v", "time")
    w("case6.logcat.txt", lg)
    anr = [l for l in lg.splitlines()
           if ("ANR in " + o.PKG) in l or "Input dispatching timed out" in l]
    w("case6-anr.txt", "\n".join(anr) + "\n" if anr else "(0 行含 ANR in com.ispeech.ime / Input dispatching timed out)\n")
    commits = len([l for l in lg.splitlines() if "phrase_learn commit" in l])
    ok = all(r["not_responding"] == 0 for r in rows) and not anr
    return dict(verdict="pass" if ok else "fail",
                detail="10 次 not responding 全 0=%s，ANR 行=%d，期间 commit=%d"
                       % (all(r["not_responding"] == 0 for r in rows), len(anr), commits),
                rows=rows, anr=anr)


def case4():
    """④ AC-3.7/3.12：新输入框 klqt → 一次截图读候选序（不逐 index 点选，点选会自我污染）。"""
    ed = host()
    if not ed:
        return dict(verdict="blocked", detail="宿主输入框没起来")
    if not stable("case4-start"):
        return dict(verdict="blocked", detail="interference")
    keyseq("klqt")
    time.sleep(0.8)
    o.shot(S, os.path.join(OUT, "case4-klqt-cand.png"))
    xml = o.dump(S)                       # 上屏前不 dump；这里只为拿输入框回读
    w("case4-host.xml", xml)
    path = os.path.join(OUT, "case4-klqt-cand.png")
    return dict(verdict="needs-human-read", detail="候选条截图已落 %s（候选文本不进 dump，须看图读序）" % path,
                screenshot=path)


def probe_dict_clear():
    """⑤ 清空分支探针：把「用户词库」区块可用文本全量落盘，判定是否存在「清空」入口。"""
    if not v.to_dict_section():
        return dict(verdict="blocked", detail="用户词库入口不可达")
    texts = []
    for _ in range(6):
        for t, _c, _n in v.texts(o.dump(S)):
            if t not in texts:
                texts.append(t)
        o.sh(S, "shell", "input", "swipe", "800", "1800", "800", "900", "300")
        time.sleep(0.9)
    w("dict-probe.txt", "\n".join(texts) + "\n")
    cand = [t for t in texts if "清空" in t or "清除" in t or "重置" in t]
    return dict(verdict="ok" if cand else "no-clear-entry",
                detail="候选清空入口=%s；文本 %d 条已落 dict-probe.txt" % (cand, len(texts)),
                clear_candidates=cand)


def main():
    os.makedirs(OUT, exist_ok=True)
    d = ident()
    w("device.txt", "\n".join("%-16s %s" % kv for kv in d.items()) + "\n")
    log("[ident]", json.dumps(d, ensure_ascii=False))
    if d["qemu"] == "1" or S.startswith("emulator-"):
        log("BLOCKED: 模拟器不顶替真机")
        return 2
    only = sys.argv[2] if len(sys.argv) > 2 else "all"
    res = {}
    todo = [("case2", case2), ("case6", case6), ("case4", case4), ("case5probe", probe_dict_clear)]
    for name, fn in todo:
        if only != "all" and only != name:
            continue
        log("=== %s ===" % name)
        try:
            res[name] = fn()
        except Exception as e:                              # noqa: BLE001
            res[name] = dict(verdict="error", detail=repr(e))
        log("  -> %s %s" % (res[name]["verdict"], res[name].get("detail", "")))
        w(name + ".json", res[name])
    w("summary.json", res)
    return 0


if __name__ == "__main__":
    sys.exit(main())