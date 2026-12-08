#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 六项真机复跑（MStudio / UDTGK22212000004）。

判据（该 ROM 抑制 uid 级 logcat，release 包 run-as 不可用，2026-12-08 实测）：
  第一判据 = 「设置→用户词库」条目全量枚举 + klqt/klxx 候选序；logcat 记为 0 条。
学习开关在本机 Compose 页未暴露 Switch 节点，用「右侧热区点击 + 差分」自证开关态。
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o

S = sys.argv[1] if len(sys.argv) > 1 else "UDTGK22212000004"
OUT = sys.argv[2] if len(sys.argv) > 2 else "qa-evidence/voca657-final"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "w")


def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); LOG.write(s + "\n"); LOG.flush()


def ks(codes):
    o.sh(S, "shell", "input", "keyevent", " ".join(str(o.CODE[c]) for c in codes))


def pair(a, b, gap=1.0, move=False):
    o.fresh_host(S); o.clear_field(S); time.sleep(0.3)
    ks(a); o.sh(S, "shell", "input", "keyevent", "8"); time.sleep(gap)
    c1 = o.field_text(S)
    if move:
        o.sh(S, "shell", "input", "keyevent", "21"); time.sleep(0.55)
    ks(b); o.sh(S, "shell", "input", "keyevent", "8"); time.sleep(0.8)
    return c1, o.field_text(S)


def top_of(code):
    o.fresh_host(S); o.clear_field(S); o.type_code(S, code)
    o.sh(S, "shell", "input", "keyevent", "8"); time.sleep(0.8)
    return o.field_text(S)


def find_row(label="用户词频学习"):
    o.open_kb(S)
    for _ in range(6):                       # 先回顶
        o.sh(S, "shell", "input", "swipe", "800", "700", "800", "2200", "250"); time.sleep(0.5)
    for _ in range(12):
        ns = o.nodes(o.dump(S))
        hit = [n for n in ns if o.T(n) == label]
        if hit and hit[0].get("_c"):
            return hit[0]
        o.sh(S, "shell", "input", "swipe", "800", "2100", "800", "1100", "300"); time.sleep(1.0)
    return None


def toggle():
    row = find_row()
    if not row:
        return None
    y = row["_c"][1]
    o.shot(S, os.path.join(OUT, "switch-before-%d.png" % y))
    o.tap(S, 1447, y, wait=1.8)
    o.shot(S, os.path.join(OUT, "switch-after-%d.png" % y))
    return y


def grows(tag):
    n0 = len(o.dict_entries(S))
    c1, c2 = pair("klge", "pwtq")
    n1 = len(o.dict_entries(S))
    t = top_of("klpw")
    log("[%s] 词库 %d->%d chars=%s top(klpw)=%r" % (tag, n0, n1, [c1, c2], t))
    return dict(n0=n0, n1=n1, chars=[c1, c2], top=t, grew=n1 > n0)


