#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 ③ AC-3.4③ 单会话收口（2026-12-10 · 只跑 ③，不碰 ①②④⑤⑥）。

判据（督导员 v3 口径，两条腿必须同时成立）：
  腿 A：日志无 `phrase_learn commit`
  腿 B：词库 N_after == N_before（词库入口必须在起跑时**读到**，N_before=0 视为无读数 = 未验）

自证要求：
  - 面板真的开过：IME 窗口 mFrame 顶边位移（键盘态 ≈1810 → 面板态 ≈1003）
  - 面板关得回来：顶边回到键盘态 ±20px
  - 首字/第二字都上屏到宿主，且两个单字条目起跑前已在词库中
    （单字上屏本身只抬次数、不增条目，故 N 不变只可能来自「没有词组入表」）

用法：ANDROID_ADB_SERVER_PORT=5099 python3 voca657_case3_final_20261210.py <outdir>
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o                      # noqa: E402
import voca657_device_20261210 as base           # noqa: E402
import userdict_reader as ud                     # noqa: E402

S = os.environ.get("SERIAL", "UDTGK22212000004")
OUT = sys.argv[1] if len(sys.argv) > 1 else "qa-evidence/voca657-20261210-c3final"
PHRASE_KEY = (671, 1990)      # 工具栏第 4 键「短语」；本轮先做位移自证再算数
FIRST, SECOND = "klge", "pwtq"   # 喂 / 窗（两个字起跑前均已在词库，单字上屏不增条目）


def log(*a):
    print(*a, flush=True)


def w(name, obj):
    p = os.path.join(OUT, name)
    with open(p, "w") as f:
        f.write(obj if isinstance(obj, str)
                else json.dumps(obj, ensure_ascii=False, indent=1))
    return p


def ime_frame():
    d = o.sh(S, "shell", "dumpsys", "window", "windows")
    for seg in d.split("Window #"):
        if " InputMethod}:" in seg.split("\n")[0]:
            m = re.search(r"mFrame=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", seg)
            if m:
                return list(map(int, m.groups()))
    return None


def shot(name):
    p = os.path.join(OUT, name)
    o.shot(S, p)
    return p


def dict_entries():
    return ud.entries()


