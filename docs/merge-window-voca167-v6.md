# VOCA-167 合并窗口清单 v6（2026-12-11 现场复核，并集已建并跑绿）

本版**不是**又一版「等窗口」的纸面清单：它把 5 个在跑的 PR 在**今天的 main** 上真正求了一次并集，
跑完判定与全部既有门禁，结果全绿，并把过程固化成可复现脚本
`tools/verify/check_merge_window_voca167.py`。v5 的「无 qiaozhou 批准 ⇒ 不合并」在本版被替换为
**按 11-26 工作区发布门禁执行**：合 `develop` 不需要人类另开窗口，等人类授权的只有 `develop → master`。

## 一、本版推翻的三条旧结论（都是「main 已前进」造成的过期）

| v5 的说法 | 现况（2026-12-11 现场实测） |
|---|---|
| 8 个 PR 待合、main 停在 `0168e59` | main 已到 `fd1d686`；**#22 / #30 已合**、#16 已关闭，在跑的只剩 **5 个** |
| #16 待合、`CONFLICTING` | #16 于 2026-11-24T10:18Z **CLOSED**，VOCA-310 由后续 PR 承接，不参与本窗口 |
| `--tree 9d04388` 是「36/0 的预演树」 | 该树是 11-19 的手工 merge-tree 快照，**已不可复现**；本轮用真实并集 `129c40c` 复得 **36 passed / 0 failed** |

## 二、真正在跑的 5 个 PR（现场取 head）

| 次序 | PR | 源分支 | head | 并集结果 |
|---|---|---|---|---|
| 1 | #20 | `docs/voca-399-ac1-alignment` | `2fde23c` | 干净并入 |
| 2 | #21 | `docs/voca-398-ime-list-visibility-adr` | `75b0b57` | 干净并入 |
| 3 | #35 | `docs/voca-167-acceptance-restore` | `b9f66b6` | 干净并入 |
| 4 | #23 | `fix/voca-401-ime-list-visibility` | `a89c34d` | 干净并入（manifest 与 #16 的旧冲突随 #16 关闭而消失） |
| 5 | #29 | `agent/agent/voca-402-verified` | `95f14a7` | **2 处冲突，按并集解，零丢弃** |

- 并集分支：`agent/integration/voca-167-union`，HEAD `129c40c`（基于 `fd1d686`，含全部 5 个 head）。
- 2 处冲突都是「两侧在同一锚点各加一段」：`.gitignore`（dist 临时包/日志 vs `__pycache__`）、
  `tools/verify/README.md`（`check_crosscut` 一节 vs `check_voca167` 一节）。**两侧内容全留**，
  没有删掉任何一方的断言说明或忽略规则 —— 这正是「后合入者适配先合入者、不得简单丢弃」。

## 三、并集上的实际读数（本轮现跑，非转述）

```
$ python3 tools/verify/check_merge_window_voca167.py     # exit=0
SUMMARY: passed=20 failed=0 warned=2
  check_voca167 --tree HEAD → rc=0  passed=36 failed=0 warned=2 skipped=9
  check_static        rc=0  6/0      check_input_logic    rc=0  40/0
  check_crosscut      rc=0  192/0    check_t9             rc=0  87/0/w1
  check_phrase_csv    rc=0  49/0     check_quick_trigger  rc=0  82/0/w1
  check_dist_manifest rc=0  7/0
```

- `AC2-1` 命中：并集 manifest 的 `<queries>` 同时声明 `RecognitionService` 与 `InputMethod`（缺陷 D 根因门禁）。
- **9 条 SKIP 是运行时判定（AC2-D / AC3-1 / AC4-1 / AC5-* / AC6-*）**：本机无 `adb`
  （`ANDROID_HOME` 空、`adb` 不在 PATH），按脚本设计一律 `SKIP`，**不计入通过**。
  这三条 AC 的真机证据仍未取得，不得因为 36/0 就写成「验收通过」。
- 2 条 WARN 是 AC1-5 的非工具栏摘录（`docs/stats-and-hanconversion.md:361`、`docs/t9-and-symbols.md:61`），
  按锚点判为数字页/符号页用例，需人工核对，不计红也不计绿。

## 四、缺什么才能置 done

1. **MR 合入 `develop`**：本仓库**没有 `develop` 分支**（`git ls-remote --heads` 只有 `main` 与两条 `release/*`）。
   按项目规则「若仓库确认只有 main 而无 develop，沿用既有门禁：分支 + MR，合并动作只由人类授权执行」，
   并集分支已推 origin，等人类在 MR 上放行。
2. **真机三项运行时判定**：需一台可独占的取证设备跑 AC2-D / AC3-1 / AC4-1。本机当前无 adb，
   设备台账里的 `FMR0224913042917` 未接回；`MRR-W29` 已在 MStudio 侧 USB 枚举但未开 USB 调试。
3. **出包与回归**：并集合入后从 main 重打 release（抬 6/1.6）→ 装真机 → 全量回归。

## 五、回滚

- 并集分支：`git push origin --delete agent/integration/voca-167-union`，main 未受影响（本分支只读 main）。
- 合入后回滚：逐个 `git revert <squash commit>`；5 件相互独立可单件回退
  （#20/#21/#35 纯文档，#23 manifest+面板，#29 只加一个脚本 + `.gitignore` + README 一节，回退无运行时影响）。
- 安装包回滚：重装上一版 release（`dist/` 留有历史包与 `SHA256SUMS`）。

## 六、复现方式

```bash
python3 tools/verify/check_merge_window_voca167.py --dry-run   # 只看 5 个 head 现值
python3 tools/verify/check_merge_window_voca167.py             # 建并集 + 跑全门禁（约 1 分钟）
python3 tools/verify/check_merge_window_voca167.py --keep      # 保留并集目录供人工看树
python3 tools/verify/check_merge_window_voca167.py --self-test # 只验判定逻辑
```

脚本在 `tempfile.mkdtemp()` 里从 origin 现取，**不碰运行仓库的 `.git`、不改任何分支**；
出现未登记冲突文件、diff3 形态或嵌套标记时一律判 FAIL 交人工，不做「猜一个」的自动解。