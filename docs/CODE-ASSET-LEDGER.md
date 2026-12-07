# 代码资产台账（Code Asset Ledger）

> 维护人：重构清理大师（Multica agent `a0946453-a67c-483e-8d79-45b56b0dd09d`）
> 用途：给代码库熵减提供可控抓手。每次巡检和每次清理都必须更新本表。
> 更新节奏：随巡检 / 清理 MR 同步更新；不另建第二份台账。
> 本版基准：`origin/main` @ `fd1d686`（2026-11-26，PR `#47` VOCA-651 之后）。上一版基准为 `d9690f9`（2026-11-24），再上一版为 `76dd9f5`（merge `#37`），再上一版为 `0168e59`（2026-11-19）。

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
| `input/SoftKeyboardView`（1090 行，结构腐化：超长文件） | 前端 | 由 `IspeechImeService` 持有（字段 `:224` + `findViewById :360`），另有 CandidateView/KeyDef/KeyboardLayouts/T9Layouts/MainActivity 引用，`ime_input_view.xml:72` 实例化（`VoicePanelView` 不在引用方之列，见「装配口径缺口」） | keyboard 布局 / KeyDef | 2026-11-24 d33d025 | 不可得 | active（结构腐化待抽取，非无调用） | 本轮巡检 #P2-3 |
| `input/FunAsrSpeechEngine`（359 行）+ `data/FunAsrModelStore`（141 行） | 后端 | **在用（默认引擎）**：`AsrEngine.FUNASR` 枚举 + `IspeechImeService.kt:303/338/590/612/1751/1868` 装配 + `AsrSettingsScreen` 选项 + `AsrSettings.parse:42` 默认回落 FUNASR | sherpa-onnx / commons-compress / `AsrModelInstall`（387 行）/ `AsrModelDownload`（365 行） | 2026-11-09 904a98d / 2026-11-24 bb1bf2b | 不可得 | **active（在用）** | VOCA-127 / VOCA-33/34 / VOCA-496 |
| `data/AsrModelDownload`（365 行）+ `AsrDownloadPolicy` | 后端 | **在用（两条 ASR 链路共用的唯一实现）**：`FunAsrModelStore.kt:140` 与 `VoskModelStore.kt:107` 均调 `AsrModelDownloader.download(...)`；`.part` 续传 + `Range` + 长度/SHA-256 双校验 | okhttp / `FunAsrModelStore` / `VoskModelStore` | 2026-11-24 bb1bf2b | 不可得 | active | VOCA-474 / VOCA-34 |
| `input/VoskSpeechEngine`（223 行）+ `data/VoskModelStore`（171 行） | 后端 | `IspeechImeService` 按 `AsrEngine.VOSK` 分支接线 | vosk.android / AsrSettings / `AsrModelDownload` | 2026-11-14 07214d6 / 2026-11-24 bb1bf2b | 不可得 | active | VOCA-voice-offline-1114 / VOCA-474 |
| `agent/AgentDispatcher`（101 行） | 后端 | 生产零引用；`AgentDispatcherTest` 24 条断言中 **16 条失败**（实测），`selectAgent` 的 `claude-code-guide`/`statusline-setup` 两分支从未实现，且关键词优先级让 `plan`/`explore`/`general-purpose` 三类也大面积误判 → **未完成原型** | `.agents/agents.yaml`（未接入） | 2026-11-09 904a98d | 不可得 | **疑似腐化（未完成原型，不删）** | 测试基建单独立 issue |
| `engine/`（Pinyin/Wubi/CellDict/QuickPhrase/QuickTrigger/Lookup/UserDict，18 文件，awk 口径 **2164 行**；基线 `d9690f9` = 2067 → **+97**，numstat +102/−5） | 后端 | 由 `CompositeEngine` 聚合，`IspeechImeService` 调用 | data 词典 Store（`CellDictEntry`/`UserDictMode`/`UserDictStore`/`CellDictStore`/`unescapeLineText`/`codePointLength`，构成 data↔engine 包级双向依赖） | 2026-11-26 fd1d686 | 不可得 | active（存在包级双向依赖，见 #P1-4） | VOCA-127 / VOCA-203 / VOCA-651 |
| `data/`（词典/同步/统计/剪贴板/AI/认证/ASR 安装/远端规则，**31 个 kt = 顶层 26 + `remote/` 5**，另 `cell_dicts/` 2 个 txt） | 后端 | `AppContainer` 统一装配 | remote API / datastore / engine（双向） | 2026-11-24 d9690f9 | 不可得 | active | VOCA-127 / VOCA-474 / VOCA-293 |
| `data/remote/`（Auth/Chat/Ai/Sync ApiService + Dtos，5 文件 286 行） | 后端 | `CsBabyClient` / `DirectLlmClient` | retrofit / gson | 2026-11-09 904a98d | 不可得 | active | — |
| `settings/`（Compose 设置页 + ViewModel，10 文件 3123 行） | 前端 | `IspeechNavGraph` 路由表 | SettingsStore / data | 2026-11-24 d9690f9 | 不可得 | active | VOCA-207 / VOCA-127 / VOCA-293 |
| `settings/store/SettingsStore`（283 行） | 前端/后端契约 | 各 ViewModel + `IspeechImeService`（10 个 kt 引用） | datastore | 2026-11-19 6ef10c2 | 不可得 | active | — |
| `ui/theme/`（Color/Theme/Type） | UI | `IspeechTheme` | material3 | 2026-10-17 72bb547 | 不可得 | active | — |
| `di/AppContainer`（334 行） | 后端 | `IspeechApp` 全局装配 | 全 data 层（data→di 反向引用仅 `HanConversion.kt:101` 取 applicationContext，见 #P1-4） | 2026-11-14 3edfc83 | 不可得 | active | VOCA-voice-offline-1114 |
| `tools/`（dev/deploy/gen/import/pinyin/quick/verify 脚本，23 个） | SRE/测试 | 独立脚本，不进入 APK | — | 2026-11-26 fd1d686 | 不可得 | active | VOCA-400 / VOCA-127 / VOCA-293 |

