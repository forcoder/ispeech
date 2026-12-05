# VOCA-65 统一合并窗口清单（规格链路收口）

> **Owner：项目经理 ｜ 生成：2026-11-16 ｜ v3 修订：11-17 ｜ v3.1 复测：11-17 18:02 CST ｜ v3.2：11-18 02:0x CST ｜ v3.3（11-18 14:4x CST）｜ v4（11-25 10:4x UTC）｜ v5.2（12-02 03:0x UTC）｜ v5.3（12-02 04:2x UTC）｜ v5.4（12-05 02:0x UTC · 挂账版）｜ **v5.5（12-05 19:5x UTC · 补登真机修复段四条 PR）**——§6 三条按序合并**已实测 0 冲突**、合并树门禁全绿（v5.1：VOCA-842 rebase + 文档解冲突落定，三条 head 换新）；v5.5 补登 `#67/#68/#69/#70`（883/884/885 真机修复段）；**v5.6（12-05 21:5x UTC · R39 订正）**——R39 的「`#70` 不含 883」**经质检证伪、已删**：`#70` 自带 `fe98748`，883 的修复**在** `#70` 里；只剩 884 半句成立（`candidate_kind` 0 对 2），「禁止只合 `#70`」以 884 为唯一理由

> ## v5.6 改了什么（12-05 21:5x UTC）—— **R39 的 883 半句作废（质验证伪），核验法换上行为符号**
>
> 质检 21:35:30Z 判 `FAIL`（窄口）：R39 写的「`#70` 不含 883 修复」**不成立**。我按其指定的方法复现，四条全部成立：
>
> ```text
> $ git show 8970988:…IspeechImeService.kt | grep -c cursorFollowsLastCommit   → 2   （= #67 的 2，main=0）
> $ git log --oneline 8970988 | grep -c VOCA-883                               → 1   （fe98748）
> $ git show 8970988:…IspeechImeService.kt | grep -c isSelfCausedSelectionChange → 0 （#67=1，main=3）
> $ git show 8970988:…IspeechImeService.kt | grep -c candidate_kind              → 0   （#68=2）
> ```
>
> ⇒ **标记符号 `isSelfCausedSelectionChange` 在 `#70` 为 0 是「重构改名」的结果，不是「修复缺失」**——`#70` 自带 `fe98748`（同为 VOCA-883 `fix(phrase): 自因光标判定改为内容比对`），行为符号 `cursorFollowsLastCommit` 计数与 `#67` 相等、`main` 为 0；`PhraseLearningTracker.kt` 与 `SelectionSelfCausedTest.kt` 两文件在 `#67` 与 `#70` 之间 **diff 0 行**。**凡以「同名标记计数」判修复存亡的方法在本仓库会出假阴性，核验一律改用行为符号或 `git log --grep VOCA-883`。**
>
> **只有 884 半句成立**：`candidate_kind` 在 `#70` 为 0、`#68` 为 2 ⇒ `#70` 确实不含 `#68` 的归因日志。**「禁止只合 `#70`」的唯一理由是 884，与 883 无关。**
>
> **修正后的合并集合不变（仍 6 条）**：`#41 + #49 + #40 + #67 + #68 + #70`。`#67` 保留为**必合但幂等**——它不引入 `#70` 之外的修复（两处文件逐字节相同），保留它是为了不依赖「`#70` 恰好自带 883」这个巧合；若窗口内改为 5 条（省 `#67`），必须补跑同一套门禁并另记一版。

> ## v5.5 改了什么（12-05 19:5x UTC）—— **补登真机修复段四条 PR，并钉住一个会静默丢修复的合并陷阱**（⚠️ 本节 883 半句已被 v5.6 作废，留档不删）
>
> 12-04 至 12-05 之间，VOCA-657 的真机链派生出一批修复段，它们**不在 v5.4 的账上**，而 `#70` 的标题又写着「含 883 合并」——本轮逐 blob 实测，这句**成立**（v5.6 订正；v5.5 原写「不成立」，是拿改名后的旧标记计数得出的假阴性）。四条实测（base 全是 `main@fd1d686`、全 `MERGEABLE`、`mergedAt=null`）：
>
> | PR | 分支 | head | 文件 | 内容 | 处置 |
> |---|---|---|---|---|---|
> | `#67` | `fix/voca-883-phrase-interrupt` | `01ae38c` | 3（+180/−5） | 自因光标判定改内容比对，真机迟到回调不再清掉上一跳（VOCA-883） | **必合**（883 的主体修复；`#70` 已自带同款，故幂等） |
> | `#68` | `fix/voca-884-phrase-candidate-kind` | `fe6a1d3` | 1（+29/−7） | 词组学习跳过日志补 `candidate_kind` 与 `len`（VOCA-884 归因盲区） | **必合**（纯日志，零产品行为变化） |
> | `#69` | `fix/voca-885-learning-gate` | `40127ee` | 48（+483/−18） | AC-3.8 开关写库以持久化值为准 | **可不合**：`#70` 是它的严格前身延伸（`compare 40127ee...8970988` = ahead 4 / behind 0） |
> | `#70` | `fix/voca-885-learning-gate-v3` | `8970988` | 95（+1443/−25，含 `qa-evidence/`） | AC-3.8 写库前从磁盘重读（**含 883：自带 `fe98748`**） | **必合**；**不含 `#68` 的 884 日志**（`#67` 的 883 已含） |
>
> **R39 的实测依据（v5.6 修正后的核验法；`git show <head>:<file> | grep -c <marker>`）**：
>
> ```text
> IspeechImeService.kt: cursorFollowsLastCommit      #67=2  #70=2  main(fd1d686)=0   ← 883 在 #70 里
> IspeechImeService.kt: isSelfCausedSelectionChange  #67=1  #70=0  main=3            ← 已改名，不可用作判据
> IspeechImeService.kt: candidate_kind               #68=2  #70=0  main=0            ← 884 缺，成立
> git log --oneline 8970988 | grep VERBOSE           → fe98748 …（VOCA-883）
> ```
>
> ⇒ **合并集合 = `#41 → #49 → #40`（v5.4 原账） + `#67 + #68 + #70`（真机修复段），共 6 条**；`#69` 跳过。**禁止只合 `#70`**：那会让 884 的归因日志静默缺失（**883 不缺**），657 的复跑结论会被错误归因到「修了但没用」。
>
> **这四条仍受同一道人类门约束**：合并本身等 `VOCA-739` §二 的「合并 go」，本轮不代合、不出包、不部署。

