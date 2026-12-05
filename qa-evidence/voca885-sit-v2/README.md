# VOCA-885 v2 部署 SIT + 巡检（2026-12-05T17:38–17:45 CST / 09:38–09:45Z）

## 交付包（本任务分支自建）

| 项 | 值 |
|---|---|
| 分支 / commit | `agent/sre/voca-885` @ `020e033`(885 v2) + `fe98748`(883) + 本证据提交 |
| 包 | `ispeech-sit-voca885-vc11-20261205-1738.apk` |
| 落点 | `~/ispeech-artifacts/ispeech-sit-voca885-vc11-20261205-1738.apk` |
| sha256 | `c474493cc944043e5a66d013e67a9df6fbc5fed0668b3eb9784310e6552a9b65` |
| versionCode / versionName | `11` / `1.5` |

**与 09:18Z 那条 vc11 的关系**：`e2fb7b5d…` 那个包是在临时树里合并的，未落到任何分支（`git ls-remote`
只有 `fix/voca-885-learning-gate-v2@4958387`，没有合并提交）。本轮把 v2 + 883 正式落到本任务分支并重建，
内容一致但**字节不同**（`c474493c…`），旧 sha `e2fb7b5d…` 作废。

## 部署

```
$ adb -s emulator-5572 install -r app-release.apk
Success
$ adb -s emulator-5572 shell dumpsys package com.ispeech.ime | grep versionCode
    versionCode=11 minSdk=26 targetSdk=34
$ adb -s emulator-5572 pull <pm path>/base.apk && shasum -a 256 base.apk
c474493cc944043e5a66d013e67a9df6fbc5fed0668b3eb9784310e6552a9b65   ← 与交付包逐字一致
$ adb -s emulator-5572 shell settings get secure default_input_method
com.ispeech.ime/com.ispeech.input.IspeechImeService
```

层：**SIT = Android 模拟器实例**（`ro.kernel.qemu=1`，AVD `w885` 克隆自 `voca885_sit`，android-34 arm64-v8a）。
**不顶替真机**：真机 `UDTGK22212000004` 本轮实测不在线（见下），AC-3.8 真机复跑仍归 VOCA-657。

## AC-3.8 正反两例（`run_ac38.sh`，设备侧写 DataStore 单键驱动）

反例（`learning=false`）→ **pass**
```
prefs  0a0e 0a08 6c65 6172 6e69 6e67 1202 0800 = learning=false
logcat 12-05 17:41:36.753 D/IspeechIme( 7072): phrase_learn skipped reason=disabled cached=false persisted=false gate=skip_disabled
dict   before 1 行 → after 1 行（无新增）
```

正例（`learning=true`）→ **pass**（功能未被关死）
```
logcat 12-05 17:41:56.612 I/IspeechIme( 7431): phrase_learn commit code=klqt text=喂猫 cached=true persisted=true gate=write
dict   1 行 → 4 行：klge 喂 / qtal 猫 / klqt 喂猫
```

### UI 开关真机链路（不是只改文件）
设置 → 键盘与输入 → 「用户词频学习」点一次：层级 `checked=true→false`，盘上
`preferences_pb` 同步写 `learning 1202 0800`。见 `settings/p4-learning-*.png/xml`。

### 未取到的一次读数
在 UI 关掉开关后复跑同操作，`phrase_learn` 一条都没打、宿主框收到 `klgeqtal` 原文 —— 该 run 里
输入法被设置页切走后未重新绑定（`mCurMethodId` 曾回落到 LatinIME），属**测法失效不是代码问题**，
故不据此判 pass/fail；上表两例是在确认 `mInputShown=true` 且 `mCurMethodId` 为本 IME 的前提下采到的。

## 门禁

| 项 | 读数 |
|---|---|
| `:app:testDebugUnitTest` | 242 tests, 1 failed（唯一 `AgentDispatcherTest`，main 基线既有、issue 已豁免）；新增 20 例全绿 |
| 静态八项 | static 6/0、input_logic 40/0、t9 87/1w、stats 53/0、phrase_usage 31/0、pinyin 66/0、crosscut **194/0**、quick_trigger 82/1w |
| `check_dist_manifest` | 7/0 |
| 版本显示门禁 | `passed=3 failed=0 warned=0`（包管理器 / 主页 / 关于页均 1.5） |
| 界面巡检 | 设置 7 项菜单与 vc9 基线一致、0 缺失；用户词频学习开关在列表内 |

`check_crosscut` 本轮修了一处**断言漂移**：原断言要求源码有 `isSelfCausedSelectionChange(...)`，
883 已把它换成 `shouldInterruptOnSelection(...)`，旧断言会把正确代码判红。改为两者任一即可。

## 真实 Chrome 巡检

Chrome 158.0.8127.108（`channel=chrome`），本产品唯一联网面 `api.agentai0.com`：

| 端点 | HTTP | pageerror |
|---|---|---|
| `/` | 404 | 0 |
| `/api/v1/health` | 404 | 0 |
| `/api/v1/platform/status` | 404 | 0 |
| `/api/auth/login` | 404 | 0 |
| `/api/sync/all` | 404 | 0 |
| `/api/ai/generate` | 405 | 0 |

与 05:16Z 的 vc9 基线逐项一致（404/405 是后端未实现路由，非本次回归）。
注：headless Chrome 需 macOS 系统临时目录写 socket，沙箱下必须放宽才能起（`Failed to create socket directory`）。

## 未闭环

**真机 AC-3.8 未验** —— 本轮 `adb devices -l` 0 条、`ioreg -p IOUSB -l -w 0` 无 HUAWEI/12d1、
`adb mdns services` 空。包已在 `~/ispeech-artifacts/`，真机回线后直接装 vc11 复跑。

## 回滚

`adb -s emulator-5572 install -r ~/ispeech-artifacts/ispeech-sit-voca885-vc9-20261205-1307.apk`（回 vc9）。
代码回滚：revert `020e033`（v2）与 `fe98748`（883）。