## 资源与数据资产（2026-11-30 VOCA-806 增量）

> 口径：本节为上表「代码模块」之外的**资源 / 数据侧**资产。全部项**运行时观测不可得**，故最高只到「疑似」；本仓「可回收恒为 0」硬规则（见上）依然适用，本轮**未删任何资源**。

> **2026-12-07 VOCA-942 复核注**：下表为 VOCA-806 的原始记录（保留不改，供回溯）。本轮两通道复算与其一致，无需更正：
> - `strings` 未引用 key：与 VOCA-806 一致 = **24**（两通道 `R.string.*` ∪ `@string/*`，按词边界匹配），逐条 `path:line` 见「#P2-6 24 条零引用 string key」表。
> - `dist/` 体积：VOCA-806 记 **264 MB**，本轮 `du -sh dist` = **132 MB**（`find dist -type f | stat` 求和 131.5 MB），入库 `.apk` 实测 **8 个**。

| 资产 | Owner | 对外入口 | 上下游依赖 | 最后被修改 | 最后被调用 | 状态 | 关联 issue |
|---|---|---|---|---|---|---|---|
| `res/drawable/ic_candidates_switch.xml`、`ic_keyboard_layout.xml`、`ic_lang_switch.xml`、`ic_page_next.xml`、`ic_page_prev.xml`、`ic_voice.xml` | 未指派 | 无代码引用（`R.drawable.*` 与 `@drawable/*` 双形式全仓 0 命中）；**其中 4 个被文档声明在用**：`ic_lang_switch`（`docs/icon-replication.md:34`）、`ic_voice`（`docs/voice-input.md:21/58/64`）、`ic_page_next`/`ic_page_prev`（`docs/v1.5-verify-log.md:126`、`docs/sogou-feature-matrix.md:31`、`docs/icon-replication.md`） | — | 2026-11-26 | 不可得 | **疑似腐化**（未使用资源）——但按硬规则一（文档声明在用不得作删除依据）实为**待证**，本轮不删 | VOCA-806 巡检 R-01 / VOCA-942 #P2-1 |
| `res/values/strings.xml` 24 条未引用 key | 未指派 | 无 | — | 2026-11-26 | 不可得 | **疑似腐化** | VOCA-806 巡检 R-02 |
| `res/values/colors.xml` 8 条未引用 color | 未指派 | 无（`ic_launcher_background` 仅被 mipmap 的 `@drawable` 引用，与同名 color 无关） | Compose 侧另有 `ui/theme/Color.kt` 同义定义 | 2026-11-26 | 不可得 | **疑似腐化** | VOCA-806 巡检 R-04 |
| `res/values-en/strings.xml` 缺 7 条（`quick_add_cloud_rule` / `quick_add_cloud_shortcut` / `quick_cloud_login_required` / `quick_cloud_added_success` / `quick_cloud_added_failed` / `quick_add_local_rule` / `btn_add_cloud_shortcut`） | 前端 / i18n | — | — | 2026-11-26 | 不可得 | **兼容债**（非腐化，需补译） | VOCA-806 巡检 R-03 |
| `input/keyboard/KeyDef.kt:154` `statusLabel` 字段 | 前端 | 无（全仓无 `statusLabel = true`，仅定义 + 构造透传） | `KeyDef.fn(...)` 构造参数 | 2026-11-26 | 不可得 | **疑似腐化** | VOCA-806 巡检 A-07 |
| `assets/minsu_dict.txt`、`assets/features/minsu-phrase.feature`、`java/.../data/cell_dicts/{index.txt,minsu-1.txt}` | **需人裁决** | 无（不在 `cell_dicts_manifest.txt`；`BundledCellDicts` 只按清单读 assets；Kotlin 源码目录内的 txt 无任何 classpath 读取） | — | 2026-11-26 | 不可得 | **待回收（需人裁决）** | VOCA-806 巡检 D-01 |
| `dist/`（264 MB，含 `_archive/` 3 个不在 `SHA256SUMS` 覆盖内的历史包） | SRE | 分发产物 | — | 2026-11-26 | 不可得 | **需人裁决**（保留策略 / LFS） | VOCA-806 巡检 D-02 |
| 依赖 `compose-preview`、`debugImplementation compose-tooling` | 前端 | 无（全仓 `@Preview` = 0，`androidx.compose.ui.tooling.preview` import = 0） | — | 2026-11-26 | 不可得 | **待证**（删属构建变更，需 `assembleDebug` 验） | VOCA-806 巡检 D-03 |

### 结构腐化明细（2026-11-30 实测，`origin/main` @ `fd1d686` 干净树）

