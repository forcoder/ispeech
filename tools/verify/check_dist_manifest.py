#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_dist_manifest.py —— dist/SHA256SUMS 与包字节一致性校验（出包门禁）

清单的唯一职责：让人用一条命令回答「我手上这份 APK 的字节，是不是仓库里那份」——
也就是 VOCA-167 里反复取证「用户机上装的是哪一包」的自助路径。清单一旦与字节漂移，
它给的就不是「不知道」而是「假答案」，比没有清单更坏，所以本脚本把它当契约校验。

三条不变量：
  1. 记的那个数 == 文件实际字节（等价 `cd dist && shasum -a 256 -c SHA256SUMS`）
  2. 穷尽覆盖：`dist/` 下**每一个** APK 都有一行 —— 漏记比记错更难发现，
     main 上 `dist/_archive/` 三个包从未进清单就是这么来的
  3. 无孤儿行：清单里不能指向不存在的文件

「该入清单」= `dist/` 目录里实际存在的 `*.apk`（按文件系统穷尽）。

口径变更（2026-12-04，VOCA-292）：此前是「git 里已跟踪的 + 会被 `git add -A` 扫进来的」，
用 git 索引当口径。`dist/` 下 APK 与清单本身从仓库取消跟踪后，git 索引里一个 APK 都没有，
继续用 git 会把「穷尽覆盖」变成恒真的空断言 —— 于是改为文件系统穷尽：
本地 `dist/` 里刚出包的新 APK 立刻要求一行记录，漏记仍然被堵住。
「超大包能不能入库」不再是本脚本的职责，改由 `check_repo_hygiene.py` 拦
（它只看索引与 HEAD 里该不该出现大二进制，与清单是两件事）。

用法：
    python3 tools/verify/check_dist_manifest.py            # 校验，任一 FAIL 退出码 1
    python3 tools/verify/check_dist_manifest.py --regen    # 按当前字节重写清单

清单是**生成物**，唯一写入路径是 `--regen`；不要手改，也不要 `>>` 追加
（追加会产生同一路径的两行，`shasum -c` 取后一行，前一行永久静默）。

输出沿用 tools/verify 约定：每行 `PASS` / `FAIL` / `WARN`，末尾 `SUMMARY: ...`。
不联网、不依赖 cwd、不改源码（除 `--regen` 明确改写清单本身）。
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
MANIFEST = DIST / "SHA256SUMS"

LINE_RE = re.compile(r"^([0-9a-f]{64})  (.+)$")
# GitHub 单文件 100 MB 硬限制（GH001 拒推）。超限时按「会不会被提交」分流（判定见 check_manifest 体积段）：
# 已被 git add（含已跟踪）→ FAIL（这条分支推不上去，交付无法记录）；不在索引里 → WARN（不入库就无推送风险）。
SIZE_WARN_BYTES = 100 * 1024 * 1024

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


def check(ok: bool, message: str, warn: bool = False) -> bool:
    report("PASS" if ok else ("WARN" if warn else "FAIL"), message)
    return ok


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_git(args: list[str]) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT)] + args,
            capture_output=True, text=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout


def required_apks() -> list[str]:
    """该入清单的包：`dist/` 下实际存在的每个 APK（相对 dist/ 的路径）。

    用文件系统而不是 `git ls-files`：2026-12-04 起 `dist/` 下 APK 已不入库（VOCA-292），
    拿 git 索引当口径会得到空集合，穷尽覆盖就退化成恒真的假断言。
    """
    if not DIST.is_dir():
        return []
    return sorted(str(p.relative_to(DIST)) for p in DIST.rglob("*.apk") if p.is_file())


def staged_apks() -> set[str]:
    """被 `git add` 进索引的包（含已跟踪的）。空集 = 没有任何 APK 会被提交。

    只用于体积规则的**可提交性**判定：决定了这包会不会真的推上 GitHub、撞 100 MB 硬限。
    """
    stdout = run_git(["ls-files", "-z", "--cached", "--", "dist"])
    if stdout is None:
        return set()
    return {p[len("dist/"):] if p.startswith("dist/") else p
            for p in stdout.split("\0") if p.endswith(".apk")}


