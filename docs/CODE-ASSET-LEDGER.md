# 代码资产台账（Code Asset Ledger）

> 维护人：重构清理大师（Multica agent `a0946453-a67c-483e-8d79-45b56b0dd09d`）
> 用途：给代码库熵减提供可控抓手。每次巡检和每次清理都必须更新本表。
> 更新节奏：随巡检 / 清理 MR 同步更新；不另建第二份台账。
> 本版基准：`main` @ `fd1d686`（2026-11-26，merge `#47` 之后）。上一版基准为 `d9690f9`（2026-11-24），再上一版为 `76dd9f5`（merge `#37`）、`0168e59`（2026-11-19）。

## 状态与证据等级约定

| 状态 | 含义 |
|---|---|
| `active` | 正常维护：在生产调用链上，**或已由人类/文档/测试声明“在用”** |
| `疑似腐化` | 静态检索无调用、缺运行时观测证据，**只报告、不删除**；含「未完成原型」（有测试/配置声明但实现未完成），此类保留意图线索、不得删 |
| `待回收` | 四级证据齐全（静态+产物+调用链+近30天运行时），可提交删除 |
| `已回收` | 已删除并合入 main |

证据等级：`确认`=四级齐全；`疑似`=缺运行时观测；`待证`=只有静态检索。
「最后被调用」取「近 30 天运行时观测」结果；拿不到运行时观测的一律写 `不可得`，不得推断。
「最后被修改」取 `git log -1 --date=short -- <target>` 的文件粒度提交日期与短哈希。

**硬规则一（2026-11-17 人类裁定，长期有效）**：凡文档 / 文案 / 资源 / 测试声称「在用」的能力，**静态零引用不得作为删除依据**。清理必须先证「该项无任何在用声明 + 无装配入口」，再走四证据流程。

**硬规则二（2026-11-17 质检裁定）**：「边标疑似边删」**禁止**，无例外可由清理方或质检方自行授予。本仓无埋点 / 监控 / CI，「近 30 天运行时观测」对任何项都结构性不可得（见「已知缺陷」），故本仓合规结论恒为**可回收 = 0**；若人类 owner 决定放行某项，必须落成「三级证据 + 具名批准人 + 日期 + 关联 issue + 独立可 revert 的 commit」写入台账。

## 模块清单

行数为 `git show main:<path> | awk 'END{print NR}'`（无尾换行的文件 awk 计 `wc -l + 1`，本表统一用 awk 口径）。

