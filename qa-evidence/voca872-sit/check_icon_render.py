#!/usr/bin/env python3
"""VOCA-872 键面渲染门禁：回删键必须画出图案，不能是空白键面。

真机反馈「没有删除键」的根因之一，是键面用 `⌫`（U+232B）字形渲染，缺字体的 ROM
会画成空白。本脚本从 uiautomator 层级里取回删键的 bounds，裁到截图里度量深色像素占比，
低于阈值即判 FAIL —— 无论修复手法是字形还是矢量，只要键面有可见图案就算过。

用法：
    python3 qa-evidence/voca872-sit/check_icon_render.py pages/symbol-p1.png pages/symbol-p1.xml
"""
import re
import sys

from PIL import Image

# 同屏截图里，148x143 的键面画出图标时深色像素占比约 4.5%–5%；
# 空白键面为 0%，被字体换成豆腐块时也远低于该值。
MIN_DARK_RATIO = 0.02
DARK_LUMA = 130


def key_bounds(xml_path: str, desc: str = "⌫"):
    xml = open(xml_path, encoding="utf-8").read()
    for node in re.findall(r"<node[^>]*/?>", xml):
        if f'content-desc="{desc}"' in node or f'text="{desc}"' in node:
            m = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
            if m:
                cls = re.search(r'class="([^"]+)"', node)
                return tuple(int(v) for v in m.groups()), (cls.group(1) if cls else "?")
    raise SystemExit(f"FAIL: 层级里找不到键面为 {desc} 的按键（{xml_path}）")


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    png, xml = sys.argv[1], sys.argv[2]
    box, cls = key_bounds(xml)
    crop = Image.open(png).convert("RGB").crop(box)
    pixels = list(crop.getdata())
    dark = sum(1 for p in pixels if sum(p) / 3 < DARK_LUMA)
    ratio = dark / len(pixels)
    verdict = "PASS" if ratio >= MIN_DARK_RATIO else "FAIL"
    print(
        f"{verdict}: 回删键键面（{cls}）bounds={box} 深色像素 {dark}/{len(pixels)}"
        f" = {ratio:.2%}（阈值 ≥{MIN_DARK_RATIO:.0%}）"
    )
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())