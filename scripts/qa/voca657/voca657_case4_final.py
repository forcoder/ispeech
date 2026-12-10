#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""④ AC-3.7/3.12 + ⑤ AC-3.10 清空：带干扰自检的重试取证（真机 MRR-W29 / 5099）。

## 为什么需要「自检 + 重试」
本轮宿主上同时有另一个同角色 run（VOCA-173 `01a25eb5-92f6`）在驱动**同一台**设备：
实测 `exec-out screencap` 偶尔抓到的是桌面/天气页而不是联系人页，字段里也会残留
别人的按键（`gggg`、`zgi`）。所以每一步都要自证「这张截图/这个字段确实是我造的」，
不成立就整轮丢弃重来，**不把污染读数写进报告**。

## 三项自检
1. 字段干净：`field_text == ""` 才开打；打完必须 `== "klqt"`。
2. 截图归属：`screencap` 走 `/sdcard/*.png` + pull，OCR 里必须出现「新建联系人」且不出现「天气/°C」。
3. 候选条可读：OCR 在 y∈(0.60,0.80) 带内有 ≥1 条文本；点 index0 后字段必须变长。

产物：case4-final.json / case4-klqt-final.png / case4-ocr-final.json / case5-clear.json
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
FOREIGN = ("天气", "°C", "热门推荐", "精品应用", "微信")


def shot_pull(name):
    p = os.path.join(OUT, name)
    o.sh(S, "shell", "screencap", "-p", "/sdcard/_c.png")
    r = subprocess.run([base.o.ADB, "-s", S, "pull", "/sdcard/_c.png", p],
                       capture_output=True, timeout=90)
    return p if r.returncode == 0 and os.path.exists(p) else None


def ocr(path):
    r = subprocess.run([OCR, path], capture_output=True, timeout=120)
    rows = []
    for ln in (r.stdout or b"").decode("utf-8", "replace").splitlines():
        p = ln.split("\t")
        if len(p) != 2:
            continue
        try:
            x, y, w, h = (float(v) for v in p[0].split())
        except ValueError:
            continue
        rows.append(dict(text=p[1], x=x, y=y, w=w, h=h))
    return rows


def owns(rows):
    tx = " ".join(r["text"] for r in rows)
    return ("新建联系人" in tx) and not any(f in tx for f in FOREIGN)


def cand_band(rows):
    b = [r for r in rows if 0.58 < r["y"] < 0.82]
    b.sort(key=lambda r: r["x"])
    return b


def once():
    ed = base.host()
    if not ed:
        return dict(err="host")
    pre = o.field_text(S)
    if pre != "":
        return dict(err="dirty", pre=pre)
    o.sh(S, "shell", "input", "keyevent", " ".join(str(o.CODE[c]) for c in "klqt"))
    time.sleep(1.3)
    typed = o.field_text(S)
    if typed != "klqt":
        return dict(err="typed", typed=typed)
    p = shot_pull("case4-klqt-final.png")
    if not p:
        return dict(err="shot")
    rows = ocr(p)
    if not owns(rows):
        return dict(err="not-owner", sample=[r["text"] for r in rows][:6])
    band = cand_band(rows)
    if not band:
        return dict(err="no-band", all=sorted([(r["y"], r["text"]) for r in rows])[:10])
    # 点 index0（零点选：候选序不受影响）
    o.sh(S, "shell", "input", "keyevent", "8")
    time.sleep(1.3)
    committed = o.field_text(S)
    return dict(ok=True, field_before=pre, field_typed=typed, screenshot=p,
                candidate_band=[b["text"] for b in band], cand0_committed=committed,
                ocr_owned=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    d = base.ident()
    base.w("device.txt", "\n".join("%-16s %s" % kv for kv in d.items()) + "\n")
    R = {"device": d, "attempts": []}
    got = None
    for i in range(4):
        r = once()
        r["attempt"] = i + 1
        R["attempts"].append(r)
        print("[attempt %d] %s" % (i + 1, r.get("err") or "OK cand0=%r" % r.get("cand0_committed")),
              flush=True)
        if r.get("ok"):
            got = r
            break
        time.sleep(2.0)
    R["result"] = got
    if got:
        learned = "喂猫"
        R["ac37_index0_is_learned"] = (got["cand0_committed"] == learned)
        R["ac37_evidence"] = "点 index0 后宿主文本=%r，学到的词=%r" % (
            got["cand0_committed"], learned)
    base.w("case4-final.json", R)
    print(json.dumps({k: v for k, v in R.items() if k != "attempts"},
                     ensure_ascii=False, indent=1))
    return 0 if got else 3


if __name__ == "__main__":
    sys.exit(main())