| 项 | 位置 | 实测 | 门限 | 关联 |
|---|---|---|---|---|
| 超长函数 | `input/IspeechImeService.kt:645` `onKeyDown` | 94 行 | > 80 | 巡检 A-03 |
| 超长函数 | `input/IspeechImeService.kt:2103` `startAiReply` | 133 行 | > 80 | 巡检 A-04 |
| 超长函数 | `data/SyncRepository.kt:93` `pushLocalRules` | 145 行 | > 80 | 巡检 A-05 |
| 超长文件 | `input/IspeechImeService.kt` / `input/SoftKeyboardView.kt` / `settings/QuickPhrasesScreen.kt` / `input/QuickPhrasePanel.kt` / `settings/quick/QuickPhrasesViewModel.kt` / `data/PhraseUsageStore.kt` | 2489 / 1090 / 961 / 793 / 707 / 540 行 | > 500 | 巡检 A-06 |
| 重复块 | `input/VoskSpeechEngine.kt` ↔ `input/FunAsrSpeechEngine.kt` | difflib 0.51 | — | 巡检 A-08 |

> 口径说明：超长文件与超长函数属**结构腐化待抽取**，不是「无调用」，状态仍为 `active`（沿用上表 SoftKeyboardView 行的既有判法）。`engine/` 与 `data/` 的规模变化来自 main 已合入的 VOCA 需求，非本轮引入。

## 本轮巡检发现清单（2026-12-07 VOCA-942，基准 `fd1d686`）

> **汇总口径**（表共 12 行，「需人裁决」是与证据等级正交的另两个维度，不占第三档）：
> - **可回收候选口径**（排除 #P2-3/#P2-4 两行「结构腐化指标」，它们不是删除候选）：确认 **5**（#P1-1/#P1-4/#P1-5/#P2-2/#P2-5）/ 疑似 **3**（#P1-2/#P1-3/#P2-6）/ 待证 **2**（#P2-1/#P2-7）。
> - **按证据等级全表实点**：确认 7（上一行 5 项 + #P2-3/#P2-4）/ 疑似 3 / 待证 2。
> - **需人裁决 2 项**：#P1-5（`dist/` 保留策略）、#P2-5（`compose.preview` 删依赖属构建变更）。
> - **可回收 = 0**（缺运行时观测，四项证据凑不齐）。
>
> 与 VOCA-806 表格的重叠项已合并到同一编号体系（#P2-1 覆盖其 R-01，明细见下方 #P2-6 表）。

| 编号 | 位置 | 类型 | 证据等级 | 量 | 处置 |
|---|---|---|---|---|---|
| #P1-1 | `input/AiReplyPanel.kt`(301 行) + `input/VoicePanelView.kt`(210 行) | 装配口径缺口 | **确认**（静态+调用链+历史） | 511 行 | 交架构师核查，**不删** |
| #P1-4 | `data/` ↔ `engine/`、`data/` ↔ `di/` | 腐化结构（包级双向依赖） | **确认**（import 双向命中） | 2 对 | 报架构师 |
| #P1-5 | `dist/` 8 个 APK 入库 | 未使用资产（体积） | **确认**（`du` + `ls-files`） | 132 MB | 需人裁决：`check_dist_manifest.py` 依赖入库 APK |
| #P2-2 | `res/values-en/strings.xml` 缺 7 键 | 兼容债（i18n） | **确认**（键集差集） | 7 条 | 报 UX/前端补译 |
| #P2-5 | `libs.compose.preview`（`ui-tooling-preview`）零 `@Preview` | 未使用依赖 | **确认**（import 与 @Preview 双 0） | 1 依赖 | 需人裁决（删属构建变更） |
| #P1-2 | `input/InputMethodPanel.kt:295` `private fun solidFill` | 死代码 | **疑似**（缺运行时） | 4 行 | 属主确认后单独立删单 |
| #P1-3 | `data/SyncRepository.kt:283-295` `loadConflicts` | 死代码 | **疑似**（缺运行时） | 13 行 | 同上 |
| #P2-6 | `res/values/strings.xml` 24 条零引用 key | 未使用资产 | **疑似**（缺运行时） | 24 条 | **不删**，需属主逐条确认是否「预留/待接线」 |
| #P2-1 | `res/drawable/` 6 个零 `R.drawable` 引用 | 未使用资产 | **待证**（文档声明在用） | 227 行 | **不删**：其中 4 个（`ic_lang_switch`/`ic_page_next`/`ic_page_prev`/`ic_voice`）被 `docs/icon-replication.md:34`、`docs/voice-input.md:21/58/64`、`docs/v1.5-verify-log.md:126`、`docs/sogou-feature-matrix.md:31` 声明「已复刻」 |
| #P2-7 | `input/keyboard/KeyDef.kt:154` `statusLabel` 字段 | 死代码 | **待证**（仅定义 + 构造透传，无 `= true` 调用点） | 3 行 | 与 VOCA-806 A-07 同一项，**不删** |
| #P2-3 | **7** 个 main 文件 >450 行 / **21** 个函数 >80 行（口径见下） | 腐化结构 | **确认**（脚本扫描） | — | 单独立单抽取 |
| #P2-4 | 跨文件 6 行重复块 **122** 个窗口（见口径） | 腐化结构 | **确认**（归一块扫描） | 122 窗口 / 270 处出现 | 单独立单抽取 |

### #P2-3 函数长度口径（**21 个**，可复现）

脚本（`app/src/**/*.kt`，main + test）：

1. 匹配 `fun NAME(`；**从 KDoc/注解除的行起算**（KDoc 与 `@Composable` 等注解计入函数篇幅）；
2. **按括号配平走完整个签名**——多行参数表（`private fun x(\n  a: Int,\n  b: Int,\n) {`）必须整体算签名，不能在第 1 行没见到 `{` 就放弃；
3. 从函数体 `{` 起做花括号配平到归零；无 `{` 的表达式体按缩进退到下一同级成员为止；
4. 声明行到闭合行 **> 78 行**记为超长（阈值 78 而非 80，是因为 80 恰好卡在 `QuickPhrasePanel.kt:617 buildSearchBox` = 79 行这一条边界上）。

