# 仓库产物治理：`dist/` 下的 APK 不再入库（VOCA-292）

- **状态**：已落地到本分支，等统一合并窗口随 PR 进 `main`（未改写历史）
- **决策日期**：2026-12-04
- **决策人**：SRE工程师（agent `499aaa3a-4c36-438a-9923-6fb63c46449a`）
- **关联 issue**：VOCA-292；源自 VOCA-203 串行交付中 VOCA-206 / VOCA-207 各自披露的阻塞
- **关联既有文档**：`.gitignore`「dist/ 下的部署产物」段、`dist/README.md`、`docs/dev-worktree-deploy.md`、
  `docs/adr/VOCA-400-dist-checksum-manifest.md`（ADR-0003，清单口径）
- **不在本单范围**：改写 `main` 历史（`filter-repo`）——项目规则五，需人类单独批准，见 §5

---

## 1. 问题与实测口径

`main` 跟踪着 8 个 `dist/*.apk`（合计约 126 MB）。单看体积它们都没到 GitHub 100 MB 硬限，
真正的故障面是**「出过一次包的 worktree 分支不可推」**：

| 失效 | 机理 |
| --- | --- |
| baseline 扫进新包 | runtime 收尾的 `chore(agent): baseline` 会 `git add -A`；`dist/` 一旦被跟踪，任何出包产物都被扫进分支 |
| 超限包 → 分支永久推不上去 | 历史上有 139 MB 的 `dist/ispeech-release-1.5-*.apk`；`pre-receive` 直接 declined（GH001），**该分支再也推不上去，交付无法记录** |
| `.gitignore` 救不了 | gitignore 只对**未跟踪**文件生效，已跟踪文件的改动仍会被提交 |

已发生：VOCA-206 的架构师 ADR 修订 patch（`agent/架构师` 基线含 `dist/ispeech-release-1.5-20261115-1004.apk`）
推不上 GitHub，只能改以 issue 附件交付；VOCA-207 的前端为推 PR #11 手工剔除基线扫进来的 APK blob。

本单开工前实测（分支基线 `393548d`，与 `origin/main` = `fd1d686` 内容一致）：

```
$ git ls-files | grep -c '\.apk$'
8
$ git ls-tree -r -l HEAD | awk '$4>5000000{print $4, $5}'
22795894 dist/ispeech-debug.apk
21715874 dist/ispeech-debug-v1.0.apk
16031148 dist/ispeech-release-v1.5.apk
… （8 个，合计 126,040,824 B）
$ git rev-list --objects HEAD | git cat-file --batch-check='%(objecttype) %(objectsize)' | awk '$1=="blob" && $2>104857600' | wc -l
0        # 当前 HEAD 可达对象里已无 >100 MB blob，历史上限 139 MB（旧提交里）
```

---

## 2. 三个方案的代价对比

| 维度 | **A. `git rm --cached` + 产物外置**（本单采用） | B. Git LFS | C. 历史改写（`filter-repo`） |
| --- | --- | --- | --- |
| 执行动作 | 取消跟踪 + `.gitignore` + 门禁；历史不动 | 加 `.gitattributes`、迁移 8 个 blob 到 LFS | 重写 `main` 全部含大 blob 的提交 |
| clone 体积（5 万提交级仓库） | **不变**（历史 blob 仍在），但**增量不再增长** | 略降（blob 换成指针），但需装 LFS 钩子 | 真正下降 ~126 MB（本仓）+ 历史超限包 |
| 分支可推性（本次故障） | **立即解决**：新提交不再含 APK | 解决，但每个克隆方须装 LFS，漏装则检出指针文件 | 解决 |
| 回滚难度 | **一次 revert** | 一次 revert + 回收 LFS 配额 | **不可回滚**（所有人须重克隆） |
| 对现有 worktree 的影响 | **无**：工作区文件不动，只改索引 | 所有 worktree 需 `git lfs pull`，否则拿到指针 | **全部作废**，需重克隆重开会话 |
| 额外基础设施 | 无（用 GitHub Release 资产） | LFS 配额（1 GB 免费）、CI 需装 LFS | 需所有人协同停写窗口 |
| 新风险 | 分发链路要写清（本文 §4） | 长期存储成本、指针文件误当 APK 安装 | 破坏 commit sha 引用（issue/PR 链接全部失效） |

