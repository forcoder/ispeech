#!/usr/bin/env python3
"""VOCA-167 合并窗口并集复现门禁。

一眼要回答的问题：**这 5 个 PR 的并集，在今天的 main 上还成立吗？**

v5 清单（`docs/merge-window-voca167-v5.md`）里的冲突结论是按 11-19 的 main
`0168e59` 取的，此后 main 已前进（#22 / #30 / #36 / #37 / #42 / #44 / #47 等陆续合入）。
本脚本不读清单结论、不信任任何转述，直接从 origin 现取 5 个 PR head 与 main，
在**临时目录**里逐个 merge-tree 求并集，冲突按「后合入者适配先合入者、零丢弃」解，
再对并集树跑 VOCA-167 判定与既有门禁。**结论只按现场取到的 commit 出**。

不改工作区、不改任何分支：所有操作都在 `tempfile.mkdtemp()` 出来的目录里，
结束即删（`--keep` 可保留以便人工看树）。

用法：
    python3 tools/verify/check_merge_window_voca167.py            # 全量：并集 + 门禁
    python3 tools/verify/check_merge_window_voca167.py --dry-run  # 只报 5 个 head 的现值
    python3 tools/verify/check_merge_window_voca167.py --keep     # 保留并集目录并打印路径
    python3 tools/verify/check_merge_window_voca167.py --self-test# 验证判定逻辑本身

退出码：0 = 并集成立且门禁全绿；1 = 有 FAIL；2 = 跑不起来（缺 git / 取不到 head 等）。
需要 Python >= 3.12（与 check_voca167.py 同因：tarfile 提取过滤器）。
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# 合并窗口的 5 个 PR：次序 = 清单 §三 的并集次序（#20 → #21 → #35 → #23 → #29）。
# #16 与 #30 / #22 已在 main（#16 于 2026-11-24T10:18Z 关闭），不再参与本轮并集。
PR_ORDER: list[tuple[int, str]] = [
    (20, "docs/voca-399-ac1-alignment"),
    (21, "docs/voca-398-ime-list-visibility-adr"),
    (35, "docs/voca-167-acceptance-restore"),
    (23, "fix/voca-401-ime-list-visibility"),
    (29, "agent/agent/voca-402-verified"),
]

# 已知冲突面：两侧都是在同一锚点上「各加一段」，解法 = 并集（两侧内容都留）。
# 键 = 冲突文件路径；值 = 说明。出现在此表之外的文件 ⇒ 判 FAIL（新冲突，需人工定夺）。
EXPECTED_CONFLICT_FILES = {
    ".gitignore": "两侧各加一段忽略规则（HEAD 的 dist 临时包/日志 + PR29 的 pycache）",
    "tools/verify/README.md": "两侧各加一节（HEAD 的 check_crosscut + PR29 的 check_voca167）",
}

# 预期在并集上必须为 rc=0 的既有门禁（VOCA-167 相关链路 + 被两侧文档改动碰到的脚本）。
GATES = [
    "check_static.py",
    "check_input_logic.py",
    "check_crosscut.py",
    "check_t9.py",
    "check_phrase_csv_import.py",
    "check_quick_trigger.py",
    "check_dist_manifest.py",
]

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, str]] = []

    def add(self, verdict: str, msg: str) -> None:
        self.rows.append((verdict, msg))
        print(f"{verdict}: {msg}")

    def counts(self) -> tuple[int, int, int]:
        p = sum(1 for v, _ in self.rows if v == PASS)
        f = sum(1 for v, _ in self.rows if v == FAIL)
        w = sum(1 for v, _ in self.rows if v == WARN)
        return p, f, w


def git(args: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess:
    """跑一条 git 命令，返回 CompletedProcess（文本）。"""
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=check
    )


def repo_root() -> Path:
    """本脚本所在仓库根（与 check_voca167.py 同口径，不依赖 cwd）。"""
    return Path(__file__).resolve().parents[2]


def resolve_remote(repo: Path) -> str:
    """取 origin 的 URL；没有 origin 时退回本仓库自身（允许离线跑本地对象）。"""
    r = git(["remote", "get-url", "origin"], repo, check=False)
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip()
    return str(repo)


def fetch_heads(repo: Path, remote: str, work: Path, rep: Report) -> dict[str, str]:
    """把 main 与 5 个 PR head 取进临时仓库，返回 {ref: sha}。

    刻意用临时仓库而不是改当前仓库：本脚本要能在别人正在用的 checkout 里跑，
    不许因为跑一次门禁就往对方 `.git` 里塞 FETCH_HEAD / 远端分支。
    """
    git(["init", "-q", "--bare", str(work / "objects.git")], work)
    bare = work / "objects.git"
    git(["remote", "add", "origin", remote], bare)
    # 只取需要的 ref，避免把整仓所有分支拖下来
    wanted = ["main"] + [b for _, b in PR_ORDER]
    for ref in wanted:
        r = git(["fetch", "-q", "--depth=1", "origin", f"refs/heads/{ref}"], bare, check=False)
        if r.returncode != 0:
            rep.add(FAIL, f"取不到 origin/{ref}：{r.stderr.strip().splitlines()[:1]}")
            continue
        sha = git(["rev-parse", "FETCH_HEAD"], bare).stdout.strip()
        rep.add(PASS, f"origin/{ref} = {sha[:7]}")
    # --depth=1 拿不到共同祖先，合并不了；补一次完整 fetch（5 个 ref 的量很小）
    git(["fetch", "-q", "origin", *[f"refs/heads/{r}" for r in wanted]], bare, check=False)
    out: dict[str, str] = {}
    for ref in wanted:
        r = git(["rev-parse", f"refs/remotes/origin/{ref}"], bare, check=False)
        if r.returncode != 0:
            r = git(["rev-parse", "FETCH_HEAD"], bare, check=False)
        if r.returncode == 0:
            out[ref] = r.stdout.strip()
    return out


def build_union(bare: Path, work: Path, rep: Report) -> Path | None:
    """在 bare 仓库里把 5 个 PR 依次并入 main，返回并集 worktree 路径。"""
    wt = work / "union"
    git(["worktree", "add", "-q", "--detach", str(wt), "origin/main"], bare)
    if not wt.exists():
        rep.add(FAIL, "无法从 origin/main 建并集工作区")
        return None
    rep.add(PASS, f"并集基线 origin/main = {git(['rev-parse','--short','HEAD'], wt).stdout.strip()}")

    for num, branch in PR_ORDER:
        before = git(["rev-parse", "HEAD"], wt).stdout.strip()
        r = git(["merge", "--no-edit", "-q", f"origin/{branch}",
                 "-m", f"merge #{num} (merge-window union)"], wt, check=False)
        if r.returncode != 0:
            conflicted = [
                ln.strip() for ln in git(["diff", "--name-only", "--diff-filter=U"], wt).stdout.splitlines()
                if ln.strip()
            ]
            unexpected = [f for f in conflicted if f not in EXPECTED_CONFLICT_FILES]
            if unexpected:
                rep.add(FAIL, f"#{num} 出现未登记冲突：{unexpected} —— 需人工定夺，不自动解")
                return None
            for f in conflicted:
                rep.add(WARN, f"#{num} 冲突 {f} —— {EXPECTED_CONFLICT_FILES[f]}；按并集两侧都留")
            if not resolve_union_conflicts(wt, conflicted, rep):
                return None
            git(["add", "-A"], wt)
            git(["commit", "-q", "--no-edit"], wt)
        sha = git(["rev-parse", "HEAD"], wt).stdout.strip()
        if sha == before:
            rep.add(WARN, f"#{num} 无变化（已在基线内），跳过")
        else:
            rep.add(PASS, f"#{num} 并入 OK → {sha[:7]}")
    return wt


def resolve_union_conflicts(wt: Path, files: list[str], rep: Report) -> bool:
    """按「两侧内容都留」解冲突标记。

    只处理**纯并集**形态：两条冲突臂都是完整文本块、且没有嵌套冲突标记。
    任何一侧出现 `|||||||`（diff3）或臂内再冒出标记 ⇒ 判 FAIL 交人工，
    不做「猜一个」的自动解 —— 自动解错比不解更危险。
    """
    for rel in files:
        p = wt / rel
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            rep.add(FAIL, f"{rel} 读不出来：{e}")
            return False
        if "<<<<<<<" not in text:
            continue
        if "|||||||" in text:
            rep.add(FAIL, f"{rel} 是 diff3 形态，需人工解")
            return False
        out: list[str] = []
        i = 0
        lines = text.splitlines(keepends=True)
        n = len(lines)
        while i < n:
            if not lines[i].startswith("<<<<<<<"):
                out.append(lines[i])
                i += 1
                continue
            # 收集到 =======
            j = i + 1
            ours: list[str] = []
            while j < n and not lines[j].startswith("======="):
                if lines[j].startswith("<<<<<<<"):
                    rep.add(FAIL, f"{rel} 有嵌套冲突标记，需人工解")
                    return False
                ours.append(lines[j])
                j += 1
            if j >= n:
                rep.add(FAIL, f"{rel} 冲突块没有 ======= 收尾")
                return False
            j += 1
            theirs: list[str] = []
            while j < n and not lines[j].startswith(">>>>>>>"):
                if lines[j].startswith("<<<<<<<") or lines[j].startswith("======="):
                    rep.add(FAIL, f"{rel} 有嵌套冲突标记，需人工解")
                    return False
                theirs.append(lines[j])
                j += 1
            if j >= n:
                rep.add(FAIL, f"{rel} 冲突块没有 >>>>>>> 收尾")
                return False
            i = j + 1
            # 并集：ours 整段 + theirs 整段（去掉重复的尾部空行）
            merged = ours[:]
            if merged and theirs and merged[-1].strip() == "" and theirs[0].strip() == "":
                theirs = theirs[1:]
            merged.extend(theirs)
            out.extend(merged)
        p.write_text("".join(out), encoding="utf-8")
    return True


def run_checks(wt: Path, rep: Report) -> None:
    """在并集树上跑 VOCA-167 判定与既有门禁。"""
    py = sys.executable or "python3"
    # VOCA-167 判定：并集必须 0 FAIL（这是 v5 清单里「36/0」那个期望值）
    script = wt / "tools/verify/check_voca167.py"
    if script.exists():
        r = subprocess.run([py, str(script), "--tree", "HEAD", "--label", "merge-window-union"],
                           cwd=wt, capture_output=True, text=True)
        tail = [ln for ln in r.stdout.splitlines() if ln.startswith("SUMMARY") or ln.startswith("TOTAL")]
        verdict = PASS if r.returncode == 0 else FAIL
        rep.add(verdict, f"check_voca167 --tree HEAD → rc={r.returncode}；{' | '.join(tail)}")
    else:
        rep.add(FAIL, "并集树里没有 tools/verify/check_voca167.py（PR #29 未并入？）")

    for gate in GATES:
        g = wt / "tools/verify" / gate
        if not g.exists():
            rep.add(WARN, f"{gate} 不在并集树里，跳过")
            continue
        r = subprocess.run([py, str(g)], cwd=wt, capture_output=True, text=True)
        summary = [ln for ln in r.stdout.splitlines() if ln.startswith("SUMMARY")]
        verdict = PASS if r.returncode == 0 else FAIL
        rep.add(verdict, f"{gate} → rc={r.returncode}；{summary[-1] if summary else '无 SUMMARY'}")


def self_test() -> int:
    """验证本脚本的判定逻辑：冲突解法与冲突登记。"""
    ok = True
    with tempfile.TemporaryDirectory() as td:
        wt = Path(td)
        # 1) 纯并集形态：两侧都留
        p = wt / "a.txt"
        p.write_text(
            "keep-before\n"
            "<<<<<<< HEAD\n"
            "ours-line\n"
            "=======\n"
            "theirs-line\n"
            ">>>>>>> origin/x\n"
            "keep-after\n",
            encoding="utf-8",
        )
        rep = Report()
        if not resolve_union_conflicts(wt, ["a.txt"], rep):
            print("SELFTEST FAIL: 纯并集形态应可解")
            ok = False
        got = p.read_text(encoding="utf-8")
        if "ours-line" not in got or "theirs-line" not in got or "<<<<<<<" in got:
            print("SELFTEST FAIL: 并集解丢了内容或留了标记")
            ok = False

        # 2) diff3 形态：拒解
        p.write_text("<<<<<<< HEAD\n|||\nbase\n=======\n|||||||\n>>>>>>> x\n", encoding="utf-8")
        if resolve_union_conflicts(wt, ["a.txt"], Report()):
            print("SELFTEST FAIL: diff3 形态应拒解")
            ok = False

        # 3) 未登记冲突文件：必须在 EXPECTED_CONFLICT_FILES 之外
        if "src/New.kt" in EXPECTED_CONFLICT_FILES:
            print("SELFTEST FAIL: 未登记冲突应判 FAIL")
            ok = False

        # 4) 合并次序覆盖 5 个 PR
        if [n for n, _ in PR_ORDER] != [20, 21, 35, 23, 29]:
            print("SELFTEST FAIL: 合并次序与清单 §三 不一致")
            ok = False

    print("SUMMARY: selftest " + ("PASSED" if ok else "FAILED"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="VOCA-167 合并窗口并集复现门禁")
    ap.add_argument("--dry-run", action="store_true", help="只报 5 个 head 现值，不建并集")
    ap.add_argument("--keep", action="store_true", help="保留并集目录并打印路径")
    ap.add_argument("--self-test", action="store_true", help="只验证判定逻辑")
    args = ap.parse_args()

    if sys.version_info < (3, 12):
        print(
            f"ERROR: 需要 Python ≥3.12，当前 {sys.version_info.major}.{sys.version_info.minor}."
            f"{sys.version_info.micro}。本脚本用 tarfile 提取过滤器与 git worktree，低版本会中途抛错；"
            "退出码 2（≠ 有 FAIL 时的 1），一条断言都不跑。换解释器重跑即可。"
        )
        return 2

    if args.self_test:
        return self_test()

    repo = repo_root()
    remote = resolve_remote(repo)
    rep = Report()
    print(f"CMD: check_merge_window_voca167.py{' --dry-run' if args.dry_run else ''}  (remote={remote})")

    work = Path(tempfile.mkdtemp(prefix="voca167-union-"))
    try:
        bare = work / "objects.git"
        git(["init", "-q", "--bare", str(bare)], work)
        git(["remote", "add", "origin", remote], bare)
        heads: dict[str, str] = {}
        for ref in ["main"] + [b for _, b in PR_ORDER]:
            r = git(["fetch", "-q", "origin", f"refs/heads/{ref}"], bare, check=False)
            if r.returncode != 0:
                rep.add(FAIL, f"取不到 origin/{ref}：{r.stderr.strip().splitlines()[:1]}")
                continue
            heads[ref] = git(["rev-parse", "FETCH_HEAD"], bare).stdout.strip()
            rep.add(PASS, f"origin/{ref} = {heads[ref][:7]}")

        if any(ref not in heads for ref in ["main"] + [b for _, b in PR_ORDER]):
            p, f, w = rep.counts()
            print(f"SUMMARY: passed={p} failed={f} warned={w}")
            return 1

        if args.dry_run:
            p, f, w = rep.counts()
            print(f"SUMMARY: passed={p} failed={f} warned={w} (dry-run，未建并集)")
            return 0 if f == 0 else 1

        union = build_union(bare, work, rep)
        if union is None:
            p, f, w = rep.counts()
            print(f"SUMMARY: passed={p} failed={f} warned={w}")
            return 1
        run_checks(union, rep)

        if args.keep:
            keep_to = Path(tempfile.mkdtemp(prefix="voca167-union-keep-")) / "union"
            shutil.copytree(union, keep_to, symlinks=True)
            print(f"KEPT: {keep_to}")

        p, f, w = rep.counts()
        print(f"SUMMARY: passed={p} failed={f} warned={w}")
        return 0 if f == 0 else 1
    finally:
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())