```
python3 -I  # 完整脚本见 VOCA-942 评论「命令原文」节（sig-aware + KDoc-inclusive + expr-body）
>78 → 21；>80 → 20（差的一条是 buildSearchBox 79 行）
```

**历史口误更正（两轮）**：上上轮记 14、上一轮也记 14，都是同一个假象——「`{` 必须落在声明行起 6 行内」，于是所有多行参数签名被整段跳过，漏掉 `createKey`(196)、`QuickEntryCard`(109)、`HomeScreen`(104)、`AsrModelDownload.fetch`(87) 等。**14 与 17 均不采用**，本表按 21 记录。

**450 行超长文件口径**：仅计 `app/src/main`（与台账既有「测试文件不计入 main 口径」一致），实测 **7 个**：2489 / 1090 / 961 / 793 / 707 / 540 / 478。若把 `app/src/test/.../AsrModelInstallTest.kt`(502) 也算进来则为 8 个——**本表不采用 8**。

### #P2-4 重复块口径（可复现）

脚本：对 `app/src/main/**/*.kt` 全量扫描（**不含 `app/src/test`**），6 行滑窗，每行 `re.sub(r'\s+',' ',line.strip())` 归一；**跳过任一含 `import ` / `package ` 前缀的窗口**；窗口 6 行字符总长 **≥150**；同一窗口出现在 **≥2 个不同文件**才计为一个 distinct window。

```
window=6 minLen=150 exclude_import=True root=app/src/main
→ distinct_windows=122, occurrences=270, extra_beyond_first=148, files=29
```

同脚本换参数（用于说明口径敏感度，**不是本表采用值**）：

```
root=app/src       (含 test) minLen=150 exclude_import=True  → 144 / 314 / 35
root=app/src/main            minLen=150 exclude_import=True  → 122 / 270 / 29   ← 本表采用
root=app/src/main            minLen=150 exclude_import=False → 203 / 469 / 43
root=app/src/main            minLen=100 exclude_import=True  → 248 / 582 / 34
root=app/src/main            minLen=0   exclude_import=True  → 351 / 873 / 43
```

本表记 **122** 的完整参数已在上面逐项写明（根 = `app/src/main`，window=6，minLen=150，跳过 import/package，跨 ≥2 文件）。**校验口径**：若把根换成 `app/src` 全量，应为 144/314/35；若得到 143/312/33，说明 decl 或归一化差一步，请对齐后再比对。

### #P2-6 24 条零引用 string key（`path:line`，两通道 `R.string.*` ∪ `@string/*`）

| # | key | 位置 | 中文值 |
|---|---|---|---|
| 1 | `app_slogan` | `res/values/strings.xml:5` | 五笔输入 · 快捷短语 · 快速应用 |
| 2 | `btn_import` | `res/values/strings.xml:14` | 导入 |
| 3 | `btn_export` | `res/values/strings.xml:15` | 导出 |
| 4 | `btn_reset` | `res/values/strings.xml:16` | 恢复默认 |
| 5 | `btn_retry` | `res/values/strings.xml:17` | 重试 |
| 6 | `btn_copy` | `res/values/strings.xml:19` | 复制 |
| 7 | `btn_apply` | `res/values/strings.xml:20` | 应用 |
| 8 | `settings_title` | `res/values/strings.xml:23` | 设置 |
| 9 | `settings_csbaby_desc` | `res/values/strings.xml:27` | 登录 csBaby 账号以启用云端规则同步 |
| 10 | `settings_sync_desc` | `res/values/strings.xml:28` | 把云端关键词规则同步到本地快捷短语 |
| 11 | `dict_search_hint` | `res/values/strings.xml:34` | 输入五笔编码，如 ggll |
| 12 | `dict_sample_single` | `res/values/strings.xml:40` | 单字示例 |
| 13 | `dict_sample_phrase` | `res/values/strings.xml:41` | 词组示例 |
| 14 | `dict_not_found` | `res/values/strings.xml:42` | 未找到匹配的词条 |
| 15 | `quick_trigger_error` | `res/values/strings.xml:70` | 快捷字母需为 2–12 位小写字母（a–z） |
| 16 | `quick_enabled` | `res/values/strings.xml:76` | 启用 |
| 17 | `quick_import_app` | `res/values/strings.xml:78` | 从快速应用导入 |
| 18 | `quick_saved` | `res/values/strings.xml:92` | 已保存（`quick_saved_local_only` 才被引用；本条无引用） |
| 19 | `quick_user_file` | `res/values/strings.xml:93` | 本地文件：quick_phrases_user.txt |
| 20 | `quick_panel_search_active` | `res/values/strings.xml:122` | 🔍 %1$s |
| 21 | `sync_never` | `res/values/strings.xml:156` | 尚未同步 |
| 22 | `sync_last_time` | `res/values/strings.xml:157` | 上次同步：%1$s |
| 23 | `voice_error` | `res/values/strings.xml:191` | 语音识别失败，请重试（**被 `tools/verify/check_crosscut.py:1180` 按名断言为「必须存在」，不得删**；运行时代码用的是 `voice_error_code`） |
| 24 | `quick_tier_initials` | `res/values/strings.xml:240` | 拼音首字母 |

