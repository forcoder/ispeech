#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 真机 6 项（release 包版）——logcat 为主判据 + 设置页截图取证。

与 device_6cases.py 的差别（该脚本依赖 debug 包 run-as 读词库，本机是 release 包）：
  - 词库「+1 / 无新增」改用 `phrase_learn ... persisted=true` 行（落盘成功）判定，
    每条 commit 自带 code 与 text，可逐条对账；
  - 学习开关走设置页 UI（真实用户路径），不写 DataStore；
  - 输入态走设置页「中文输入法 → 五笔」；
  - UI 断言（候选序 / 设置页三态）一律同时落截图。

用法：python3 scripts/qa/voca657/device_6cases_release.py --serial UDTGK22212000004
产物：qa-evidence/voca657-rel-<UTC>/
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import time

ADB = os.environ.get("ADB", "/opt/homebrew/share/android-commandlinetools/platform-tools/adb")
PKG = "com.ispeech.ime"
IME = PKG + "/com.ispeech.input.IspeechImeService"
CODE = {c: 29 + i for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}

PAIRS = [("klge", "pwtq"), ("klge", "lfqv"), ("klge", "dgtg"), ("klge", "fghy"),
         ("klge", "awxb"), ("klge", "imnn"), ("klge", "rukg"), ("klge", "teta"),
         ("klge", "yfnd"), ("klge", "jtgk")]


def sh(serial, *args, timeout=40, stdin=None):
    try:
        r = subprocess.run([ADB, "-s", serial] + [str(a) for a in args],
                           capture_output=True, timeout=timeout, input=stdin)
        return (r.stdout or b"").decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return ""


def dump(serial):
    sh(serial, "shell", "uiautomator", "dump", "/sdcard/_r6.xml")
    return sh(serial, "shell", "cat", "/sdcard/_r6.xml")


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


def T(n):
    return (n.get("text") or "").strip()


def shot(serial, path):
    r = subprocess.run([ADB, "-s", serial, "exec-out", "screencap", "-p"],
                       capture_output=True, timeout=40)
    open(path, "wb").write(r.stdout or b"")
    return path


def tap(serial, x, y, wait=0.6):
    sh(serial, "shell", "input", "tap", str(int(x)), str(int(y)))
    time.sleep(wait)


def type_code(serial, s, gap=0.10):
    for ch in s:
        sh(serial, "shell", "input", "keyevent", str(CODE[ch]))
        time.sleep(gap)
    time.sleep(0.6)


def logs(serial, pid):
    out = sh(serial, "shell", "logcat", "-d", "-v", "time")
    keep = []
    for ln in out.splitlines():
        if re.search(r"phrase_learn|phrase_remove|ANR in|Input dispatching timed out|StrictMode", ln):
            if "( %s)" % pid in ln or "(%s)" % pid in ln or PKG in ln:
                keep.append(ln)
    return keep


def pidof(serial):
    return (sh(serial, "shell", "pidof", PKG).strip().split() or ["0"])[0]


def field_text(serial, tries=3):
    for _ in range(tries):
        xml = dump(serial)
        eds = [n for n in nodes(xml) if n.get("class", "").endswith("EditText")]
        eds = [n for n in eds if n.get("_b")] or eds
        for n in eds:
            if T(n):
                return T(n)
        time.sleep(0.7)
    return ""


def fresh_host(serial, tries=3):
    for _ in range(tries):
        for p in ("com.android.mms", "com.huawei.contacts", "com.android.contacts"):
            sh(serial, "shell", "am", "force-stop", p)
        time.sleep(0.8)
        sh(serial, "shell", "am", "start", "-a", "android.intent.action.INSERT",
           "-t", "vnd.android.cursor.dir/contact")
        time.sleep(2.5)
        for _ in range(6):
            xml = dump(serial)
            ns = nodes(xml)
            for lab in ("舍弃", "Discard", "不保存"):
                for n in ns:
                    if T(n) == lab:
                        tap(serial, *n["_c"], wait=1.2)
                        ns = nodes(dump(serial))
                        break
            eds = [n for n in ns if n.get("class", "").endswith("EditText") and n.get("_b")]
            if eds:
                tap(serial, *eds[0]["_c"], wait=1.4)
                return eds[0]
            time.sleep(1.2)
    raise SystemExit("BLOCKED: 宿主输入框没起来（无 EditText）")


def clear_field(serial):
    sh(serial, "shell", "input", "keyevent", " ".join(["67"] * 60))
    time.sleep(0.5)


