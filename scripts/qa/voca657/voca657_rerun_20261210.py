#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 条目 3 三项真机重跑（2026-12-10 · 设备独占窗口内，无并发 run）。

设备：`UDTGK22212000004 / MRR-W29`（平板，adb server **5099**）
     —— **不是**登记验收机 `FMR0224913042917`（ALN-AL00），本证据不顶替验收机读数。

本轮重跑（督导员 2026-12-10T08:3xZ / PM 07:4xZ 口径）：
  ④ AC-3.7 / 3.12  干净态重测：新输入框 klqt → 候选 index0 = 已学「喂猫」，
                    原「中国银行」「喂猪」仍在，项数 +1；同段截图。
  ① AC-3.4①       同会话连续两组（不换宿主、不动光标）→ 每组词库 +1，
                    全程同 pid 的 `phrase_learn commit`（case1 logcat）。
  ③ AC-3.4③       拼完首字 → 开「短语」面板 → 关回 → 拼第二字 →
                    无 `phrase_learn commit`、词库无新增。
                    面板是否真开过用 **IME 窗口顶边位移** 自证（1815 → 1003），
                    不靠比例硬套（15:24Z 打回项 ② 的根因）。

用法：ANDROID_ADB_SERVER_PORT=5099 python3 voca657_rerun_20261210.py <outdir>
"""
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o
import voca657_device_20261210 as base
import userdict_reader as ud

S = os.environ.get("SERIAL", "UDTGK22212000004")
OUT = sys.argv[1] if len(sys.argv) > 1 else "qa-evidence/voca657-20261210-rerun"
OCR = os.path.join(OUT, "ocr")
PHRASE_KEY = (671, 1990)          # 工具栏第 4 键「短语」（权重 1.3，横扫自证见 probe_phrase_key）

PAIRS = [("klge", "pwtq"), ("klge", "lfqv")]     # 喂窗 / 喂园（klge=喂）
ENTRY_RE = re.compile(r"^(拼音|五笔)｜(\S+?) → (\S+) ×(\d+)$")


def log(*a):
    print(*a, flush=True)


def w(name, obj):
    p = os.path.join(OUT, name)
    with open(p, "w") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=1))
    return p


def ime_frame():
    """IME 窗口 mFrame。短语面板打开时窗口顶边上移（快捷短语面板与键盘同屏）。"""
    d = o.sh(S, "shell", "dumpsys", "window", "windows")
    for seg in d.split("Window #"):
        if " InputMethod}:" in seg.split("\n")[0]:
            m = re.search(r"mFrame=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", seg)
            if m:
                return list(map(int, m.groups()))
    return None


def ocr(path):
    r = subprocess.run([OCR, path], capture_output=True, timeout=120)
    rows = []
    for ln in (r.stdout or b"").decode("utf-8", "replace").splitlines():
        parts = ln.split("\t")
        if len(parts) != 2:
            continue
        try:
            x, y, ww, h = (float(t) for t in parts[0].split())
        except ValueError:
            continue
        rows.append(dict(text=parts[1], x=x, y=y, w=ww, h=h))
    return rows


def band(path, y0=0.66, y1=0.79):
    """候选条 = 键盘上方那一行（归一化 y 窗口内），按 x 升序 = index 序。"""
    rows = [r for r in ocr(path) if y0 < r["y"] < y1]
    rows.sort(key=lambda r: r["x"])
    return rows


CAND_BAND = (1770, 1910)          # 全屏 1600x2560 上候选条所在的横向窄带（实测）


def cand_band(path, tag):
    """截出候选条窄带并放大 3× 后 OCR，按 x 升序返回 = 候选 index 序。

    候选条不进 `uiautomator dump`；逐 index 点选会经 `UserDictStore.record()`
    自我加权重排，因此这里只读一张截图，零点选、零污染。
    """
    from PIL import Image
    im = Image.open(path)
    top, bottom = CAND_BAND
    z = os.path.join(OUT, "_zoom_%s.png" % tag)
    im.crop((0, top, im.size[0], bottom)).resize(
        (im.size[0] * 3, (bottom - top) * 3), Image.LANCZOS).save(z)
    rows = [r for r in ocr(z) if re.search(r"[\u4e00-\u9fff]", r["text"])]
    if not rows:
        return []
    # 候选条是一行：按 y 聚簇（阈值 0.15），取条目最多的那一簇，再按 x 升序 = index 序。
    # 同一条窄带里还会捞到输入串回显/提示行，聚簇把它们排掉，避免把误读行算成候选。
    rows.sort(key=lambda r: r["y"])
    clusters, cur = [], [rows[0]]
    for r in rows[1:]:
        if abs(r["y"] - cur[-1]["y"]) <= 0.15:
            cur.append(r)
        else:
            clusters.append(cur)
            cur = [r]
    clusters.append(cur)
    best = max(clusters, key=lambda c: (len(c), -min(r["y"] for r in c)))
    best.sort(key=lambda r: r["x"])
    return best


def host(tries=8):
    """全新空输入框（换宿主 = 清空；退格会产生 cursor 回调，不用于清场）。"""
    for _ in range(tries):
        f = base.focus()
        if "com.ispeech.ime" in f:
            o.sh(S, "shell", "input", "keyevent", "4")
            time.sleep(1.0)
            continue
        o.sh(S, "shell", "am", "force-stop", "com.huawei.contacts")
        time.sleep(0.7)
        o.sh(S, "shell", "am", "start", "-a", "android.intent.action.INSERT",
             "-t", "vnd.android.cursor.dir/contact")
        time.sleep(3.2)
        ed = [n for n in o.nodes(o.dump(S))
              if (n.get("class") or "").endswith("EditText") and n.get("_c")]
        if "ContactEditor" in base.focus() and ed:
            o.tap(S, *ed[0]["_c"], wait=1.8)
            time.sleep(0.6)
            return ed[0]
        o.sh(S, "shell", "input", "keyevent", "4")
        time.sleep(0.9)
    return None


def shot(name):
    p = os.path.join(OUT, name)
    o.shot(S, p)
    return p


def dict_n():
    """全量词库条目（单字 + 词组）。"""
    return ud.entries()


def phrases(entries):
    """只取词组条目（`→` 后文字长度 > 1）；单字条目是对单字上屏的记账，不是词组学习结果。

    AC-3.4①/③ 判的是「词组是否 +1」，把单字条目算进增量会把 ③ 判成 fail：
    ③ 里第二字「窗」上屏本身就会新增一条 `五笔｜pwtq → 窗 ×1`，与词组学习无关。
    """
    out = []
    for e in entries:
        m = ENTRY_RE.match(e)
        if m and len(m.group(3)) > 1:
            out.append(e)
    return out


def pid():
    return o.sh(S, "shell", "pidof", o.PKG).strip()


def logcat(tag):
    d = o.sh(S, "shell", "logcat", "-d", "-v", "threadtime")
    w("case%s.logcat.txt" % tag, d)
    lines = [l for l in d.splitlines() if "phrase_learn" in l or "IspeechIme" in l]
    return lines


# ───────────────────────── ④ AC-3.7 / 3.12 ─────────────────────────
def case4():
    R = {"case": "④ AC-3.7 / 3.12", "serial": S, "model": "MRR-W29",
         "note": "平板 MRR-W29，非验收机 FMR0224913042917"}
    before = dict_n()
    R["dict_n_before"] = len(before)
    R["dict_klqt_before"] = [e for e in before if "klqt" in e]
    log("[④] dict N=%d klqt=%s" % (len(before), R["dict_klqt_before"]))

    ed = host()
    if not ed:
        R["verdict"] = "blocked"
        R["detail"] = "宿主输入框没起来"
        return R
    R["ime_pid"] = pid()
    # 新输入框里打 klqt（不上屏，只读候选条）
    base.keyseq("klqt")
    time.sleep(1.0)
    p = shot("case4-klqt-cand.png")
    R["screenshot"] = p
    R["field_typed_not_committed"] = o.field_text(S)      # 应为字母 "klqt"（未上屏）
    b = cand_band(p, "case4")
    R["cand_band_raw"] = b
    R["cand_index"] = [r["text"] for r in b]
    R["cand0_is_learned"] = bool(R["cand_index"]) and R["cand_index"][0] == "喂猫"
    R["originals_present"] = ("中国银行" in R["cand_index"]) and ("喂猪" in R["cand_index"])
    # AC-3.12 项数 +1：系统词库 klqt 恰 2 条（wubi86.dict），加已学 1 条 = 3
    R["system_dict_klqt"] = grep_system_dict("klqt")
    R["system_dict_klqt_n"] = len(R["system_dict_klqt"])
    R["cand_total"] = len(R["cand_index"])
    R["cand_total_expected"] = R["system_dict_klqt_n"] + 1
    R["total_plus_one"] = R["cand_total"] == R["cand_total_expected"]
    R["verdict"] = "pass" if (R["cand0_is_learned"] and R["originals_present"]
                              and R["total_plus_one"]) else "fail"
    # 上屏一次交叉验证 index0 的文本（点选会给该条 +1 计数，可接受，随后 ⑤ 路径可复原）
    o.sh(S, "shell", "input", "keyevent", "8")
    time.sleep(1.0)
    R["index0_committed"] = o.field_text(S)
    R["index0_commit_matches"] = R["index0_committed"] == "喂猫"
    if not R["index0_commit_matches"]:
        R["verdict"] = "fail"
    after = dict_n()
    R["dict_n_after"] = len(after)
    R["dict_delta"] = len(after) - len(before)
    return R


def grep_system_dict(code):
    p = os.path.join(os.path.dirname(__file__), "..", "..", "..",
                     "app", "src", "main", "assets", "wubi86.dict")
    p = os.path.abspath(p)
    out = []
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for ln in f:
                if ln.startswith(code + "\t"):
                    out.append(ln.rstrip("\n"))
    return out


# ───────────────────────── ③ AC-3.4③ ─────────────────────────
def case3():
    R = {"case": "③ AC-3.4③", "serial": S, "model": "MRR-W29",
         "note": "平板 MRR-W29，非验收机 FMR0224913042917"}
    before = dict_n()
    R["dict_n_before"] = len(before)
    R["phrase_before"] = phrases(before)
    ed = host()
    if not ed:
        R["verdict"] = "blocked"
        R["detail"] = "宿主输入框没起来"
        return R
    R["ime_pid"] = pid()
    o.sh(S, "shell", "logcat", "-c")
    time.sleep(0.3)
    base.keyseq("klge")           # 首字「喂」
    base.pick(0)
    time.sleep(0.9)
    R["field_after_first"] = o.field_text(S)

    f0 = ime_frame()
    o.sh(S, "shell", "input", "tap", str(PHRASE_KEY[0]), str(PHRASE_KEY[1]))
    time.sleep(1.4)
    f1 = ime_frame()
    R["ime_frame_before_panel"] = f0
    R["ime_frame_panel_open"] = f1
    R["panel_opened"] = bool(f0 and f1 and f1[1] != f0[1])
    shot("case3-panel-open.png")
    # 面板开着时字母进面板筛选框、宿主输入框不变 —— 第二重自证
    R["field_panel_open"] = o.field_text(S)
    o.sh(S, "shell", "input", "keyevent", "4")   # BACK 关面板
    time.sleep(1.2)
    f2 = ime_frame()
    R["ime_frame_panel_closed"] = f2
    # 关面板后顶边回到键盘态；允许 ≤20px 抖动（insets 动画尾差实测 1810 vs 1815）
    R["panel_closed"] = bool(f2 and f0 and abs(f2[1] - f0[1]) <= 20)
    R["field_after_panel_close"] = o.field_text(S)

    base.keyseq("pwtq")           # 第二字「窗」
    base.pick(0)
    time.sleep(1.2)
    R["field_final"] = o.field_text(S)
    shot("case3-after.png")
    lines = logcat("3")
    R["logcat_phrase_learn"] = [l for l in lines if "phrase_learn" in l]
    R["commits"] = [l for l in R["logcat_phrase_learn"] if "phrase_learn commit" in l]
    R["skipped"] = [l for l in R["logcat_phrase_learn"] if "skipped" in l]
    after = dict_n()
    R["dict_n_after"] = len(after)
    R["dict_delta_all"] = len(after) - len(before)
    R["phrase_after"] = phrases(after)
    R["phrase_delta"] = len(R["phrase_after"]) - len(R["phrase_before"])
    R["new_entries_all"] = [e for e in after if e not in before]
    R["new_phrases"] = [e for e in R["phrase_after"] if e not in R["phrase_before"]]
    R["verdict"] = "pass" if (R["panel_opened"] and not R["commits"]
                              and R["phrase_delta"] == 0) else "fail"
    return R


# ───────────────────────── ① AC-3.4① ─────────────────────────
def case1():
    R = {"case": "① AC-3.4①", "serial": S, "model": "MRR-W29",
         "note": "平板 MRR-W29，非验收机 FMR0224913042917"}
    before = dict_n()
    R["dict_n_before"] = len(before)
    ed = base.host()                       # 只换一次宿主：两组同一会话
    if not ed:
        R["verdict"] = "blocked"
        R["detail"] = "宿主输入框没起来"
        return R
    R["ime_pid"] = pid()
    o.sh(S, "shell", "logcat", "-c")
    time.sleep(0.3)
    rows = []
    for i, (a, b) in enumerate(PAIRS, 1):
        base.keyseq(a)
        base.pick(0)
        time.sleep(0.9)                    # 不动光标、不切面板
        c1 = o.field_text(S)
        base.keyseq(b)
        base.pick(0)
        time.sleep(1.1)
        c2 = o.field_text(S)
        cur = dict_n()
        ph = phrases(cur)
        rows.append(dict(group=i, first=a, second=b, chars=[c1, c2],
                         dict_n=len(cur), phrase_n=len(ph),
                         phrase_delta_from_start=len(ph) - len(R["phrase_before"]),
                         learned=[e for e in ph if e not in R["phrase_before"]]))
        log("[①] group%d %s+%s → %r phrases=%d (+%d)"
            % (i, a, b, c2, len(ph), rows[-1]["phrase_delta_from_start"]))
    R["groups"] = rows
    lines = logcat("1")
    R["logcat_phrase_learn"] = [l for l in lines if "phrase_learn" in l]
    R["commits"] = [l for l in R["logcat_phrase_learn"] if "phrase_learn commit" in l]
    R["interrupts"] = [l for l in R["logcat_phrase_learn"] if "reason=interrupt" in l]
    pids = set(re.findall(r"\s(\d+)\s+\d+\s+[DIWE]\s+IspeechIme", "\n".join(R["commits"])))
    R["commit_pids"] = sorted(pids)
    R["pid_stable"] = len(pids) == 1 and R["ime_pid"] in pids
    R["each_group_plus1"] = all(g["phrase_delta_from_start"] == g["group"] for g in rows)
    R["verdict"] = "pass" if (R["each_group_plus1"] and R["pid_stable"]
                              and not R["interrupts"]) else "fail"
    # 收尾：把本轮学到两条删掉，回到 ④ 的干净态由报告注明（不在此处做，避免动词库）
    return R


def main():
    os.makedirs(OUT, exist_ok=True)
    d = base.ident()
    w("device.txt", "\n".join("%-16s %s" % kv for kv in d.items()) + "\n")
    log("[ident]", json.dumps(d, ensure_ascii=False))
    if d["qemu"] == "1" or S.startswith("emulator-"):
        log("BLOCKED: 模拟器不顶替真机")
        return 2
    if len(sys.argv) > 2:
        only = sys.argv[2]
    else:
        only = "all"
    res = {}
    for name, fn in (("case4", case4), ("case3", case3), ("case1", case1)):
        if only != "all" and only != name:
            continue
        log("=== %s ===" % name)
        try:
            res[name] = fn()
        except Exception as e:                      # noqa: BLE001
            res[name] = dict(verdict="error", detail=repr(e))
        log("  -> %s %s" % (res[name]["verdict"], res[name].get("detail", "")))
        w(name + ".json", res[name])
    w("summary.json", res)
    return 0


if __name__ == "__main__":
    sys.exit(main())