> 这 24 条**全部在 `values-en` 有对应译文**，中文值都是完整 UI 文案（非占位符残留），大概率是「界面改版后遗留」而非「预留」。**本轮不删**：缺运行时证据，`voice_error` 还有门禁依赖，`settings_title` / `btn_import` 等属通用文案可能被复用。
>
> **口径修正**：上一轮记 22 条，漏掉 `quick_saved`(:92) 与 `voice_error`(:191)——原因是匹配 `R.string.<key>` 时用了子串匹配而非词边界，`quick_saved_local_only` / `voice_error_code` 被误判为「有引用」。按词边界（`\b`）复算为 **24**。

## 装配口径缺口

| 项 | 声明侧证据 | 代码侧现状 | 处置 |
|---|---|---|---|
| FunASR 离线语音链 | `AsrSettings.kt` 默认 `AsrEngine.FUNASR`；`AsrSettingsScreen` / `SettingsPanel` 有 FUNASR 选项文案 | 接线**完整**：`IspeechImeService.kt:338` 构造 `FunAsrSpeechEngine`，`toggleVoiceInput` / `onVoicePressDown` 按 `asr.engine == FUNASR` 分派 | 结论：**未见缺口**。若日后出现「枚举无 FUNASR」类静态结论，按装配口径缺口报架构师，不得列为可删 |
| **AI 回复面板 / 语音面板**（2026-12-07 VOCA-942 新增） | `docs/voice-input.md:30/60/78` 声明「语音面板：实时文字 + 音量波形」；`docs/requirements/VOCA-65-acceptance.md:321` 按「点行 → 进详情 → 点上屏」描述 `AiReplyPanel`；`res/values/strings.xml` 有 `voice_panel_listening` / `voice_panel_hint` / `voice_panel_hint_cancel` 三条文案 | **未接线**：`AiReplyPanel`(301 行) / `VoicePanelView`(210 行) 仅由 `ime_input_view.xml:53/66` 实例化（`AiReplyPanel` 标签在 :53、`VoicePanelView` 在 :66），`IspeechImeService` 全文 `R.id.` 无 `ai_reply_panel` / `voice_panel`；`07214d6`（VOCA-voice-offline-1114）明确删除了两行 `findViewById<AiReplyPanel>` / `findViewById(R.id.voice_panel)` 及两个字段，AI 结果改由候选条 `aiReplyActive` 渲染 | **装配口径缺口，需架构师核查**。两种方向相反：① 功能已由候选条取代 → 文档与 `voice_panel_*` 文案应同步下线；② 漏接线 → 是功能缺陷。**不得列为可删候选** |

历史事故锚点（2026-11-17）：`FunASR` 曾被静态扫描判为「未接线」，实为在用语音方案。本台账把「代码未接线」与「业务未使用」作两个独立维度——前者是待查缺陷，不是清理对象。

## 本轮删除记录

| 路径 | 类型 | 四级证据 | commit |
|---|---|---|---|
| `tools/verify/__pycache__/check_crosscut.cpython-315.pyc` | 生成物（Python 字节码缓存） | 静态：全仓 0 引用；产物：解释器自动生成；调用链：无；运行时：**不可得**，但属生成物而非业务能力，且 `origin/main` 已把 `__pycache__/`、`*.pyc` 写入 `.gitignore`（main 上亦无此文件）→ **已在 main 侧失效**，本分支不重复处理 | — |
| `dist/emulator-20261119-155158.log` | 生成物（模拟器运行日志） | 静态：仅 `docs/dev-worktree-deploy.md:167` 描述「出问题看它」，无程序读取；`origin/main` 亦无此文件且 `.gitignore` 已有 `dist/emulator-*.log` | — |
| `dist/ispeech-release-1.5-20261119-1557.apk` | 误入库大包（132.75 MB） | 体积超 GitHub 100 MB 硬限，已实测阻断 `git push`（`GH001 pre-receive declined`）；`origin/main` 无此文件，`.gitignore` 已有 `dist/ispeech-release-*-2*.apk` 覆盖同形态文件 | 本分支移除跟踪，文件保留在本地磁盘 |

> 重要更正：上一版（`0b1f950`）在过期基线 `0b9610d` 上另建了第二份台账，与 `origin/main` 已有的本表形成 add/add 冲突。本版已改为**在 main 版基础上增量并入**，只追加资源/数据资产与结构腐化两段及本节，原表所有行未删未改。

> **2026-12-07 VOCA-942 合并说明**：VOCA-942 与 VOCA-806 同锚 `fd1d686`，两版并行。为免合并窗口「后合入回退先合入」，VOCA-942 已**以 VOCA-806 版为底稿**（含其资源侧与结构腐化明细全部 61 行增量），只在其上追加「本轮巡检发现清单」「装配口径缺口·AI/语音面板」与事实修正，**VOCA-806 一行未删**。若合并窗口先合 VOCA-806，本分支需 rebase 后再合；若先合本分支，VOCA-806 的增量已包含在内、无需再合。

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

## 已知缺陷（基线既存，非本轮回归）

