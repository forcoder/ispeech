#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 ⑤ AC-3.10 单条删除专项（真机 UDTGK22212000004 / MRR-W29）。

只做两件事：
  1) 用户词库里定位 `五笔｜klqt → 喂猫` 行，点同行「删除」，截图 + dump 双证该行消失；
  2) 回宿主拼 klqt，确认 cand0 不再是「喂猫」。

做法要点（上一轮失败原因）：词库行滚动后「删除」按钮与行的 y 漂移，
本脚本每次读当前屏 dump，按「同一行文字块的 y 中心」选最近的「删除」按钮，
即时点击而不缓存坐标。
"""
import json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o

S = "UDTGK22212000004"
OUT = sys.argv[1] if len(sys.argv) > 1 else "qa-evidence/voca657-vc13-final"
TARGET_CODE, TARGET_TEXT = os.environ.get("TC","klqt"), os.environ.get("TT","喂猫")
ENTRY_RE = re.compile(r"^(拼音|五笔)｜(\S+?) → (\S+) ×(\d+)$")
ROW_RE = re.compile(r"^五笔｜klqt → \S+$")


def log(*a):
    print(*a, flush=True)


def texts(xml):
    out = []
    for n in o.nodes(xml):
        t = o.T(n)
        if t:
            out.append((t, n.get("_c"), n))
    return out


def find_row_and_delete(xml):
    """返回 (行文字, 行y, 删除按钮中心)。按行文字 y 中心挑最近的「删除」。"""
    items = texts(xml)
    rows = [(t, c) for t, c, _ in items if ENTRY_RE.match(t) and TARGET_CODE in t and TARGET_TEXT in t]
    dels = [(t, c) for t, c, _ in items if t == "删除" and c]
    if not rows:
        return None, rows, dels
    ry = rows[0][1][1]
    best = min(dels, key=lambda d: abs(d[1][1] - ry)) if dels else None
    return best, rows, dels


def scroll_down(n=1, dur=300):
    for _ in range(n):
        o.sh(S, "shell", "input", "swipe", "740", "2200", "740", "800", str(dur))
        time.sleep(0.9)


def scroll_top():
    for _ in range(14):
        o.sh(S, "shell", "input", "swipe", "740", "700", "740", "2250", "200")
        time.sleep(0.35)
    time.sleep(0.8)


def main():
    os.makedirs(OUT, exist_ok=True)
    R = {"serial": S, "model": None, "pre": {}, "delete": {}, "post": {}}

    R["model"] = o.sh(S, "shell", "getprop", "ro.product.model").strip()
    R["version_code"] = o.sh(S, "shell", "dumpsys", "package", o.PKG).split("versionCode=")[-1].split()[0]
    log("device:", R["serial"], R["model"], "vc", R["version_code"])

    o.open_kb(S)
    scroll_top()
    o.shot(S, os.path.join(OUT, "ac310-dict-top.png"))

    # 逐屏找目标行，最多 16 屏
    hit = None
    for page in range(16):
        xml = o.dump(S)
        best, rows, dels = find_row_and_delete(xml)
        if rows:
            hit = (page, xml, best, rows)
            break
        scroll_down(1)

    if not hit:
        R["delete"] = {"row_found": False}
        log("ROW NOT FOUND")
        json.dump(R, open(os.path.join(OUT, "ac310-delete.json"), "w"), ensure_ascii=False, indent=1)
        return 1

    page, xml, best, rows = hit
    open(os.path.join(OUT, "ac310-before.xml"), "w").write(xml)
    o.shot(S, os.path.join(OUT, "ac310-before-delete.png"))
    R["pre"] = {"page": page, "row": rows[0][0], "row_center": rows[0][1],
                "del_center": best[1] if best else None,
                "all_klqt_rows": [t for t, _c, _n in texts(xml) if ROW_RE.match(t)]}
    log("found:", rows[0][0], "del at", best[1] if best else None)

    # 点同行「删除」
    if not best:
        R["delete"] = {"row_found": True, "delete_btn": None, "error": "no 删除 button on screen"}
        json.dump(R, open(os.path.join(OUT, "ac310-delete.json"), "w"), ensure_ascii=False, indent=1)
        return 2
    o.tap(S, *best[1], wait=1.6)
    xml2 = o.dump(S)
    # 可能弹确认框
    for t, c, n in texts(xml2):
        if t in ("删除", "确定", "确认") and c and n.get("clickable") == "true":
            pass
    confirm = [ (t, c) for t, c, n in texts(xml2) if t in ("删除", "确定") and n.get("clickable") == "true" ]
    if confirm:
        R["delete"]["confirm_dialog"] = confirm
        o.shot(S, os.path.join(OUT, "ac310-confirm-dialog.png"))
        o.tap(S, *confirm[0][1], wait=1.6)
        xml2 = o.dump(S)

    open(os.path.join(OUT, "ac310-after.xml"), "w").write(xml2)
    o.shot(S, os.path.join(OUT, "ac310-after-delete.png"))
    after = [t for t, _c, _n in texts(xml2) if ROW_RE.match(t)]
    R["delete"].update({"row_found": True, "after_rows": after,
                        "row_gone": not any(TARGET_TEXT in t for t in after),
                        "klqt_china_bank_gone": not any("中国银行" in t for t in after)})
    log("after rows:", after)

    # 回宿主拼 klqt
    n_after = len(after)
    o.sh(S, "shell", "am", "start", "-a", "android.intent.action.INSERT",
         "-t", "vnd.android.cursor.dir/contact")
    time.sleep(2.2)
    for t, c, n in texts(o.dump(S)):
        if t in ("舍弃", "Discard", "不保存") and c:
            o.tap(S, *c, wait=1.2)
            break
    eds = [n for n in o.nodes(o.dump(S)) if n.get("class", "").endswith("EditText") and n.get("_c")]
    if eds:
        o.tap(S, *eds[0]["_c"], wait=1.6)
    o.type_code(S, "klqt", gap=0.10)
    time.sleep(1.0)
    xml3 = o.dump(S)
    open(os.path.join(OUT, "ac310-host-klqt.xml"), "w").write(xml3)
    o.shot(S, os.path.join(OUT, "ac310-host-klqt.png"))
    R["post"]["field"] = o.field_text(S)
    R["post"]["cands"] = [t for t, _c, _n in texts(xml3) if 1 <= len(t) <= 6 and re.search(r"[\u4e00-\u9fff]", t)][:12]
    json.dump(R, open(os.path.join(OUT, "ac310-delete.json"), "w"), ensure_ascii=False, indent=1)
    log(json.dumps(R, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())