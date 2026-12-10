#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 导航基元（真机 UDTGK22212000004 / MRR-W29，adb server 端口 5099）。

上一轮踩到的坑：`am start MainActivity` 只会把已在栈里的设置页带到前台，
若上次停在「快捷短语」子页，后续 `键盘与输入` 的匹配会点到别的控件。
本模块每次都先连续 BACK 到根页（`智语 iSpeech` 可见）再逐级进入，并在每级校验锚点文本。
"""
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o

S = os.environ.get("SERIAL", "UDTGK22212000004")
ENTRY = re.compile(r"^(拼音|五笔)｜(\S+) → (\S+) ×(\d+)$")


def texts(xml):
    return [(o.T(n), n.get("_c"), n) for n in o.nodes(xml) if o.T(n)]


def focus():
    d = o.sh(S, "shell", "dumpsys", "window")
    part = d.split("mCurrentFocus=")[-1].split("\n")[0]
    return part.strip()


def wait_text(needle, tries=10, gap=0.7):
    for _ in range(tries):
        if any(needle in t for t, _c, _n in texts(o.dump(S))):
            return True
        time.sleep(gap)
    return False


def tap_text(needle, wait=2.2, exact=False):
    for _ in range(6):
        hits = [(t, c, n) for t, c, n in texts(o.dump(S))
                if (t == needle if exact else needle in t) and c]
        if hits:
            o.tap(S, *hits[0][1], wait=wait)
            return True
        time.sleep(0.8)
    return False


def to_root():
    """BACK 到设置根页（锚点：`智语 iSpeech`）。"""
    o.open_settings(S)
    for _ in range(8):
        if any(t == "智语 iSpeech" for t, _c, _n in texts(o.dump(S))):
            return True
        o.sh(S, "shell", "input", "keyevent", "4")
        time.sleep(1.0)
        if "com.ispeech.ime" not in focus():
            o.open_settings(S)
            time.sleep(1.5)
    return False


def to_keyboard_page():
    """根页 → 键盘与输入（锚点：`中文输入法`）。"""
    if not to_root():
        return False
    # 点「键盘与输入」整行（label 在左侧，点行中心更稳）
    rows = [(t, c) for t, c, n in texts(o.dump(S)) if t == "键盘与输入"]
    if not rows:
        return False
    x, y = rows[0][1]
    o.tap(S, 800, y, wait=2.4)
    return wait_text("中文输入法", tries=8)


def to_dict_section():
    """键盘与输入页 → 滚到「用户词库」标题可见。"""
    if not to_keyboard_page():
        return False
    for _ in range(6):
        if any(t == "用户词库" for t, _c, _n in texts(o.dump(S))):
            return True
        o.sh(S, "shell", "input", "swipe", "800", "2100", "800", "800", "300")
        time.sleep(1.0)
    return any(t == "用户词库" for t, _c, _n in texts(o.dump(S)))


def dict_entries(full=True, pages=24):
    """全量枚举用户词库（去重、保序）。`full=False` 只读当前屏。"""
    if not to_dict_section():
        raise SystemExit("BLOCKED: 用户词库入口不可达")
    for _ in range(16):                     # 先滚到顶
        o.sh(S, "shell", "input", "swipe", "800", "700", "800", "2300", "180")
        time.sleep(0.25)
    time.sleep(0.9)
    seen, order = set(), []
    for page in range(pages if full else 1):
        ents = [m.group(0) for m in
                (ENTRY.match(t) for t, _c, _n in texts(o.dump(S))) if m]
        for e in ents:
            if e not in seen:
                seen.add(e)
                order.append(e)
        if not full:
            break
        o.sh(S, "shell", "input", "swipe", "800", "2250", "800", "1050", "280")
        time.sleep(0.85)
    return order


def find_row_and_delete(target):
    """在当前屏找命中 `target`（形如 '五笔｜klqt → 喂猫'）的行及其同行「删除」按钮。"""
    items = texts(o.dump(S))
    rows = [(t, c) for t, c, _n in items if ENTRY.match(t) and target in t]
    dels = [(t, c) for t, c, _n in items if t == "删除" and c]
    if not rows:
        return None, None
    ry = rows[0][1][1]
    best = min(dels, key=lambda d: abs(d[1][1] - ry)) if dels else None
    return rows[0], best


def learning_switch():
    """返回「用户词频学习」当前是否开启（读 Switch 节点的 checked）。"""
    if not to_keyboard_page():
        raise SystemExit("BLOCKED: 键盘与输入页不可达")
    for _ in range(6):
        ns = o.nodes(o.dump(S))
        hit = None
        for i, n in enumerate(ns):
            if o.T(n) == "用户词频学习":
                hit = i
                break
        if hit is not None:
            y = ns[hit].get("_c", (0, 0))[1]
            cands = [n for n in ns
                     if n.get("class", "").endswith("Switch") and n.get("_c")
                     and abs(n["_c"][1] - y) < 90]
            if cands:
                return cands[0].get("checked") == "true", cands[0]["_c"]
            return "?", None
        o.sh(S, "shell", "input", "swipe", "800", "2100", "800", "1000", "300")
        time.sleep(0.9)
    return "?", None


def set_learning(on):
    state, c = learning_switch()
    if state == "?" or c is None:
        return "?"
    if state != on:
        o.tap(S, *c, wait=1.6)
        state = learning_switch()[0]
    return state