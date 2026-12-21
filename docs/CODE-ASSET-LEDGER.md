# 代码资产台账（Code Asset Ledger）

> 维护人：重构清理大师（Multica agent `a0946453-a67c-483e-8d79-45b56b0dd09d`）
> 用途：给代码库熵减提供可控抓手。每次巡检和每次清理都必须更新本表。
> 更新节奏：随巡检 / 清理 MR 同步更新；不另建第二份台账。
> 本版基准：`origin/main` @ `fd1d686`（2026-11-26，PR `#47` 之后）。上一版基准为 `d9690f9`（2026-11-24），再上一版为 `76dd9f5` / `0168e59`。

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
| `input/SoftKeyboardView`（1090 行，结构腐化：超长文件） | 前端 | 由 `IspeechImeService` 持有（字段 `:224` + `findViewById :360`），另有 CandidateView/VoicePanelView/KeyDef/KeyboardLayouts/T9Layouts/MainActivity 引用，`ime_input_view.xml:72` 实例化 | keyboard 布局 / KeyDef | 2026-11-24 d33d025 | 不可得 | active（结构腐化待抽取，非无调用） | 本轮巡检 #P2 |
| `input/FunAsrSpeechEngine`（359 行）+ `data/FunAsrModelStore`（141 行） | 后端 | **在用（默认引擎）**：`AsrEngine.FUNASR` 枚举 + `IspeechImeService.kt:303/338/590/612/1751` 装配 + `AsrSettingsScreen` 选项 + `AsrSettings.parse:42` 默认回落 FUNASR | sherpa-onnx / commons-compress / `AsrModelInstall`（387 行）/ `AsrModelDownload`（365 行） | 2026-11-09 904a98d / 2026-11-24 bb1bf2b | 不可得 | **active（在用）** | VOCA-127 / VOCA-33/34 / VOCA-496 |
| `data/AsrModelDownload`（365 行）+ `AsrDownloadPolicy` | 后端 | **在用（两条 ASR 链路共用的唯一实现）**：`FunAsrModelStore.kt:140` 与 `VoskModelStore.kt:107` 均调 `AsrModelDownloader.download(...)`；`.part` 续传 + `Range` + 长度/SHA-256 双校验 | okhttp / `FunAsrModelStore` / `VoskModelStore` | 2026-11-24 bb1bf2b | 不可得 | active | VOCA-474 / VOCA-34 |
| `input/VoskSpeechEngine`（223 行）+ `data/VoskModelStore`（171 行） | 后端 | `IspeechImeService` 按 `AsrEngine.VOSK` 分支接线 | vosk.android / AsrSettings / `AsrModelDownload` | 2026-11-14 07214d6 / 2026-11-24 bb1bf2b | 不可得 | active | VOCA-voice-offline-1114 / VOCA-474 |
| `agent/AgentDispatcher`（101 行） | 后端 | 生产零引用；`AgentDispatcherTest` 24 条断言中 **16 条失败**（实测），`selectAgent` 的 `claude-code-guide`/`statusline-setup` 两分支从未实现，且关键词优先级让 `plan`/`explore`/`general-purpose` 三类也大面积误判 → **未完成原型** | `.agents/agents.yaml`（未接入） | 2026-11-09 904a98d | 不可得 | **疑似腐化（未完成原型，不删）** | 测试基建单独立 issue |
| `engine/`（Pinyin/Wubi/CellDict/QuickPhrase/QuickTrigger/Lookup/UserDict，18 文件；`CompositeEngine` 153 行，`lookup(input, limit, visibleSlots)` 首屏单字兜底） | 后端 | 由 `CompositeEngine` 聚合，`IspeechImeService.lookupCandidates:1285` 调用 | data 词典 Store | 2026-11-26 fd1d686 | 不可得 | active | VOCA-127 / VOCA-203 / VOCA-496 / VOCA-651 |
| `data/`（词典/同步/统计/剪贴板/AI/认证/ASR 安装/远端规则，33 文件＝顶层 kt 26 + `remote/` 5 + 内置词表 2） | 后端 | `AppContainer` 统一装配 | remote API / datastore | 2026-11-24 d9690f9 | 不可得 | active | VOCA-127 / VOCA-474 / VOCA-293 |
| `data/remote/`（Auth/Chat/Ai/Sync ApiService + Dtos） | 后端 | `CsBabyClient` / `DirectLlmClient` | retrofit / gson | 2026-11-09 904a98d | 不可得 | active | — |
| `settings/`（Compose 设置页 + ViewModel） | 前端 | `IspeechNavGraph` 路由表 | SettingsStore / data | 2026-11-24 d9690f9 | 不可得 | active | VOCA-207 / VOCA-127 / VOCA-293 |
| `settings/store/SettingsStore`（283 行） | 前端/后端契约 | 各 ViewModel + `IspeechImeService`（10 个 kt 引用） | datastore | 2026-11-19 6ef10c2 | 不可得 | active | — |
| `ui/theme/`（Color/Theme/Type） | UI | `IspeechTheme` | material3 | 2026-10-17 72bb547 | 不可得 | active | — |
| `di/AppContainer` | 后端 | `IspeechApp` 全局装配 | 全 data 层 | 2026-11-14 3edfc83 | 不可得 | active | VOCA-voice-offline-1114 |
| `tools/`（dev/deploy/gen/import/pinyin/quick/verify 脚本） | SRE/测试 | 独立脚本，不进入 APK | — | 2026-11-26 fd1d686 | 不可得 | active | VOCA-400 / VOCA-127 / VOCA-293 / VOCA-651 |

