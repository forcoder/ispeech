#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 条目 3 六项真机复跑（logcat 被 ROM 抑制 → 候选序 + 词库条目数为第一判据）。

每个词组用「首个不同词组码」做正向/反向取证：
  学进词库 ⇒ 该码候选 index 0 == 学到的词组；未学 ⇒ index 0 != 该词组。
用法: python3 scripts/qa/voca657/run6_ui_oracle.py <serial> <outdir>
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o

S = sys.argv[1] if len(sys.argv) > 1 else "UDTGK22212000004"
OUT = sys.argv[2] if len(sys.argv) > 2 else "qa-evidence/voca657-ui-6cases"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "w")
R = {"cases": {}}


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n")
    LOG.flush()


def ident():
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
    log("[identity] " + json.dumps(d, ensure_ascii=False))
    return d


def top(code, text, tag, tries=2):
    """拼 code，上屏 index0，返回 (上屏文本, 是否==text)。"""
    got = None
    for k in range(tries):
        o.fresh_host(S)
        o.clear_field(S)
        o.type_code(S, code)
        if k == 0:
            o.shot(S, os.path.join(OUT, "cand-%s.png" % tag))
        o.sh(S, "shell", "input", "keyevent", "8")
        time.sleep(0.8)
        got = o.field_text(S)
        if got and got != code:
            break
    return got, (got == text)


def cand_seq(code, n, tag):
    seq = []
    for i in range(n):
        o.fresh_host(S)
        o.clear_field(S)
        o.type_code(S, code)
        if i == 0:
            o.shot(S, os.path.join(OUT, "candseq-%s.png" % tag))
        o.sh(S, "shell", "input", "keyevent", str(8 + i))
        time.sleep(0.8)
        t = o.field_text(S)
        if not t or t == code:
            break
        seq.append(t)
    return seq


def pair(a, b, gap=0.9, move=False, leave=False):
    o.fresh_host(S)
    o.clear_field(S)
    o.type_code(S, a)
    o.sh(S, "shell", "input", "keyevent", "8")
    time.sleep(gap)
    c1 = o.field_text(S)
    if move:
        o.sh(S, "shell", "input", "keyevent", "21")
        time.sleep(0.5)
    if leave:
        o.sh(S, "shell", "input", "keyevent", "3")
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
    return c1, o.field_text(S)


def toggle_learning():
    o.open_kb(S)
    for _ in range(6):
        ns = o.nodes(o.dump(S))
        lab = [n for n in ns if o.T(n) == "用户词频学习"]
        if lab and lab[0].get("_c"):
            y = lab[0]["_c"][1]
            o.tap(S, 1447, y, wait=1.8)
            return y
        o.sh(S, "shell", "input", "swipe", "800", "2000", "800", "1000", "300")
        time.sleep(1.2)
    return None


def case1():
    pairs = [("klge", "pwtq"), ("klge", "lfqv"), ("klge", "dgtg"), ("klge", "fghy"), ("klge", "awxb")]
    rows = []
    for i, (a, b) in enumerate(pairs, 1):
        c1, c2 = pair(a, b)
        code = a[:2] + b[:2]
        got, ok = top(code, c1 + c2, "1-%d-%s" % (i, code))
        rows.append(dict(i=i, chars=[c1, c2], code=code, top=got, learned=ok))
        log("[1] r%d %s->%s code=%s top=%r learned=%s" % (i, a, b, code, got, ok))
    return dict(rows=rows, verdict="pass" if all(r["learned"] for r in rows) else "fail")


