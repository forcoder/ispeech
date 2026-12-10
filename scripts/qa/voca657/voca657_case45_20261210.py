#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""④ AC-3.7/3.12 + ⑤ AC-3.10 清空分支 单轮取证（真机 MRR-W29 / adb server 5099）。

## 为什么用「点 index 0/1/2」而不是逐 index 枚举全表
候选条**不进 `uiautomator dump`**（实测 dump 里 0 个 ispeech 节点），只能靠图上人工读。
但每次点选都会经 `UserDictStore.record()` 给该候选 +1 计数（上一轮已证：切一轮后
`中国银行`/`喂猪` 就进了用户词库），所以「枚举全表」会自我污染。
本轮只点**前三位各一次**（3 次 +1 的代价可忽略，且收尾用 ⑤ 的清空整表复原并留证），
换来的是 index0/1/2 的**文本**证据，而不是靠图猜。

## 顺序（不可颠倒）
1. ④ 前置：先记词库干净态（只应有 `五笔｜klqt → 喂猫`）；
2. ④ index0：新输入框打 klqt → 截图 → 点 index0 → 回读宿主 = 学到的词；
3. ④ AC-3.12：另开两个新输入框，分别点 index1 / index2，回读宿主 = 原有两条仍在；
4. ⑤ 清空：设置页点「清空用户词库」→ 确认 → 词库条目数归 0；再打 klqt 看 cand0 不再是喂猫。
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o
import voca657_device_20261210 as base

S, OUT = base.S, base.OUT


def focus():
    return o.sh(S, "shell", "dumpsys", "window").split("mCurrentFocus=")[-1].split("\n")[0].strip()


def open_root():
    o.sh(S, "shell", "am", "force-stop", o.PKG)
    time.sleep(0.5)
    o.sh(S, "shell", "am", "start", "-n", o.PKG + "/com.ispeech.settings.MainActivity",
         "-f", "0x10000000")
    time.sleep(3.0)
    for _ in range(6):
        if any(o.T(n) == "智语 iSpeech" for n in o.nodes(o.dump(S))):
            return True
        o.sh(S, "shell", "input", "keyevent", "4")
        time.sleep(0.9)
    return False


def dict_scan(max_pages=16, key=None):
    """滚全表读词库条目（只读 dump，不改词库）。返回 (全部条目, 命中 key 的行)。"""
    if not open_root():
        return [], []
    ns = o.nodes(o.dump(S))
    row = [n for n in ns if o.T(n) == "键盘与输入"]
    if not row:
        return [], []
    o.tap(S, 800, row[0]["_c"][1], wait=2.4)
    allx, hit = [], []
    for _ in range(max_pages):
        for n in o.nodes(o.dump(S)):
            t = o.T(n)
            if not t:
                continue
            if t not in allx:
                allx.append(t)
            if o.ENTRY.match(t) and key and key in t and t not in hit:
                hit.append(t)
        o.sh(S, "shell", "input", "swipe", "800", "1800", "800", "950", "320")
        time.sleep(0.8)
    return allx, hit


def read_one(idx, tag):
    """新输入框 → 空字段校验 → 打 klqt → 截图 → 点 index{idx} → 回读宿主。"""
    ed = base.host()
    for _ in range(3):
        if ed:
            break
        time.sleep(1.5)
        ed = base.host()
    if not ed:
        return dict(idx=idx, err="host")
    pre = o.field_text(S)          # 空白校验（host 是全新联系人编辑器）
    o.sh(S, "shell", "input", "keyevent", " ".join(str(o.CODE[c]) for c in "klqt"))
    time.sleep(1.2)
    after = o.field_text(S)        # 应仍是 "klqt"（未上屏）
    if idx == 0:
        o.shot(S, os.path.join(OUT, "case4-%s-klqt-cand.png" % tag))
    o.sh(S, "shell", "input", "keyevent", str(8 + idx))
    time.sleep(1.2)
    got = o.field_text(S)
    return dict(idx=idx, tag=tag, field_before=pre, field_typed=after, committed=got,
                clean_entry=(pre == ""))


def clear_dict():
    """⑤ AC-3.10：点「清空用户词库」→ 有确认框就点确认 → 复读词库条目数。"""
    if not open_root():
        return dict(err="root")
    ns = o.nodes(o.dump(S))
    row = [n for n in ns if o.T(n) == "键盘与输入"]
    if not row:
        return dict(err="no-row")
    o.tap(S, 800, row[0]["_c"][1], wait=2.4)
    btn = None
    for _ in range(14):
        ns = o.nodes(o.dump(S))
        cand = [n for n in ns if o.T(n) == "清空用户词库"]
        if cand:
            btn = cand[0]
            break
        o.sh(S, "shell", "input", "swipe", "800", "1800", "800", "950", "320")
        time.sleep(0.8)
    if not btn:
        return dict(err="no-clear-button")
    o.shot(S, os.path.join(OUT, "ac310-clear-before.png"))
    o.tap(S, *btn["_c"], wait=1.8)
    dlg = o.dump(S)
    open(os.path.join(OUT, "ac310-clear-dialog.xml"), "w").write(dlg)
    o.shot(S, os.path.join(OUT, "ac310-clear-dialog.png"))
    ns2 = o.nodes(dlg)
    conf = [n for n in ns2 if o.T(n) in ("清空", "确定", "确认", "删除") and n.get("_c")]
    tapped = None
    if conf:
        tapped = o.T(conf[0])
        o.tap(S, *conf[0]["_c"], wait=2.0)
    o.shot(S, os.path.join(OUT, "ac310-clear-after.png"))
    entries, _ = dict_scan(10, key="klqt")
    rows = [t for t in entries if o.ENTRY.match(t)]
    return dict(button_found=True, confirm_tapped=tapped,
                dict_rows_after=rows, dict_row_count=len(rows))


def main():
    os.makedirs(OUT, exist_ok=True)
    d = base.ident()
    base.w("device.txt", "\n".join("%-16s %s" % kv for kv in d.items()) + "\n")
    print("[ident]", json.dumps(d, ensure_ascii=False))

    R = {}
    before, klqt_before = dict_scan(16, key="klqt")
    R["dict_before"] = dict(klqt_rows=klqt_before,
                            row_count=len([t for t in before if o.ENTRY.match(t)]))
    print("[dict-before]", R["dict_before"])
    base.w("dict-klqt-before.json", R["dict_before"])

    R["index0"] = read_one(0, "i0")
    print("[④ index0]", R["index0"])
    R["index1"] = read_one(1, "i1")
    print("[④ index1]", R["index1"])
    R["index2"] = read_one(2, "i2")
    print("[④ index2]", R["index2"])

    c0 = R["index0"].get("committed") or ""
    seq = [R["index%d" % i].get("committed") or "" for i in range(3)]
    learned = klqt_before[0].split("→ ")[-1].split(" ×")[0] if klqt_before else ""
    R["learned_word_from_dict"] = learned
    R["ac37_index0_is_learned"] = (learned in c0) if learned else None
    R["ac312_seq"] = seq
    R["ac312_both_present"] = all(any(w in s for s in seq) for w in ("中国银行", "喂猪"))

    R["clear"] = clear_dict()
    print("[⑤ clear]", R["clear"])

    afterwards, klqt_after = dict_scan(10, key="klqt")
    R["dict_after"] = dict(klqt_rows=klqt_after,
                           row_count=len([t for t in afterwards if o.ENTRY.match(t)]))
    R["clear"]["klqt_rows_after"] = klqt_after
    base.w("dict-klqt-after.json", R["dict_after"])
    base.w("case45-result.json", R)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()