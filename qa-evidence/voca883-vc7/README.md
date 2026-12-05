# VOCA-883 vc7 重出包 + SIT 重部署 + 巡检（2026-12-05 11:25–11:45 CST / 03:25–03:45Z）

前置：本单 03:21Z 被人类/项目经理从 `sit_accept` 退回 `in_progress`，原因是上一轮交付包
`ispeech-sit-voca883-20261204-2341.apk`（`b6f0c267…`）为 `versionCode=5 / 1.5`，而真机
`com.ispeech.ime` 已装 `versionCode=6 / 1.6`，`adb install -r` 报 `INSTALL_FAILED_ABORTED`、
设备弹窗「系统已存在更高版本，无法安装」，`-r -d` 同样被拒。

本轮**只改版本号**，不动业务代码、不动 AC，未合并 main、未部署生产。

层：**模拟器层（`ro.kernel.qemu=1`），不顶替真机**。真机 AC1–3 与装机段仍归 VOCA-657。

## 包与环境

| 项 | 值 |
|---|---|
| 交付包 | `ispeech-sit-voca883-vc7-20261205-1131.apk`（仓库根，`.gitignore` 的 `ispeech-*.apk` 规则下不入库） |
| sha256 | `1b53fcefb24457504c166f46b5334733000523a9a123311a22e453ad3666ba0b` |
| versionCode | **7** |
| versionName | `1.5` |
| 签名 | `CN=iSpeech Prototype`，SHA-256 `70b4f4a2…0cf2ac7`（与上一轮 vc5 交付包同证书，故可 `-r` 覆盖升级） |
| 分支 / commit | `agent/sre/voca-883`，交付 commit 见分支 HEAD |
| 唯一代码改动 | `app/build.gradle.kts`: `versionCode 5 → 7`（+2 行注释） |
| 设备 | `emulator-5560`（sdk_gphone64_arm64 / Android 14 / API 34 / 1080×1920 @ 480dpi） |
| 默认 IME | `com.ispeech.ime/com.ispeech.input.IspeechImeService` |

> 为什么出 release 变体而非 debug：debug 变体用 `CN=Android Debug` 签名，与 SIT 上已装的
> release 签名包证书不同，`install -r` 会被 `INSTALL_FAILED_UPDATE_INCOMPATIBLE` 拒；
> 而卸载重装会破坏 SIT 既有用户词库/设置态。改用仓库 `keystore/ispeech-release.jks`
> 与上一轮同证书，实现原地覆盖升级。

## 出包自验（原命令 + 输出见 `deploy-readings.txt`）

| 判据 | 读数 |
|---|---|
| `aapt2 dump badging` | `versionCode='7' versionName='1.5'` |
| `unzip -p <apk> 'classes*.dex' \| strings \| grep -c shouldInterruptOnSelection` | **1**（≥1 达标；debug 变体 2，release 收缩后 1） |
| `... \| grep -c phrase_learn` | 5（与真机失败时基线一致） |
| `shasum -a 256` | `1b53fcef…3666ba0b` |
| 设备回拉 `base.apk` sha256 | 同上，逐字一致 |
| `dumpsys package` | `versionCode=7` / `versionName=1.5` / `lastUpdateTime=2026-12-05 11:30:34` |

## AC-3.4 复跑（vc7 构建，`smoke/`）

* `c1-r01..03.log` — AC-3.4① 连拼两字、不动光标：**commit 3/3、`reason=interrupt` 0**；
  对应词库条目逐轮落盘（`klqt 喂猫` / `klmm 喂山` / `klii 喂水`，见 `smoke/user_dict-c1-*`）。
  **口径更正（本轮实读）**：`c1-before-r01/r02/r03` 三份原文均为
  `No such file or directory` ⇒ 这 3 轮**不是**同会话不清库连续跑，不能据它宣称覆盖了
  「词库增长后的去重与写盘路径」；该形态由 `qa-evidence/voca883-sit/r3-smoke/ac1/`
  （同一 pid 10574、词库 1→22 行）覆盖，真机轮仍须按 VOCA-657「同会话不清库」口径重跑。
* `c2-r01..02.log` — AC-3.4② 首字后 MOVE_HOME 真移光标、等 0.9s 再拼第二字：
  **`reason=interrupt` 2/2、任何 commit 0**，词库 `klqt` 零新增。
* AC-3.4③（切短语面板再切回）：本轮**未取得面板打开读数** —— 工具栏「短语」键在本轮
  坐标探测中未命中，`panel_opened=False`，该用例本轮不计入结论；判据未变，
  r2/r3 两轮在上一交付包上的 3/3、2/2 通过仍成立（见 `qa-evidence/voca883-sit-r2/`）。
  **补充**：`voca883-sit/r3-smoke/ac3/` 的 `case3-0*.log` 均为 1 字节空文件，
  只能作「面板已打开（截图在）」的旁证，不能作「无 commit 日志」的判据；
  该用例须在真机复跑时重新取证。

## 发布巡检

### 1. 真机界面（模拟器层，设置侧 5 页，`settings/`）

| 页面 | 结果 | 菜单/元素清单 |
|---|---|---|
| 设置首页 | PASS | 引擎与词典、键盘与输入、Quick Phrases、csBaby 账号与同步、输入统计（**5 项**，与基线一致，0 缺失；`版本 v1.5`） |
| 键盘与输入 | PASS | 中文输入法（拼音/全拼简拼、五笔 86）、键盘高度（紧凑 46dp / 标准 52dp / 加高 58dp） |
| 键盘与输入（下滚） | PASS | 候选显示数量（5/7/9）、输入行为（震动反馈…） |
| 引擎与词典 | PASS | Dictionary Summary 165599 entries / 114116 codes / 75034 单字 / 90565 词组；规则开关 3 项；Wubi Dictionary |
| Quick Phrases | PASS | 搜索框、Smart search 0 total、Local/Remote 文件、Import CSV、从远程同步、Save & Sync |