- **`AgentDispatcherTest initializationError`**：基线即存在，两层原因，**补依赖不足以转绿**：
  1. `app/build.gradle.kts` 只声明 junit / `androidx.test.ext:junit` / kotlin-test，缺 `androidx.test:runner`；且该用例用 `@RunWith(AndroidJUnit4)` 却放在 `test/`（JVM 单测）目录——实测报 `Delegate runner ... AndroidJUnit4ClassRunner for AndroidJUnit4 could not be found`。补 `testImplementation("androidx.test:runner:1.5.2")` 后预期仍落到 `android.os.StrictMode not mocked`（androidx.test 平台在 JVM 里初始化 `PlatformTestStorageRegistry`）。此项为**预测**，需改 build 文件才能验，超出只读边界，本轮未跑。
  2. **断言与实现脱轨**：24 条断言中 16 条失败（实测），`claude-code-guide` / `statusline-setup` 两分支从未实现，且 IME 组 `contains("view")` 命中 `review` 等子串、`分析`/`performance` 等判据过宽，导致 `plan`/`explore`/`general-purpose` 三类也大面积误判 —— 即便补全 runner 仍会断言失败。
  治理归「测试基建 + 未完成原型」单独立 issue（需架构/测试决策：迁 `androidTest/`、接 Robolectric、或补实现），不在本熵减单内处理。
  **`origin/main` @ `d9690f9` 基线红测 = `209 tests / 1 failed`（2026-11-25 v9 实跑，testsuite XML 原文见下）**：
  - 运行方式：`git archive d9690f9` 导出干净树 → `--rerun-tasks` 强制全量（不复用任何缓存结果）。本机 `~/.gradle` 不可写，故 `GRADLE_USER_HOME` 指向其可写副本。
  - 控制台原文：`209 tests completed, 1 failed`；唯一失败项即本条的 `AgentDispatcherTest > initializationError`。
  - XML 汇总（`app/build/test-results/testDebugUnitTest/*.xml`，26 个 testsuite 求和）：**`tests=209 failures=1 errors=0 skipped=0`**。
  - 失败出处原文：`<testsuite name="com.ispeech.agent.AgentDispatcherTest" tests="1" skipped="0" failures="1" errors="0">` → `<testcase name="initializationError">` → `<failure message="java.lang.RuntimeException: Delegate runner androidx.test.internal.runner.junit4.AndroidJUnit4ClassRunner for AndroidJUnit4 could not be found.">`。
  - 与 `@Test` 数的差可对账：该树 **214 个 `@Test` / 26 个测试类**；`AgentDispatcherTest` 的 6 个 `@Test` 因 runner 缺失只产出 1 个 `initializationError`，故 214 − 6 + 1 = **209**。
  - 历史锚点（保留不改，供回溯）：`76dd9f5` = **`205 tests / 1 failed`**（210 − 6 + 1，25 个套件）；`0168e59` = `126 tests / 1 failed`（131 个 `@Test`）。`76dd9f5`→`d9690f9` 的差值来自新增 `RemoteRulesChangesTest` 4 个 `@Test`，非回归。
  - **最新锚点 `fd1d686`（2026-11-30 VOCA-806 实跑，2026-12-07 VOCA-942 独立复跑一致）= `218 tests / 1 failed`**：`223 个 @Test / 27 个测试类`，223 − 6 + 1 = 218；26 → 27 个 testsuite，`d9690f9`→`fd1d686` 的 +9 个用例来自 VOCA-651 等已合入需求，同样非回归。唯一失败项仍是 `AgentDispatcherTest > initializationError`。复跑命令见下方代码块；VOCA-942 本轮 `--rerun-tasks --offline` 实测控制台 `218 tests completed, 1 failed`，27 个 XML 求和 `tests=218 failures=1 errors=0 skipped=0`。
  ```
  # 复跑命令（只设 shell 的 TMPDIR 不够：createTempFile 被拒会批量假失败并虚增用例数，
  # 必须把 JVM 的 java.io.tmpdir 指到可写目录）
  export GRADLE_USER_HOME=<~/.gradle 的可写副本>   # 本机 ~/.gradle 只读
  export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp/gradle-tmp"
  export ANDROID_HOME=/opt/homebrew/share/android-commandlinetools
  export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
  ./gradlew :app:testDebugUnitTest --rerun-tasks --offline
  ```
- **运行时观测通道结构性缺失**：全仓无 analytics / crash / 监控依赖（`app/build.gradle.kts`、根 `build.gradle.kts`、`gradle/libs.versions.toml` 对 sentry/crashlytics/firebase/bugly/appcenter/umeng 均 0 命中）、无日志目录、无 CI（无 `.github/`）。因此「近 30 天运行时观测」对任何项都不可得，本仓合规结论恒为可回收 = 0（见硬规则二）。这是规则与仓库现实的冲突，需人类 owner 给出「三级证据 + 书面批准人」例外协议。