def parse_manifest() -> tuple[list[tuple[str, str]], list[str]]:
    entries: list[tuple[str, str]] = []
    errors: list[str] = []
    text = MANIFEST.read_text(encoding="utf-8")
    for lineno, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            errors.append(f"第 {lineno} 行：空行")
            continue
        m = LINE_RE.match(raw)
        if not m:
            errors.append(f"第 {lineno} 行：格式非法（期望 `<64位小写sha256><两个空格><路径>`）")
            continue
        sha, path = m.group(1), m.group(2)
        if path.startswith("/") or ".." in Path(path).parts:
            errors.append(f"第 {lineno} 行：路径越出 dist/（{path}）")
            continue
        entries.append((sha, path))
    return entries, errors


def check_manifest() -> int:
    print(f"== check_dist_manifest.py == 仓库根：{ROOT}")

    present_apks = required_apks()
    if not MANIFEST.is_file():
        # 2026-12-04（VOCA-292）起清单不入库，干净克隆的 dist/ 必然没有任何 APK 与清单。
        # 出包门禁 ③ 段在这一步之前跑，此时「无包可校验」是正常空态，不是故障；
        # 但已有 APK 却没有清单就是真问题（有人清了清单或忘了 --regen），必须 FAIL。
        if not present_apks:
            report("PASS", f"{MANIFEST.relative_to(ROOT)} 不存在，且 dist/ 下没有 APK（未出包的干净树：空态放行）")
            print(f"SUMMARY: passed={_passed} failed={_failed} warned={_warned}")
            return 0
        check(False, f"{MANIFEST.relative_to(ROOT)} 存在（dist/ 已有 {len(present_apks)} 个 APK 但清单缺失）"
                     "：跑 python3 tools/verify/check_dist_manifest.py --regen")
        print(f"SUMMARY: passed={_passed} failed={_failed} warned={_warned}")
        return 1
    check(True, f"{MANIFEST.relative_to(ROOT)} 存在")

    entries, errors = parse_manifest()
    check(not errors, f"每行格式合法、路径不越出 dist/（问题 {len(errors)} 处）"
          + "".join(f"\n      {e}" for e in errors[:10]))

    dupes = sorted({p for _, p in entries if [q for _, q in entries].count(p) > 1})
    check(not dupes, f"无重复路径记录（重复: {dupes or '无'}）")

    by_path = {p: s for s, p in entries}

    missing = [p for p in by_path if not (DIST / p).is_file()]
    check(not missing, f"清单里每条都指向实际存在的文件（缺文件: {missing or '无'}）")

    present = [p for p in by_path if (DIST / p).is_file()]
    mismatched = [p for p in present if sha256_of(DIST / p) != by_path[p]]
    check(not mismatched,
          "每条记录的 sha256 == 文件实际字节"
          + ("".join(
                 f"\n      {p}: 清单 {by_path[p][:16]}… != 实际 {sha256_of(DIST / p)[:16]}…"
                 for p in mismatched) or "（对读通过）"))

    uncovered = [p for p in required_apks() if p not in by_path]
    check(not uncovered,
          f"穷尽覆盖：dist 下每个 APK 都在清单里（漏记 {len(uncovered)} 个: {uncovered or '无'}）")

    ordered = [p for _, p in entries] == sorted(p for _, p in entries)
    check(ordered, "清单按路径升序（--regen 的输出顺序）", warn=True)

    staged = staged_apks()
    for p in sorted(set(required_apks()) | set(present)):
        apk = DIST / p
        if not apk.is_file():
            continue
        size = apk.stat().st_size
        if size <= SIZE_WARN_BYTES:
            continue
        if p in staged:
            # 进了索引就会随下一次提交推到 GitHub → 直接撞 pre-receive GH001，整条分支不可推
            report("FAIL", f"{p} 体积 {size:,} B 超 GitHub 单文件 100 MB 硬限，且已被 git add 进索引："
                           "含它的分支推不上去 —— 执行 `git rm --cached` 后重跑（产物治理见 VOCA-292）")
        else:
            # 未入库：推不上去的问题天然不存在，但分发前要知道它超了 GitHub 资产上限（2 GB 以内可用）
            report("WARN", f"{p} 体积 {size:,} B 超 GitHub 单文件 100 MB 硬限（未入库，不影响推送）："
                           "分发走 Release 资产，别 `git add` 它（产物治理见 VOCA-292）")
    print(f"SUMMARY: passed={_passed} failed={_failed} warned={_warned}")
    return 1 if _failed else 0