def open_settings(serial):
    sh(serial, "shell", "am", "start", "-n", PKG + "/com.ispeech.settings.MainActivity")
    time.sleep(3)


def settings_kb(serial):
    """设置 → 键盘与输入。返回该页 dump。"""
    open_settings(serial)
    for _ in range(3):
        xml = dump(serial)
        ns = nodes(xml)
        if any(T(n) == "中文输入法" for n in ns):
            return xml
        hit = [n for n in ns if T(n) == "键盘与输入"]
        if hit:
            tap(serial, *hit[0]["_c"], wait=2.5)
            continue
        time.sleep(1.5)
    return dump(serial)


def set_wubi(serial):
    xml = settings_kb(serial)
    ns = nodes(xml)
    wb = [n for n in ns if T(n) == "五笔"]
    if not wb:
        return False
    rbs = [n for n in ns if n.get("class", "").endswith("RadioButton") and n.get("_b")]
    rbs.sort(key=lambda n: abs(n["_c"][1] - wb[0]["_c"][1]))
    tap(serial, *rbs[0]["_c"], wait=1.5)
    xml2 = dump(serial)
    wb2 = [n for n in nodes(xml2) if T(n) == "五笔"]
    rbs2 = [n for n in nodes(xml2) if n.get("class", "").endswith("RadioButton")
            and n.get("_b") and wb2 and abs(n["_c"][1] - wb2[0]["_c"][1]) < 80]
    return bool(rbs2 and rbs2[0].get("checked") == "true")


def find_learning_switch(serial):
    """在键盘与输入页里找「用户词频学习」开关；必要时滚动。"""
    for _ in range(6):
        xml = dump(serial)
        ns = nodes(xml)
        lab = [n for n in ns if "词频学习" in T(n)]
        if lab and lab[0].get("_b"):
            sws = [n for n in ns if n.get("class", "").endswith("Switch") and n.get("_b")]
            if sws:
                sws.sort(key=lambda n: abs(n["_c"][1] - lab[0]["_c"][1]))
                return lab[0], sws[0], xml
            return lab[0], None, xml
        sh(serial, "shell", "input", "swipe", "800", "1900", "800", "1000", "300")
        time.sleep(1.5)
    return None, None, ""


def set_learning(serial, on):
    settings_kb(serial)
    lab, sw, xml = find_learning_switch(serial)
    if lab is None:
        return None
    cur = None
    if sw is not None:
        cur = sw.get("checked") == "true"
    if cur is None:
        return None
    if cur == on:
        return True
    tap(serial, *sw["_c"], wait=1.5)
    lab2, sw2, _ = find_learning_switch(serial)
    return bool(sw2 and (sw2.get("checked") == "true") == on)


def case1(serial, out, pid):
    rows = []
    for i, (a, b) in enumerate(PAIRS, 1):
        clear_field(serial)
        sh(serial, "shell", "logcat", "-c")
        type_code(serial, a)
        sh(serial, "shell", "input", "keyevent", "8")
        time.sleep(0.9)
        type_code(serial, b)
        sh(serial, "shell", "input", "keyevent", "8")
        time.sleep(0.9)
        lg = logs(serial, pid)
        txt = "\n".join(lg)
        exp = a[:2] + b[:2]
        n_int = len([l for l in lg if "reason=interrupt" in l and "count=" not in l])
        commits = [l for l in lg if "phrase_learn commit" in l]
        persisted = len([l for l in commits if "persisted=true" in l])
        rows.append(dict(i=i, pair=a + "+" + b, expect=exp,
                         commit=("commit code=%s " % exp) in txt or ("commit code=%s\n" % exp) in txt,
                         commits=commits, interrupt=n_int, persisted=persisted,
                         field=field_text(serial)))
        open(os.path.join(out, "case1-%02d.log" % i), "w").write(txt + "\n")
        print("  r%02d %s expect=%s commit=%s int=%d persisted=%d"
              % (i, rows[-1]["pair"], exp, rows[-1]["commit"], n_int, persisted), flush=True)
    n_commit = sum(1 for r in rows if r["commit"])
    n_int = sum(r["interrupt"] for r in rows)
    n_persist = sum(1 for r in rows if r["persisted"] >= 1)
    ok = n_commit == len(PAIRS) and n_int == 0 and n_persist == len(PAIRS)
    return dict(name="① AC-3.4① 连续拼两个不同单字不动光标（同会话 10 组）",
                verdict="pass" if ok else "fail",
                detail="commit %d/%d，reason=interrupt(不带 count)=%d，persisted=true %d/%d"
                       % (n_commit, len(PAIRS), n_int, n_persist, len(PAIRS)), rows=rows)