| 模块 | Owner | 对外入口 | 上下游依赖 | 最后被修改 | 最后被调用 | 状态 | 关联 issue |
|---|---|---|---|---|---|---|---|
| `input/IspeechImeService`（2489 行 IME 主服务） | 后端/输入法 | `AndroidManifest` IME 组件 `com.ispeech.ime/com.ispeech.input.IspeechImeService` | engine / data / settings 全链路 | 2026-11-26 fd1d686 | 不可得 | active | VOCA-127 / VOCA-651 |
| `input/SoftKeyboardView`（1090 行，结构腐化：超长文件） | 前端 | 由 `IspeechImeService` 持有（字段 `:224` + `findViewById :360`），另有 CandidateView/KeyDef/KeyboardLayouts/T9Layouts/MainActivity 引用，`ime_input_view.xml:72` 实例化 | keyboard 布局 / KeyDef | 2026-11-24 d33d025 | 不可得 | active（结构腐化待抽取，非无调用） | 本轮巡检 #P2 |
| `input/FunAsrSpeechEngine`（359 行）+ `data/FunAsrModelStore`（141 行） | 后端 | **在用（默认引擎）**：`AsrEngine.FUNASR` 枚举 + `IspeechImeService.kt:303/338/590/612/1751/1868` 装配 + `AsrSettingsScreen` 选项 + `AsrSettings.parse:42` 默认回落 FUNASR | sherpa-onnx / commons-compress / `AsrModelInstall`（387 行）/ `AsrModelDownload`（365 行） | 2026-11-09 904a98d / 2026-11-24 bb1bf2b | 不可得 | **active（在用）** | VOCA-127 / VOCA-33/34 / VOCA-496 |
| `data/AsrModelDownload`（365 行）+ `AsrDownloadPolicy` | 后端 | **在用（两条 ASR 链路共用的唯一实现）**：`FunAsrModelStore.kt:140` 与 `VoskModelStore.kt:107` 均调 `AsrModelDownloader.download(...)`；`.part` 续传 + `Range` + 长度/SHA-256 双校验 | okhttp / `FunAsrModelStore` / `VoskModelStore` | 2026-11-24 bb1bf2b | 不可得 | active | VOCA-474 / VOCA-34 |
| `input/VoskSpeechEngine`（223 行）+ `data/VoskModelStore`（171 行） | 后端 | `IspeechImeService` 按 `AsrEngine.VOSK` 分支接线 | vosk.android / AsrSettings / `AsrModelDownload` | 2026-11-14 07214d6 / 2026-11-24 bb1bf2b | 不可得 | active | VOCA-voice-offline-1114 / VOCA-474 |
| `agent/AgentDispatcher`（101 行） | 后端 | 生产零引用；`AgentDispatcherTest` 24 条断言中 **16 条失败**（实测），`selectAgent` 的 `claude-code-guide`/`statusline-setup` 两分支从未实现，且关键词优先级让 `plan`/`explore`/`general-purpose` 三类也大面积误判 → **未完成原型** | `.agents/agents.yaml`（未接入） | 2026-11-09 904a98d | 不可得 | **疑似腐化（未完成原型，不删）** | 测试基建单独立 issue |
| `engine/`（Pinyin/Wubi/CellDict/QuickPhrase/QuickTrigger/Lookup/UserDict，18 文件 2164 行） | 后端 | 由 `CompositeEngine` 聚合，`IspeechImeService` 调用 | data 词典 Store（`CellDictEntry`/`UserDictMode`/`UserDictStore`/`CellDictStore`/`unescapeLineText`/`codePointLength`，构成 data↔engine 包级双向依赖） | 2026-11-26 fd1d686 | 不可得 | active（存在包级双向依赖，见 #P1-4） | VOCA-127 / VOCA-203 / VOCA-651 |
| `data/`（词典/同步/统计/剪贴板/AI/认证/ASR 安装/远端规则，31 个 kt＝顶层 26 + `remote/` 5，另 `cell_dicts/` 2 个 txt） | 后端 | `AppContainer` 统一装配 | remote API / datastore / engine（双向） | 2026-11-24 d9690f9 | 不可得 | active | VOCA-127 / VOCA-474 / VOCA-293 |
| `data/remote/`（Auth/Chat/Ai/Sync ApiService + Dtos，5 文件 286 行） | 后端 | `CsBabyClient` / `DirectLlmClient` | retrofit / gson | 2026-11-09 904a98d | 不可得 | active | — |
| `settings/`（Compose 设置页 + ViewModel，10 文件 3123 行） | 前端 | `IspeechNavGraph` 路由表 | SettingsStore / data | 2026-11-24 d9690f9 | 不可得 | active | VOCA-207 / VOCA-127 / VOCA-293 |
| `settings/store/SettingsStore`（283 行） | 前端/后端契约 | 各 ViewModel + `IspeechImeService`（10 个 kt 引用） | datastore | 2026-11-19 6ef10c2 | 不可得 | active | — |
| `ui/theme/`（Color/Theme/Type） | UI | `IspeechTheme` | material3 | 2026-10-17 72bb547 | 不可得 | active | — |
| `di/AppContainer`（334 行） | 后端 | `IspeechApp` 全局装配 | 全 data 层（data→di 反向引用仅 `HanConversion.kt:101` 取 applicationContext，见 #P1-4） | 2026-11-14 3edfc83 | 不可得 | active | VOCA-voice-offline-1114 |
| `tools/`（dev/deploy/gen/import/pinyin/quick/verify 脚本，23 个） | SRE/测试 | 独立脚本，不进入 APK | — | 2026-11-26 fd1d686 | 不可得 | active | VOCA-400 / VOCA-127 / VOCA-293 |
| `input/AiReplyPanel`（301 行）+ `input/VoicePanelView`（210 行） | 前端 | **装配口径缺口**：仅 `ime_input_view.xml:53/66` 实例化，`IspeechImeService` 无 `findViewById(R.id.ai_reply_panel/voice_panel)`——`07214d6`（VOCA-voice-offline-1114）删除了两处 `findViewById`，面板改由候选条渲染；`docs/voice-input.md:30/60/78` 仍声明「语音面板：实时文字 + 音量波形」。**不得列为可删候选**，按硬规则交架构师核查 | `res/values/strings.xml` 的 `voice_panel_*` 文案 / 候选条渲染链路 | 2026-11-09 904a98d | 不可得 | **装配口径缺口（需架构师核查，非死代码）** | 本轮 #P1-1 |
| `res/drawable/` 零 `R.drawable` 引用资产 6 个（`ic_candidates_switch` `ic_keyboard_layout` `ic_lang_switch` `ic_voice` `ic_page_next` `ic_page_prev`，共 227 行） | UI | 无代码引用；`ic_lang_switch`/`ic_voice`/`ic_page_next` 仍被 `docs/icon-replication.md:34`、`docs/voice-input.md:21/58/64`、`docs/v1.5-verify-log.md:126` 声明「已复刻」；`ic_candidates_switch`/`ic_keyboard_layout` 仅 `docs/icon-replication.md:19` 提到搜狗原资产名 | — | 2026-11-09 904a98d | 不可得 | **待证（文档声明在用，不得删）** | 本轮 #P2-1 |
| `res/values-en/strings.xml`（214 键，缺 7 条） | UI | 英文 locale 文案表 | — | 2026-11-26 fd1d686 | 不可得 | active（i18n 缺口 7 条，见 #P2-2） | 本轮巡检 #P2-2 |

