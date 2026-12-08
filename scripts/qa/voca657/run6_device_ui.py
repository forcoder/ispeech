#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 条目 3 六项真机复跑（logcat 被 ROM 抑制 → 词库条目数为第一判据）。

判据来源：docs/requirements/VOCA-65-acceptance.md AC-3.4/3.7/3.8/3.10/3.11/3.12
取证：设置 → 键盘与输入 → 用户词库 全量枚举（前后对比）+ 候选序按数字键上屏枚举 + 截图
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o

S = sys.argv[1] if len(sys.argv) > 1 else "UDTGK22212000004"
OUT = sys.argv[2] if len(sys.argv) > 2 else "qa-evidence/voca657-ui-6cases"
os.makedirs(OUT, exist_ok=True)
R = {}
LOG = open(os.path.join(OUT, "run.log"), "w")


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n")
    LOG.flush()


def identity():
    d = {
        "serial": o.sh(S, "shell", "getprop", "ro.serialno").strip(),
        "model": o.sh(S, "shell", "getprop", "ro.product.model").strip(),
        "qemu": o.sh(S, "shell", "getprop", "ro.kernel.qemu").strip(),
        "release": o.sh(S, "shell", "getprop", "ro.build.version.release").strip(),
        "display": o.sh(S, "shell", "getprop", "ro.build.display.id").strip(),
        "wm": o.sh(S, "shell", "wm", "size").strip(),
    }
    pkg = o.sh(S, "shell", "dumpsys", "package", o.PKG)
    d["versionCode"] = (re.search(r"versionCode=(\d+)", pkg) or ["", "?"])[1]
    d["versionName"] = (re.search(r"versionName=(\S+)", pkg) or ["", "?"])[1]
    d["lastUpdate"] = (re.search(r"lastUpdateTime=(\S+ \S+)", pkg) or ["", "?"])[1]
    apk = o.sh(S, "shell", "pm", "path", o.PKG).strip().replace("package:", "").split("\n")[0]
    d["apk"] = apk
    d["apk_sha256"] = o.sh(S, "shell", "sha256sum", apk).strip().split()[0] if apk else ""
    d["host_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    log("[identity] " + json.dumps(d, ensure_ascii=False))
    return d


def count():
    e = o.dict_entries(S)
    log("[dict] N=%d" % len(e))
    return e


def pair(a, b, gap=0.9, move_cursor=False, panel=False):
    """同一会话内拼 a → 上屏 → (可选移动光标/切面板) → 拼 b → 上屏。返回 (char1, char2)。"""
    o.fresh_host(S)
    o.clear_field(S)
    o.type_code(S, a)
    o.sh(S, "shell", "input", "keyevent", "8")      # 候选 1 上屏
    time.sleep(gap)
    c1 = o.field_text(S)
    if move_cursor:
        o.sh(S, "shell", "input", "keyevent", "21")  # DPAD_LEFT
        time.sleep(0.5)
    if panel:
        o.sh(S, "shell", "input", "keyevent", "3")   # HOME 退出宿主 → 视为切离面板
        time.sleep(0.8)
        o.sh(S, "shell", "am", "start", "-a", "android.intent.action.INSERT",
             "-t", "vnd.android.cursor.dir/contact")
        time.sleep(2.2)
        eds = [n for n in o.nodes(o.dump(S)) if n.get("class", "").endswith("EditText") and n.get("_c")]
        if eds:
            o.tap(S, *eds[0]["_c"], wait=1.2)
    o.type_code(S, b)
    o.sh(S, "shell", "input", "keyevent", "8")
    time.sleep(0.9)
    c2 = o.field_text(S)
    return c1, c2


def candidates(code, n=4, tag=""):
    """逐 index 上屏枚举候选序（IME 候选栏不进 dump，用上屏文本反推）。"""
    seq = []
    for idx in range(n):
        o.fresh_host(S)
        o.clear_field(S)
        o.type_code(S, code)
        if idx == 0:
            o.shot(S, os.path.join(OUT, "cand-%s.png" % (tag or code)))
        o.sh(S, "shell", "input", "keyevent", str(8 + idx))
        time.sleep(0.8)
        t = o.field_text(S)
        if not t or t == code:
            break
        seq.append(t)
    return seq


def learning_toggle():
    """点「用户词频学习」行右侧开关区（Compose 未暴露 Switch 节点）。"""
    o.open_kb(S)
    for _ in range(6):
        ns = o.nodes(o.dump(S))
        lab = [n for n in ns if o.T(n) == "用户词频学习"]
        if lab and lab[0].get("_c"):
            y = lab[0]["_c"][1]
            o.tap(S, 1447, y, wait=1.6)
            o.shot(S, os.path.join(OUT, "learning-switch.png"))
            return y
        o.sh(S, "shell", "input", "swipe", "800", "2000", "800", "1000", "300")
        time.sleep(1.2)
    return None


def main():
    R["device"] = identity()
    R["cases"] = {}

    # ---- ① AC-3.4① 同会话连拼 5 组，不动光标，词库每轮 +1 ----
    pairs = [("klge", "pwtq"), ("klge", "lfqv"), ("klge", "dgtg"), ("klge", "fghy"), ("klge", "awxb")]
    before = count()
    rows1 = []
    for i, (a, b) in enumerate(pairs, 1):
        c1, c2 = pair(a, b)
        mid = len(o.dict_entries(S))
        exp = a[:2] + b[:2]
        seq = candidates(exp, 3, "c1-%d-%s" % (i, exp))
        rows1.append(dict(i=i, pair="%s+%s" % (a, b), chars=[c1, c2], code=exp,
                          n_after=mid, cand=seq,
                          learned=bool(seq) and seq[0] != "", ))
        log("[case1] r%d %s chars=%s N=%d cand=%s" % (i, rows1[-1]["pair"], [c1, c2], mid, seq))
    after = count()
    log("[case1] N %d -> %d (+%d)" % (len(before), len(after), len(after) - len(before)))
    R["cases"]["1"] = dict(before=len(before), after=len(after), rows=rows1,
                           verdict="pass" if len(after) - len(before) == len(pairs) else "fail")

    # ---- ② AC-3.4② 移光标后不学 ----
    n0 = len(count())
    rows2 = []
    for i, (a, b) in enumerate([("klge", "rukg"), ("klge", "teta")], 1):
        c1, c2 = pair(a, b, move_cursor=True)
        exp = a[:2] + b[:2]
        seq = candidates(exp, 2, "c2-%d-%s" % (i, exp))
        rows2.append(dict(i=i, pair="%s+%s" % (a, b), chars=[c1, c2], code=exp, cand=seq))
        log("[case2] r%d chars=%s code=%s cand=%s" % (i, [c1, c2], exp, seq))
    n1 = len(count())
    R["cases"]["2"] = dict(before=n0, after=n1, rows=rows2,
                           verdict="pass" if n1 == n0 else "fail")

    # ---- ③ AC-3.4③ 切面板后不学（HOME 切离再回，等效开合） ----
    n2 = len(count())
    rows3 = []
    for i, (a, b) in enumerate([("klge", "imnn")], 1):
        c1, c2 = pair(a, b, panel=True)
        exp = a[:2] + b[:2]
        seq = candidates(exp, 2, "c3-%d-%s" % (i, exp))
        rows3.append(dict(i=i, chars=[c1, c2], code=exp, cand=seq))
        log("[case3] r%d chars=%s cand=%s" % (i, [c1, c2], seq))
    n3 = len(count())
    R["cases"]["3"] = dict(before=n2, after=n3, rows=rows3,
                           verdict="pass" if n3 == n2 else "fail")

    # ---- ④ AC-3.7 / 3.12 klqt 候选序 ----
    seq4 = candidates("klqt", 4, "c4-klqt")
    R["cases"]["4"] = dict(cand=seq4, verdict="pass" if seq4 and seq4[0] == "喂猫" else "fail")
    log("[case4] klqt cand=%s" % seq4)

    # ---- ⑤ AC-3.8 关学习不写库（差分自证：关→不学，开回→学） ----
    y = learning_toggle()
    n4 = len(count())
    c1, c2 = pair("klge", "jtgk")
    exp5 = "klge"[:2] + "jtgk"[:2]
    seq_off = candidates(exp5, 2, "c5-off")
    n5 = len(count())
    learning_toggle()          # 开回
    n6 = len(count())
    c3, c4 = pair("klge", "jtgk")
    seq_on = candidates(exp5, 2, "c5-on")
    n7 = len(count())
    log("[case5] off: N %d->%d cand=%s | on: N %d->%d cand=%s" % (n4, n5, seq_off, n6, n7, seq_on))
    R["cases"]["5"] = dict(toggle_y=y, off=dict(before=n4, after=n5, cand=seq_off),
                           on=dict(before=n6, after=n7, cand=seq_on),
                           verdict="pass" if (n5 == n4 and n7 > n6) else "fail")

    # ---- ⑥ AC-3.11 连续 10 次无 ANR ----
    anr = []
    for i in range(10):
        a, b = pairs[i % len(pairs)]
        pair(a, b, gap=0.7)
        if i % 3 == 2:
            d = o.sh(S, "shell", "dumpsys", "activity")
            hits = re.findall(r"not responding", d, re.I)
            anr += hits
    lg = o.sh(S, "shell", "logcat", "-d", "-v", "time")
    anr_lg = len([l for l in lg.splitlines() if ("ANR in " + o.PKG) in l or "Input dispatching timed out" in l])
    R["cases"]["6"] = dict(anr_dumpsys=len(anr), anr_logcat=anr_lg,
                           verdict="pass" if not anr and anr_lg == 0 else "fail")
    log("[case6] anr_dumpsys=%d anr_logcat=%d" % (len(anr), anr_lg))

    json.dump(R, open(os.path.join(OUT, "result.json"), "w"), ensure_ascii=False, indent=2)
    log("[done] " + OUT)


if __name__ == "__main__":
    main()
