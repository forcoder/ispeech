#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_repo_hygiene.py —— 仓库产物卫生守卫（VOCA-292）

为什么需要这条门禁：`dist/` 曾跟踪 8 个 APK（合计约 126 MB，最大 22.8 MB，历史上曾出现
139 MB 的超限 blob）。这些包本身不大到必然拒推，但只要出过一次包，runtime 收尾的
`chore(agent): baseline` 提交就会把新 APK 扫进分支；一旦某个包超 GitHub 单文件 100 MB
硬限，`pre-receive` 直接 declined（GH001），**该分支永久推不上去、交付无法记录** ——
VOCA-206 的 ADR 修订 patch、VOCA-207 的 PR #11 都是这么被卡住的。

`.gitignore` 管不了已跟踪文件，所以本脚本直接对 git 的两个事实面做断言：

  A. 索引（下一次提交的内容）里，不许有「被政策排除入库」的产物：
     `dist/` 下任何 `*.apk`、`dist/SHA256SUMS`、以及任何 > 100 MB 的 blob。
  B. HEAD（已提交的内容）里，不许有 `dist/` 下的 `*.apk` —— 否则该分支一推就被拒。

政策出处：`docs/dist-artifact-policy.md`（本单产出）、`.gitignore` 的「dist/ 下的部署产物」段。
口径变更记录：2026-12-04 前 `dist/*.apk` 是入库的；本单取消跟踪、改写 `.gitignore`，
历史 blob 保留（改写历史需人类批准）。

用法：
    python3 tools/verify/check_repo_hygiene.py            # 校验，任一 FAIL 退出码 1
    python3 tools/verify/check_repo_hygiene.py --self-test  # 临时仓库里双向验证判定逻辑

输出沿用 tools/verify 约定：每行 `PASS` / `FAIL` / `WARN`，末尾 `SUMMARY: ...`。
不联网、不依赖 cwd、不改仓库。
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# GitHub 单文件 100 MB 硬限制（超过即 pre-receive 拒推 GH001）
HARD_LIMIT_BYTES = 100 * 1024 * 1024
# 政策排除入库的路径（相对仓库根的 glob，按 fnmatch 语义）
BANNED_INDEX_PATTERNS = ("dist/*.apk", "dist/**/*.apk", "dist/SHA256SUMS")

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


def check(ok: bool, message: str) -> bool:
    report("PASS" if ok else "FAIL", message)
    return ok


def git(root: Path, args: list[str]) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(root)] + args,
                             capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout


def matches_banned(path: str) -> bool:
    """`dist/a.apk` 与 `dist/_archive/b.apk` 都算；不用 fnmatch 是因为 `**` 语义不统一。"""
    if path == "dist/SHA256SUMS":
        return True
    return path.startswith("dist/") and path.endswith(".apk")