> ## v5.4 改了什么（12-05 02:0x UTC，逾期收口轮）—— **本清单从此是「挂账清单」，不是「待执行清单」**
>
> 12-05T02:00Z 逾期看守到点：`VOCA-739` 自 11-30 起人类评论 **0 条**、索引 doc §二 该条无人改、本单自 11-20 起人类评论 **0 条** ⇒ v5.3 写下的逾期口径条件成立。
>
> | 项 | 状态（本轮实测，12-05 02:0x UTC） |
> |---|---|
> | `origin/main` | **`fd1d686`**（自 11-26 起未前进；`git ls-remote`） |
> | `#41` | `OPEN` / `MERGEABLE` / `5f9d547` / `mergedAt=null` |
> | `#49` | `OPEN` / `MERGEABLE` / `0aed88b` / `mergedAt=null` |
> | `#40` | `OPEN` / `MERGEABLE` / `230de6f` / `mergedAt=null` |
> | 文档取件 3 份 | 仍未入库（`36403e6` / `9801d7f` / `02b7cee`） |
> | 真机 | `adb devices -l` **空表** ⇒ 条目 3 真机 6 项仍 **0/6**（归 VOCA-657） |
>
> **挂账是什么意思**：三条 PR 与三份文档的合入请求**不撤回、不关闭、不再由 agent 轮询**，原地等人类一句话；`VOCA-65` 父单按「已完成子单已交付 + 合并项挂账」收口到 `in_review`，**明写未合并 / 未发布**。解冻方式只有一条：在 `VOCA-739` §二 回「合并 go」（或分别「#41/#49/#40 合/不合」）。看守 `01a2124d`（`comment.created` / actor=qiaozhou / 到期 2027-01-01）在役，回话即按 §6 执行。
>
> **本清单仍然有效**：一旦拿到 go，§6 的 5 行命令与 §7 的三条前提就是执行口径，不需要重新设计验证方案。**没有 go 就不合、不出包、不部署**——本版不授权任何 agent 自行合并。



> ## v5 改了什么（12-02 01:3x UTC，本轮实测；其余章节读数前以本节 + v4 节为准）
>
> | 项 | v4 写的 | v5 实测 | 影响 |
> |---|---|---|---|
> | 基线 | `main@a3336e8` | **`main@fd1d686`**（#47 VOCA-651 已于 11-26 合入） | 所有「落后 4 个提交」的计数作废，rebase 目标改为 `fd1d686` |
> | 代码段条数 | #41 + #40（两条） | **#41 + #40 + #49（三条）** | **#49 = 条目 2 的全部交付（VOCA-654，head `0a4615f`，base `a3336e8`，`MERGEABLE`，5 文件），v4 从未登记 ⇒ 漏发一段** |
> | #39 | 「合并时跳过」 | **不变**：`git diff --stat 1870849 7fb70fd` 对 #39 的 5 个产品文件全为净增；#41 文件集 ⊇ #39，差集为空 | 仍不单合 |
> | 冲突面 | 「#41 与 main 有 1 处冲突」 | **实测逐文件三方合并**：`#41` 唯一冲突文件 = `docs/quick-phrase-enhancement.md`（1 处，main 的 VOCA-293 §12.7 与 #41 的 §12.7 撞名）；`app/…/IspeechImeService.kt` **0 处冲突**；`#39` 冲突也只在这同一份文档；`#40` / `#49` **0 冲突** | 合并动作收敛成「一份文档的节号重排」，不是三处代码冲突 |
> | 出包前置 | 无 | 新增：**`main@fd1d686` 的 `app/build.gradle.kts` 仍是 `versionName 1.5`**，出 v1.6 包须先补版本号（VOCA-762） | 见 §8 |
>
> **v5 未做的检查（诚实声明）**：`git merge-tree --write-tree` 在沙箱内仍报 `unable to create temporary file`（连 `TMPDIR` 指到可写目录也一样），所以**「#41 rebase 到 `fd1d686` 后自动无冲突」这条仍未给出结论**。上面所有冲突数用的是逐文件 `git merge-file`（三方合并、可写工作目录）实测，覆盖每个 PR 的全部改动文件，不只重叠文件。
>
> **结论一句话**：**窗口现在是「三条 PR + 一份文档节号重排 + 一次人类 go」，不是 v4 写的两条。**

> ## v5.3 改了什么（12-02 04:2x UTC，督导「blocked」步骤复核轮）

> **只订正账目，不动取件、不动顺序。** 前次（v5.2）之后，human 侧的唯一入口 `VOCA-739` §二 仍写着过期状态（`#41 7fb70fd` / `CONFLICTING` / 「rebase 单待批」），人类照旧账读会先反问再批，等于把一次 go 拖成两轮。本轮实测订正 + 同步进 739：

> | 项 | 739 旧账 | 本轮实测（12-02 04:2x UTC） |
> |---|---|---|
> | `main` | `fd1d686` | **`fd1d686`（未前进）** |
> | #41 | `7fb70fd` / `CONFLICTING` | **`5f9d547` / `OPEN` / `MERGEABLE` / base `main@fd1d686`** |
> | #49 | `0a4615f` | **`0aed88b` / `OPEN` / `MERGEABLE` / base `main@fd1d686`** |
> | #40 | `383d702` | **`230de6f` / `OPEN` / `MERGEABLE` / base `main@fd1d686`** |
> | rebase 单 | 「待人类批」 | **已执行完毕（VOCA-842 01:45Z）**，不再需要人类批 |

> ⇒ 窗口剩下的门**只有一个**：人类一句「合并 go」（`main` 是仓库唯一主干，合并动作按项目规程五与分支铁律只能由人类授权，agent 不自办）。**逾期口径（本版新增，PM 权限内）**：12-05（三个工作日后）仍无回话 → 合入请求转为 `VOCA-739` 长驻待办、父单不再以 `blocked` 挂在人类名下，按「已完成子单已交付、合并项挂账」收口并明写未发布；`at` 看守定 12-05T02:00Z。**不代人类合并、不出包。**