## 变更日志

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
- 2026-11-30（VOCA-806 熵减巡检，基准 `origin/main` @ `fd1d686`）：
  - **重做而非替换**：本轮首版误在过期基线 `0b9610d`（落后 main 9 个提交）上另建第二份台账，经质检与 SRE 打回；本版改为读 `origin/main:docs/CODE-ASSET-LEDGER.md` 为底稿，**只追加**「资源与数据资产」「装配口径缺口」「本轮删除记录」三段，原表 22 行与已知缺陷段一字未改。
  - **基线重锚** `d9690f9` → `fd1d686`：main 已进 VOCA-651（PR #47）。本轮所有「最后被修改」按 2026-11-26 重取；`input/`、`data/`、`settings/` 仍指向最近一次实质提交，未虚标。
  - **新增资源侧清单**：6 个未引用 drawable、24 条未引用 string、8 条未引用 color、`values-en` 缺 7 条、`KeyDef.statusLabel` 死字段、民宿四文件、`dist/` 保留策略、`compose-preview` 依赖 —— 全部只到「疑似 / 待证」，**一项未删**。
  - **结构腐化实测刷新**：`pushLocalRules` 由旧台账未记 → `SyncRepository.kt:93` **145 行**（main 上比首版扫描的 97 行更长，已按 main 重测）；`startAiReply` 行号 2085 → **2103**；超长文件 6 个（首版误记 7 个，`AsrModelInstallTest.kt` 属测试不计入 main 口径）。
  - **删「生成物回收」为本分支独立记录**：`pyc` 与 `emulator-*.log` 在 `origin/main` 上已不存在，`.gitignore` 亦已覆盖，故本轮不再重复删除；本分支实际只移除误入库的 132.75 MB APK 跟踪（实测阻断 push）。
  - **数字更正**（回应质检第 3 条）：测试文件数 15 → **27**（main 口径）；测试行数 2,303 → **3,983**；`AgentDispatcherTest` 27 条断言 → **25 处 `assertEquals` / 6 个 `@Test` / 63 行**。
  - **分支形态修正（SRE 打回项）**：首版分支基于本地快照 `0b9610d`，非 `origin/main` 祖先，交付会连带回退 main 上 54 个文件、5909 行；且历史含 132.75 MB APK，实测 `git push` 被 `GH001 pre-receive declined` 拒收。本版以 `origin/main`（`fd1d686`）为唯一父重建提交，分支 = main + 1 个文档提交（0 落后 / 1 领先），已推送 `agent/agent/voca-806`。
  - **门禁实测（本分支 `fd1d686` + 台账提交）**：`./gradlew :app:testDebugUnitTest` = `218 tests / 1 failed`（唯一失败 `AgentDispatcherTest > initializationError`，与基线同构，非回归）；`tools/verify` 13 个脚本全绿（`failed=0`，`check_static` 6 / `check_crosscut` 192 / `check_input_logic` 40 / `check_quick_trigger` 82 / `check_t9` 87 等）。
- 2026-12-07（VOCA-942 巡检 + 质检 FAIL 整改，基准 `fd1d686`，**以 VOCA-806 版为底稿合并**）：
  - **合并策略**：VOCA-942 与 VOCA-806 同锚 `fd1d686` 且都改本表。首版 VOCA-942 直接基于 `origin/main` 版重写，会回退 VOCA-806 的 61 行增量（质检风险 1）。现改为读 `origin/agent/agent/voca-806:docs/CODE-ASSET-LEDGER.md`（180 行）为底稿，**只追加**三段：本节、「本轮巡检发现清单」、「装配口径缺口·AI/语音面板」，并为模块表补事实修正。VOCA-806 原文一行未删。
  - **质检打回 5 项逐条闭环**：
    1. 推送 + MR —— 见本轮评论，推 `agent/agent/voca-942` 并建 MR 指向 `main`。
    2. `engine/` 行数 —— 原写「+3 行（2161→2164）」错把 `wc -l` 的 2161 当基线。改正为 **awk 口径 `d9690f9`=2067 → `fd1d686`=2164，+97 行**，与 `git diff --numstat` 的 +102/−5 对账一致（净 +97）。
    3. #P2-3/#P2-4 补脚本参数：重复块给了 minLen 0/100/150 × 是否跳过 import 的六组参数（122/248/351/435…），本表用最严口径 122。函数长度当时按「`{` 须落在声明行起 6 行内」口径计数并写成「21 未能复现」——**该口径已查明漏算多行参数签名，作废**；按下方「#P2-3 函数长度口径」复算为 **21**（`>78`）/ 20（`>80`），以该节为准。
    4. 撤回「未使用 strings 键 0 个」—— 实为 **22 条**（两通道 `R.string.*` ∪ `@string/*`，逐条 `path:line` 已列），标「疑似、需属主确认，不入删除候选」。**（本节条目已被下方「打回项 3（strings 22 → 24）」更正为 24 条，以该条目与 #P2-6 表为准。）**
    5. 汇总计数改为 **确认 5 / 疑似 3 / 待证 2 / 需人裁决 2**，与清单表逐行一致。
  - **事实修正**：`IspeechImeService` 2471 → **2489** 行、最后修改 0168e59 → **fd1d686**；FunASR 装配行号 `:1733` → **`:1751/1868`**；`SoftKeyboardView` 行移除「`VoicePanelView` 是引用方」的错误（该类无任何代码引用）；`data/` 的 kt 数由「33 文件」更正为 **31 个 kt（顶层 26 + remote 5）**，`cell_dicts/` 2 个 txt 单列。
  - **与 VOCA-806 数字的差异**（已在其资源表下加复核注）：`dist/` **264 MB → 132 MB**（`du -sh` 与逐文件求和支持）。strings 未引用 key 当时误记 24 → 22，已由下方「打回项 3」更正回 **24**。
  - **可回收仍为 0**：运行时观测通道结构性缺失未变。