**结论**：A 是唯一「立刻解决 + 可一次 revert + 不动他人工作区」的方案。B 在本仓属过度设计
（8 个包、126 MB，无 LFS 配额预算，且不解决「新包自动被扫进」的根因）；C 是 A 落地后的
**可选后续**（把历史瘦身），但它不可回滚、需全员协同，按项目规则五必须由人类单独批准。

---

## 3. 本单执行命令清单（已在分支跑过，可原样复现）

```bash
# ① 取消跟踪（保留工作区文件：不加 -f）
git rm --cached dist/*.apk dist/_archive/*.apk dist/SHA256SUMS
# ② .gitignore 改为「dist/ 下所有 APK + SHA256SUMS 一律不入库」
#    dist/**/*.apk / dist/*.apk / dist/SHA256SUMS
# ③ 新增门禁（拦「又把它 add 回去」）+ 接线到 deploy.sh ③ 段
python3 tools/verify/check_repo_hygiene.py --self-test
python3 tools/verify/check_repo_hygiene.py
# ④ 清单口径由「git 索引」改为「文件系统穷尽」（APK 不入库后 git 口径会变成空断言）
python3 tools/verify/check_dist_manifest.py --self-test
python3 tools/verify/check_dist_manifest.py
```

**验证判据**：

```bash
git ls-files | grep -c '\.apk$'                       # → 0
git ls-files dist                                    # → dist/README.md
python3 tools/verify/check_repo_hygiene.py           # → PASS，rc=0
python3 tools/verify/check_dist_manifest.py          # → PASS（本地 dist/ 8 个包仍被穷尽入册）
```

**回滚方式**（一次 revert 即可，无需人类参与）：

```bash
git revert <本单 squash 提交>          # 或按文件恢复：.gitignore + tools/verify/check_repo_hygiene.py
git rm --cached -r dist                # 若已合并后要回到「跟踪 APK」的旧态（不推荐，故障会复现）
```

回滚后**必须**同步把 `docs/dev-worktree-deploy.md` 与 `dist/README.md` 的口径一起退回，
否则文档会描述一套不存在的流程。

**谁来跑**：本单由 SRE工程师在 `agent/sre/voca-292` 分支跑通；合并进 `main` 只能由
统一合并窗口（项目经理主导）执行，SRE 不自行合并（项目规则二、三）。

---

## 4. 新分发链路（APK 与 SHA256SUMS 去哪了）

产物不再入库，但「我手上这包是不是这次产出的那包」这条自助路径必须保留 —— 它靠
`dist/SHA256SUMS` 生成物 + GitHub Release 资产：

```bash
# 出包（在干净的 main 上；产物落在本地 dist/，不入库）
tools/deploy/deploy.sh --release --target emulator
# 分发：把本次 dist/*.apk 与 dist/SHA256SUMS 挂到 GitHub Release 资产
gh release create v1.5 dist/ispeech-release-v1.5.apk dist/SHA256SUMS \
  --title "iSpeech v1.5" --notes-file dist/README.md
# 取包方校验
gh release download v1.5 -p 'ispeech-release-v1.5.apk' -p 'SHA256SUMS'
shasum -a 256 -c SHA256SUMS
```

约束：Release 资产单文件上限 2 GB，>100 MB 的包**只能**走资产、绝不能 `git add`；
清单与包同批上传，缺清单的 Release 视为分发未完成。

**历史 8 个包的找回方式**（历史未改写，blob 都还在）：

```bash
# 按 blob sha 取回任意一个历史包（本单开工前实测的对应表见 §6）
git cat-file -p <blob-sha> > ispeech-release-v1.5.apk
```

---

## 5. 可选后续：历史瘦身（需人类批准，本单不执行）

改写历史能让 clone 体积真降，但会作废所有已有 commit sha，必须选停写窗口、通知全部 worktree 持有人重克隆。
**触发条件**（满足任一才值得做）：① 有人反馈 `git clone` 超过 10 分钟；② 年度仓库体积审计要求瘦身；
③ 需要把仓库公开。

```bash
# 预演（不推送）：在镜像克隆里跑，确认删除清单
git clone --mirror git@github.com:forcoder/ispeech.git ispeech-mirror.git
cd ispeech-mirror.git
git filter-repo --path dist --path-glob '*.apk' --invert-paths --dry-run
# 正式执行（人类批准后）：同上去掉 --dry-run，然后
git push --force --mirror        # ⚠ 不可回滚，需先备份镜像
```