> ## v5.2 改了什么（12-02 03:0x UTC，**本轮首次给出「顺序合并 + 合并树门禁」的实测答案**）
>
> v5.1 的两条诚实声明（`git merge-tree` 在沙箱内跑不通、顺序合并从未被证明）**本轮已解除**，做法是在 worktree 内建 scratch clone 绕开共享 `.git` 的写限制：
>
> ```text
> git clone --shared . .dsh/mergeprobe && cd .dsh/mergeprobe
> git checkout -B window fd1d686
> git merge --no-ff --no-edit 5f9d547   # #41 → c79d9a3  clean
> git merge --no-ff --no-edit 0aed88b   # #49 → b2600a7  clean（IspeechImeService.kt 自动合并）
> git merge --no-ff --no-edit 230de6f   # #40 → 4fc2cad  clean（同文件再次自动合并）
> ```
>
> | 复验项 | 结果 |
> |---|---|
> | 三次合并冲突数 | **0 / 0 / 0**（`IspeechImeService.kt` 两次均 `Auto-merging`，无人工介入） |
> | 三份交付在合并树里是否都存活 | ✅ `#41` `panelCursor`/`SearchCaret.kt`/`CursorRepeater.kt`/`PanelKeywordState.kt`；`#49` `AltPopupEntries.kt` + Test；`#40` `commitAiReply` 7 处；§12.1–**§12.10 十节齐全无重号**（VOCA-293 的 §12.7 与条目 1 的 §12.8–§12.10 并存） |
> | `tools/verify/check_*.py`（**合并树**上跑） | **13 只全部 rc=0**：`check_crosscut` 192/0/0、`check_ai_suggest` 60/0、`check_t9` 87/0、`check_quick_trigger` 82/0、`check_pinyin` 66/0、`check_stats` 53/0、`check_phrase_csv_import` 49/0、`check_input_logic` 40/0、`check_phrase_usage` 31/0、`check_keyboard_ui` 19/0、`check_static` 8/0、`check_dist_manifest` 7/0、`check_model_host` 源可用 |
> | `:app:compileDebugKotlin` | **BUILD SUCCESSFUL** |
> | `:app:testDebugUnitTest` | **275 tests / 1 failed**；唯一红 `AgentDispatcherTest.initializationError`（`AndroidJUnit4` delegate 缺失） |
> | 对照 main 基线 `fd1d686` 同命令 | **218 tests / 1 failed**，同一类 ⇒ **零新增失败**；新增 57 条全绿（`SearchCaretTest` 18、`PanelKeywordStateTest` 17、`PhraseLearningTrackerTest` 17、`CursorRepeaterTest` 8、`AltPopupEntriesTest` 7） |
>
> ⇒ **§6-前置 3 的「门禁复跑」不再是待办**：合并树已验证可编译、可测、13 只静态门禁全绿。**窗口执行前只需按上面 5 行命令重跑一次**（确认 `origin/main` 未再前进），不需要重新设计验证方案。
>
> ⚠️ 本机执行要点（否则必失败）：gradle 缓存与 `~/.gradle` 在沙箱内只读 → 需 `cp -R ~/.gradle/{wrapper,caches}` 到可写目录并设 `GRADLE_USER_HOME`；Kotlin 编译器的 `/var/folders/...` 临时文件也被拒 → 必须 `--no-daemon` + `_JAVA_OPTIONS=-Djava.io.tmpdir=<可写目录>`；`local.properties` 的 `sdk.dir=/opt/homebrew/share/android-commandlinetools`。
>
> ## v5.1 改了什么（12-02 02:4x UTC，VOCA-842 已执行完，本轮实测复核）
>
> | 项 | v5 写的 | v5.1 实测 |
> |---|---|---|
> | #41 head | `7fb70fd`（`CONFLICTING`，待 rebase） | **`5f9d547`**（`merge-base=fd1d686`，`MERGEABLE`）；文档冲突已解，§12.1–§12.10 十节无重号 |
> | #49 head | `0a4615f`（`base=a3336e8`） | **`0aed88b`**（`merge-base=fd1d686`，`MERGEABLE`）；**patch-id 未变** ⇒ 零内容变化 |
> | #40 head | `383d702`（`base=bb1bf2b`） | **`230de6f`**（`merge-base=fd1d686`，`MERGEABLE`）；**patch-id 未变** ⇒ 零内容变化 |
> | 前置 1、2 | 未完成 | **已完成**；剩余前置仅「门禁复跑」与「人类一次 go」 |
> | 未变 | — | `origin/main` 仍 `fd1d686`、`versionName` 仍 1.5、真机仍 0/6 ⇒ 窗口条目数不变，出 v1.6 包仍须 VOCA-762 |
>
> **诚实声明**：本节 head 取自 `git ls-remote` + 本地 `merge-base`/`patch-id` 实测，**未**逐条调 GitHub API 复读 `mergeable` 字段（本机 `gh` 对这三个 PR 的状态需联网重测）；「`MERGEABLE`」沿用 842 交付评论的自跑结论。合并窗口执行前按 §6 前置 1 复测。