def main():
    R = {"device": {}, "cases": {}}
    d = {k: o.sh(S, "shell", "getprop", v).strip() for k, v in [
        ("serial", "ro.serialno"), ("model", "ro.product.model"), ("qemu", "ro.kernel.qemu"),
        ("release", "ro.build.version.release"), ("display", "ro.build.display.id")]}
    d["wm"] = o.sh(S, "shell", "wm", "size").strip()
    pkg = o.sh(S, "shell", "dumpsys", "package", o.PKG)
    d["versionCode"] = (re.search(r"versionCode=(\d+)", pkg) or ["", "?"])[1]
    d["versionName"] = (re.search(r"versionName=(\S+)", pkg) or ["", "?"])[1]
    d["lastUpdate"] = (re.search(r"lastUpdateTime=(\S+ \S+)", pkg) or ["", "?"])[1]
    apk = o.sh(S, "shell", "pm", "path", o.PKG).strip().replace("package:", "").split("\n")[0]
    d["apk_sha256"] = o.sh(S, "shell", "sha256sum", apk).strip().split()[0] if apk else ""
    d["host_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    R["device"] = d
    log("[device] " + json.dumps(d, ensure_ascii=False))

    # 0) 学习开关态：差分自证（不动光标拼词，词库是否 +1）
    s0 = grows("switch-probe-0")
    y = toggle()
    s1 = grows("switch-probe-1")
    if not s1["grew"]:
        toggle(); s1 = grows("switch-probe-2")
    R["switch"] = dict(y=y, probe=[s0, s1])
    log("[switch] probe0=%s probe1=%s" % (s0["grew"], s1["grew"]))

    # ① 不动光标连拼 5 组 → 每组词库 +1、klxx 候选 index0 = 该词组
    rows = []
    n = len(o.dict_entries(S))
    for i, (a, b) in enumerate([("klge", "lfqv"), ("klge", "dgtg"), ("klge", "fghy"),
                                ("klge", "awxb"), ("klge", "imnn")], 1):
        c1, c2 = pair(a, b)
        code = a[:2] + b[:2]
        m = len(o.dict_entries(S))
        t = top_of(code)
        ok = (t == (c1 or "") + (c2 or ""))
        rows.append(dict(i=i, chars=[c1, c2], code=code, n=m, top=t, learned=ok))
        log("[1] r%d code=%s chars=%s top=%r learned=%s N=%d" % (i, code, [c1, c2], t, ok, m))
    R["cases"]["1"] = dict(rows=rows, n_start=n,
                           verdict="pass" if all(r["learned"] for r in rows) else "fail")

    # ② 移光标 → 不学；同字不动光标 → 学（对照）
    n0 = len(o.dict_entries(S))
    c1, c2 = pair("klge", "rukg", move=True)
    n1 = len(o.dict_entries(S))
    t = top_of("klru")
    c3, c4 = pair("klge", "rukg")
    t2 = top_of("klru")
    log("[2] moved chars=%s N %d->%d top=%r | ctrl chars=%s top=%r" % ([c1, c2], n0, n1, t, [c3, c4], t2))
    ok2 = (n1 == n0) and (t != (c1 or "") + (c2 or ""))
    R["cases"]["2"] = dict(moved=dict(chars=[c1, c2], n0=n0, n1=n1, top=t),
                           control=dict(chars=[c3, c4], top=t2),
                           verdict="pass" if ok2 else "fail")

    # ③ 拼首字后切离宿主再回 → 不学
    n2 = len(o.dict_entries(S))
    o.fresh_host(S); o.clear_field(S); ks("klge"); o.sh(S, "shell", "input", "keyevent", "8")
    time.sleep(1.0)
    o.sh(S, "shell", "input", "keyevent", "3"); time.sleep(1.0)
    o.sh(S, "shell", "am", "start", "-a", "android.intent.action.INSERT",
         "-t", "vnd.android.cursor.dir/contact"); time.sleep(2.5)
    eds = [x for x in o.nodes(o.dump(S)) if x.get("class", "").endswith("EditText") and x.get("_c")]
    if eds:
        o.tap(S, *eds[0]["_c"], wait=1.2)
    ks("pwtq"); o.sh(S, "shell", "input", "keyevent", "8"); time.sleep(0.9)
    n3 = len(o.dict_entries(S))
    t3 = top_of("klpw")
    log("[3] N %d->%d top(klpw)=%r" % (n2, n3, t3))
    R["cases"]["3"] = dict(n0=n2, n1=n3, top=t3, verdict="pass" if n3 == n2 else "fail")

    # ④ klqt 候选序（AC-3.7 / 3.12）
    seq = []
    for i in range(4):
        o.fresh_host(S); o.clear_field(S); o.type_code(S, "klqt")
        if i == 0:
            o.shot(S, os.path.join(OUT, "klqt-candidates.png"))
        o.sh(S, "shell", "input", "keyevent", str(8 + i)); time.sleep(0.8)
        t = o.field_text(S)
        if not t or t == "klqt":
            break
        seq.append(t)
    ok4 = bool(seq) and seq[0] == "喂猫" and "中国银行" in seq and "喂猪" in seq
    log("[4] klqt cand=%s pass=%s" % (seq, ok4))
    R["cases"]["4"] = dict(cand=seq, verdict="pass" if ok4 else "fail")

    # ⑤ 关开关 → 不学；开回 → 学回（同一组字做正反对照）
    toggle()
    off = grows("case5-off")
    toggle()
    on = grows("case5-on")
    R["cases"]["5"] = dict(off=off, on=on,
                           verdict="pass" if (not off["grew"] and on["grew"]) else "fail")
    log("[5] off_grew=%s on_grew=%s" % (off["grew"], on["grew"]))

    # ⑥ 连续 10 次拼接无 ANR
    hits = 0
    for i in range(10):
        pair("klge", ["pwtq", "lfqv", "dgtg", "fghy", "awxb"][i % 5], gap=0.8)
        if i % 3 == 2:
            hits += len(re.findall(r"not responding", o.sh(S, "shell", "dumpsys", "activity"), re.I))
    lg = o.sh(S, "shell", "logcat", "-d", "-v", "time")
    anr = len([l for l in lg.splitlines() if ("ANR in " + o.PKG) in l or "Input dispatching timed out" in l])
    log("[6] dumpsys_not_responding=%d logcat_anr=%d" % (hits, anr))
    R["cases"]["6"] = dict(dumpsys=hits, logcat=anr, verdict="pass" if hits == 0 and anr == 0 else "fail")

    json.dump(R, open(os.path.join(OUT, "result.json"), "w"), ensure_ascii=False, indent=2)
    for k in sorted(R["cases"]):
        log("  case%s -> %s" % (k, R["cases"][k]["verdict"]))
    log("[done] " + OUT)


if __name__ == "__main__":
    main()