## 重点条目

### FunASR 离线语音引擎（active，在用）

- 文件：`input/FunAsrSpeechEngine.kt`（359 行）、`data/FunAsrModelStore.kt`（141 行）、配套 `data/AsrModelInstall.kt`（387 行）与 `data/AsrModelDownload.kt`（365 行）。
- **人类 2026-11-17 裁定：FunASR 是本项目当前在用的语音识别方案**；主干已于 2026-11-19 把 `AsrEngine.FUNASR` 落地为**默认引擎**（`AsrSettings.parse:42` 未存过时回落 FUNASR），装配入口在 `IspeechImeService`。
- `FunAsrModelStore` 由 439 行降到 141 行是 `bb1bf2b`（VOCA-474）把下载逻辑抽到 `AsrModelDownload` 的结果——**是抽取，不是废弃**；下载能力仍在，且被 FunASR 与 Vosk 两条链路共用。
- 7 项保护（不得删除、不得降级依赖）：`FunAsrSpeechEngine.kt`、`FunAsrModelStore.kt`、`FunAsrModelStoreTest.kt`、`strings.xml` 的 `asr_engine_funasr*` 文案（2 处）、`docs/voice-input.md`、`docs/model-host-runbook.md` / `docs/asr-model-source-migration-log.md`。以上 7 个路径本版已逐项 `git cat-file -e` 复核全部存在。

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

## 已知缺陷（基线既存，非本轮回归）