> ## v4 改了什么（只此一处，其余章节读数前请以本节为准）
>
> v3 是按「VOCA-124 / PR #4」写的。**那个前提已经作废两次**：① PR #4 早已 `CLOSED`、代码经 squash `0168e59` 进了 `main`（v3 §6 整段因此失效）；② 之后又交付了三条新 PR（#39 / #40 / #41），v3 里一条都没有。v4 按现在真实在飞的东西重写合并面：
>
> | 段 | v3 写的 | v4 实际 | 命令 |
> |---|---|---|---|
> | 文档段 | 三条取件（验收 `36403e6` / UX `9801d7f` / UI `02b7cee`） | **不变，仍三条**；本轮实测两份规格在 `origin/main` 上仍 MISSING、验收文件 main 版 532 行 vs v1.1.3 969 行 | 见 §2 |
> | 代码段-1 | 合 PR #4 | **PR #4 不存在了**（CLOSED，`0168e59` 已入库）——**本节删除** | — |
> | 代码段-2 | （无） | **PR #41**（VOCA-631 条目 1 本体，head `7fb70fd`，16 文件）——**它已完整包含 PR #39**，合它即覆盖 #39 | `gh pr merge` 或 squash cherry-pick |
> | 代码段-3 | （无） | **PR #40**（VOCA-628 条目 5a，head `3d2fc3e`，8 文件，质检已 `PASS-WITH-CAVEAT`） | 同上 |
> | 代码段-4 | （无） | **PR #39**（VOCA-627 D-2，head `1870849`）**不再单独合**：`git diff --stat 1870849 7fb70fd` 对它的 5 个产品文件全部为净增，说明 #41 含 #39 的子集 | 不合，跳过 |
>
> **三条硬前提（v4 新增，缺一不可）**：
>
> 1. **先 rebase 再合**（新登 **R32**）：`gh api …/pulls/{40,41}` → 两条 `base` 都是 `bb1bf2b`，而 `main` 已到 **`a3336e8`**（期间进了 `#36`/`#37`/`#42`/`#44`）。直接 squash 现 head 会把 main 上的改动回退。
> 2. **`docs/quick-phrase-enhancement.md` 必冲突**（实测）：main 的 §12.7 是 VOCA-293「从远程同步」，#41 的 §12.7 是 VOCA-627「文本+光标双状态」。`git merge-file` 实测 **1 处冲突块**。解法 = **两节都保留**，把 #41 侧三节（原文 §12.7/§12.8/§12.9）顺延为 **§12.8/§12.9/§12.10**，并改掉 `:766`/`:771`/`:830` 三处内部交叉引用（`见 §12.8` → `见 §12.9` 等）。**不得丢任何一节的正文**。
> 3. **合并窗口的前提不再是「人类批窗口」，而是「人类给一次合并 + 出包 go」**（见计划 §10 v3.14）。合并到 `main`、打包、装真机仍属生产操作，按项目规程五 **agent 只产出命令与回滚，执行需人类确认**。
>
> **v4 未做的检查（诚实声明）**：`git merge-tree` 在本 worktree 因沙箱拒写临时文件跑不通（`unable to create temporary file: Operation not permitted`），故**没有**给出「#40 / #41 rebase 到 main 后自动无冲突」的结论。上面第 2 条冲突是用逐文件 `git merge-file`（三方合并，可写工作目录）测出来的，#40 与 main 无文件名重叠（`comm -12` 空），但**行级冲突仍须执行时验**。：取件 ref、命令、顺序**一字未改**。v3.3 变更：**F 逾期默认已执行**（11-18 12:00 CST 无人类回复），§6 期限整链 +1 天（窗口 yes → **11-19**、出包 → 11-19、真机 → **11-20**）；§8 补 11-18 复测（PR #4/#18/release 未变；adb 出现真机 `FMR0224913042917`，serial ≠ 基线机，待人类确认）与 **P1 门禁（VOCA-510，main 既存设置页 NPE，挡 AC-3.10）**。v3.2 只重写 §8-2 的决策 F 表述（去掉作废分支 + 两档代价 + 逾期默认，已同步 VOCA-419 item 17），并把 PR #18 head 从 `c524351` 更正为 **`78343a4`**（实测仍 `OPEN`/`MERGEABLE`，且 `TOOLBAR_HEIGHT_DP` 在该 head 上仍是 34）。
> 用途：VOCA-65 规格链路（66 / 67 / 68 / 69 / 122 / 414）**已验收结论的交付物 → `main`** 的取件命令、顺序与回滚。合并到 `main` 属生产操作（项目规程五），**本清单只给命令与回滚，执行需人类确认**。
> 所有 SHAs 与结论均为 2026-11-17 在本机仓库 `/Users/cookie/workspace/ispeech` 实测（命令与输出见 §4），不是转述。

## 0. v3 相对 v2 改了什么（**历史留痕**：v3 的代码段已被 v4 取代，见顶部与 §6）

| # | 变更 | 证据 |
|---|---|---|
| 1 | **Stage 2 规格链路 6/6 全部关闭**（VOCA-69 11-17 04:14Z 质检 PASS → `done`，是最后一条） | `multica issue children VOCA-65` → stage2 total 5 closed 5 + stage1 1/1 |
| 2 | **§2.1 的三方合并作废**：验收文件升到 **v1.1.3 `36403e6`**，其基线就是 `main` 当前那份 blob，逐文件覆盖不再退回人类的 APK 路径 | `git rev-parse origin/main:docs/requirements/VOCA-65-acceptance.md` = `76d178c:…` = **`99619fb`**（同一个 blob）；v1.1.3 §9 A1 自述「三方合并要求随之解除」（N7 ⑦） |
| 3 | **VOCA-68 取件 ref 换成远程可达的 `9801d7f`**（`origin/agent/ux/voca-68-spec`），不再是本地未推的 `agent/ux/voca-68@1d567d5` | `git ls-remote` → `9801d7f705cb10b0065d86883b2a91ecfd323dd5 refs/heads/agent/ux/voca-68-spec`；780 行 |
| 4 | **VOCA-69 取件 ref 换成 `02b7cee`**（`origin/agent/ui/voca-69-docs`，质检第四轮 PASS 的那份），任务分支 `agent/ui/voca-69` 仍停在 `28f61d8` 且**不该推**（见 R25） | `git ls-remote` → `02b7cee…  refs/heads/agent/ui/voca-69-docs`；`git diff --name-only 28f61d8..02b7cee` 只有那一个 md；846 行 |
| 5 | **新增 VOCA-414（验收文件 v1.1.3）** 一条取件，其分支**只在本地**（`agent/ba/voca-414`），origin 无 ref | `git branch --contains 36403e6` → 仅 `agent/ba/voca-414`；`git ls-remote --heads origin \| grep voca-414` → 空 |
| 6 | **第二段（代码）head 换代**：PR #4 由 `7ed1230` → **`8ab0a88`**，仍 `MERGEABLE` / `CLEAN` | `gh pr view 4 --json headRefOid,mergeable,mergeStateStatus` |

## 1. 结论一览

| Issue | 交付物 | 验收 | 是否已在 `main` | 取件 ref | 依赖决策 F |
|---|---|---|---|---|---|
| VOCA-66 | `docs/requirements/VOCA-65-acceptance.md` v1.0 | **通过** `done` | **已合入** `56ac41b`（人类 11-10 23:09 CST） | 无需再合 | 否 |
| VOCA-67 | `docs/adr/VOCA-65-phrase-learning.md` | **通过** `done` | **已合入** `70a0ded`（同上） | 无需再合 | 否 |
| VOCA-122 + VOCA-414 | 同 66 的文件 → **v1.1.3**（13 项回写 + AC-3.7/3.12 新口径 + §6.3 五项 + D-6 改写） | **通过** `done` | 未合 | **`36403e6`（本地）** — 覆盖式取件，v2 的三方合并已作废 | 否 |
| VOCA-68 | `docs/ux/VOCA-65-interaction-spec.md` v1.1.1（780 行） | **通过** `done`（质检·UX 11-16 PASS） | 未合 | **`9801d7f`**（origin 可达） | 否 |
| VOCA-69 | `docs/ui/VOCA-65-key-visual-spec.md`（846 行） | **通过** `done`（质检·UI 11-17 04:14Z PASS） | 未合 | **`02b7cee`**（origin 可达） | 否 |

