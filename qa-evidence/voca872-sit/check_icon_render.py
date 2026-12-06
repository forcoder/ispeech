#!/usr/bin/env python3
"""VOCA-872 键面渲染门禁：回删键必须由矢量图标画出，不能靠 `⌫` 字形。

为什么不能只看深色像素占比：模拟器字体里 U+232B 是有字形的，vc10 那版「字形渲染」的坏样本
量出来是 2.08%，比旧阈值 2% 还高 —— 阈值门禁对真机故障没有任何判别力（质检 2026-12-06
打回项 2 的原话：「阈值 2% 无判别力，坏样本 2.08% 也过」）。

现在的判据改成结构性断言 + 像素双证：
  1) 结构性：键面节点 class 必须是 `android.widget.ImageView`（走 [KeyDef.iconRes] 的矢量
     图标分支）。只要是 TextView，就说明这一页还在靠字形画 —— 真机缺字体的 ROM 上必空白，
     直接 FAIL，跟在模拟器上量出多少深色像素无关。
  2) 像素性：按键面 bounds 裁图后必须有可见图案（深色占比 >= 1%）。这一条只用来抓
     「ImageView 在、但 drawable 没进包 / 没着色」的空白键面。

用法：
    python3 qa-evidence/voca872-sit/check_icon_render.py pages/symbol-p1.png pages/symbol-p1.xml

退出码：0 通过；1 FAIL；2 用法错误。
"""
import re
import sys

from PIL import Image

# 键面画出图标时实测深色像素占比约 4.5%–5%（148x143 键面，24dp 描边图标）；
# 空白 ImageView 为 0%。阈值取 1%：只判「有没有画出东西」，字形 / 矢量的判别交给
# 上面的 ImageView 断言，不再让阈值承担它判不了的事。
MIN_DARK_RATIO = 0.01
DARK_LUMA = 130

# 矢量图标分支的节点类型（见 SoftKeyboardView.createKey 的 iconView）。
ICON_CLASS = "android.widget.ImageView"


def key_node(xml_path: str, desc: str = "⌫"):
    """在 uiautomator 层级里找键面为 [desc] 的节点，返回 (bounds, class)。"""
    xml = open(xml_path, encoding="utf-8").read()
    for node in re.findall(r"<node[^>]*/?>", xml):
        if f'content-desc="{desc}"' in node or f'text="{desc}"' in node:
            m = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
            if not m:
                continue
            cls = re.search(r'class="([^"]+)"', node)
            return tuple(int(v) for v in m.groups()), (cls.group(1) if cls else "?")
    raise SystemExit(f"FAIL: 层级里找不到键面为 {desc} 的按键（{xml_path}）")


def dark_ratio(png_path: str, box) -> float:
    crop = Image.open(png_path).convert("RGB").crop(box)
    pixels = list(crop.getdata())
    dark = sum(1 for p in pixels if sum(p) / 3 < DARK_LUMA)
    return dark / len(pixels)


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    png, xml = sys.argv[1], sys.argv[2]
    box, cls = key_node(xml)
    ratio = dark_ratio(png, box)

    ok_class = cls == ICON_CLASS
    ok_pixels = ratio >= MIN_DARK_RATIO
    verdict = "PASS" if (ok_class and ok_pixels) else "FAIL"

    print(
        f"{verdict}: 回删键键面 class={cls}"
        f"（要求 {ICON_CLASS}；{'矢量图标' if ok_class else '字形渲染 —— 真机缺字体即空白'}）"
        f" bounds={box} 深色像素 {ratio:.2%}（要求 ≥{MIN_DARK_RATIO:.0%}）"
    )
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())