- **`AgentDispatcherTest initializationError`**：基线即存在，两层原因，**补依赖不足以转绿**：
  1. `app/build.gradle.kts` 只声明 junit / `androidx.test.ext:junit` / kotlin-test，缺 `androidx.test:runner`；且该用例用 `@RunWith(AndroidJUnit4)` 却放在 `test/`（JVM 单测）目录——实测报 `Delegate runner ... AndroidJUnit4ClassRunner for AndroidJUnit4 could not be found`。补 `testImplementation("androidx.test:runner:1.5.2")` 后预期仍落到 `android.os.StrictMode not mocked`（androidx.test 平台在 JVM 里初始化 `PlatformTestStorageRegistry`）。此项为**预测**，需改 build 文件才能验，超出只读边界，本轮未跑。
  2. **断言与实现脱轨**：24 条断言中 16 条失败（实测），`claude-code-guide` / `statusline-setup` 两分支从未实现，且 IME 组 `contains("view")` 命中 `review` 等子串、`分析`/`performance` 等判据过宽，导致 `plan`/`explore`/`general-purpose` 三类也大面积误判 —— 即便补全 runner 仍会断言失败。
  治理归「测试基建 + 未完成原型」单独立 issue（需架构/测试决策：迁 `androidTest/`、接 Robolectric、或补实现），不在本熵减单内处理。
  **`origin/main` @ `fd1d686` 基线红测 = `218 tests / 1 failed`（2026-12-21 VOCA-1042 实跑，testsuite XML 原文见下）**：
  - 运行方式：本轮在任务 worktree（与 `fd1d686` 同树，`git diff fd1d686 HEAD` 0 行）直接 `--rerun-tasks` 强制全量；本机 `~/.gradle` 当前可写，无需副本。
  - 控制台原文：`218 tests completed, 1 failed`；唯一失败项即本条的 `AgentDispatcherTest > initializationError`。
  - XML 汇总（`app/build/test-results/testDebugUnitTest/*.xml`，27 个 testsuite 求和）：**`tests=218 failures=1 errors=0 skipped=0`**。
  - 失败出处原文：`<testsuite name="com.ispeech.agent.AgentDispatcherTest" tests="1" skipped="0" failures="1" errors="0">` → `<testcase name="initializationError">` → `<failure message="java.lang.RuntimeException: Delegate runner androidx.test.internal.runner.junit4.AndroidJUnit4ClassRunner for AndroidJUnit4 could not be found.">`。
  - 与 `@Test` 数的差可对账：该树 **223 个 `@Test` / 27 个测试类**；`AgentDispatcherTest` 的 6 个 `@Test` 因 runner 缺失只产出 1 个 `initializationError`，故 223 − 6 + 1 = **218**。
  - 历史锚点（保留不改，供回溯）：`d9690f9` = **`209 tests / 1 failed`**（214 − 6 + 1，26 个套件）；`76dd9f5` = **`205 tests / 1 failed`**（210 − 6 + 1，25 个套件）；`0168e59` = `126 tests / 1 failed`（131 个 `@Test`）。差值全部来自新增测试类（`d9690f9`→`fd1d686` 增 `QuickPhraseCandidateStarvationTest` 9 个 `@Test`，223−214=9），非回归。
  ```
  # 复跑命令（只设 shell 的 TMPDIR 不够：createTempFile 被拒会批量假失败并虚增用例数，
  # 必须把 JVM 的 java.io.tmpdir 指到可写目录）
  export GRADLE_USER_HOME=<~/.gradle 的可写副本>   # 若 ~/.gradle 只读则必须（2026-12-21：重构清理大师运行时实测可写；质检专员运行时实测只读 Operation not permitted，保守保留）
  export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp/gradle-tmp"
  export ANDROID_HOME=/opt/homebrew/share/android-commandlinetools
  export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
  ./gradlew :app:testDebugUnitTest --rerun-tasks --offline
  ```
- **运行时观测通道结构性缺失**：全仓无 analytics / crash / 监控依赖（`app/build.gradle.kts`、根 `build.gradle.kts`、`gradle/libs.versions.toml` 对 sentry/crashlytics/firebase/bugly/appcenter/umeng 均 0 命中）、无日志目录、无 CI（无 `.github/`）。因此「近 30 天运行时观测」对任何项都不可得，本仓合规结论恒为可回收 = 0（见硬规则二）。这是规则与仓库现实的冲突，需人类 owner 给出「三级证据 + 书面批准人」例外协议。

## 巡检发现（2026-12-21，VOCA-1042，基线 `fd1d686`）

> 以下全部为「静态零引用 + 缺运行时观测」→ 证据等级 **待证 / 疑似**，按硬规则二**只报告、不删除**。