- **六条规格子单的验收全部与决策 F 无关**；F 只卡条目 4 的**实现开工**，不卡任何规格结论。
- 文档段与代码段**互相独立**：文档段三条取件现在就能走；代码段（v4：**#41 + #40**，PR #4 已不存在，见 §6）两条均已质检 `PASS-WITH-CAVEAT`、均可合，前置只剩 rebase 与人类一次 go。
- **v4 复测（11-25 10:4x UTC，本轮实测）**：`origin/main` = **`a3336e8`**；`git cat-file -e origin/main:docs/ux/VOCA-65-interaction-spec.md` 与 `…/docs/ui/VOCA-65-key-visual-spec.md` **均 MISSING**（两份规格仍未入库）；`origin/main:docs/requirements/VOCA-65-acceptance.md` = blob `99619fb` / 532 行，v1.1.3 `36403e6` = blob `85fa819b` / 969 行；`gh api …/pulls/{39,40,41}` → 三条全 `OPEN`、`base` 全 `bb1bf2b`（落后 main 4 个提交）；`adb devices -l` 仅 `emulator-5554`。三条取件 SHA（`36403e6` / `9801d7f` / `02b7cee`）在本机**仍可解析**，行数 969 / 780 / 846 与 v3 记录一致。

## 2. 取件命令（在 `/Users/cookie/workspace/ispeech` 执行）

⚠️ **不要 `git merge` 这些分支**。整分支合并会把夹带的非交付文件一起进 `main`（实测见 §3）。只取指定的 3 个 doc 路径。

```bash
cd /Users/cookie/workspace/ispeech
git fetch origin --prune
git checkout main && git pull --ff-only          # 应为 fa57a07

git checkout 36403e6 -- docs/requirements/VOCA-65-acceptance.md   # 本地 SHA，未推 origin（见 §7 前提 1）
git checkout 9801d7f -- docs/ux/VOCA-65-interaction-spec.md       # origin/agent/ux/voca-68-spec
git checkout 02b7cee -- docs/ui/VOCA-65-key-visual-spec.md        # origin/agent/ui/voca-69-docs

git status --short        # 必须只出现这 3 个 docs/ 路径，否则停（§3）
git diff --stat --cached  # 预期：acceptance +478/−42、ux 新增 780 行、ui 新增 846 行
git commit -m "docs(voca-65): 合入规格链路（验收 v1.1.3 + 交互规格 v1.1.1 + 视觉规格）"
python3 tools/verify/check_crosscut.py    # 纯文档改动，预期仍 161/0/0
```

行数自检（取件后 `wc -l`）：`969 / 780 / 846`。三条路径互不重叠，`36403e6` 的那份基线 = `main` 现 blob ⇒ 覆盖不会丢人类改动。

## 3. 夹带物（这些分支都有，**不得进 `main`**）

| ref | 夹带内容 | 后果 |
|---|---|---|
| `agent/ux/voca-68`（本地 `1d567d5`） | `.claude/worktrees/voca-74` gitlink（`.gitignore:37` 已忽略却仍被 baseline 提交） | 进 `main` 后是无 `.gitmodules` 的坏条目 |
| `agent/ba/voca-122` / `agent/ba/voca-414` | 同上 gitlink；**`agent/ba/voca-414` 另在 baseline 提交 `be4657e` 里带 139 MB 的 `dist/ispeech-release-1.5-20261115-1004.apk`** | 该分支**不可推**（一推净传 139 171 786 B） |
| `agent/ui/voca-69`（任务分支，`28f61d8`） | gitlink + `IDENTITY.md` / `SOUL.md` / `USER.md` | agent 人格文件混进应用仓库 |
| 32 条 `agent/agent/*` 本地分支（共 42 条，含本单 `agent/agent/voca-65`）；本机 77 条本地分支里 45 条携带 | 同一 139 MB APK（baseline 快照） | 见 R25：远程 46 个 ref 目前 0 命中，推任何一条都是净上传 |

`9801d7f` 与 `02b7cee` 已核对**不含**该 blob：`git rev-list --objects 9801d7f \| grep -c d0a15bc6` → **0**；`02b7cee` → **0**。

## 4. 复现方式（11-17 本轮实际跑的）

```bash
git rev-parse --short origin/main                                   # fa57a07（未变）
git show origin/main:app/build.gradle.kts | grep versionName         # "1.5" → dist/ 无 v1.6 产物，条目 3 未入库
git rev-parse origin/main:docs/requirements/VOCA-65-acceptance.md \
            76d178c:docs/requirements/VOCA-65-acceptance.md          # 均 99619fb ⇒ 三方合并作废
git show 36403e6:docs/requirements/VOCA-65-acceptance.md | wc -l     # 969（v1.1.3）
git show 36403e6:docs/requirements/VOCA-65-acceptance.md | grep -c 'Q6\|D-6'   # 28（414 的两项回写在文内）
git show 9801d7f:docs/ux/VOCA-65-interaction-spec.md | wc -l         # 780
git show 02b7cee:docs/ui/VOCA-65-key-visual-spec.md | wc -l          # 846
git ls-remote --heads origin | grep -E 'voca-(68-spec|69-docs|124)'   # 三条远程 ref 在位
git branch --contains 36403e6                                        # 仅 agent/ba/voca-414（本地）
git rev-list --objects --all | grep -c d0a15bc6                      # 1（对象存在于本机）
git rev-list --objects --remotes | grep -c d0a15bc6                  # 0（远程 46 个 ref 全干净）
gh pr view 4 --repo forcoder/ispeech --json state,mergeable,mergeStateStatus,headRefOid
# → OPEN / MERGEABLE / CLEAN / 8ab0a88210546285dacf2e30cfaf0c33f0256a41
```

## 5. 回滚

- 三条都是纯文档、单提交：`git revert <merge-window-commit>` 整批退回，**不影响任何代码**（条目 3 的代码在 PR #4，尚未合）。
- 只想退一条：`git checkout <上一提交> -- docs/ux/VOCA-65-interaction-spec.md`（或对应路径）后单独提交。
- 验收文件退回 v1.0：`git checkout 56ac41b -- docs/requirements/VOCA-65-acceptance.md`。
- 交互规格 / 视觉规格在 `main` 上原本不存在 → 退回即 `git rm docs/ux/VOCA-65-interaction-spec.md docs/ui/VOCA-65-key-visual-spec.md`。