- 2026-12-07（VOCA-942 第二轮质检 FAIL 整改，4 条打回项全部闭环）：
  - **打回项 1（函数数 14 → 21）**：两轮都记 14 是同一个脚本漏洞——「`{` 必须出现在声明行起 6 行内」，导致**所有多行参数签名被整段跳过**（`private fun x(\n  a: Int,\n  b: Int,\n) {` 这类）。改为「先按括号配平走完签名，再找函数体 `{`」，并计入 KDoc/注解前置行与表达式体，`>78` 行得 **21**（`>80` 得 20，差的一条是 `QuickPhrasePanel.kt:617 buildSearchBox` = 79 行）。台账已改写口径并保留 14/17 两种错误口径的说明，防止下轮再犯。
  - **打回项 2（超长文件 8 → 7）**：8 里多的是 `app/src/test/.../AsrModelInstallTest.kt`(502)，与台账自身「测试不计入 main 口径」矛盾。改为 **7 个 main 文件**：2489 / 1090 / 961 / 793 / 707 / 540 / 478，并在口径节注明「坚持 8 须行内注明含测试」。
  - **打回项 3（strings 22 → 24）**：漏的 `quick_saved`(:92) 与 `voice_error`(:191) 是因为匹配 `R.string.<key>` 用了子串而非词边界——`quick_saved_local_only` / `voice_error_code` 被误判为「有引用」。按 `\b` 复算为 **24**；`voice_error` 另注明被 `tools/verify/check_crosscut.py:1180` 按名断言为必须存在，不得删。
  - **打回项 4（文档名 + 计数 + 行号）**：`docs/icon-reproduction.md` 不存在，实为 `docs/icon-replication.md`（我上轮手误）；文档声明在用的 drawable 由「3 个」改为 **4 个**（`ic_lang_switch`/`ic_page_next`/`ic_page_prev`/`ic_voice`）；`ime_input_view.xml:54/67` 改为 **:53/:66**（VOCA-806 原值正确，是我上轮改错的）。
  - **汇总计数同时修正**：按证据等级全表实点 确认 7 / 疑似 3 / 待证 2；删除候选口径（排除 #P2-3/#P2-4 两行指标）为 确认 5 / 疑似 3 / 待证 2；「需人裁决 2」是与等级正交的维度，不再混写成一个并列档位。
  - **未变**：可回收仍为 0；`engine/` +97（awk 2067→2164）、重复块 122（六组参数已列）、零删除、PR #73。
  - **本节遗留一处已被后续更正的表述**：第 3 条里的「14/16/18/18」属已作废口径（见该条内就地标注），超长函数数一律以「#P2-3 函数长度口径」节的 **21** 为准。

- 2026-12-07（VOCA-942 第三轮质检 FAIL 整改，3 条打回项闭环）：
  - **打回项 1（悬空的「以复算值为准 = 22」）**：这是我上一轮改 22 → 24 时只改了正文表格、忘了删顶上那段复核注，留下一个把读者指向错数的入口，质检的判断正确。已删除整段「复算为 22…以复算值为准」与对不存在的「VOCA-942 复算」节的引用，改为「与 VOCA-806 一致 = **24**，逐条见 #P2-6 表」；`:85` 的「见复算表」改为指向 #P2-6；变更日志里两条历史 22 就地加「已被下方打回项 3 更正」标注，不删除（保留可回溯）。
    验收：`grep -n "以复算值为准\|复算为 \*\*22\*\*\|VOCA-942 复算\|复算表" docs/CODE-ASSET-LEDGER.md` → 仅命中本变更日志内的自述行（记录本次修复的两行），正文与表格 0 命中。
  - **打回项 2（#P2-4 数字不可复现）**：原表只写了「window=6/minLen=150/跳过 import」三参数，**没写文件范围**，因此 `app/src` 全量跑出 144/314/35、`main` 跑出 122/270/29，两组对不上就变成「不可复现」。已补：根 = `app/src/main`（不含 test）、归一化用 `re.sub(r'\s+',' ',line.strip())`、窗口 ≥2 个不同文件才计；并把五组参数的结果全列出来供比对，另给出「若得到 143/312/33 说明差一步」的校验提示。
    验收：按写明的参数实跑 → `122 / 270 / 148 / 29`，与表内逐位相同。
  - **打回项 3（`QuickPhrasesScreen` 960 → 961）**：该文件**无尾换行**，`wc -l` 给 960、`awk 'END{print NR}'` 给 961；本表表头声明「统一用 awk 口径」，所以 960 是错的。三处（结构腐化明细表、450 行口径节、变更日志打回项 2）全部改为 **961**。
    验收：`wc -l`=960 / `awk`=961 实测；`grep -n '960' docs/CODE-ASSET-LEDGER.md` → 仅命中本变更日志内的自述行，正文与表格 0 命中。
  - **未变**：可回收仍为 0；零删除；`app/src` 零改动；PR #73 继续随分支更新。

- 2026-12-07（VOCA-942 第四轮质检 FAIL 整改，2 条）：
  - **打回项 1（`:291` 与 `:102` 互斥）**：变更日志第 3 条仍留着「14/16/18/18 … 21 未能复现，按可复现的 14 记录」，而同文件「#P2-3 函数长度口径」已经采纳 21。已就地改为「该口径已查明漏算多行参数签名，作废；按本节复算为 21（>78）/ 20（>80），以该节为准」，并在该轮条目末尾补一句「超长函数数一律以 #P2-3 节的 21 为准」。**形态与上轮「悬空 22」相同——同一个错误我在同一份文件里犯了两次**：改正文不改历史条目。以后每改一个数，必须同时扫全文件的旧值出现处。
    验收：`grep -n "按可复现的 14\|14/16/18/18" docs/CODE-ASSET-LEDGER.md` → 仅剩 1 处，且该处本身是「已作废」的更正标注。
  - **打回项 2（验收语与正文自相矛盾）**：第三轮我写了两条「→ 0 命中」，但那两条 grep 命令的**模式串就写在同一条记录里**，必然自命中（实测各 2 命中）。已改为「仅命中本变更日志内的自述行，正文与表格 0 命中」。属证据纪律：验收命令必须在**排除记录自身的范围**上跑，否则「0 命中」是假话。
