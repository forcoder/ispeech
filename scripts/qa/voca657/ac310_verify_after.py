#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 ⑤ AC-3.10 删除后复验：全量枚举词库 + 宿主 klqt 候选序。"""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dev_dict_oracle as o

S = "UDTGK22212000004"
OUT = sys.argv[1] if len(sys.argv) > 1 else "qa-evidence/voca657-20261209-mrrw29c"


def probe_cand(code, idx, tag):
    o.fresh_host(S)
    o.clear_field(S)
    o.type_code(S, code, gap=0.10)
    time.sleep(0.9)
    if idx == 0:
        o.shot(S, os.path.join(OUT, "cand-%s.png" % tag))
    o.sh(S, "shell", "input", "keyevent", str(8 + idx))
    time.sleep(0.9)
    return o.field_text(S)


def main():
    os.makedirs(OUT, exist_ok=True)
    R = {"serial": S, "model": o.sh(S, "shell", "getprop", "ro.product.model").strip()}
    entries = o.dict_entries(S)
    R["N_after"] = len(entries)
    R["klqt_rows_after"] = [e for e in entries if "klqt" in e]
    R["has_feimao"] = any("klqt → 喂猫" in e for e in entries)
    R["has_zhongguoyinhang"] = any("klqt → 中国银行" in e for e in entries)
    R["has_feizhu"] = any("klqt → 喂猪" in e for e in entries)
    json.dump(entries, open(os.path.join(OUT, "dict-entries-after.json"), "w"),
              ensure_ascii=False, indent=1)
    print("N_after=%s klqt_rows=%s" % (R["N_after"], R["klqt_rows_after"]), flush=True)

    seq = []
    for i in range(3):
        t = probe_cand("klqt", i, "klqt-%d" % i)
        if not t or t == "klqt":
            break
        seq.append(t)
    R["klqt_cand_seq_after"] = seq
    R["cand0_no_longer_feimao"] = bool(seq) and seq[0] != "喂猫"
    json.dump(R, open(os.path.join(OUT, "ac310-post.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())