## 6. 第二段：代码 —— **v4 已重写，PR #4 不存在了，看这里**

| 序 | 取件 | head | 文件数 | 前置于 | 状态 |
|---|---|---|---|---|---|
| 1 | **PR #41**（条目 1 本体 VOCA-631） | **`5f9d547`** | 19 | 无 | **`OPEN` / `MERGEABLE` / 已 rebase 到 `fd1d686`**（VOCA-842 执行，`merge-base` = `fd1d686`）；文档节号冲突已解：main §12.7 保留、条目 1 三节顺延 §12.8–§12.10，正文俱全；patch-id 与旧 head 的差异**仅来自该文档重编号**（v5 追加 `108+` 行就是这三节） |
| 2 | **PR #49**（条目 2 本体 VOCA-654） | **`0aed88b`** | 9 | 无 | **`OPEN` / `MERGEABLE` / 已 rebase 到 `fd1d686`**（VOCA-842 执行）；**patch-id 与旧 head `0a4615f` 完全相同**（`14e7bd6ea0bb`）⇒ rebase 零内容变化、只换基 |
| 3 | **PR #40**（条目 5a VOCA-628） | **`230de6f`** | 19 | 无 | **`OPEN` / `MERGEABLE` / 已 rebase 到 `fd1d686`**（VOCA-842 执行）；**patch-id 与旧 head `383d702` 完全相同**（`c89859fd8de1`）⇒ rebase 零内容变化、只换基 |
| 4 | **PR #67**（VOCA-883 真机修复主体） | **`01ae38c`** | 3 | 无 | **`OPEN` / `MERGEABLE` / base `main@fd1d686` / `mergedAt=null`**（v5.5 补登）：`IspeechImeService.kt` +23/−5（自因选择改内容比对）、`PhraseLearningTracker.kt` +26、`SelectionSelfCausedTest.kt` +131 |
| 5 | **PR #68**（VOCA-884 归因日志） | **`fe6a1d3`** | 1 | 无 | **`OPEN` / `MERGEABLE` / base `main@fd1d686`**（v5.5 补登）：`IspeechImeService.kt` +29/−7，纯日志透传 `candidate_kind` / `len`，不改 `sourceOf`、不碰 tracker 判据与 AC |
| 6 | **PR #70**（VOCA-885 AC-3.8 写库门 v3） | **`8970988`** | 95 | 无 | **`OPEN` / `MERGEABLE` / base `main@fd1d686`**（v5.5 补登）：+1443/−25，含 `PhraseLearnGate.kt`/`PersistedLearning.kt`/`PersistedPreferenceReader.kt` 与 `qa-evidence/`。**自带 883（`fe98748`，`cursorFollowsLastCommit`=2，与 `#67` 相等），但不含 `#68` 的 `candidate_kind`/`len` 日志（计数 0 vs 2）⇒ 必须与 5 分开合，884 段不得靠它替代（R39，v5.6 订正）** |
| — | ~~PR #69（`fix/voca-885-learning-gate` `40127ee`）~~ | `40127ee` | 48 | — | **跳过**：`#70` 是它的严格前身延伸（`compare 40127ee...8970988` = **ahead 4 / behind 0**）⇒ 合 `#70` 即覆盖 |
| — | ~~PR #39（D-2 VOCA-627）~~ | `1870849` | 7 | — | **合并时跳过**：#41 已完整包含它的 5 个产品文件（`git diff --stat 1870849 7fb70fd` 全净增） |

**顺序**：#41 → #49 → #40 → **#67 → #68 → #70**，理由 = #41 改 `IspeechImeService.kt` +127/-18（面板搜索状态），#40 同文件 +77/-9（AI 上屏分支），两者区域不重叠（实测 `git merge-file` 三方合并 **0 冲突**）；#41 先进 main，#40 后合时按「后合入者适配先合入者」rebase 一次即可。反过来也可，代价一样。

**v5.5 新实测：六条按此序合并，`#41/#49/#40/#67` 四条 clean，`#68` 与 `#70` 各有冲突，必须人工解（R40）。** 本轮在 scratch clone（`git clone --shared`）里逐条 `git merge --no-ff` 实跑，树 `b9ca63b`：

```text
5f9d547 CLEAN  →  0aed88b CLEAN  →  230de6f CLEAN  →  01ae38c CLEAN
fe6a1d3 CONFLICT (content): IspeechImeService.kt   ← 与 #67 同一行日志
8970988 CONFLICT (content): IspeechImeService.kt   ← 2 处：import 段 + 同一行日志
```

两处冲突的**正确解法都是并集，不许二选一**（丢任一侧等于静默丢修复）：

1. **import 段**（`:55`）：`#70` 加 `phraseLearnGate` / `phraseLearnGateLog`，`#67` 侧无对应行 ⇒ 保留 `#70` 的两行。
2. **跳过日志行**（`:1324`）：`#67` 加 `source=`、`#68` 加 `candidate_kind=`/`len=`、`#70` 又把这行写成只有 `source=` 的旧形状 ⇒ 合并结果必须三者齐全：
   `"phrase_learn skipped reason=… count=… source=… candidate_kind=… len=… first=… second=…"`。

**合并树门禁（在 `b9ca63b` 上跑，非单 PR；树已推 `pyt/merge/voca-65-tree-v5.5`，可取件复算）**：`tools/verify/check_*.py` **13 只全 `failed=0`**（`check_crosscut` 194/0/0、`check_t9` 87/0/1 warn、`check_quick_trigger` 82/0/1 warn、`check_pinyin` 66/0/0 等）；`app/build.gradle.kts` 在合并树里是 **`versionCode = 11` / `versionName = "1.5"`**（`#70` 已把 vc 抬到 11 ⇒ **R38 的降级门在窗口里自动越过**，不需要再单独 sed 抬版本）。**未跑**：`./gradlew :app:testDebugUnitTest`（合并树在 scratch clone 里、无 gradle 缓存，本轮不烧时间重跑；v5.2 已在 `4fc2cad` 上跑过 275/1，窗口执行时须在新树上重跑一次）。

**六条合并集合（v5.6 定稿，同 v5.5）**：`#41 + #49 + #40 + #67 + #68 + #70`。`#69` 跳过（被 `#70` 覆盖）、`#39` 跳过（被 `#41` 覆盖）。**`#70` 不得单独充当 884/885 的合集**（R39，v5.6 订正：`#70` **含** 883 但不含 `#68` 的 884 日志，见页首 v5.6 节）。`#67` 保留为必合但幂等（883 已在 `#70` 内，保留是为了不依赖该巧合）。