## 重点条目

### FunASR 离线语音引擎（active，在用）

- 文件：`input/FunAsrSpeechEngine.kt`（359 行）、`data/FunAsrModelStore.kt`（141 行）、配套 `data/AsrModelInstall.kt`（387 行）与 `data/AsrModelDownload.kt`（365 行）。
- **人类 2026-11-17 裁定：FunASR 是本项目当前在用的语音识别方案**；主干已于 2026-11-19 把 `AsrEngine.FUNASR` 落地为**默认引擎**（`AsrSettings.parse:42` 未存过时回落 FUNASR），装配入口在 `IspeechImeService`。
- `FunAsrModelStore` 由 439 行降到 141 行是 `bb1bf2b`（VOCA-474）把下载逻辑抽到 `AsrModelDownload` 的结果——**是抽取，不是废弃**；下载能力仍在，且被 FunASR 与 Vosk 两条链路共用。
- 6 项保护（不得删除、不得降级依赖）：`FunAsrSpeechEngine.kt`、`FunAsrModelStore.kt`、`FunAsrModelStoreTest.kt`、`strings.xml` 的 `asr_engine_funasr*` 文案（2 处）、`docs/voice-input.md`、`docs/model-host-runbook.md` / `docs/asr-model-source-migration-log.md`。以上 7 个路径本版已逐项 `git cat-file -e` 复核全部存在。

### AgentDispatcher（疑似腐化：未完成原型）

- 生产零引用。全仓 `grep -rIn AgentDispatcher` 命中 4 个文件：自身、自身测试、本台账，以及 `openspec/changes/fix-voice-mic-permission/tasks.md:67`（历史变更记录，非生产代码）。因此准确口径是：**生产代码零引用；其余引用为自身测试、本台账与一条历史 openspec 记录**。
- `selectAgent` 实际返回 `ime-expert / plan / explore / testing-expert / localization-expert / general-purpose`，无 `claude-code-guide` / `statusline-setup`。
- **实测口径（2026-11-23 按源码逐字复刻 24 条断言）**：**16 条失败**，不止两条分支缺失——关键词优先级 + 判据过宽导致大面积误判。失败样例：
  - `review design` 期望 `plan`，实得 `ime-expert`——IME 组判据 `contains("view")` 命中了 `review` 的子串，IME 组先判即返回
  - `分析内存泄漏` 期望 `general-purpose`，实得 `explore`（`分析` 命中 explore 组，explore 先于默认分支）
  - `execute performance test` 期望 `general-purpose`，实得 `testing-expert`
  - `claude 命令帮助` / `状态行配置` 期望 `claude-code-guide` / `statusline-setup`，实得 `general-purpose`（两分支从未实现）
- 受影响类别：`plan` / `explore` / `general-purpose` 三类均有断言失败。属未完成原型，**保留意图线索、不得删**。

### AgentDispatcher 文档下线的理由

`.agents/README.md` 与 `README.md.agent-docs` 中的 `AgentDispatcher.dispatch(...)` 调用指引已删除，而代码保留。理由是两者描述的不是同一件事：