def main():
    os.makedirs(OUT, exist_ok=True)
    R = {"case": "③ AC-3.4③", "serial": S, "model": "MRR-W29",
         "note": "平板 MRR-W29，非登记验收机 FMR0224913042917；本会话只跑 ③"}
    d = base.ident()
    w("device.txt", "\n".join("%-16s %s" % kv for kv in d.items()) + "\n")
    R["device"] = d
    log("[ident]", json.dumps(d, ensure_ascii=False))
    if d["qemu"] == "1" or S.startswith("emulator-"):
        R["verdict"] = "blocked"
        R["detail"] = "模拟器不顶替真机"
        w("case3.json", R)
        return 2

    # ── 腿 B 前置：词库入口必须读到 ──
    try:
        before = dict_entries()
    except Exception as e:                                    # noqa: BLE001
        R["verdict"] = "error"
        R["detail"] = "词库入口不可读（起跑前）：%r" % (e,)
        w("case3.json", R)
        return 3
    R["dict_n_before"] = len(before)
    R["dict_before"] = before
    w("dict-before.txt", "\n".join(before) + "\n")
    log("[③] 词库 BEFORE N=%d" % len(before))
    if len(before) == 0:
        R["verdict"] = "unverified"
        R["detail"] = "N_before=0 无读数，判据不可成立（不按空过升 PASS）"
        w("case3.json", R)
        return 4
    first_entry = [e for e in before if re.match(r"^五笔｜%s →" % FIRST, e)]
    second_entry = [e for e in before if re.match(r"^五笔｜%s →" % SECOND, e)]
    R["first_char_prelearned"] = first_entry
    R["second_char_prelearned"] = second_entry

    # ── 会话 ──
    ed = base.host()
    if not ed:
        R["verdict"] = "blocked"
        R["detail"] = "宿主输入框没起来"
        w("case3.json", R)
        return 5
    R["host"] = list(ed["_c"])
    R["ime_pid"] = o.sh(S, "shell", "pidof", o.PKG).strip()
    o.sh(S, "shell", "logcat", "-c")
    time.sleep(0.4)

    base.keyseq(FIRST)          # 首字「喂」
    base.pick(0)
    time.sleep(1.1)
    R["field_after_first"] = o.field_text(S)

    f0 = ime_frame()
    o.sh(S, "shell", "input", "tap", str(PHRASE_KEY[0]), str(PHRASE_KEY[1]))
    time.sleep(1.5)
    f1 = ime_frame()
    R["ime_frame_keyboard"] = f0
    R["ime_frame_panel_open"] = f1
    R["panel_opened"] = bool(f0 and f1 and abs(f1[1] - f0[1]) > 100)
    R["panel_delta"] = (f1[1] - f0[1]) if (f0 and f1) else None
    R["screenshot_panel_open"] = shot("case3-panel-open.png")
    R["field_panel_open"] = o.field_text(S)      # 面板开着时字母进筛选框，宿主不变

    o.sh(S, "shell", "input", "keyevent", "4")   # BACK 关面板
    time.sleep(1.4)
    f2 = ime_frame()
    R["ime_frame_panel_closed"] = f2
    R["panel_closed"] = bool(f2 and f0 and abs(f2[1] - f0[1]) <= 20)
    R["field_after_panel_close"] = o.field_text(S)

    base.keyseq(SECOND)         # 第二字「窗」
    base.pick(0)
    time.sleep(1.4)
    R["field_final"] = o.field_text(S)
    R["screenshot_after"] = shot("case3-after.png")

    # ── 腿 A：日志 ──
    lg = o.sh(S, "shell", "logcat", "-d", "-v", "threadtime")
    w("case3.logcat.txt", lg)
    phrases = [l for l in lg.splitlines() if "phrase_learn" in l]
    R["logcat_phrase_learn"] = phrases
    R["commits"] = [l for l in phrases if "phrase_learn commit" in l]
    R["skipped"] = [l for l in phrases if "skipped" in l]
    # 腿 A 的活性对照：`phrase_learn` 只在真触发时才打印，零行既可能是「无 commit」
    # 也可能是日志通道整体不可见。故要求**同一 pid** 的 `IspeechIme` D 行在窗口内出现，
    # 证明通道活着；通道不活 ⇒ 腿 A 无读数，判 unverified，不按空过升 PASS。
    pid = R["ime_pid"]
    same_pid = [l for l in lg.splitlines()
                if "IspeechIme" in l and re.search(r"\s%s\s+%s\s+[DIWE]\s" % (pid, pid), l)]
    R["logcat_same_pid_lines"] = same_pid
    R["logcat_channel_live"] = bool(phrases) or bool(same_pid)
    R["logcat_visible"] = R["logcat_channel_live"]

    # ── 腿 B：词库 ──
    after = dict_entries()
    R["dict_n_after"] = len(after)
    R["dict_after"] = after
    w("dict-after.txt", "\n".join(after) + "\n")
    R["dict_n_unchanged"] = len(after) == len(before)
    R["new_entries"] = [e for e in after if e not in before]
    R["removed_entries"] = [e for e in before if e not in after]

    cases_ok = R["panel_opened"] and R["panel_closed"]
    legs_ok = (not R["commits"]) and R["dict_n_unchanged"]
    if not cases_ok or not R["logcat_channel_live"]:
        # 日志通道不可见时不能把「没有 commit」当成证据
        R["verdict"] = "unverified"
        R["detail"] = ("面板自证失败（opened=%s closed=%s）" % (R["panel_opened"], R["panel_closed"])
                       if not cases_ok else "logcat 无 phrase_learn 行且无同 pid 活性行，腿 A 无读数")
    else:
        R["verdict"] = "pass" if legs_ok else "fail"
        R["detail"] = ("腿A 无 commit=%s（phrase_learn 行 %d 条，同 pid 活性行 %d 条）"
                       " 腿B N %d→%d 不变=%s 新增=%d"
                       % (not R["commits"], len(phrases), len(same_pid),
                          len(before), len(after), R["dict_n_unchanged"], len(R["new_entries"])))
    log("[③] %s  %s" % (R["verdict"], R["detail"]))
    w("case3.json", R)
    return 0 if R["verdict"] == "pass" else 6


if __name__ == "__main__":
    sys.exit(main())