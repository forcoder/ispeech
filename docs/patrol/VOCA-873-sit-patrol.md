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