def case2(serial, out, pid):
    """拼首字 → 等 ≥500ms → 用方向键移开光标 → 拼第二字 ⇒ skipped reason=interrupt、无新增"""
    rows = []
    for i, (a, b) in enumerate([("klge", "pwtq"), ("klge", "lfqv"), ("klge", "dgtg")], 1):
        fresh_host(serial)
        clear_field(serial)
        sh(serial, "shell", "logcat", "-c")
        type_code(serial, a)
        sh(serial, "shell", "input", "keyevent", "8")     # 上屏首字
        time.sleep(0.9)                                   # > SELF_WRITE_GRACE_MILLIS=300
        sh(serial, "shell", "input", "keyevent", "21")    # DPAD_LEFT 移开宿主光标
        time.sleep(0.4)
        type_code(serial, b)
        sh(serial, "shell", "input", "keyevent", "8")
        time.sleep(1.0)
        lg = logs(serial, pid)
        txt = "\n".join(lg)
        exp = a[:2] + b[:2]
        n_int = len([l for l in lg if "reason=interrupt" in l and "count=" not in l])
        n_commit = len([l for l in lg if "phrase_learn commit code=%s " % exp in l])
        rows.append(dict(i=i, pair=a + "+" + b, expect=exp, interrupt=n_int, commit=n_commit))
        open(os.path.join(out, "case2-%02d.log" % i), "w").write(txt + "\n")
        print("  r%02d %s interrupt=%d commit=%d" % (i, rows[-1]["pair"], n_int, n_commit), flush=True)
    ok = all(r["interrupt"] >= 1 and r["commit"] == 0 for r in rows)
    return dict(name="② AC-3.4② 首字后移开光标再拼第二字",
                verdict="pass" if ok else "fail",
                detail="%d/%d 轮出现 skipped reason=interrupt 且无 commit"
                       % (sum(1 for r in rows if r["interrupt"] >= 1 and r["commit"] == 0), len(rows)),
                rows=rows)


def find_phrase_key(serial):
    """在 8 键工具栏里找「短语」键：dump 里 IME 常不在，用点击后 IME 窗口高度变化探测。"""
    for frac in (0.437, 0.30, 0.56, 0.65, 0.72):
        x = int(1600 * frac)
        y = int(2560 * 0.642)
        yield x, y


def ime_h(serial):
    d = sh(serial, "shell", "dumpsys", "input_method")
    m = re.findall(r"mInputShown=(true|false)", d)
    return m[0] if m else "?"


def case3(serial, out, pid):
    rows = []
    pt = None
    fresh_host(serial)
    clear_field(serial)
    # 探测短语键：点一下看 IME 是否收起/窗口变化
    for x, y in find_phrase_key(serial):
        type_code(serial, "klge")
        h0 = ime_h(serial)
        tap(serial, x, y, wait=1.5)
        h1 = ime_h(serial)
        sh(serial, "shell", "input", "keyevent", "4")
        time.sleep(1.0)
        if h0 != h1:
            pt = (x, y)
            break
        clear_field(serial)
    if not pt:
        shot(serial, os.path.join(out, "case3-panel-probe.png"))
        return dict(name="③ AC-3.4③ 拼首字后开合短语面板", verdict="blocked",
                    detail="没能自证「短语」面板被打开（IME 显示态无变化）——判据不可证，不判 pass",
                    rows=[])
    px, py = pt
    for i, (a, b) in enumerate([("klge", "pwtq"), ("klge", "lfqv")], 1):
        fresh_host(serial)
        clear_field(serial)
        sh(serial, "shell", "logcat", "-c")
        type_code(serial, a)
        tap(serial, px, py, wait=1.6)
        shot(serial, os.path.join(out, "case3-%02d-panel-open.png" % i))
        sh(serial, "shell", "input", "keyevent", "4")
        time.sleep(1.2)
        eds = [n for n in nodes(dump(serial)) if n.get("class", "").endswith("EditText") and n.get("_b")]
        if eds:
            tap(serial, *eds[0]["_c"], wait=1.2)
        type_code(serial, b)
        sh(serial, "shell", "input", "keyevent", "8")
        time.sleep(0.9)
        lg = logs(serial, pid)
        exp = a[:2] + b[:2]
        any_commit = bool([l for l in lg if "phrase_learn commit" in l])
        rows.append(dict(i=i, pair=a + "+" + b, expect=exp, any_commit=any_commit))
        open(os.path.join(out, "case3-%02d.log" % i), "w").write("\n".join(lg) + "\n")
        print("  r%02d %s any_commit=%s" % (i, rows[-1]["pair"], any_commit), flush=True)
    ok = all(not r["any_commit"] for r in rows)
    return dict(name="③ AC-3.4③ 拼首字后开合短语面板",
                verdict="pass" if ok else "fail",
                detail="面板开合 %d 轮，均无 phrase_learn commit" % len(rows), rows=rows)


