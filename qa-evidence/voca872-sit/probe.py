#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-872 SIT 读数辅助：从 uiautomator 层级里按语义取键盘 / 宿主应用的元素。

为什么需要它：`com.ispeech.ime` 既是输入法包名也是 App 包名（设置页 MainActivity 同包），
单看 window 里的 package 会把设置页当成键盘；而且各布局页行数不同，工具栏 y 会上下移动，
写死像素坐标必然错位。所以统一按「含空格键 + 可点节点最多」挑键盘窗口，键位按文案定位。

用法（stdin 传入 uiautomator --windows 的 XML）：
  probe.py keys         # 可点键：label<TAB>cx<TAB>cy<TAB>top<TAB>bottom
  probe.py bottom       # 最下一行可点键，以 " / " 连接
  probe.py title        # 页码条文案（单页布局输出占位说明）
  probe.py fields       # 宿主联系人三个 EditText 的 text
  probe.py fieldpos     # 「First name」栏中心点 "cx cy"
  probe.py toolbar      # 工具栏键文案（y 最小的一带）
  probe.py find LABEL   # 按标签定位键，输出 "cx cy"（先精确、再包含）
"""
import re
import sys

KEYBOARD_PKG = "com.ispeech.ime"
HOST_PKG = "com.google.android.contacts"
NAV_BAR_TOP = 2200  # 系统导航栏起始 y，排除掉


def windows(xml):
    for wm in re.finditer(r"<window[^>]*>(.*?)</window>", xml, re.S):
        yield wm.group(0), wm.group(1)


def nodes(body):
    return [m.group(0) for m in re.finditer(r"<node[^>]*>", body)]


def attr(node, name):
    m = re.search(name + r'="([^"]*)"', node)
    return m.group(1) if m else ""


def bounds(node):
    m = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
    if not m:
        return None
    return tuple(int(v) for v in m.groups())


def keyboard_body(xml):
    """挑出真正的键盘窗口：优先含「空格」键，其次可点节点最多。"""
    cands = []
    for full, body in windows(xml):
        if KEYBOARD_PKG not in full:
            continue
        click = [n for n in nodes(body) if attr(n, "clickable") == "true"]
        cands.append(((1 if "空格" in body else 0, len(click)), body))
    return max(cands, key=lambda x: x[0])[1] if cands else ""


def clickable_keys(xml):
    body = keyboard_body(xml)
    out = []
    for n in nodes(body):
        if attr(n, "clickable") != "true":
            continue
        label = attr(n, "text").replace("&#127908;", "VOICE") or attr(n, "content-desc")
        b = bounds(n)
        if not label or not b:
            continue
        x1, y1, x2, y2 = b
        out.append((label, (x1 + x2) // 2, (y1 + y2) // 2, y1, y2))
    return out


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "keys"
    xml = sys.stdin.read()

    if cmd == "keys":
        for label, cx, cy, top, bot in clickable_keys(xml):
            print("%s\t%d\t%d\t%d\t%d" % (label, cx, cy, top, bot))
        return

    if cmd == "bottom":
        rows = {}
        for label, cx, _cy, top, _bot in clickable_keys(xml):
            if top >= NAV_BAR_TOP:
                continue
            rows.setdefault(top, []).append((cx, label))
        bands = []
        for k in sorted(rows):
            if bands and k - bands[-1][-1] <= 8:
                bands[-1].append(k)
            else:
                bands.append([k])
        last = bands[-1] if bands else []
        # 同一行内各键 top 有 1-6px 抖动，整体按 x 从左到右排，保证键序稳定
        flat = []
        for k in last:
            flat.extend(rows[k])
        print(" / ".join(label for _cx, label in sorted(flat)))
        return

    if cmd == "toolbar":
        keys = [k for k in clickable_keys(xml) if k[3] < NAV_BAR_TOP]
        if not keys:
            print("")
            return
        top = min(k[3] for k in keys)
        band = [k for k in keys if k[3] - top <= 8]
        print(" / ".join(k[0] for k in band))
        return

    if cmd == "title":
        for n in nodes(keyboard_body(xml)):
            txt = attr(n, "text")
            if "点此翻页" in txt:
                print(txt)
                return
        print("(single page, no page bar)")
        return

    if cmd == "fields":
        vals = []
        for full, body in windows(xml):
            if HOST_PKG not in full:
                continue
            for n in nodes(body):
                if "EditText" not in n:
                    continue
                vals.append(attr(n, "text"))
        print(" | ".join(vals[:3]))
        return

    if cmd == "fieldpos":
        # 「First name」栏在页面顶部（y < 键盘顶），而键盘窗口里也有同名节点；
        # 因此取 y 最小、且中心点落在键盘上沿之上的那个 EditText。
        kb = keyboard_body(xml)
        kb_top = None
        for n in nodes(kb):
            b = bounds(n)
            if b:
                kb_top = b[1] if kb_top is None else min(kb_top, b[1])
        limit = kb_top if kb_top is not None else 10 ** 6
        best = None
        for _full, body in windows(xml):
            if HOST_PKG not in body:
                continue
            for n in nodes(body):
                if "EditText" not in n:
                    continue
                b = bounds(n)
                if not b:
                    continue
                cx, cy = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
                if cy >= limit:
                    continue
                if attr(n, "text") == "First name" and best is None:
                    best = (cx, cy)
        if best is None:
            # 退而求其次：键盘上沿之上可点节点里的第一个 EditText
            for _full, body in windows(xml):
                if HOST_PKG not in body:
                    continue
                for n in nodes(body):
                    if "EditText" not in n:
                        continue
                    b = bounds(n)
                    if not b or b[1] >= limit:
                        continue
                    best = ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)
                    break
            # 「First name」为空栏时 text 会是 hint 而不是内容，兜底用页面顶部的第一个输入栏
        print("%d %d" % best if best else "")
        return

    if cmd == "find":
        # 按标签找键，输出 "cx cy"；先精确、再包含。匹配放在 Python 里做：
        # macOS awk 在 UTF-8 locale 下对多字节字符串的 == 比较不可靠（实测会命中错键）。
        want = sys.argv[2]
        keys = clickable_keys(xml)
        for label, cx, cy, _t, _b in keys:
            if label == want:
                print("%d %d" % (cx, cy))
                return
        for label, cx, cy, _t, _b in keys:
            if want in label:
                print("%d %d" % (cx, cy))
                return
        print("")
        return

    raise SystemExit("unknown command: " + cmd)


if __name__ == "__main__":
    main()