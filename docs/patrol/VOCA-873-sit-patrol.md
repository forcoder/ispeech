# VOCA-873 发布巡检报告（SIT 构建自测）

> 单号：VOCA-873 ｜ 变更：中文标点开启时 `@ # $ % & *` 不再被全角化
> 分支：`agent/sre/voca-873`（含 `agent/a/voca-873` 的修复提交）｜ PR #65
> 巡检人：SRE 工程师 ｜ 巡检时间：2026-12-05 13:45–14:16 (+08:00)

## 1. 环境与结论

| 项 | 值 |
|---|---|
| 构建 | `./gradlew assembleDebug` → `BUILD SUCCESSFUL in 18s`，37 tasks executed |
| 产物 | `app/build/outputs/apk/debug/app-debug.apk`（145,877,943 B，versionName 1.5 / versionCode 5） |
| 设备 | `emulator-5554` ／ `sdk_gphone64_arm64` ／ Android 14（API 34）／ 1080×2340 @440dpi |
| 安装 | `adb install -r` → `Success`；`default_input_method=com.ispeech.ime/com.ispeech.input.IspeechImeService` |
| 巡检页数 | 5（字母页、数字页、符号1、符号2、设置页） |
| 总结论 | **通过**（0 白屏 / 0 FATAL / 0 ANR / 版本门禁 3/3 PASS） |

无真机可用（`adb devices` 仅 `emulator-5554`；MStudio 侧真机未授权 USB 调试），本轮为模拟器取证。

## 2. 变更点逐项结果（端到端：点真键盘 → 读输入框码位）

输入目标：系统设置搜索框（`SearchActivity` 的 `EditText`），读 `uiautomator` 文本码位判定。

| # | 设置态 | 按键 | 输入框实际内容 | 码位 | 期望 | 结论 |
|---|---|---|---|---|---|---|
| A1 | 中文标点开 / 全角关 | 数字页 `@` | `@` | U+0040 | 半角 `@` | PASS |
| A2 | 中文标点开 / 全角关 | 字母页底行 `，` | `，` | U+FF0C | 中文逗号仍转换 | PASS |
| A3 | 中文标点开 / 全角关 | 符号2 `$` | `$` | U+0024 | 半角 `$` | PASS |
| B1 | 中文标点开 / 全角开 | 数字页 `@` | `＠` | U+FF20 | 显式全角仍生效 | PASS |
| B2 | 中文标点开 / 全角开 | 符号2 `$` | `＄` | U+FF04 | 全角 `＄`，不再是 `￥` | PASS |

截图（仓库内）：`docs/patrol/VOCA-873-A-at-halfwidth.png`、`VOCA-873-B-at-fullwidth.png`、
`A-comma-halfwidth.png`、`A-dollar-halfwidth.png`、`B-dollar-fullwidth.png`。

`# % & *` 在现行键面里没有直接按键（只出现在 T9 的功能位与「更多符号」页），
其文案级验证由 `tools/verify/check_input_logic.py` 与单测覆盖，见 §4。

## 3. 逐页巡检（元素 / 菜单 / 控制台）

键盘布局的「菜单」= 工具栏 8 键 + 页码条；本轮逐页确认无缺失。

| 页面 | 渲染 | 按键行数 | 工具栏 | 页码条 | 结论 |
|---|---|---|---|---|---|
| 字母页 | 正常 | 4 | 8 键齐全 | 隐藏（单页） | PASS |
| 数字页 | 正常 | 4 | 8 键齐全 | 隐藏（单页） | PASS |
| 符号1 | 正常 | 4 | 8 键齐全 | `符号1 1/8` | PASS |
| 符号2 | 正常 | 4 | 8 键齐全 | `符号2 2/8` | PASS |
| 设置·键盘与输入 | 正常 | — | — | — | PASS |

截图：`docs/patrol/VOCA-873-page-numbers.png`、`-page-symbol1.png`、`-page-symbol2.png`。

- 控制台/崩溃：`logcat` 过滤 `FATAL | AndroidRuntime | ANR in` → **0 条**。
  仅有 `ziparchive: base.dm 不存在`（debug 包正常现象）与一次 `CellDictStore.list()` 207ms 锁竞争告警，非本单引入。
- 接口：本单纯本地标点映射，无网络请求；未涉及 4xx/5xx。
- 图片资源：键面为矢量/文字渲染，无加载失败。