- **代码保留**：`AgentDispatcher` 是未完成原型，保留其意图线索（含 16 条失败断言所记录的原始设计预期），供日后考古或补实现。
- **文档下线**：原指引教读者「在代码中调用 `dispatch()`」——但该方法在生产中零调用方、内部仅 `Log` 打日志（`[模拟]` 模式），照做不会产生任何实际调度行为，属误导性说明。删指引不影响原型保留。
- 二者口径：**代码按原型保留，文档不再对外宣传未接线的 stub**。

## 本轮巡检发现清单（2026-12-07，基准 `fd1d686`）

> 编号与 `docs/CODE-ASSET-LEDGER.md` 模块表「关联 issue」列对应；详细命令原文与判定见 VOCA-942 评论。
> **本轮可回收 = 0**：运行时观测通道结构性缺失（下方「已知缺陷」），任何项都凑不齐四级证据，按硬规则二不得删。

| 编号 | 位置 | 类型 | 证据等级 | 量 | 处置 |
|---|---|---|---|---|---|
| #P1-1 | `input/AiReplyPanel.kt`(301) + `input/VoicePanelView.kt`(210) | 装配口径缺口 | 确认（静态+调用链+历史） | 511 行 | 交架构师核查，**不删**；`07214d6` 删了 `findViewById(R.id.ai_reply_panel/voice_panel)`，文档仍声明语音面板在用 |
| #P1-2 | `input/InputMethodPanel.kt:295` `private fun solidFill` | 死代码 | 疑似（缺运行时） | 4 行 | 报架构师/属主确认后单独立删单 |
| #P1-3 | `data/SyncRepository.kt:283-295` `internal suspend fun loadConflicts` | 死代码 | 疑似（缺运行时） | 13 行 | 同上；底层 `LocalRuleSyncPlan.conflictsFromFiles` 有测试覆盖，只可能是调用方缺失 |
| #P1-4 | `data/` ↔ `engine/`、`data/` ↔ `di/` | 腐化结构（包级双向依赖） | 确认（静态 import 双向命中） | 2 对 | 报架构师；`HanConversion.kt:101` 是 data→di 唯一反向引用 |
| #P1-5 | `dist/`（8 个 APK 入库，132 MB） | 未使用资产（仓库体积） | 待证 | 132 MB | 需人裁决：`tools/verify/check_dist_manifest.py` 依赖入库 APK 做校验 |
| #P2-1 | `res/drawable/` 6 个零 `R.drawable` 引用 | 未使用资产 | 待证（文档声明在用） | 227 行 | **不删**；`ic_lang_switch`/`ic_voice`/`ic_page_next` 被 3 份文档声明已复刻 |
| #P2-2 | `res/values-en/strings.xml` 缺 7 条 | 兼容债（i18n 缺口） | 确认（键集差集） | 7 条 | 报 UX/前端补文案，非清理 |
| #P2-3 | 8 个文件 >450 行 / 14 个函数 >80 行 | 腐化结构 | 确认（脚本扫描） | — | 超长函数集中在 Compose Screen（`DictionaryScreen` 257 行、`QuickPhrasesScreen` 235 行） |
| #P2-4 | 122 处跨文件 6 行重复块 | 腐化结构 | 确认（归一化块扫描） | 122 | 主要为 `KeyboardScreen`/`DictionaryScreen` 的 `SwitchRow` 同构块，抽取需单独立单 |
| #P2-5 | `compose.preview`（`ui-tooling-preview`）零 `@Preview` | 未使用依赖 | 疑似 | 1 个依赖 | 需人裁决，删依赖属构建变更；`material` 依赖**不可删**（`themes.xml` 的 `Theme.Material3.*` 父样式来自它） |

**本轮未发现**：`TODO` / `FIXME` / `HACK` / `XXX` = 0 处；连续 ≥5 行注释掉的代码块 = 0 处。（命令：`grep -rIn --include='*.kt' -E '\b(TODO|FIXME|HACK|XXX)\b' app/src`）

## 已知缺陷（基线既存，非本轮回归）