| 编号 | 位置 | 类型 | 证据等级 | 预估行数 | 风险 | 建议动作 |
|---|---|---|---|---|---|---|
| R-01 | `app/src/main/res/drawable/ic_voice.xml`、`ic_page_next.xml`、`ic_page_prev.xml`、`ic_keyboard_layout.xml`、`ic_lang_switch.xml`、`ic_candidates_switch.xml` | 未使用资产 | 待证（静态 0 引用；`docs/voice-input.md`、`docs/icon-replication.md` 明示 `ic_voice`/`ic_lang_switch` 为已复刻图标资产） | 6 文件 | 中：文档声称在用，删前需人裁定 | 报架构师/人类裁决后单独 issue |
| R-02 | `app/src/main/res/values/strings.xml` 22 项：`app_slogan:5`、`btn_import:14`、`btn_export:15`、`btn_reset:16`、`btn_retry:17`、`btn_copy:19`、`btn_apply:20`、`settings_title:23`、`settings_csbaby_desc:27`、`settings_sync_desc:28`、`dict_search_hint:34`、`dict_sample_single:40`、`dict_sample_phrase:41`、`dict_not_found:42`、`quick_trigger_error:70`、`quick_enabled:76`、`quick_import_app:78`、`quick_user_file:93`、`quick_panel_search_active:122`、`sync_never:156`、`sync_last_time:157`、`quick_tier_initials:240` | 未使用资产 | 待证（代码/布局/测试 0 引用；`quick_trigger_error` 被 `tools/verify/check_quick_trigger.py:321` 与 ADR VOCA-203 引用，另有 `voice_error` 被 `check_crosscut.py:1180` 要求存在） | 22 行（+ en 对应行） | 低–中：`quick_trigger_error` 受门禁脚本保护，不可动 | 报 owner 裁决后单独 issue |
| R-03 | `app/src/main/res/values/colors.xml` 7 项：`ispeech_primary_dark:5`、`ispeech_surface:12`、`ispeech_surface_night:13`、`ispeech_text_primary:16`、`ispeech_text_secondary:17`、`ispeech_text_night:18`、`ispeech_divider:19` | 未使用资产 | 待证（`themes.xml` 只引用 primary/secondary/on_primary/bg/bg_night） | 7 行 | 低 | 同上，单独立 issue |
| S-01 | `input/SoftKeyboardView.kt`（1090 行）、`input/IspeechImeService.kt`（2489 行） | 腐化结构（超长文件） | 确认（行数） | — | 中：热点文件，近 14 天有他人提交 | 不拆，留待专项 |
| S-02 | `settings/QuickPhrasesScreen.kt`（960 行）、`QuickPhrasePanel.kt`（793 行）、`settings/quick/QuickPhrasesViewModel.kt`（707 行） | 腐化结构（超长文件 >500） | 确认（行数） | — | 中 | 单独立 issue |
| S-03 | >80 行函数 18 处（`python3 tools/verify/scan_entropy.py .` 实测，按行数降序）：`DictionaryScreen.kt:51`(257)、`QuickPhrasesScreen.kt:158`(235)、`SyncScreen.kt:50`(188)、`SoftKeyboardView.kt:497 createKey`(180)、`SyncRepository.kt:93 pushLocalRules`(145)、`AboutScreen.kt:43`(134)、`IspeechImeService.kt:2103 startAiReply`(133)、`AsrSettingsScreen.kt:47`(126)、`AiSettingsScreen.kt:45`(124)、`KeyboardScreen.kt:49`(120)、`CsBabyLoginScreen.kt:48`(111)、`QuickPhrasesScreen.kt:495 QuickEntryCard`(108)、`AsrModelInstall.kt:134 extractAtomically`(104)、`HomeScreen.kt:48`(102)、`IspeechImeService.kt:645 onKeyDown`(94)、`KeyboardLayouts.kt:191 symbols`(92)、`QuickPhrasesScreen.kt:672 QuickEditorDialog`(91)、`PhraseCsvImport.kt:122 parse`(85) | 腐化结构 | 确认（脚本统计，见 `tools/verify/scan_entropy.py`） | — | 中：多为 UI/装配热点 | 列入 P2 专项 |
| S-04 | 跨文件重复窗口（`python3 tools/verify/scan_entropy.py .` 实测，口径：6 行滑窗、行 strip、≥5 行有效行、窗口 md5 跨文件出现）：跨文件窗口 md5 **82** 个、窗口出现次数 **198**、文件内合并块 **64**；配对计数（按共享窗口 md5 数）：`ClipboardPanel`↔`QuickPhrasePanel` 19、`ClipboardPanel`↔`InputMethodPanel` 16、`AboutViewModel`↔`DictionaryViewModel` 13、`InputMethodPanel`↔`SettingsPanel` 11、`InputMethodPanel`↔`QuickPhrasePanel` 11、`DictionaryScreen`↔`KeyboardScreen` 11、`ClipboardPanel`↔`SettingsPanel` 7、`FunAsrSpeechEngine`↔`VoskSpeechEngine` 6 | 腐化结构（重复） | 确认（脚本统计） | — | 中 | 纯抽取需单独立 issue + 行为等价评审 |
| C-01 | `agent/AgentDispatcher.kt`（101 行）+ `AgentDispatcherTest`（6 个 `@Test`，红） | 兼容债 / 未完成原型 | 疑似 | — | 已在台账「重点条目」记录 | 维持不动 |
| C-02 | `strings.xml` 与 `values-en/strings.xml` 键差 7 项（`btn_add_cloud_shortcut`、`quick_add_cloud_shortcut`、`quick_add_cloud_rule`、`quick_add_local_rule`、`quick_cloud_added_failed`、`quick_cloud_added_success`、`quick_cloud_login_required` 仅中文有；代码 `R.string.*` 均引用） | 兼容债（本地化缺口） | 待证 | 7 行/侧 | 低 | 单独立 issue 补英文文案 |
| C-03 | `openspec/changes/` 4 个在途变更（`init-harness-rules` 18 open、`quick-phrase-chinese-search` 25 open、`fix-voice-mic-permission` 2 open、`quick-phrase-csv-import` 1 open）未归档 | 流程债 | 待证 | — | 低 | 由 PM 判定是否归档 |