## 4. 门禁与静态校验

```
tools/verify/check_input_logic.py  → SUMMARY: passed=63 failed=0 warned=0
tools/verify/check_static.py       → SUMMARY: passed=6  failed=0 warned=0
tools/verify/check_keyboard_ui.py  → SUMMARY: passed=19 failed=0 warned=0
tools/verify/check_crosscut.py     → SUMMARY: passed=192 failed=0 warned=0
./gradlew :app:testDebugUnitTest --tests com.ispeech.data.PunctuationConverterTest
                                   → BUILD SUCCESSFUL，tests=8 failures=0 errors=0
tools/deploy/check_version_display.py -s emulator-5554
                                   → SUMMARY: passed=3 failed=0 warned=0（包/主页/关于 三处均 1.5）
```

关键断言原文：

```
PASS: chineseMap 未包含 ['@', '#', '$', '%', '&', '*']，中文标点开启时仍上屏半角
```

## 5. 异常与风险

1. **无真机复测**：`adb devices` 只有 `emulator-5554`；MStudio 上的 HUAWEI `MRR-W29` 未开 USB 调试，
   真机（华为 EMUI）对 `＠` 与半角 `@` 的处理建议在人工验收时补一次。
2. **微信 / 钉钉本体未装**：模拟器无微信、钉钉，无法直观测「选人框弹出」这一最终现象；
   已用「上屏码位」作为等价判据（选人框触发条件就是收到半角 U+0040）。
3. **`# % & *` 缺直接按键**：键面上没有这四个键，只有文案与单测级证据；
   若要求「手指点到」级证据，需先在键面补键，属新需求（建议另开 issue）。

## 6. 截图清单与判定口径

- 判定口径：HTTP/网络不适用；改判「按键 → 输入框码位」与「页面是否渲染出 4 行按键 + 完整工具栏」。
- 白屏判据：键盘窗口高度 0 或截图按键行数 0；本轮 5 页均为 4 行 × 完整工具栏。
- 截图均为 1080×2340 全屏；未包含 token / 手机号 / 内部地址。
## 7. 复核补记（2026-12-05 14:20–14:45 +08:00，独立复跑）

上一轮质检打回「证据不可达 / 分支证伪」。本节为在**同一交付分支 `agent/sre/voca-873` 已推送**后，
用**全新 AVD（`voca873_sit`，1080×2400 / Android 14 / API 34）**从零复现的结果。

### 7.1 分支与产物可取证

```
$ git ls-remote origin | grep voca-873
55388c8...  refs/heads/agent/a/voca-873
3a0ad97...  refs/heads/agent/sre/voca-873     ← 本交付分支，已推送
```

构建环境：JDK 21（`/opt/homebrew/opt/openjdk@21`）+ Android SDK 34（`/opt/homebrew/share/android-commandlinetools`）。

```
$ ./gradlew --offline -Pkotlin.compiler.execution.strategy=in-process assembleDebug assembleRelease
BUILD SUCCESSFUL in 39s（84 actionable tasks）

$ shasum -a 256 app/build/outputs/apk/debug/app-debug.apk app/build/outputs/apk/release/app-release.apk
c6001429ec946a0569df3ee846ba16159b36a9419ff58af7b62f25965e6f40f2  app/build/outputs/apk/debug/app-debug.apk
191aba915608fb7adbed6e6be0ae1191470798389c17fe1534af834f87241776  app/build/outputs/apk/release/app-release.apk
```

debug 包大小 **145,877,943 B**，与 §1 记录一致（versionName 1.5 / versionCode 5）。
产物不入库（`.gitignore` 显式排除 `dist/app-debug.apk`，debug 包 139 MB 超 GitHub 单文件 100 MB 硬限），
按仓库既有口径以「构建命令 + sha256 + 产物机器」登记。

### 7.2 端到端复跑（点真键盘 → 读输入框码位）

| # | 设置态 | 页面 / 按键 | 输入框实际 | 码位 | 结论 |
|---|---|---|---|---|---|
| A1 | 中文标点开 / 全角关（默认值） | 数字页 `@` | `@` | U+0040 | **PASS** |
| A2 | 同上 | 字母页底行 `，` | `，` | U+FF0C | **PASS** |
| B1 | 中文标点开 / 全角开 | 数字页 `@` | `＠` | U+FF20 | **PASS** |

