#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""④ AC-3.7/3.12 单次读数（真机 MRR-W29 / 5099）。

为什么不枚举候选：候选条不进 `uiautomator dump`（实测 dump 里 0 个 ispeech 节点），
逐 index 点选又会经 `UserDictStore.record()` 自我加权重排（上一轮已证）。
本轮做三件事，一次性把可得证据拿全：
  1. 新输入框打 `klqt` → `screencap` 全屏截图（候选条靠图读，人工可复核）；
  2. 同一刻 `logcat -d` 抓全部 `IspeechIme` 行（若包内有候选发射点，这里能读到原文）；
  3. 只点 **index 0 一次**并回读宿主文本 —— 单点 index 0 不改变 index 0 是谁，
     但能给出 cand0 的**文本**证据（不是靠图猜）。
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o
import voca657_device_20261210 as base

S = base.S
OUT = base.OUT


def run():
    os.makedirs(OUT, exist_ok=True)
    R = {"serial": S}
    ed = base.host()
    if not ed:
        return dict(verdict="blocked", detail="宿主输入框没起来")
    R["host_edit"] = ed["_c"]
    o.sh(S, "shell", "logcat", "-c")
    o.sh(S, "shell", "input", "keyevent", " ".join(str(o.CODE[c]) for c in "klqt"))
    time.sleep(1.3)

    # 1) 截图（唯一能读全候选条的手段）
    shot = os.path.join(OUT, "case4-klqt-cand.png")
    o.shot(S, shot)
    R["screenshot"] = shot

    # 2) 同一刻 logcat 全量 ispeech 行
    lg = o.sh(S, "shell", "logcat", "-d", "-v", "time")
    lines = [l for l in lg.splitlines() if "IspeechIme" in l or "Ispeech" in l]
    with open(os.path.join(OUT, "case4-logcat.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    R["logcat_lines"] = len(lines)
    R["cand_emit"] = [l for l in lines if re.search(r"cand|candidate|klqt", l, re.I)][:20]

    # 3) 点 index 0 一次，回读宿主文本 → cand0 的文本证据
    o.sh(S, "shell", "input", "keyevent", "8")
    time.sleep(1.2)
    txt = o.field_text(S)
    R["cand0_text"] = txt
    R["committed"] = txt not in ("", "klqt")

    # 4) 再打一次 klqt，看剩余候选是否含系统两条（此项仍须图读，这里只记宿主回读）
    verdict = "pass-cand0" if R["committed"] else "fail-cand0"
    return dict(verdict=verdict,
                detail="cand0 上屏文本=%r；logcat 候选发射点=%d 行；全屏截图 %s"
                       % (txt, len(R["cand_emit"]), shot),
                **R)


if __name__ == "__main__":
    r = run()
    base.w("case4-result.json", r)
    print(json.dumps(r, ensure_ascii=False, indent=1))