**共同前置（不完成不许合）**：

1. ~~rebase 到 `main@fd1d686`~~ —— **已完成（VOCA-842，12-02 01:45Z）**：三条 PR 的 `merge-base` 实测均为 `fd1d686`；`#49`/`#40` 的 patch-id 与旧 head 逐字节相同（`14e7bd6ea0bb`/`c89859fd8de1`），`#41` 的差异只有那份文档重编号。**合并前仍须复测一次 `merge-base`，确认 main 未再前进。**
2. ~~`docs/quick-phrase-enhancement.md` 冲突~~ —— **已解（同上）**：main 的 §12.7 保留，条目 1 三节顺延为 §12.8/§12.9/§12.10，内部引用已改。复测：`git show 5f9d547:docs/quick-phrase-enhancement.md | grep '^### 12\.'` → 12.1–12.10 十节齐全、无重号；`git diff fd1d686 5f9d547 -- <该文件>` = 108 行**纯新增**、0 删除 ⇒ 未丢 VOCA-293 的 §12.7。
3. **门禁复跑**：#41 侧 `tools/verify/check_*.py` 全绿（质检 11 只已复跑 `failed=0`）、`./gradlew :app:testDebugUnitTest` 与 main 基线对比零新增失败（`AgentDispatcherTest` 在 main 上即失败，不计回归）；#40 侧 13 只 `check_*.py` `failed=0`。
   **→ v5.2（12-02）已实测完成，且是在「三条按序合并后的树」上做的**（`4fc2cad`）：13 只 `check_*.py` rc=0、`testDebugUnitTest` 275/1 对 main 基线 218/1 零新增、`compileDebugKotlin` 通过。**执行窗口前按 v5.2 的 5 行命令重跑一次即可**，不必再单 PR 各跑一遍。
4. **人类给一次 go**（合并 + 出包同一次答复）：见计划 §10 v3.14。合并本身可自主（工作区铁律 (a)~(d) 满足时），**出包与装真机仍等人类**。

**回滚**：两条都是独立 PR，`git revert <squash sha>` 各自回退；#41 回退影响条目 1（搜索框中间编辑）与 D-2 渲染面，#40 回退影响条目 5a（AI 一步填入），互不牵连。回退后 `main` 的 `docs/quick-phrase-enhancement.md` 需确认回退没带走 VOCA-293 的 §12.7。

**出包后**：VOCA-127 的真机 6 项与 VOCA-628 的 AC-5a.3 在发布后真机回归里补跑（都已按豁免口径收口，不阻塞出包）。

## 6-b. v3 留痕（**已失效，仅供追溯**）：原第二段「代码（VOCA-124 / PR #4）」

| 步骤 | 内容 | owner | 期限（CST） |
|---|---|---|---|
| 1 | PR #4 第 4 次质检（**增量复验**，只看 `7ed1230..8ab0a88` 那两份文档） | 质检专员·前端 | 11-17 内 |
| 2 | squash 合入 `main`（顺序在文档段之后：后合入者适配先合入者） | PM 执行 · **人类确认** | **11-19 窗口**（v3.3：11-18 12:00 无答复，+1 天；与 VOCA-203 对齐） |
| 3 | 重新打全量 release 包（现 `main` = `versionName 1.5`，无 v1.6 产物；VOCA-186 那批包不含条目 3，不能用） | SRE / 装机 · **人类确认** | 11-19（v3.3 +1 天） |
| 4 | VOCA-127 六项真机 AC（判据认 `8ab0a88` 的 `docs/voice-phrase-learning-verify.md`，旧 SHA `7ed1230`/`48f91ea`/`8015e80` 一律作废） | 测试 | **11-20**（v3.3 +1 天；AC-3.10 另需 VOCA-510 先入库） |

**取件只认 SHA，不认分支名**：`agent/agent/voca-124` 那条本地链永远推不上去（`9ccbba4` 带 139 MB 包被 pre-receive 拒绝），可合的只有 PR #4 的 **`8ab0a88`**。

## 7. 执行本窗口的前提（三条，缺一先补齐）

1. **验收文件 v1.1.3 目前只在本地** `agent/ba/voca-414`。本机执行窗口不受影响；若要远程留痕，需**另起一条干净 docs-only 分支**（从 `main` 切 → `git checkout 36403e6 -- docs/requirements/VOCA-65-acceptance.md` → 单提交 → 推），**不要推 `agent/ba/voca-414` 本身**（会净上传 139 MB，见 §3）。
2. **人类的 yes**（v2 两段走 + 出包）。11-18 12:00 CST 前拿不到 → 整链后移一天，我在 VOCA-65 报偏差，不压缩测试轮次。**已执行（11-18，v3.3）**：到期无答复，窗口顺延至 **11-19**，VOCA-127 due 改 **11-20**，偏差已在 VOCA-65 上报。
3. **`git status --short` 只出现 3 个 `docs/` 路径**再提交（§2 的自检）。
4. **v4 新增：两条代码 PR 先 rebase**（R32）。`gh api …/pulls/{40,41}` 现 `base=bb1bf2b`，main 已 `a3336e8`；不 rebase 直接 squash 会回退 `#36`/`#37`/`#42`/`#44` 的改动。rebase 后重跑各自门禁（§6 前置 3）再合。
5. **v4 新增：`docs/quick-phrase-enhancement.md` 冲突必须两节都留**（§6 前置 2）。丢一节的后果 = 要么 `main` 上 VOCA-293 的「同步后立刻可见」口径消失，要么本次条目 1 的双状态口径不进文档。

## 8. 合完之后的门禁（不在本窗口内）

> **11-25 10:5x UTC（PM，v4.1）—— 发布准入加一条硬条件（承接 VOCA-127 收口核验）**：本次合并后打的全量包，**不得**以「VOCA-127 已 `done`」作为条目 3 真机验收凭据。127 判的是 `PASS-WITH-CAVEAT`，真机 6 项 **0/6 未验**，模拟器层读数所在宿主 `emulator-5560` 已销毁、自报包指纹 `156ac579…018e8` 在 `dist/` 六个 apk 中 0 命中。真机准入的唯一凭据是 **VOCA-657**（`backlog`，事件唤醒 `01a21259-98aa` enabled）的 6 项 go/no-go；发布前若它仍是 `backlog`，在发布记录里明写「条目 3 真机 6 项未验，随发布后回归」，不得写成已通过。见计划 R33。