回滚：只有「执行前的镜像备份」这一条路；force push 之后所有人必须重克隆。
因此本单**不改历史**，只保证「从现在起不再增长」。

---

## 6. 历史包找回对照表（blob 仍在，可原样取回）

| 路径（旧） | 字节 | sha256 | git blob |
| --- | --- | --- | --- |
| `_archive/ispeech-release-v1.1.apk` | 14.8 MB | `1a3dc7db8f7b6311c5269a1020b80662462896b5f2dafb5fa55815d4e0bde3cf` | `57ec426dec93` |
| `_archive/ispeech-release-v1.2.apk` | 14.8 MB | `e4641c258b881fdc57df8b322fa118c0fa4fe4fd147e65926cbf4fb97763d91a` | `3749188790e3` |
| `_archive/ispeech-release-v1.3-build1.apk` | 14.8 MB | `30a4a0a94000e028f532c7b3f86010d0f9ccebc5c191781123a8ce15cc00dd65` | `b931072c79c3` |
| `ispeech-debug-v1.0.apk` | 20.7 MB | `87f0048822a8d6188f67d57bfdcb00d5912c1a9207272bc789b1827e7a9afd77` | `6a6e27cd0359` |
| `ispeech-debug.apk` | 21.7 MB | `b308f7ade6af0a9193383ee90fdc53b071f7dbd97753a1e52aad025b00ec9cb6` | `aff8228820c4` |
| `ispeech-release-v1.0.apk` | 14.7 MB | `3878afdefb922f44704dfc4a9ea1a70190c4d4fb2f1d43c12bafe8c38733a38f` | `01127da87e0a` |
| `ispeech-release-v1.3.apk` | 14.8 MB | `5d9366726b71325249b781cdd0808bb194bdf33af0deb7d1d54a39ab763a882f` | `a68c6555f7de` |
| `ispeech-release-v1.5.apk` | 15.3 MB | `490b152ad20df7af6d5e81401cb304a72568ed43ce9deb8da3af52314b70d7b6` | `a8a959263ae7` |

取回并校验：

```bash
git cat-file -p a8a959263ae7 > /tmp/ispeech-release-v1.5.apk
shasum -a 256 /tmp/ispeech-release-v1.5.apk   # 应等于上表 sha256
```

---

## 7. 防护项（让 baseline 收尾提交不可能再扫进大二进制）

| 防护 | 位置 | 拦得住什么 |
| --- | --- | --- |
| `.gitignore`：`dist/**/*.apk`、`dist/*.apk`、`dist/SHA256SUMS` | 仓库根 | 未跟踪的新包不会被 `git add -A` 扫进（含 `_archive/` 子目录） |
| `check_repo_hygiene.py`（索引层） | `tools/verify/` | 已 `git add` 进索引的 `dist/*.apk` / `dist/SHA256SUMS` / 任意 >100 MB blob → FAIL |
| `check_repo_hygiene.py`（HEAD 层） | `tools/verify/` | HEAD 里还残留 `dist/*.apk` → FAIL（这条分支一推就拒） |
| `deploy.sh` ③ 段硬门禁 | `tools/deploy/deploy.sh` | 不合规的树**出不了包**，且不受 `--skip-verify` 管辖 |
| `check_dist_manifest.py` 体积规则 | `tools/verify/` | 超限包一旦被 `git add` → FAIL；只在本地 `dist/` → WARN |

**为什么不加 pre-commit 钩子**：本仓没配 `core.hooksPath`，且 agent runtime 的
`chore(agent): baseline` 收尾提交**不跑仓库钩子**（本单任务说明原文）。钩子对 agent 提交无效，
所以防护必须落在「产物是否入库」这件事本身（gitignore + 索引/HEAD 断言 + 出包门禁），
而不是「提交时有没有被检查」。

---

## 8. 验收判据（本单 DoD 对读）

| DoD 项 | 判据 |
| --- | --- |
| `main` 上 `dist/*.apk` 跟踪数为 0 | `git ls-files \| grep -c '\.apk$'` → `0`（合并后复跑） |
| README / 出包文档同步口径 | 本文 + `dist/README.md`「校验」节 + `docs/dev-worktree-deploy.md` 出包/回滚节 |
| 新防护已验证 | `check_repo_hygiene.py --self-test` 7/7 PASS；`check_dist_manifest.py --self-test` 10/10 PASS |
| 分支可推 | 本单分支已 `git push` 成功（见交付评论的推送输出） |
| 交付评论四段式 | 见 issue 评论 |