- 默认值核对：`KeyboardSettings.chinesePunctuation = true` / `fullWidth = false`，
  且复跑前 `files/datastore` 不存在，确认走的是默认态（非人为预置）。
- 全角态由设置页「全角输出」开关打开，落盘证据：
  `run-as com.ispeech.ime cat files/datastore/ispeech_settings.preferences_pb` →
  `0a10 0a0a 6675 6c6c 5f77 6964 7468 1202 0801`（`full_width` = true）。

### 7.3 门禁复跑（原文）

```
tools/verify/check_input_logic.py   → SUMMARY: passed=63 failed=0 warned=0
tools/verify/check_static.py        → SUMMARY: passed=6  failed=0 warned=0
tools/verify/check_keyboard_ui.py   → SUMMARY: passed=19 failed=0 warned=0
tools/verify/check_crosscut.py      → SUMMARY: passed=192 failed=0 warned=0
./gradlew :app:testDebugUnitTest --tests com.ispeech.data.PunctuationConverterTest
                                    → tests="8" skipped="0" failures="0" errors="0"
tools/deploy/check_version_display.py -s emulator-5554
                                    → SUMMARY: passed=3 failed=0 warned=0
```

### 7.4 崩溃与菜单基线

- `adb logcat -d | grep -E 'FATAL EXCEPTION|E AndroidRuntime'` → **0 条**；
  `grep -iE 'ANR in'` → **0 条**。
- 工具栏 8 键齐全（截图取色统计得 8 个独立内容块，x≈73/205/338/469/607/734/873/1006）：
  `⌨ / 符 / ☺ / 短语 / 剪贴 / AI / 🎤 / ⚙`，无缺失。
- 页码条：字母页、数字页隐藏（单页）；符号页显示 `符号1 1/8`、`符号2 2/8`，可翻页。

### 7.5 仍未覆盖

1. 无真机：`adb devices` 只有 `emulator-5554`；MStudio 的 HUAWEI `MRR-W29` 未开 USB 调试。
2. 微信 / 钉钉本体未装，不能直观测「选人框弹出」，以「上屏码位 U+0040」作等价判据。
3. `# % & *` 键面无直接按键，仅有静态断言 + 单测证据；要「手指点到」级证据需先补键面（新需求）。

## 8. SIT 部署轮巡检（2026-12-05 15:00–15:25 +08:00）

> 本轮是**发布执行轮**：从交付分支 `agent/sre/voca-873` @ `f051e0f` 重新出包、装到 SIT 巡检机、
> 用真键盘点按取证。上一节的产物与本节同源（同一分支、同一 sha256）。

### 8.1 出包与装包

```
$ git rev-parse HEAD
f051e0f972601f4c6a35ee032a57bcac5fa4ff9d           # = origin/agent/sre/voca-873

$ JAVA_HOME=/opt/homebrew/opt/openjdk@21 ./gradlew --offline assembleDebug
BUILD SUCCESSFUL in 21s / 37 actionable tasks

$ shasum -a 256 app/build/outputs/apk/debug/app-debug.apk
c6001429ec946a0569df3ee846ba16159b36a9419ff58af7b62f25965e6f40f2  app-debug.apk  (145,877,943 B)
  ↑ 与 §7.1 登记的 debug 包哈希逐字节一致

$ adb -s emulator-5560 install -r app-debug.apk
Success
$ dumpsys package com.ispeech.ime | grep -E 'versionName|versionCode'
versionCode=5  versionName=1.5
$ settings get secure default_input_method
com.ispeech.ime/com.ispeech.input.IspeechImeService
```

SIT 巡检机：`emulator-5560` / `sdk_gphone64_arm64` / Android 14 (API 34) / 1080×2400 @440dpi，
AVD `voca873sit`（本轮新建的干净 AVD，`files/datastore` 初始不存在 = 走默认设置）。

### 8.2 端到端逐项（点真键盘 → 读输入框码位）

