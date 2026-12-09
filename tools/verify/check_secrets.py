#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_secrets.py —— 入库凭据门禁（VOCA-477）

拦的是「凭据又回到 git 跟踪里」这一类回归：签名口令一旦入库，删掉也收不回，
只能靠轮换证书补救。所以在这里挡住，比事后追查便宜。

检查（只看 git 跟踪的文件，未跟踪的本地配置一律不管）：

  1. 任何 `*.properties` 被跟踪且含非占位的 `storePassword=` / `keyPassword=` → FAIL
  2. `keystore/keystore.properties` 被 git 跟踪 → FAIL（应走 .example 模板 + 环境变量）
  3. `keystore/*.jks` / `*.keystore` 被跟踪 → WARN（私钥在仓库里；轮换前无法靠删除撤回）

占位判定：空值、`__…__`、`<…>`、含 `替换|redacted|changeme|your_|xxx`、`${ENV}` 形式，
均视为模板，不报。

纯标准库、不联网，输出格式与同目录其它脚本一致（`PASS` / `FAIL` / `WARN` + `SUMMARY`）。

    python3 tools/verify/check_secrets.py             # 仓库自查
    python3 tools/verify/check_secrets.py --self-test # 正负样本回归，不读本仓库
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SECRET_KEYS = ("storePassword", "keyPassword")
# 模板/占位写法，不算泄露
PLACEHOLDER = re.compile(
    r"^(|__.*__|<.*>|\$\{.*\}|\$[A-Z_]+)$"
    r"|替换|redacted|changeme|your[_ -]?|placeholder|\*\*\*",
    re.IGNORECASE,
)
PASSWORD_LINE = re.compile(r"^\s*(?P<key>[A-Za-z_.]*?(?:storePassword|keyPassword))\s*[=:]\s*(?P<value>.*?)\s*$")

_passed = 0
_failed = 0
_warned = 0


def report(level: str, message: str) -> None:
    global _passed, _failed, _warned
    print(f"{level}: {message}")
    if level == "PASS":
        _passed += 1
    elif level == "FAIL":
        _failed += 1
    elif level == "WARN":
        _warned += 1


def tracked_files(repo: Path) -> list[str]:
    """git 跟踪的文件列表；不是 git 仓库时返回空（由调用方降级）。"""
    try:
        out = subprocess.run(
            ["git", "-C", str(repo), "ls-files", "-z"],
            capture_output=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return [p for p in out.decode("utf-8", "replace").split("\0") if p]


def is_placeholder(value: str) -> bool:
    return bool(PLACEHOLDER.search(value.strip()))


def scan_properties(path: Path) -> list[tuple[int, str]]:
    """返回 [(行号, 键)]，即该文件里非占位的口令行。"""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    hits: list[tuple[int, str]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        m = PASSWORD_LINE.match(line)
        if m and not is_placeholder(m.group("value")):
            hits.append((lineno, m.group("key")))
    return hits


def check_repo(repo: Path) -> None:
    files = tracked_files(repo)
    if not files:
        report("WARN", f"{repo} 不是 git 仓库或无法读取跟踪列表，跳过入库凭据检查")
        return

    props = [f for f in files if f.endswith(".properties")]
    leaked = 0
    for name in props:
        for lineno, key in scan_properties(repo / name):
            report("FAIL", f"明文口令入库 {name}:{lineno}（{key}）—— 改为 .example 模板 + 环境变量，见 keystore/README.md")
            leaked += 1
    if leaked == 0:
        report("PASS", f"入库 .properties 检查：{len(props)} 个被跟踪文件中无非占位口令")

    tracked_real = [f for f in files if f == "keystore/keystore.properties"]
    if tracked_real:
        report("FAIL", "keystore/keystore.properties 被 git 跟踪 —— 应只入库 .example 模板")
    elif any(f.startswith("keystore/") and f.endswith(".properties") for f in files):
        report("PASS", "keystore/ 下无真实 properties 入库（仅模板）")
    else:
        report("PASS", "keystore/ 下无 properties 入库")

    jars = [f for f in files if f.endswith((".jks", ".keystore"))]
    if jars:
        report("WARN", f"仓库跟踪私钥文件 {len(jars)} 个（{', '.join(jars)}）—— 已公开历史无法撤回，正式分发前必须轮换")
    else:
        report("PASS", "仓库未跟踪 .jks / .keystore 私钥")


def self_test() -> int:
    """正负样本：模板文件必须 PASS，真实口令必须 FAIL。"""
    cases = [
        ("example_ok.properties", "storeFile=keystore/x.jks\nstorePassword=__替换为真实口令__\nkeyPassword=__替换为真实口令__\n", 0),
        ("empty_ok.properties", "storePassword=\nkeyPassword=\n", 0),
        ("env_ok.properties", "storePassword=${ISPEECH_STORE_PASSWORD}\nkeyPassword=$ISPEECH_KEY_PASSWORD\n", 0),
        ("comment_ok.properties", "# storePassword=real-secret\nstorePassword=changeme\n", 0),
        ("real_bad.properties", "storeFile=keystore/x.jks\nstorePassword=ispeech-1.0-prototype\nkeyPassword=ispeech-1.0-prototype\n", 2),
        ("one_bad.properties", "storePassword=hunter2\nkeyPassword=__占位__\n", 1),
    ]
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        for name, body, want in cases:
            p = Path(tmp) / name
            p.write_text(body, encoding="utf-8")
            got = len(scan_properties(p))
            ok = got == want
            print(f"{'PASS' if ok else 'FAIL'}: self-test {name} 命中 {got}，期望 {want}")
            if not ok:
                failures += 1
    print(f"SUMMARY: passed={len(cases) - failures} failed={failures} warned=0")
    return 1 if failures else 0


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        return self_test()
    print(f"== check_secrets.py == 仓库根：{ROOT}")
    check_repo(ROOT)
    print(f"SUMMARY: passed={_passed} failed={_failed} warned={_warned}")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())