控制台：`logcat` 无 `FATAL EXCEPTION` / `NPE` / `ANR in`。

### 2. 真实 Chrome 巡检（`chrome/`）

**口径说明（必须写下）**：本产品是 Android 输入法，仓库内 **0 个 `.html`、0 处 `WebView`、
0 个前端工程**；SIT 是 Android 模拟器实例，不存在可「逐页」巡检的 Web 站点。因此 Chrome
只覆盖本包唯一联网面 —— `BuildConfig.API_BASE_URL = http://api.agentai0.com`（csBaby 后端）。
用 `channel: 'chrome'`（Google Chrome 158，headless）逐 URL 打开、采集 HTTP/正文/控制台/截图。

| 路径 | HTTP | 渲染 | 控制台 | 结论 |
|---|---|---|---|---|
| `/` | 404 | HTML 非空 | 1 条 resource 404 | 后端根不可浏览（非产品面） |
| `/api/v1/health` | 404 | HTML 非空 | 1 条 | **未实现**（README 未承诺该端点） |
| `/api/v1/platform/status` | 404 | HTML 非空 | 1 条 | **未实现** |
| `/api/auth/login` | 404 (GET) / 404 (POST) | HTML 非空 | 1 条 | **未实现** |
| `/api/sync/all` | 404 (POST) | HTML 非空 | 1 条 | **未实现** |
| `/api/ai/generate` | 405 (GET) / 401 (POST) | JSON `{"error":"Method not allowed"}` / 401 | 1 条 | **在线**：GET 方法不允许、POST 需鉴权，属预期 |

结论：Chrome 侧**无白屏、无 JS pageerror**；4xx 全部来自后端未实现的路由或方法/鉴权预期行为，
非本次发布引入。**不判发布失败**，但需登记风险（见下）。

### 3. 版本显示门禁

`python3 tools/deploy/check_version_display.py -s emulator-5560` → `passed=2 failed=0 warned=1`
（包管理器 1.5 / 主页 1.5 一致；「关于智语」入口本轮未定位，该项未判定，非失败）。

## 未证 / 风险

1. **真机装机与 AC1–3 仍未取**：本轮 `adb devices -l` 只有 `emulator-5560`，无 USB 真机枚举；
   装机段与真机判据归 VOCA-657，等真机回线。**vc=7 已高于真机现装 vc=6，具备覆盖升级条件**。
2. **后端契约与 README 不符**：README §228–232 声称的 `/api/auth/login`、`/api/sync/all`
   实测 404，仅 `/api/ai/generate` 在线（GET 405 / POST 401）。属既有后端状态，非本次改动，
   建议单开 issue 给后端核对契约（本单不改）。
3. **AC-3.4③ 本轮未取读数**（面板键未命中）；判据与既有证据不变，需在真机复跑时一并补。
4. 本次**零环境配置变化**（仅版本号常量），无配置项增删改。

## `source=word_candidate` 归因（质检打回项 3 的去向）

真机 `01a24441` 报的失败形态是：

```text
D IspeechIme: phrase_learn skipped reason=interrupt count=3 source=word_candidate first=件 second=阿
```

本仓库代码对该形态有确定解释，**不是光标误判**：

| 事实 | 依据 |
|---|---|
| `source` 由 `sourceOf()` 判定，只有 `kind==WUBI && 码点数==1` 才是 `single_char` | `IspeechImeService.kt:1169-1174` |
| `WUBI` 只在 `WubiEngine.candidates()` 里由 `!entry.isPhrase` 产出 | `WubiEngine.kt:237` |
| `entry.isPhrase` 来自码表第 4 列 `p`；`wubi86.dict` 中「件」「阿」两字均为 `s`（单字） | `WubiEngine.kt:63`；`awk '$2=="件"\|$2=="阿"'` 实测 |
| 任何 `source != SINGLE_CHAR` 的上屏都会 `skipIfPending(INTERRUPT)` 并清掉上一跳 | `PhraseLearningTracker.kt:onCommit` |

⇒ 真机那次点中的候选**不是** `WUBI` 档单字，而是 `WUBIPHRASE` / `PINYIN` 等其它档位
（该机默认拼音态，`kind=PINYIN` 一律归 `word_candidate`）。即：

- 883 原定根因（两次单字上屏被 `onUpdateSelection` 误判成中断）**在本轮真机上未复现**；
- 卡住 AC-3.4① 的是**用例没点中首屏单字候选**（或该码首屏本就被词组占满），
  属 VOCA-657 用例选取问题 + 缺一条 `candidate.kind` 原始档位日志，**不是本单学习链路缺陷**。

**去向**：已单开 **VOCA-884**（id `01a2445d-f8d4-7539-b97e-06080b000aa2`，
「词组学习日志缺原始候选档位：source=word_candidate 无法归因到 WUBIPHRASE/PINYIN」），
派给前端工程师，只加 `candidate_kind=` 日志、不改行为；VOCA-657 真机复跑时按该日志
把用例收紧到「必须点到 `kind=wubi` 的单字候选」。本单**不改代码**——
因为改了就得重出包、sha 对拍全部作废，而质检要的正是 vc7 包的 sha 对拍；
加日志属另一单的取证增强，不塞进本次交付。