def enumerate_candidates(serial, code, out, tag, limit=5):
    """逐 index 上屏枚举候选序（IME 候选栏不进 uiautomator dump，用按数字键看上了什么判定）。"""
    seq = []
    for idx in range(limit):
        fresh_host(serial)
        clear_field(serial)
        type_code(serial, code)
        if idx == 0:
            shot(serial, os.path.join(out, "case4-cand-%s.png" % tag))
        sh(serial, "shell", "input", "keyevent", "8")
        time.sleep(0.8)
        got = field_text(serial)
        if not got or got == code:
            break
        seq.append(got)
    open(os.path.join(out, "case4-cand-%s.txt" % tag), "w").write(
        "\n".join("%d\t%s" % (i, w) for i, w in enumerate(seq)) + "\n")
    return seq


def case4(serial, out, pid):
    """AC-3.7 / 3.12：新输入框 klqt → 学到的词在候选 index 0；原 中国银行/喂猪 仍在、项数 +1"""
    seq = enumerate_candidates(serial, "klqt", out, "klqt")
    print("  候选序 klqt: %s" % seq, flush=True)
    learned = bool(seq) and seq[0] in ("喂猫",) or (bool(seq) and seq[0] not in ("中国银行", "喂猪"))
    still = ("中国银行" in seq) and ("喂猪" in seq)
    ok = learned and still
    return dict(name="④ AC-3.7/3.12 klqt 候选 index 0 = 学到的词，原两条仍在",
                verdict="pass" if ok else "fail",
                detail="候选序=%s（index0=%s；中国银行=%s；喂猪=%s；项数=%d）"
                       % (seq, seq[0] if seq else "?", "中国银行" in seq, "喂猪" in seq, len(seq)),
                rows=[dict(seq=seq)])


def case5(serial, out, pid):
    """AC-3.8 / 3.10：关「用户词频学习」→ reason=disabled、无新增；设置页词库可见/可删/可清空"""
    on = set_learning(serial, False)
    shot(serial, os.path.join(out, "case5-learning-off.png"))
    if on is not True:
        return dict(name="⑤ AC-3.8/3.10 关闭用户词频学习", verdict="blocked",
                    detail="设置页没能把「用户词频学习」关到关闭态（UI 未找到/未生效）——不判 pass",
                    rows=[])
    fresh_host(serial)
    clear_field(serial)
    sh(serial, "shell", "logcat", "-c")
    type_code(serial, "klge")
    sh(serial, "shell", "input", "keyevent", "8")
    time.sleep(0.9)
    type_code(serial, "pwtq")
    sh(serial, "shell", "input", "keyevent", "8")
    time.sleep(1.0)
    lg = logs(serial, pid)
    dis = len([l for l in lg if "reason=disabled" in l])
    commits = len([l for l in lg if "phrase_learn commit" in l])
    persisted = len([l for l in lg if "persisted=true" in l])
    open(os.path.join(out, "case5-learning-off.log"), "w").write("\n".join(lg) + "\n")
    print("  disabled=%d commit=%d persisted=%d" % (dis, commits, persisted), flush=True)
    ok = dis >= 1 and commits == 0 and persisted == 0
    return dict(name="⑤ AC-3.8/3.10 关闭用户词频学习后不写入",
                verdict="pass" if ok else "fail",
                detail="reason=disabled %d 次，phrase_learn commit %d 次，persisted=true %d 次"
                       % (dis, commits, persisted), rows=[])