def regen() -> int:
    if not DIST.is_dir():
        print(f"FAIL: {DIST} 不存在")
        return 1
    apks = required_apks()
    if not apks:
        print("FAIL: dist 下没有找到任何应入清单的 APK，拒绝写出空清单")
        return 1
    lines = [f"{sha256_of(DIST / p)}  {p}" for p in apks]
    new = "\n".join(lines) + "\n"
    old = MANIFEST.read_text(encoding="utf-8") if MANIFEST.is_file() else ""
    MANIFEST.write_text(new, encoding="utf-8")
    print(f"已按当前字节重写 {MANIFEST.relative_to(ROOT)}（{len(apks)} 条）")
    for p in apks:
        print(f"  {sha256_of(DIST / p)}  {p}  {(DIST / p).stat().st_size:,} B")
    if old and old != new:
        print("（原清单已替换；差异请随本次出包提交一起评审）")
    return check_manifest()


def self_test() -> int:
    """在临时目录里伪造 10 种仓库状态，验证判定逻辑**双向**准确。

    门禁自己必须是可验的：只测「好状态放行」等于没测 —— 一个恒真的检查器照样让
    清单与字节漂移过去。改判定逻辑后先跑这个。
    """
    import shutil
    import tempfile

    global _passed, _failed
    _passed = _failed = 0
    script = Path(__file__).resolve()

    def build(root: Path, apks: dict[str, bytes], manifest_lines: list[str]) -> None:
        for rel_path, data in apks.items():
            f = root / "dist" / rel_path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        (root / "dist" / "SHA256SUMS").write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")

    def run_full(root: Path) -> subprocess.CompletedProcess:
        # 必须跑副本：脚本用 __file__ 的 parents[2] 定位仓库根，跑原件会去校验真仓库
        return subprocess.run(
            [sys.executable, str(root / "tools" / "verify" / script.name)], cwd=root,
            capture_output=True, text=True,
        )

    def run_check(root: Path) -> int:
        return run_full(root).returncode

    def scenario(name: str, apks: dict[str, bytes], manifest_lines: list[str],
                 expect_ok: bool) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="distsum-selftest-"))
        try:
            (tmp / "tools" / "verify").mkdir(parents=True)
            shutil.copy(script, tmp / "tools" / "verify" / script.name)
            subprocess.run(["git", "init", "-q", "."], cwd=tmp, capture_output=True)
            build(tmp, apks, manifest_lines)
            subprocess.run(["git", "add", "-A"], cwd=tmp, capture_output=True)
            rc = run_check(tmp)
            check((rc == 0) == expect_ok,
                  f"[self-test] {name}：期望 {'PASS' if expect_ok else 'FAIL'}，实得 rc={rc}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def oversize_scenario(name: str, apks: dict[str, bytes], manifest_lines: list[str],
                          size: int) -> None:
        """同一条体积规则的两个分支各跑一次：已 add 必须挡住、未 add 必须只 WARN。

        只看退出码挡不住「两个分支都返回通过」这类失效 —— 未 add 那半必须验到 WARN 行，
        否则文案写的 WARN 与机器打的 PASS 会再次分叉（本仓史上真发生过）。
        """
        tmp = Path(tempfile.mkdtemp(prefix="distsum-selftest-oversize-"))
        try:
            (tmp / "tools" / "verify").mkdir(parents=True)
            shutil.copy(script, tmp / "tools" / "verify" / script.name)
            subprocess.run(["git", "init", "-q", "."], cwd=tmp, capture_output=True)
            big = tmp / "dist" / "big.apk"
            big.parent.mkdir(parents=True, exist_ok=True)
            with big.open("wb") as fh:  # 稀疏文件：标称 101 MB，不占实际磁盘
                fh.truncate(size)
            build(tmp, apks, manifest_lines)
            subprocess.run(["git", "add", "-A"], cwd=tmp, capture_output=True)
            staged_run = run_full(tmp)
            staged_fail = [ln for ln in staged_run.stdout.splitlines()
                           if ln.startswith("FAIL:") and "big.apk" in ln]
            # 只取消暂存、保留字节：同一条包换到「未入库」分支
            subprocess.run(["git", "rm", "--cached", "-q", "--", "dist/big.apk"],
                           cwd=tmp, capture_output=True)
            unstaged_run = run_full(tmp)
            unstaged_warn = [ln for ln in unstaged_run.stdout.splitlines()
                             if ln.startswith("WARN:") and "big.apk" in ln]
            check(bool(staged_fail) and staged_run.returncode == 1
                  and bool(unstaged_warn) and unstaged_run.returncode == 0,
                  f"[self-test] {name}：期望 已 add=FAIL+rc1 / 未 add=WARN+rc0，实得 "
                  f"已 add={len(staged_fail)} FAIL+rc{staged_run.returncode} / "
                  f"未 add={len(unstaged_warn)} WARN+rc{unstaged_run.returncode}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def lines_for(root_apks: dict[str, bytes]) -> list[str]:
        return [f"{hashlib.sha256(d).hexdigest()}  {p}" for p, d in sorted(root_apks.items())]

    print("== check_dist_manifest.py --self-test ==")
    good = {"a.apk": b"AAA", "_archive/b.apk": b"BBB"}
    scenario("好状态：清单与字节一致且穷尽", good, lines_for(good), True)

    tampered = dict(good)
    bad_lines = lines_for(good)
    c, p = bad_lines[0][:64], bad_lines[0][66:]
    flipped = ("0" if c[0] != "0" else "1") + c[1:]
    bad_lines[0] = f"{flipped}  {p}"
    scenario("篡改一位 hex（等价 shasum -c 的 FAILED）", tampered, bad_lines, False)

    extra = dict(good)
    extra["new.apk"] = b"NNN"
    scenario("dist 下多出一个没记录的 APK", extra, lines_for(good), False)

    scenario("清单指向不存在的文件（孤儿行）", good,
             lines_for(good) + [f"{'0' * 64}  ghost.apk"], False)

    dupe = lines_for(good) + [lines_for(good)[0].replace(lines_for(good)[0][:64], "f" * 64)]
    scenario("同一路径两行（`>>` 追加的后果）", good, dupe, False)

    scenario("格式非法（缺一个空格）", good, [lines_for(good)[0].replace("  ", " ", 1),
                                            lines_for(good)[1]], False)

    # 超限包按实际字节入册：其余检查全过，只有体积规则能挡住它
    h = hashlib.sha256()
    for _ in range(101):
        h.update(b"\0" * (1024 * 1024))
    oversize_scenario("超 100 MB 的包（已 add 挡住 / 未 add 只 WARN）", good,
                      lines_for(good) + [f"{h.hexdigest()}  big.apk"], 101 * 1024 * 1024)

    # 干净树（未出包）：dist/ 下既无清单也无 APK ⇒ 空态放行，不能把「没包可校验」判成故障
    tmp = Path(tempfile.mkdtemp(prefix="distsum-selftest-empty-"))
    try:
        (tmp / "tools" / "verify").mkdir(parents=True)
        shutil.copy(script, tmp / "tools" / "verify" / script.name)
        (tmp / "dist").mkdir()
        subprocess.run(["git", "init", "-q", "."], cwd=tmp, capture_output=True)
        r = subprocess.run([sys.executable, str(tmp / "tools" / "verify" / script.name)],
                           cwd=tmp, capture_output=True, text=True)
        check(r.returncode == 0 and "空态放行" in r.stdout,
              f"[self-test] 干净树（无清单无 APK）：期望 PASS，实得 rc={r.returncode}")
        # 有 APK 却没清单 ⇒ 真问题，必须 FAIL
        (tmp / "dist" / "a.apk").write_bytes(b"PK")
        r2 = subprocess.run([sys.executable, str(tmp / "tools" / "verify" / script.name)],
                            cwd=tmp, capture_output=True, text=True)
        check(r2.returncode == 1,
              f"[self-test] 有 APK 但清单缺失：期望 FAIL，实得 rc={r2.returncode}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    tmp = Path(tempfile.mkdtemp(prefix="distsum-selftest-nogit-"))
    try:
        (tmp / "tools" / "verify").mkdir(parents=True)
        shutil.copy(script, tmp / "tools" / "verify" / script.name)
        build(tmp, good, lines_for(good))
        rc = run_check(tmp)
        check(rc == 0, f"[self-test] 无 git 元数据（git archive 解包）时仍按目录穷尽：实得 rc={rc}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"SUMMARY: passed={_passed} failed={_failed} warned=0")
    return 1 if _failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="dist/SHA256SUMS 一致性校验 / 重生成")
    ap.add_argument("--regen", action="store_true",
                    help="按当前包字节重生成清单，然后校验")
    ap.add_argument("--self-test", action="store_true",
                    help="在临时目录伪造 10 种状态，验证判定逻辑双向准确（不动仓库）")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    return regen() if args.regen else check_manifest()


if __name__ == "__main__":
    sys.exit(main())
