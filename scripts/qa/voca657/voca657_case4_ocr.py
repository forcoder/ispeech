#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""④ AC-3.7/3.12 干净态候选序读数（真机 MRR-W29 / adb server 5099）。

候选条不进 `uiautomator dump`（实测 dump 里 0 个 ispeech 节点），逐 index 点选又会
经 `UserDictStore.record()` 自我加权重排 —— 两条既有路线都已被判无效。
本轮改用 **macOS Vision OCR**（`qa-evidence/tools/ocr`，源码见同目录 ocr.swift）
直接读候选条截图上的文字与 y 坐标，一次截图拿到 index0/1/2 的文本，
零点选 ⇒ 零污染。点选只做一次（index0）用于交叉验证 OCR 读数。

用法：ANDROID_ADB_SERVER_PORT=5099 python3 voca657_case4_ocr.py <out>
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o
import voca657_device_20261210 as base

S, OUT = base.S, base.OUT
OCR = os.path.join(OUT, "ocr")


def ocr(path):
    r = subprocess.run([OCR, path], capture_output=True, timeout=120)
    rows = []
    for ln in (r.stdout or b"").decode("utf-8", "replace").splitlines():
        parts = ln.split("\t")
        if len(parts) != 2:
            continue
        try:
            x, y, w, h = (float(v) for v in parts[0].split())
        except ValueError:
            continue
        rows.append(dict(text=parts[1], x=x, y=y, w=w, h=h))
    return rows


def cand_row(rows, img_h=2560, img_w=1600):
    """候选条 = 键盘顶部那一行（y 归一化后 > 0.68），按 x 升序即为 index 序。"""
    band = [r for r in rows if 0.66 < r["y"] < 0.78]
    band.sort(key=lambda r: r["x"])
    return band


def host():
    for _ in range(3):
        ed = base.host()
        if ed:
            return ed
        time.sleep(1.5)
    return None


def main():
    os.makedirs(OUT, exist_ok=True)
    d = base.ident()
    base.w("device.txt", "\n".join("%-16s %s" % kv for kv in d.items()) + "\n")
    R = {"device": d}

    ed = host()
    if not ed:
        R["verdict"] = "blocked"
        R["reason"] = "宿主输入框没起来"
        base.w("case4-ocr.json", R)
        print(json.dumps(R, ensure_ascii=False, indent=1))
        return 1

    pre = o.field_text(S)
    o.sh(S, "shell", "input", "keyevent", " ".join(str(o.CODE[c]) for c in "klqt"))
    time.sleep(1.4)
    typed = o.field_text(S)
    shot = os.path.join(OUT, "case4-klqt-clean.png")
    o.shot(S, shot)
    R["field_before"], R["field_typed"] = pre, typed
    rows = ocr(shot)
    R["ocr_all_lines"] = len(rows)
    band = cand_row(rows)
    R["candidate_row"] = band
    R["candidate_texts"] = [b["text"] for b in band]
    base.w("case4-ocr-raw.json", rows)

    # 交叉验证：点 index0 一次，回读宿主文本（应等于 OCR 读到的第 1 项里的词）
    o.sh(S, "shell", "input", "keyevent", "8")
    time.sleep(1.3)
    R["index0_committed"] = o.field_text(S)
    base.w("case4-ocr.json", R)
    print(json.dumps(R, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())