def _index_with_sizes(root: Path, pathspec: list[str]) -> list[tuple[str, int]] | None:
    """索引里的 (路径, 字节数)。用 `ls-files -s` 取 blob sha，再 `cat-file --batch-check` 取大小 ——
    不用 `ls-files -l`，那条命令在旧版 git 上不存在（会被当成未知开关直接失败）。"""
    stdout = git(root, ["ls-files", "-s", "-z"] + pathspec)
    if stdout is None:
        return None
    entries: list[tuple[str, str]] = []
    for rec in stdout.split("\0"):
        if not rec:
            continue
        # 形如 "100644 <sha> <stage>\t<path>"
        meta, _, path = rec.partition("\t")
        parts = meta.split()
        if len(parts) < 2:
            continue
        entries.append((path, parts[1]))
    if not entries:
        return []
    try:
        out = subprocess.run(["git", "-C", str(root), "cat-file", "--batch-check"],
                             input="".join(f"{sha}\n" for _, sha in entries),
                             capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    sizes: list[int] = []
    for line in out.stdout.splitlines():
        parts = line.split()
        # "<sha> blob <size>"
        sizes.append(int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else -1)
    if len(sizes) != len(entries):
        return None
    return [(path, size) for (path, _), size in zip(entries, sizes)]


def index_entries(root: Path) -> list[tuple[str, int]] | None:
    """索引里 `dist/` 下的文件。"""
    return _index_with_sizes(root, ["--", "dist"])


def index_blobs(root: Path) -> list[tuple[str, int]] | None:
    """索引里所有文件的 (路径, 字节数)，不限 dist —— 用于全局大文件守卫。"""
    return _index_with_sizes(root, [])


def head_apks(root: Path) -> list[str] | None:
    """HEAD 树里 `dist/` 下的 APK，**扣除已暂存删除的**。空集 = 本分支下一个提交里不会带包。

    为什么要扣暂存删除：清理本单这类故障时，HEAD 必然还带着 8 个包，而取消跟踪的动作正在索引里。
    此时判 FAIL 会让「修复提交」自己过不了门禁（假阳性）。真正的判据是「下一个提交里还有没有」，
    所以「HEAD 有 且 未被暂存删除」才是残留；只被暂存删除的属于正在清理，不算违规。
    """
    stdout = git(root, ["ls-tree", "-r", "--name-only", "-z", "HEAD", "--", "dist"])
    if stdout is None:
        return None
    head = {p for p in stdout.split("\0") if p.endswith(".apk")}
    removed_out = git(root, ["diff", "--cached", "--name-only", "-z", "--diff-filter=D", "--", "dist"])
    removed = {p for p in (removed_out or "").split("\0") if p}
    return sorted(head - removed)


def check_hygiene(root: Path = ROOT) -> int:
    print(f"== check_repo_hygiene.py == 仓库根：{root}")

    index = index_entries(root)
    if index is None:
        # 无 git 元数据（git archive 解包）时，产物卫生无从判定 —— 不能谎称通过，也不能谎称失败
        report("WARN", "无 git 元数据（git archive 解包？），跳过索引层产物卫生检查")
    else:
        banned = sorted(p for p, _ in index if matches_banned(p))
        check(not banned,
              f"索引里没有 `dist/*.apk` / `dist/SHA256SUMS`（违规 {len(banned)} 个: {banned or '无'}）")

        head = head_apks(root)
        if head is None:
            report("WARN", "读不到 HEAD 树（空仓库？），跳过已提交产物检查")
        else:
            check(not head,
                  f"HEAD 里没有 `dist/*.apk`（残留 {len(head)} 个: {head or '无'}）")

        blobs = index_blobs(root)
        oversize = sorted((p, s) for p, s in (blobs or []) if s > HARD_LIMIT_BYTES)
        check(not oversize,
              "索引里没有超 GitHub 100 MB 硬限的文件"
              + ("".join(f"\n      {p}: {s:,} B（`git rm --cached` 后加进 .gitignore）"
                         for p, s in oversize) or "（最大文件在限内）"))

    # 本地产物不入库是政策，但要在出包时提醒：新包不会被提交，别再期待它出现在 PR 里
    local_apks = sorted(p for p in (root / "dist").rglob("*.apk")) if (root / "dist").is_dir() else []
    if local_apks:
        report("WARN", f"dist/ 下有 {len(local_apks)} 个本地 APK（政策：不入库、不提交）；"
                       "分发走 GitHub Release 资产，见 docs/dist-artifact-policy.md")

    print(f"SUMMARY: passed={_passed} failed={_failed} warned={_warned}")
    return 1 if _failed else 0


def self_test() -> int:
    """在临时仓库里伪造 7 种状态，验证判定逻辑**双向**准确（好状态放行、坏状态挡住）。"""
    print("== check_repo_hygiene.py --self-test ==")
    script = Path(__file__).resolve()

    def make_repo() -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="hygiene-selftest-"))
        (tmp / "tools" / "verify").mkdir(parents=True)
        (tmp / "dist").mkdir()
        (tmp / "dist" / "README.md").write_text("dist\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q", "."], cwd=tmp, capture_output=True)
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                        "add", "-A"], cwd=tmp, capture_output=True)
        return tmp

    def run(root: Path) -> subprocess.CompletedProcess:
        # 必须跑副本：脚本用 __file__ 的 parents[2] 定位仓库根，跑原件会去校验真仓库
        (root / "tools" / "verify").mkdir(parents=True, exist_ok=True)
        if not (root / "tools" / "verify" / script.name).exists():
            (root / "tools" / "verify" / script.name).write_bytes(script.read_bytes())
        return subprocess.run([sys.executable, str(root / "tools" / "verify" / script.name)],
                              cwd=root, capture_output=True, text=True)

    def commit(root: Path) -> None:
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-q", "-m", "x"], cwd=root, capture_output=True)

    import shutil

    # 1) 干净仓库：dist/ 只有 README，无 APK ⇒ PASS
    tmp = make_repo()
    try:
        commit(tmp)
        r = run(tmp)
        check(r.returncode == 0, f"[self-test] 干净仓库（dist/ 无 APK）：期望 PASS，实得 rc={r.returncode}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 2) 已提交 dist/*.apk ⇒ FAIL（HEAD 层）
    tmp = make_repo()
    try:
        (tmp / "dist" / "ispeech-release-v9.9.apk").write_bytes(b"PK\003\004fake")
        subprocess.run(["git", "-C", str(tmp), "-c", "user.email=t@t", "-c", "user.name=t",
                        "add", "-A"], capture_output=True)
        commit(tmp)
        r = run(tmp)
        check(r.returncode == 1 and "HEAD 里没有" in r.stdout,
              f"[self-test] 已提交 dist/*.apk：期望 FAIL（HEAD 命中），实得 rc={r.returncode}")
        # 2b) 同一个仓库，把包暂存删除（= 本单的修复动作）⇒ 必须放行，否则修复提交自己过不了门禁
        subprocess.run(["git", "-C", str(tmp), "rm", "--cached", "-q", "--",
                        "dist/ispeech-release-v9.9.apk"], capture_output=True)
        r2 = run(tmp)
        check(r2.returncode == 0,
              f"[self-test] HEAD 有包但已暂存删除（修复提交自身）：期望 PASS，实得 rc={r2.returncode}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 3) 只暂存未提交 ⇒ FAIL（索引层）；取消暂存后 ⇒ PASS
    tmp = make_repo()
    try:
        commit(tmp)
        apk = tmp / "dist" / "new.apk"
        apk.write_bytes(b"PK\003\004fake")
        subprocess.run(["git", "-C", str(tmp), "add", "-A"], capture_output=True)
        staged = run(tmp)
        subprocess.run(["git", "-C", str(tmp), "rm", "--cached", "-q", "--", "dist/new.apk"],
                       capture_output=True)
        unstaged = run(tmp)
        check(staged.returncode == 1 and unstaged.returncode == 0,
              f"[self-test] 暂存 APK 挡住 / 取消暂存放行：期望 FAIL+rc1→PASS+rc0，"
              f"实得 rc={staged.returncode}→rc={unstaged.returncode}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 4) dist/SHA256SUMS 入库 ⇒ FAIL
    tmp = make_repo()
    try:
        (tmp / "dist" / "SHA256SUMS").write_text("0" * 64 + "  a.apk\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(tmp), "add", "-A"], capture_output=True)
        r = run(tmp)
        check(r.returncode == 1 and "SHA256SUMS" in r.stdout,
              f"[self-test] 入库 dist/SHA256SUMS：期望 FAIL，实得 rc={r.returncode}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 5) 索引里有 > 100 MB 的任意文件 ⇒ FAIL（不限 dist）
    tmp = make_repo()
    try:
        big = tmp / "build-voca30" / "huge.bin"
        big.parent.mkdir(parents=True)
        with big.open("wb") as fh:  # 稀疏文件：标称 101 MB，不占实际磁盘
            fh.truncate(101 * 1024 * 1024)
        subprocess.run(["git", "-C", str(tmp), "add", "-A"], capture_output=True)
        r = run(tmp)
        check(r.returncode == 1 and "100 MB" in r.stdout,
              f"[self-test] 索引里 101 MB 文件：期望 FAIL，实得 rc={r.returncode}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 6) 无 git 元数据 ⇒ WARN 而非 FAIL（不能把「没验到」说成「不干净」）
    tmp = Path(tempfile.mkdtemp(prefix="hygiene-selftest-nogit-"))
    try:
        (tmp / "dist").mkdir()
        (tmp / "dist" / "a.apk").write_bytes(b"PK")
        r = run(tmp)
        check(r.returncode == 0 and "WARN" in r.stdout,
              f"[self-test] 无 git 元数据：期望 WARN+PASS，实得 rc={r.returncode}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"SUMMARY: passed={_passed} failed={_failed} warned=0")
    return 1 if _failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="仓库产物卫生守卫（dist APK / 大二进制不入库）")
    ap.add_argument("--self-test", action="store_true",
                    help="在临时仓库伪造 7 种状态，验证判定逻辑双向准确（不动仓库）")
    args = ap.parse_args()
    return self_test() if args.self_test else check_hygiene()


if __name__ == "__main__":
    sys.exit(main())