- **`AgentDispatcherTest initializationError`**：基线即存在，两层原因，**补依赖不足以转绿**：
  1. `app/build.gradle.kts` 只声明 junit / `androidx.test.ext:junit` / kotlin-test，缺 `androidx.test:runner`；且该用例用 `@RunWith(AndroidJUnit4)` 却放在 `test/`（JVM 单测）目录——实测报 `Delegate runner ... AndroidJUnit4ClassRunner for AndroidJUnit4 could not be found`。补 `testImplementation("androidx.test:runner:1.5.2")` 后预期仍落到 `android.os.StrictMode not mocked`（androidx.test 平台在 JVM 里初始化 `PlatformTestStorageRegistry`）。此项为**预测**，需改 build 文件才能验，超出只读边界，本轮未跑。
  2. **断言与实现脱轨**：24 条断言中 16 条失败（实测），`claude-code-guide` / `statusline-setup` 两分支从未实现，且 IME 组 `contains("view")` 命中 `review` 等子串、`分析`/`performance` 等判据过宽，导致 `plan`/`explore`/`general-purpose` 三类也大面积误判 —— 即便补全 runner 仍会断言失败。
  治理归「测试基建 + 未完成原型」单独立 issue（需架构/测试决策：迁 `androidTest/`、接 Robolectric、或补实现），不在本熵减单内处理。
  **`main` @ `fd1d686` 基线红测 = `218 tests / 1 failed`（2026-12-07 本轮实跑，testsuite XML 原文见下）**：
  - 运行方式：本仓 worktree 干净树直接 `--rerun-tasks` 强制全量（不复用任何缓存结果）。本机 `~/.gradle` 与 `java.io.tmpdir` 均可写，无需再指副本。
  - 控制台原文：`218 tests completed, 1 failed`；唯一失败项即本条的 `AgentDispatcherTest > initializationError`。
  - XML 汇总（`app/build/test-results/testDebugUnitTest/*.xml`，27 个 testsuite 求和）：**`tests=218 failures=1 errors=0 skipped=0`**。
  - 失败出处原文：`<testsuite name="com.ispeech.agent.AgentDispatcherTest" tests="1" skipped="0" failures="1" errors="0">` → `<testcase name="initializationError">` → `<failure message="java.lang.RuntimeException: Delegate runner androidx.test.internal.runner.junit4.AndroidJUnit4ClassRunner for AndroidJUnit4 could not be found.">`。
  - 与 `@Test` 数的差可对账：该树 **223 个 `@Test` / 27 个测试类**；`AgentDispatcherTest` 的 6 个 `@Test` 因 runner 缺失只产出 1 个 `initializationError`，故 223 − 6 + 1 = **218**。
  - 历史锚点（保留不改，供回溯）：`d9690f9` = **`209 tests / 1 failed`**（214 − 6 + 1，26 个套件）；`76dd9f5` = **`205 tests / 1 failed`**（210 − 6 + 1，25 个套件）；`0168e59` = `126 tests / 1 failed`（131 个 `@Test`）。本轮 +9 个 `@Test` 全部来自 `fd1d686` 新增的 `QuickPhraseCandidateStarvationTest`（9 个），非回归。
  ```
  # 复跑命令（2026-12-07 复核：本机 ~/.gradle 与 /tmp 均可写，无需再指副本）
  export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
  export ANDROID_HOME=/opt/homebrew/share/android-commandlinetools
  export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp/gradle-tmp"
  ./gradlew :app:testDebugUnitTest --rerun-tasks --offline
  ```
- **运行时观测通道结构性缺失**：全仓无 analytics / crash / 监控依赖（`app/build.gradle.kts`、根 `build.gradle.kts`、`gradle/libs.versions.toml` 对 sentry/crashlytics/firebase/bugly/appcenter/umeng 均 0 命中）、无日志目录、无 CI（无 `.github/`）。因此「近 30 天运行时观测」对任何项都不可得，本仓合规结论恒为可回收 = 0（见硬规则二）。这是规则与仓库现实的冲突，需人类 owner 给出「三级证据 + 书面批准人」例外协议。

## 变更日志