def case2():
    rows = []
    for i, (a, b) in enumerate([("klge", "rukg"), ("klge", "teta")], 1):
        c1, c2 = pair(a, b, move=True)
        code = a[:2] + b[:2]
        got, ok = top(code, c1 + c2, "2-%d-%s" % (i, code))
        rows.append(dict(i=i, chars=[c1, c2], code=code, top=got, learned=ok))
        log("[2] r%d chars=%s code=%s top=%r learned=%s" % (i, [c1, c2], code, got, ok))
    # 反向对照：同样的字不动光标必须学（证明不是学习被关死）
    c1, c2 = pair("klge", "rukg")
    got, ok = top("klru", c1 + c2, "2-ctrl-klru")
    log("[2] ctrl unmoved chars=%s top=%r learned=%s" % ([c1, c2], got, ok))
    return dict(rows=rows, control=dict(chars=[c1, c2], top=got, learned=ok),
                verdict="pass" if (not any(r["learned"] for r in rows) and ok) else "fail")


def case3():
    c1, c2 = pair("klge", "imnn", leave=True)
    got, ok = top("klim", c1 + c2, "3-klim")
    log("[3] 切离后 chars=%s code=klim top=%r learned=%s" % ([c1, c2], got, ok))
    return dict(rows=[dict(chars=[c1, c2], code="klim", top=got, learned=ok)],
                verdict="pass" if not ok else "fail")


def case4():
    seq = cand_seq("klqt", 4, "klqt")
    ok = bool(seq) and seq[0] == "喂猫" and "中国银行" in seq and "喂猪" in seq
    log("[4] klqt cand=%s pass=%s" % (seq, ok))
    return dict(cand=seq, verdict="pass" if ok else "fail")


def case5():
    y = toggle_learning()
    o.shot(S, os.path.join(OUT, "learning-off.png"))
    c1, c2 = pair("klge", "jtgk")
    got_off, ok_off = top("kljt", c1 + c2, "5-off-kljt")
    toggle_learning()
    o.shot(S, os.path.join(OUT, "learning-on.png"))
    n0 = len(o.dict_entries(S))
    c3, c4 = pair("klge", "ureu")
    got_on, ok_on = top("klur", c3 + c4, "5-on-klur")
    log("[5] off: chars=%s top=%r learned=%s | on: chars=%s top=%r learned=%s | N=%d"
        % ([c1, c2], got_off, ok_off, [c3, c4], got_on, ok_on, n0))
    return dict(toggle_y=y, off=dict(chars=[c1, c2], top=got_off, learned=ok_off),
                on=dict(chars=[c3, c4], top=got_on, learned=ok_on), dict_n=n0,
                verdict="pass" if (not ok_off and ok_on) else "fail")


def case6():
    pairs = [("klge", "pwtq"), ("klge", "lfqv"), ("klge", "dgtg"), ("klge", "fghy"), ("klge", "awxb")]
    hits = 0
    for i in range(10):
        a, b = pairs[i % len(pairs)]
        pair(a, b, gap=0.7)
        if i % 3 == 2:
            d = o.sh(S, "shell", "dumpsys", "activity")
            hits += len(re.findall(r"not responding", d, re.I))
    lg = o.sh(S, "shell", "logcat", "-d", "-v", "time")
    anr_lg = len([l for l in lg.splitlines() if ("ANR in " + o.PKG) in l or "Input dispatching timed out" in l])
    log("[6] dumpsys_not_responding=%d logcat_anr=%d" % (hits, anr_lg))
    return dict(dumpsys=hits, logcat=anr_lg, verdict="pass" if hits == 0 and anr_lg == 0 else "fail")


if __name__ == "__main__":
    R["device"] = ident()
    for cid, fn in (("1", case1), ("2", case2), ("3", case3), ("4", case4), ("5", case5), ("6", case6)):
        log("=== case %s ===" % cid)
        try:
            R["cases"][cid] = fn()
        except SystemExit as e:
            R["cases"][cid] = dict(verdict="blocked", detail=str(e))
        log("  -> %s" % R["cases"][cid].get("verdict"))
    json.dump(R, open(os.path.join(OUT, "result.json"), "w"), ensure_ascii=False, indent=2)
    log("[done] " + OUT)