## 变更日志

- 2026-12-21（VOCA-1042 周期巡检 v10，基准重锚 `d9690f9` → **`fd1d686`**，新增「巡检发现」表）：
  - **实跑（本轮，2026-12-21，task worktree 与 `fd1d686` 同树）**：`./gradlew :app:testDebugUnitTest --rerun-tasks --offline` → `218 tests completed, 1 failed`；27 个 testsuite XML 求和 `tests=218 failures=1 errors=0 skipped=0`；唯一失败仍是 `AgentDispatcherTest > initializationError`。对账：214→223 个 `@Test`（+9 来自 `QuickPhraseCandidateStarvationTest`），223 − 6 + 1 = **218**，非回归。
  - **事实单元格更新**：基准 `d9690f9`→`fd1d686`；`IspeechImeService` 2471→**2489** 行、最后修改 0168e59→**fd1d686**；FunASR 装配行号 `:590/:612/:1733`→**`:590/:612/:1751`**；`engine/` 与 `tools/` 最后修改→**fd1d686**；`CompositeEngine` 153 行（VOCA-651 格位兜底）补记入 `engine/` 行；`data/` 33 文件＝顶层 26+remote 5+内置词表 2 复核不变；`settings/`、`ui/theme/`、`di/` 未漂移。
  - **巡检结论**：确认可回收 0（本仓无运行时观测，按硬规则二）；疑似/待证项见「巡检发现」表；13 个 `tools/verify/check_*.py` 全绿（`check_quick_trigger` 1 WARN「slogan 前缀码 >4 位」、`check_t9` 1 WARN「分类名动物已加前缀规避」，均为既有已知项）。
  - 本轮无清理 MR（纯删除条件不满足：全部候选缺运行时证据）。
  - **质检整改（v11）**：补可复现扫描脚本 `tools/verify/scan_entropy.py`；修正 S-03 为脚本实测 18 处（删虚构 `T9Layouts:173-218`，补齐 `KeyboardLayouts.symbols:191(92)` 等全量清单）、S-04 为 82 个跨文件窗口 md5 / 198 次出现 / 64 合并块与实测配对计数；补记 verify 的 2 条既有 WARN；汇总计数改为「清单 10 行（R-01..R-03、S-01..S-04、C-01..C-03）= 疑似·待证 10 类」「需人裁决 4 项（R-01/R-02/R-03/C-02）」。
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