- 2026-12-07（VOCA-942 本轮巡检：**基线再漂移一格 `d9690f9` → `fd1d686`，红测数 209 → 218**，非回归）：
  - **触发**：`d9690f9` 之后 main 进 `a3336e8`（台账重锚）与 `fd1d686`（VOCA-651 / PR #47：`CompositeEngine` +93 行、`LookupEngine` +6、`QuickPhraseEngine` +6、`QuickMatchMode` 注释、`IspeechImeService` +20，新增 `QuickPhraseCandidateStarvationTest` 177 行 / 9 个 `@Test`）。台账「已知缺陷」写死 `d9690f9` 的 209，下轮会拿错基线判回归，故重锚。
  - **实跑（本轮实跑，2026-12-07，`fd1d686` 树）**：`--rerun-tasks` 全量 → `218 tests completed, 1 failed`；27 个 testsuite XML 求和 `tests=218 failures=1 errors=0 skipped=0`；唯一失败仍是 `AgentDispatcherTest > initializationError`。对账：214 → 223 个 `@Test`（+9 全来自 `QuickPhraseCandidateStarvationTest`），223 − 6 + 1 = **218**。
  - **事实单元格更新**：`IspeechImeService` 2471 → **2489** 行、最后修改 0168e59 → **fd1d686**；`engine/` +3 行（2161 → 2164）、最后修改 7eb60a4 → **fd1d686**；`tools/` 最后修改 d9690f9 → **fd1d686**；FunASR 装配行号 `:1733` → **`:1751/1868`**（`fd1d686` 行号位移，非新增接线）。
  - **修正上一版事实错误两处**：① `data/` 行「33 文件＝顶层 kt 26 + remote 5 + 内置词表 2」把 `cell_dicts/` 两个 `.txt` 算进了「文件」，实际 kt 是 **31 个（顶层 26 + remote 5）**，`cell_dicts/` 是独立 `.txt` 资源目录；② `SoftKeyboardView` 行仍列 `VoicePanelView` 为引用方，但该类**没有任何代码引用它**（只有 `ime_input_view.xml` 实例化），已从该行移除并单列 #P1-1。
  - **新增**：「本轮巡检发现清单」表（10 项，含证据等级与处置）；`AiReplyPanel`/`VoicePanelView` 与零引用 drawable 两组资产按硬规则**只记录不删除**。
  - **本轮可回收 = 0**：与 v9 同因（运行时观测通道结构性缺失），未削减「可回收 = 0」的合规结论。
  - 历史锚点全部保留：`d9690f9`=209/1、`76dd9f5`=205/1、`0168e59`=126/1，不改不删。

- 2026-11-25（VOCA-441 v9，PM 自裁收口：**基线再漂移一格，红测数由 205 → 209**，非回归）：
  - **触发**：`76dd9f5` 之后 main 又进 `d9690f9`（VOCA-293 / PR #36），新增 `data/RemoteRulesChanges.kt`（60 行）与 `RemoteRulesChangesTest.kt`（89 行 / 4 个 `@Test`），并把 `tools/verify/check_crosscut.py`、`settings/quick/QuickPhrasesViewModel.kt` 一并改动。台账「已知缺陷」仍写死 `76dd9f5` 的 205，下轮会拿错基线判回归，故按同一口径重锚。
  - **实跑（本轮，2026-11-25，`d9690f9` 干净树）**：`--rerun-tasks` 全量 → `209 tests completed, 1 failed`；26 个 testsuite XML 求和 `tests=209 failures=1 errors=0 skipped=0`；唯一失败仍是 `AgentDispatcherTest > initializationError`。对账：210→214 个 `@Test`（+4 来自 `RemoteRulesChangesTest`），214 − 6 + 1 = **209**，与 `76dd9f5` 的 205 同构。
  - **事实单元格更新**：`data/` 由「32 文件＝顶层 kt 25」→ **「33 文件＝顶层 kt 26 + `remote/` 5 + 内置词表 2」**；`data/`、`settings/`、`tools/` 的「最后被修改」由 `bb1bf2b`/`9564cf7` → **`d9690f9`**。其余单元格（行数、`@Test` 以外的项）本轮逐项复算，**0 处新增漂移**。
  - 历史锚点全部保留：`76dd9f5`=205/1、`0168e59`=126/1，不改不删，便于回溯哪个数字钉在哪个 commit 上。
- 2026-11-24（VOCA-441 v8，回应质检第七轮 FAIL 唯一 1 条打回项：`205 tests / 1 failed` 证据不成立）：
  - **该项已实跑补齐，数字维持 `205 tests / 1 failed`，无需改数**。质检的判断依据是「13:20 帖称实测、13:37 帖称未复跑」两条自述互斥——那是自述纪律问题，不是数字错误。本轮以一次真跑消解：导出 `76dd9f5` 干净树 + `--rerun-tasks` 全量，得 `205 tests completed, 1 failed`，25 个 testsuite XML 求和 `tests=205 failures=1 errors=0 skipped=0`，失败项与台账所述完全一致。
  - **口径改写**：原句「实测 `205 tests / 1 failed`」无任何可核查锚点，等同于让下轮凭信任采信。现改为逐项可复算：运行方式 + 控制台原文 + XML 汇总 + 失败 testsuite 原文 + `@Test` 数对账（210 − 6 + 1 = 205）+ 复跑命令块（含 `GRADLE_USER_HOME`/`java.io.tmpdir` 两个本机必需前置）。
  - 变更日志保留 v7 原条目不改，仅追加本条，便于回溯「哪一轮把哪个数字钉死在什么证据上」。