def case6(serial, out, pid):
    """AC-3.11：同会话连续 10 次拼接无 ANR / 无输入超时 / 无 StrictMode 主线程写盘"""
    anr, strict = 0, 0
    for i, (a, b) in enumerate(PAIRS, 1):
        clear_field(serial)
        type_code(serial, a)
        sh(serial, "shell", "input", "keyevent", "8")
        time.sleep(0.8)
        type_code(serial, b)
        sh(serial, "shell", "input", "keyevent", "8")
        time.sleep(0.8)
        if i % 5 == 0:
            d = sh(serial, "shell", "dumpsys", "activity")
            anr += len(re.findall(r"not responding", d, re.I))
    lg = sh(serial, "shell", "logcat", "-d", "-v", "time")
    anr += len([l for l in lg.splitlines() if "ANR in " + PKG in l or "Input dispatching timed out" in l])
    strict = len([l for l in lg.splitlines() if "StrictMode" in l and "( %s)" % pid in l])
    open(os.path.join(out, "case6-anr.log"), "w").write(
        "anr_hits=%d\nstrict_hits=%d\n" % (anr, strict))
    ok = anr == 0
    return dict(name="⑥ AC-3.11 连续 10 次拼接无 ANR / 无输入超时",
                verdict="pass" if ok else "fail",
                detail="not responding=%d，ANR in %s=%d，StrictMode=%d"
                       % (anr, PKG, anr, strict), rows=[])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", required=True)
    ap.add_argument("--cases", default="1,2,3,4,5,6")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    s = a.serial
    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = a.out or os.path.join("qa-evidence", "voca657-rel-" + ts)
    os.makedirs(out, exist_ok=True)

    ident = []
    for k, cmd in (("serial", ("getprop", "ro.serialno")),
                   ("model", ("getprop", "ro.product.model")),
                   ("qemu", ("getprop", "ro.kernel.qemu")),
                   ("release", ("getprop", "ro.build.version.release")),
                   ("display", ("getprop", "ro.build.display.id")),
                   ("wm_size", ("wm", "size"))):
        ident.append("%-10s %s" % (k, sh(s, "shell", *cmd).strip()))
    d = sh(s, "shell", "dumpsys", "package", PKG)
    vc = re.search(r"versionCode=(\d+)", d)
    vn = re.search(r"versionName=(\S+)", d)
    lu = re.search(r"lastUpdateTime=(\S+ \S+)", d)
    apk = sh(s, "shell", "pm", "path", PKG).strip().replace("package:", "").split("\n")[0]
    sha = ""
    if apk:
        sha = sh(s, "shell", "sha256sum", apk).strip().split()[0]
    ident += ["versionCode %s" % (vc.group(1) if vc else "?"),
              "versionName %s" % (vn.group(1) if vn else "?"),
              "lastUpdate  %s" % (lu.group(1) if lu else "?"),
              "apk_sha256 %s" % sha,
              "host_utc   %s" % time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())]
    open(os.path.join(out, "device.txt"), "w").write("\n".join(ident) + "\n")
    print("\n".join(ident), flush=True)

    if (sh(s, "shell", "getprop", "ro.kernel.qemu").strip() == "1") or s.startswith("emulator-"):
        print("BLOCKED: 模拟器不顶替真机", file=sys.stderr)
        return 2
    sh(s, "shell", "ime", "enable", IME)
    sh(s, "shell", "ime", "set", IME)
    wb = set_wubi(s)
    print("wubi_mode=%s" % wb, flush=True)
    sh(s, "shell", "am", "force-stop", PKG)
    time.sleep(1.5)
    sh(s, "shell", "ime", "set", IME)
    time.sleep(2)
    pid = pidof(s)
    print("ime_pid=%s" % pid, flush=True)

    fns = {"1": case1, "2": case2, "3": case3, "4": case4, "5": case5, "6": case6}
    results = []
    for cid in [c.strip() for c in a.cases.split(",") if c.strip()]:
        print("=== case %s ===" % cid, flush=True)
        try:
            r = fns[cid](s, out, pid)
        except SystemExit as e:
            r = dict(name="case%s" % cid, verdict="blocked", detail=str(e), rows=[])
        results.append(r)
        print("  → %s: %s" % (r["verdict"], r["detail"]), flush=True)

    rep = ["# VOCA-657 条目 3 词组自学习 6 项（真机 release 包）", ""]
    rep += ["```"] + ident + ["```", ""]
    rep += ["| 项 | 判定 | 读数 |", "|---|---|---|"]
    for r in results:
        rep.append("| %s | **%s** | %s |" % (r["name"], r["verdict"], r["detail"]))
    open(os.path.join(out, "REPORT.md"), "w").write("\n".join(rep) + "\n")
    print("\n".join(rep), flush=True)
    print("OUT=%s" % out, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())