> **11-25 10:4x UTC 复测（PM，v4）**：见 §1 末条。要点 = 文档段**仍未入库**（两份规格 main 上 MISSING、验收文件仍旧版 532 行）、代码段三条 PR **全 `OPEN`** 且 base 全停在 `bb1bf2b`。⇒ 「人类一次 go」是本窗口唯一的门；设备已不是门（127/628 均按豁免收口）。

> **11-17 18:02 CST 复测（PM）**：窗口前提未变——PR #4 `OPEN`/`MERGEABLE`/`CLEAN`/`mergedAt=null`/head 仍是 **`8ab0a88`**、`git merge-base --is-ancestor 8ab0a88 origin/main` **exit=1**、`origin/main` 仍 `fa57a07`、`gh release list` 空、本机 `adb devices -l` 空。VOCA-124 第 4 次质检 04:39Z **PASS-WITH-CAVEAT** → `done`，代码段取件 ref 从「等复核」正式变成「只等人类 yes」。

> **11-18 14:4x CST 复测（PM，v3.3）**：PR #4 仍 `OPEN`/`MERGEABLE`/`8ab0a88`、`merge-base --is-ancestor` exit=1、`origin/main` 仍 `fa57a07`；PR #18 仍 `OPEN`/`78343a4`；`gh release list` 空；**`adb devices -l` 变了**：真机 `FMR0224913042917`（ALN-AL00，USB）在线、emulator-5554 消失——**serial ≠ 基线机 `23F0224224000950`**，能否作回归机待人类确认；② 合入+出包未成立，VOCA-127 仍 `blocked`（due 改 11-20）。**新增门禁**：main 既存 **P1 设置页 NPE**（`8ab0a88`/`fa57a07` 双构建复现，挡 AC-3.10 与「UI 切五笔」）已开 **VOCA-510** 派前端（due 11-19）——按「P0/P1 未清零不交付」，是否列本窗口准入条件由洞察BA/人类裁定；测试模拟器层 5/6 不替代真机验收。

0. **随文档段那一次提交顺手带走的一行**（VOCA-122 质检·BA 的 caveat，计划 R29）：验收文件 **AC-3.7 的 Given 补上「且测试机启用的五笔码词库无 `code` 以 `klqt` 开头的单字条目」**——现值只挡了快捷短语 / 快速应用，分类 / 细胞词库经 `CellDictEngine` 的 `startsWith` 能在满码补出单字压过「喂猫」，11-19 真机会因此出**假 fail**（测试侧已在 `439790b` 用例集 §4 通用前置 2 自挡，所以这行不卡窗口，只是别再让它漂着）。归属洞察BA，改完 `check_crosscut.py` 预期仍 161/0/0。
1. 合入后跑 `python3 tools/verify/check_crosscut.py`（文档改动预期不影响，红则说明取件取多了）。
2. **条目 4 实现**：卡决策 F，**F 已在 11-18 重述成可回答的形状**（旧表述挂着没人回有两个原因：①作废后剩下的两档没算代价；**二是它只盯着工具栏，漏了同一句里的 ✕**）：
   - **要它决定什么**：AC-4.6 末句「独立控件（工具栏键、搜索框 ✕、面板按钮）可点 ≥40×40」现状有**两项**必然不达标——`origin/main`（`fa57a07`）`SoftKeyboardView.kt:962` `TOOLBAR_HEIGHT_DP = 34`（PR #18 head `78343a4` 的 `:963` 仍是 34，**PR #18 从不碰工具栏**）、`QuickPhrasePanel.kt:646-647` `searchClear` `minimumWidth=dp(30)`/`minimumHeight=dp(28)`；第三项 ◀▶ 属条目 1，main 上还不存在。旧①「纳入 VOCA-46」作废（VOCA-46 11-16 19:30Z 判 `done`，范围三项不含工具栏）。
   - **② 整句移出本批（PM 推荐）**：BA 改验收文件 v1.1.3 → v1.1.4 的 **4 处**（`:359` §4.2 注、`:390` AC-4.6 行末句、`:418` R4「独立控件」行、`:836` §13.4 仍待定第 2 条），**字母键的 ≥38 / ≥40 判定一字不动**；本批零代码增量 → **不多一轮全量打包 + 真机回归**；代价是工具栏与 ✕ 的可点面积本包不解决，40×40 的值仍在 VOCA-69 §5.3 与令牌 `control.toolbar.height=40`，以后开单零返工。
   - **③ 新建一条「独立控件 ≥40×40」issue**：BA 补 AC + 前端改两处（`TOOLBAR_HEIGHT_DP` 34→40 = **键盘总高 +6 dp**，吃掉 AC-4.7 ≤8 dp 预算的 6/8，R4-35 后不得再加高；`searchClear` 30/28→40/40 不改总高）。硬前置：**PR #18 先进 main**（同改 `SoftKeyboardView.kt`，R4-26 明令不得单独改工具栏高）→ 按已提请的执行序 PR #18 = W5 / **11-21**，③ 的日期在 11-21 之后并**再加一轮全量回归**，而真机 `23F0224224000950` 11-18 02:0x CST 实测仍不在线（`adb devices -l` 只有 `emulator-5554`）。
   - **回答格式与逾期默认**：一句「F=②」或「F=③」；11-18 12:00 CST 未回 → 条目 4 继续不排期，我不代人类改 AC，**本窗口的文档段/代码段不等 F**。
   - **更正**：v3.1 写的「F 落定后 1 个工作日内开派」不完整——条目 4 另有隐藏前置 **R28**（VOCA-69 整张比例表按 46 dp 键高给值，46 dp 只在未合的 PR #18 里，main 现值 `KeyboardSettings.kt:18 = 52`）。F 与 PR #18 入库都到位后，我在 1 个工作日内开派。
3. **条目 1/2 实现**：仍未开 issue（有意不派）。条目 1 首项是 D-2——`main` 上 `searchText` 已退化为 `TextView`、无 caret 渲染面，走恢复 `EditText` 路线需先过架构师；条目 2 规格已定但排在条目 1 之后（同改 `IspeechImeService.kt` / 面板）。
4. **5b（通知触发 AI 悬浮）**：需求 4 项 + 隐私结论仍未补齐，只登记不排期——追踪项由父单 VOCA-65 持有。