- 2026-11-24（VOCA-441 v7，因 merge `76dd9f5` 后基线漂移重锚，回应质检第六轮 FAIL 4 条打回项）：
  - **基准重锚**：`0168e59`（11-19）→ **`76dd9f5`（11-24）**。合并 `#37` 本身把本台账落到 main，而 main 在 11-24 已进 6 个 commit，故台账入库即漂移。
  - 事实单元格按新 main 重算（旧值 → 新值）：`FunAsrModelStore` 439 → **141**（`bb1bf2b`，VOCA-474 抽取下载逻辑）、`SoftKeyboardView` 1007 → **1090**（`d33d025`）、`VoskSpeechEngine` 222 → **223**、`VoskModelStore` 最后修改 07214d6 → **bb1bf2b**、`@Test` 131 → **210**、基线红测 `126 tests / 1 failed` → **`205 tests / 1 failed`**。
  - **补漏模块**：`data/AsrModelDownload`（365 行）在上一版台账中 0 提及，但它已是 FunASR + Vosk 两条链路的**唯一**下载实现（`FunAsrModelStore.kt:140`、`VoskModelStore.kt:107`）；本版单列一行并说明 439→141 的因果，避免下轮把「行数骤减」误判为废弃。
  - 「最后被修改」两格纠正：`SoftKeyboardView` f728231 → **d33d025**、`FunAsrModelStore` a9c5109 → **bb1bf2b**；其余行按目录粒度重算（engine 0168e59→7eb60a4、data 0168e59→bb1bf2b、settings 0168e59→9564cf7、tools 0168e59→9564cf7）。
  - 措辞收紧：AgentDispatcher「全仓 grep 仅自身+自身测试+台账」→「生产代码零引用；另有 `openspec/changes/fix-voice-mic-permission/tasks.md:67` 一条历史记录」（实测 4 文件命中）。
  - 补「复跑时须把 JVM `java.io.tmpdir` 指到可写目录」提示：只设 shell `TMPDIR` 不够，`createTempFile` 被拒会虚增 45 条假失败（本轮踩到并已排除）。
- 2026-11-24（VOCA-441 v6，回应质检第五轮 FAIL 5 条打回项，均经我方独立复现）：
  - 行号修正：`IspeechImeService.kt` 中 SoftKeyboardView 的调用点 `:196/:279` → **`:224/:360`**（旧值是已废弃基线 `fa57a07` 的行号）；验证 `git show origin/main:...IspeechImeService.kt | grep -n SoftKeyboardView`。
  - 测试数修正：`47 tests / 1 failed` → **`126 tests / 1 failed`**（`0168e59` 共 131 个 `@Test`）；本人于 `origin/main` 同树实跑确认。
  - AgentDispatcher 定性改为实测口径：24 条断言 **16 条失败**，`plan`/`explore`/`general-purpose` 三类均受影响，非「仅 2 条分支未实现」；结论仍为「不删」。
  - 文档自洽：新增「AgentDispatcher 文档下线的理由」小节，写明「代码按原型保留、文档不再宣传未接线的 stub」。
  - 五段式巡检报告重锚 `f224592` / `0168e59`（见 issue 评论）。
- 2026-11-24（VOCA-441 v5，基于 `origin/main` @ `0168e59` 重建）：
  - 因 main 已前进到 11-19 且 FunASR 已落地为默认引擎，台账事实单元格按 main 重算（ImeService 2471/0168e59、FunAsrModelStore 439/a9c5109、SettingsStore 283/6ef10c2、engine/data/settings/tools 均 0168e59）。
  - FunASR 由「主干未见装配入口」更正为「已装配为默认引擎」，状态 active。
  - 新增硬规则二：「边标疑似边删」禁止，本仓可回收恒为 0。
- 2026-11-17（VOCA-441 v1–v4）：初版建立并于多轮质检中修正（Fact 修正、状态词表、AgentDispatcher 定性、基线红测登记）。