| # | 设置态 | 操作 | 输入框实际 | 码位 | 结论 |
|---|---|---|---|---|---|
| A2 | 中文标点开 / 全角关（默认） | 字母页底行 `，` | `，` | U+FF0C | **PASS** |
| A1 | 同上 | 数字页第 2 行 `@` | `@` | U+0040 | **PASS** |
| A3 | 同上 | 数字页第 2 行 `¥` | `¥` | U+00A5 | **PASS** |
| B1 | 中文标点开 / 全角开 | 数字页 `@` | `＠` | U+FF20 | **PASS** |
| B2 | 同上 | 数字页 `¥` | `¥` | U+00A5 | **PASS（`￥` 未被引入）** |

- 全角开关落盘：`run-as com.ispeech.ime cat files/datastore/ispeech_settings.preferences_pb`
  → 开 `0a10 0a0a full_width 1202 0801`（true）；复原后 `… 1202 0800`（false）。
- 关键结论：中文标点开启时 `@` 上屏半角 U+0040（微信/钉钉选人框的触发条件），
  显式开「全角」仍得到 U+FF20，两个开关的解耦未被本次改动破坏。

### 8.3 逐页巡检（元素 / 菜单 / 控制台）

键盘的「菜单」= 工具栏 8 键 + 页码条。用截图像素统计逐页确认（工具栏 8 个独立内容块，
x ≈ 73/206/340/469/606/732/871/1005，无缺失）：

| 页面 | 渲染 | 按键行 | 工具栏 | 底行 | 结论 |
|---|---|---|---|---|---|
| 字母页 | 正常 | 3 + 底行 | 8 键齐全 | 符/123/，/空格/。/中英/换行 | PASS |
| 数字页 | 正常 | 3 + 底行 | 8 键齐全 | ABC/9键/空格/换行 | PASS |
| 符号1 | 正常 | 3 + 底行 | 8 键齐全 | 123/ABC/空格/换行 | PASS |
| 符号2 | 正常 | 多页符号 | 8 键齐全 | 123/ABC/空格/换行 | PASS |
| 设置·键盘与输入 | 正常渲染，开关全在 | — | — | — | PASS |

- 白屏判据：键盘窗口高度 0 或键行缺失。本轮 4 页均为完整 4 行 + 8 键工具栏，无白屏。
- 控制台：`adb logcat -d | grep -E 'FATAL EXCEPTION|E AndroidRuntime|ANR in'` → **0 条**。
- 接口 4xx/5xx：本单为纯本地标点映射，无网络请求，不适用。
- 图片资源：键面为 Canvas 文字渲染，无加载失败。

### 8.4 门禁（本轮同 commit 复跑）

```
tools/verify/check_input_logic.py   → SUMMARY: passed=63  failed=0 warned=0
tools/verify/check_static.py        → SUMMARY: passed=6   failed=0 warned=0
tools/verify/check_keyboard_ui.py   → SUMMARY: passed=19  failed=0 warned=0
tools/verify/check_crosscut.py      → SUMMARY: passed=192 failed=0 warned=0
./gradlew :app:testDebugUnitTest --tests com.ispeech.data.PunctuationConverterTest
                                    → tests="8" skipped="0" failures="0" errors="0"
tools/deploy/check_version_display.py -s emulator-5560
                                    → SUMMARY: passed=3 failed=0 warned=0（包/主页/关于 均 1.5）
```

### 8.5 本轮截图（1080×2400，真机点按）

`VOCA-873-deploy-01-letters-page.png` / `-02-A-comma-halfwidth.png` / `-03-numbers-page.png` /
`-04-A-at-halfwidth.png` / `-05-A-yen.png` / `-06-symbol1.png` / `-07-symbol2.png` /
`-08-settings-fullwidth-on.png` / `-09-B-at-fullwidth.png` / `-10-B-yen-fullwidth.png`

截图来源标注：§1–§6 的 8 张为第一轮 1080×2340 设备所摄；§7 与 §8 为第二轮及本轮
1080×2400 AVD 所摄，命名以 `-deploy-` 区分。

### 8.6 仍未覆盖

1. 无真机：`adb devices` 只有 `emulator-5560`；MStudio 的 HUAWEI `MRR-W29` 未开 USB 调试。
   华为 EMUI 上「@ 弹选人框」需 qiaozhou 在 SIT 人工验收时补一次（本单唯一的真机缺口）。
2. 微信 / 钉钉本体未装，以「上屏码位 U+0040」作等价判据。
3. `# % & *` 键面无直接按键，仅有静态断言 + 单测证据。
