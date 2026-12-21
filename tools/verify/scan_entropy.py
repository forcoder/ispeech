#!/usr/bin/env python3
"""代码熵减巡检扫描器（只读，可复现）：长函数 > 80 行 + 跨文件 6 行重复窗口。

口径（与 docs/CODE-ASSET-LEDGER.md「巡检发现」一致）：
- 扫描范围：app/src/main/java/com/ispeech/**/*.kt（按路径排序）。
- 长函数：`fun <name>` 声明行 → 函数体结束行（含声明行）行数 > 80。
  - 排除 `fun interface` 的抽象方法声明与无函数体的 `fun ...`（接口/抽象）。
  - 签名括号配平后，深度 0 的 `{` = 块体（按 {} 配平）；深度 0 的独立 `=` = 表达式体（按 ()[]{} 配平）。
  - 扫描前剔除字符串字面量与注释，避免字符串里的括号干扰配平。
- 重复窗口：W=6 行滑动窗口；每行 strip；6 行中至少 5 行满足「len>12 且不以 // * /* import package 开头」；
  窗口文本 md5 在 ≥2 个文件出现即跨文件窗口（按 md5 去重计数）；窗口出现次数按 (文件, 起始行) 计；
  合并块 = 同一文件内被跨文件窗口覆盖的连续行合并为一块；配对计数 = 每对文件共享的跨文件窗口 md5 数。
用法：python3 tools/verify/scan_entropy.py [repo_root]
"""
import collections
import glob
import hashlib
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")
ROOT = os.path.abspath(ROOT)
FILES = sorted(glob.glob(os.path.join(ROOT, "app/src/main/java/com/ispeech/**/*.kt"), recursive=True))
W = 6
LONG_FN_LIMIT = 80


def strip_code(s):
    s = re.sub(r'"(?:\\.|[^"\\])*"', '""', s)
    s = re.sub(r'//.*', '', s)
    s = re.sub(r'/\*.*?\*/', '', s)
    return s


def find_long_functions():
    res = []
    for f in FILES:
        lines = open(f, encoding="utf-8").read().split("\n")
        for i, line in enumerate(lines):
            if re.search(r"\bfun\s+interface\b", line):
                continue
            m = re.match(
                r"\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:override\s+|private\s+|internal\s+|public\s+|suspend\s+|inline\s+|operator\s+)*fun\s+([A-Za-z_][A-Za-z0-9_]*)",
                line,
            )
            if not m:
                continue
            name = m.group(1)
            depth = 0
            kind = None
            body_line = body_col = None
            for k in range(i, min(len(lines), i + 25)):
                s = strip_code(lines[k])
                for idx, ch in enumerate(s):
                    if ch in "(<[":
                        depth += 1
                    elif ch in ")>]" and depth > 0:
                        depth -= 1
                    elif depth == 0 and ch == "{":
                        kind, body_line, body_col = "block", k, idx
                        break
                    elif (
                        depth == 0
                        and ch == "="
                        and (idx + 1 >= len(s) or s[idx + 1] != "=")
                        and (idx == 0 or s[idx - 1] not in "!<>=+-*/%&|")
                    ):
                        kind, body_line, body_col = "expr", k, idx
                        break
                if kind:
                    break
                if depth == 0 and k >= i and not s.rstrip().endswith((",", "(", ":", "->")):
                    break
            if kind is None:
                continue
            if kind == "block":
                d = 0
                end = None
                for j in range(body_line, len(lines)):
                    s = strip_code(lines[j])
                    if j == body_line:
                        s = s[body_col:]
                    d += s.count("{") - s.count("}")
                    if d <= 0:
                        end = j
                        break
            else:
                d = 0
                end = None
                for j in range(body_line, len(lines)):
                    s = strip_code(lines[j])
                    if j == body_line:
                        s = s[body_col + 1:]
                    d += s.count("(") + s.count("[") + s.count("{")
                    d -= s.count(")") + s.count("]") + s.count("}")
                    if d <= 0:
                        end = j
                        break
            if end is None:
                continue
            n = end - i + 1
            if n > LONG_FN_LIMIT:
                res.append((n, os.path.relpath(f, ROOT), i + 1, name))
    return sorted(res, key=lambda x: (-x[0], x[1]))


def find_duplicate_windows():
    wins = collections.defaultdict(set)
    pos = collections.defaultdict(list)
    norm_lines = {}
    for f in FILES:
        ls = [l.strip() for l in open(f, encoding="utf-8").read().split("\n")]
        norm_lines[f] = ls
        for i in range(len(ls) - W + 1):
            w = ls[i : i + W]
            if sum(1 for x in w if len(x) > 12 and not x.startswith(("//", "*", "/*", "import", "package"))) < 5:
                continue
            h = hashlib.md5("\n".join(w).encode("utf-8")).hexdigest()
            wins[h].add(f)
            pos[h].append((f, i + 1))
    cross = {h for h, fs in wins.items() if len(fs) > 1}
    occurrences = sum(len(pos[h]) for h in cross)
    pairs = collections.Counter()
    for h in cross:
        fl = sorted({os.path.basename(f) for f in wins[h]})
        for a in range(len(fl)):
            for b in range(a + 1, len(fl)):
                pairs[(fl[a], fl[b])] += 1
    blocks = 0
    for f in FILES:
        ls = norm_lines[f]
        hit = [False] * len(ls)
        for i in range(len(ls) - W + 1):
            w = ls[i : i + W]
            if sum(1 for x in w if len(x) > 12 and not x.startswith(("//", "*", "/*", "import", "package"))) < 5:
                continue
            if hashlib.md5("\n".join(w).encode("utf-8")).hexdigest() in cross:
                for k in range(i, i + W):
                    hit[k] = True
        i = 0
        while i < len(hit):
            if hit[i]:
                j = i
                while j + 1 < len(hit) and hit[j + 1]:
                    j += 1
                blocks += 1
                i = j + 1
            else:
                i += 1
    return len(cross), occurrences, blocks, pairs


def main():
    lf = find_long_functions()
    print(f"[long-functions > {LONG_FN_LIMIT} lines] count={len(lf)}")
    for n, rel, line, name in lf:
        print(f"  {n}\t{rel}:{line}\t{name}")
    nh, occ, blocks, pairs = find_duplicate_windows()
    print(f"[duplicate-windows W={W}] cross_file_hashes={nh} window_occurrences={occ} merged_blocks={blocks}")
    for (a, b), c in pairs.most_common(8):
        print(f"  {c}\t{a} <-> {b}")


if __name__ == "__main__":
    main()
