#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 用户词库读数（真机 MRR-W29 / adb 5099）：设置 → 键盘与输入 → 用户词库。

`voca657_nav.dict_entries()` 在本轮 vc13 上不稳（`to_keyboard_page()` 的锚点
「中文输入法」在 vc13 页面上不存在，返回 False 后 `to_dict_section()` 仍能滚到词库区，
但 `dict_entries()` 会先 SystemExit）。本模块只做一件事：稳地读全量条目。

判据：条目形如 `五笔｜klqt → 喂猫 ×1`（`UserDictStore` 渲染格式），数量 = 词库条目数。
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o

S = os.environ.get("SERIAL", "UDTGK22212000004")
ENTRY = re.compile(r"^(拼音|五笔)｜(\S+?) → (\S+) ×(\d+)$")


ANCHORS = ("智语 iSpeech", "键盘与输入", "中文输入法", "用户词库")


def _open_root():
    """回到设置根页。IME 刚被 force-stop 时首屏可能仍是别的 App，故多次拉起 + 放宽锚点。"""
    for attempt in range(3):
        o.sh(S, "shell", "am", "start", "-n", o.PKG + "/com.ispeech.settings.MainActivity",
             "-f", "0x10000000")
        time.sleep(2.6 + attempt)
        for _ in range(6):
            ts = [o.T(n) for n in o.nodes(o.dump(S)) if o.T(n)]
            if "智语 iSpeech" in ts:
                return True
            if "用户词库" in ts or "中文输入法" in ts:
                # 已深入子页：BACK 到根
                o.sh(S, "shell", "input", "keyevent", "4")
                time.sleep(0.9)
                continue
            time.sleep(0.8)
    return False


def _to_dict_section():
    if not _open_root():
        return False
    # 根页 → 键盘与输入（点整行，标签在左）
    for _ in range(4):
        ns = o.nodes(o.dump(S))
        row = [n for n in ns if o.T(n) == "键盘与输入" and n.get("_c")]
        if row:
            o.tap(S, 800, row[0]["_c"][1], wait=2.4)
            break
        time.sleep(1.0)
    time.sleep(1.2)
    for _ in range(10):
        ts = [o.T(n) for n in o.nodes(o.dump(S)) if o.T(n)]
        if "用户词库" in ts:
            return True
        o.sh(S, "shell", "input", "swipe", "800", "2100", "800", "900", "300")
        time.sleep(1.0)
    return False


def entries():
    """全量枚举（去重、保序）。入口不可达时抛 RuntimeError，不静默返回 0。"""
    last = None
    for _ in range(3):
        try:
            ok = _to_dict_section()
        except Exception as e:              # noqa: BLE001
            last, ok = e, False
        if ok:
            break
        time.sleep(2.0)
    else:
        raise RuntimeError("用户词库入口不可达%s" % ("" if last is None else " (%r)" % last))
    # 滚回顶部（用户词库区标题附近），再逐屏下滚
    for _ in range(10):
        o.sh(S, "shell", "input", "swipe", "800", "900", "800", "2200", "250")
        time.sleep(0.4)
    time.sleep(0.8)
    seen, order = set(), []
    for _ in range(14):
        for n in o.nodes(o.dump(S)):
            t = o.T(n)
            if ENTRY.match(t) and t not in seen:
                seen.add(t)
                order.append(t)
        o.sh(S, "shell", "input", "swipe", "800", "2200", "800", "1000", "300")
        time.sleep(0.9)
    return order


if __name__ == "__main__":
    e = entries()
    print(json.dumps(e, ensure_ascii=False, indent=1))
    print("N=%d" % len(e))