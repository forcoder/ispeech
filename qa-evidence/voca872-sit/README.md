# VOCA-872 SIT 部署 + 巡检（2026-12-05 13:44–14:19 CST / 05:44–06:19Z）

前置：缺陷是「符号界面输入错了无法删除」——`KeyboardLayouts.symbols()` 的两页符号页共用
`bottomRow()`，原来只有 `123 | ABC | 空格 | ↵` 四键，没有回删键。视觉/交互分派为 `路由:快`，
代码已由快车道交付（PR #64）；督导员 12-05 05:42Z 复核后判「无 SIT 包、无截图，人类手上没有可验物」，
回派 SRE 出包并部署 SIT。

层：**SIT = Android 模拟器实例**（`ro.kernel.qemu=1`，AVD `voca872_sit` / `emulator-5574`），
**不顶替真机**。本机 USB 未枚举真机，本轮不拿 `emulator-5554` 冒充真机证据。

## 交付物

| 项 | 值 |
|---|---|
| 分支 / commit | `agent/sre/voca-872` @ `9e500cb`（fast-forward 自 `c4b5950`，仅 4 个文件变更） |
| 代码来源 | cherry-pick `4e9d6aa`（PR #64 的修复提交，内容逐字一致） |
| PR | https://github.com/forcoder/ispeech/pull/64 （目标 `main`；该仓无 `develop`，沿用既有门禁，未合并） |
| 包 | `ispeech-sit-voca872-vc10-20261205-1346.apk`（145,877,943 B，debug） |
| 落点 | `~/ispeech-artifacts/ispeech-sit-voca872-vc10-20261205-1346.apk`（仓库外，按 ADR-0003 D2） |
| sha256 | `52d619ce35dfbb3f8441402910ecd7a1bcb21267aa2c440d8349bb464af4cc9a` |
| versionCode / versionName | `10` / `1.5`（5 → 10，覆盖 SIT 上一交付 vc9 与真机 vc6；本页仅 SIT 用） |
| SIT 实例 | `emulator-5574`（AVD `voca872_sit`，android-34 google_apis arm64-v8a，pixel_5，1080×2340；07:00Z 复跑实例 AVD 名为 `voca872sit2`，见下节） |

## 结论

| 用例 | 判定 | 读数（原文见 `readings.txt`） |
|---|---|---|
| 符号1 底行 | **pass** | `123 / ABC / 空格 / ⌫ / 换行`（5 键，回删键就位） |
| 符号1 功能 | **pass** | 上屏 `，` → 点 ⌫ → 宿主栏回到 `First name`（空） |
| 符号2 底行 | **pass** | `123 / ABC / 空格 / ⌫ / 换行` |
| 符号2 功能 | **pass** | 上屏 `＋×÷` → 连点 ⌫ ×3 → `＋×` → `＋` → 空（逐字删除、顺序正确） |
| 空栏再删 | **pass** | 空栏再点 ⌫ 不越删、不崩（仍 `First name`） |
| 符号布局 8 页底行 | **pass** | 符号1/符号2 + 数学/箭头/货币/单位/希腊/线框 全部含 ⌫，无缺键 |
| 回归：字母页 / 数字页 | **pass** | 字母 `符/123/，/空格/。/拼英/换行`、数字 `ABC/9键/空格/换行` 均与基线一致，未动 |
| 包一致性 | pass | 设备回拉 `base.apk` sha256 = 交付包 sha256，逐字一致 |
| 静态门禁 | pass | `check_input_logic` 40/0、`check_t9` 87/0（1 条既有 WARN）、`check_static` 6/0 |
| 版本显示门禁 | pass | `passed=3 failed=0 warned=0` |
| 稳定性 | pass | 冒烟全程 `FATAL EXCEPTION` / `ANR in` 计数 0 |
| 真实 Chrome 巡检 | pass（后端态同前） | Chrome 158.0.8127.108，6 端点 0 pageerror；404/405 均为后端既有未实现路由 |

## 复现

```bash
# 出包（本任务分支，非 main）
export JAVA_HOME=/opt/homebrew/opt/openjdk@17
./gradlew :app:assembleDebug

# 部署到本单专用 SIT 实例
adb -s emulator-5574 install -r ~/ispeech-artifacts/ispeech-sit-voca872-vc10-20261205-1346.apk
adb -s emulator-5574 shell ime set com.ispeech.ime/com.ispeech.input.IspeechImeService

# 冒烟（键位坐标按 uiautomator 层级实时解析，不写死像素）
bash qa-evidence/voca872-sit/run_voca872_sit.sh

# Chrome 巡检
cd qa-evidence/voca872-sit/chrome && python3 patrol.py > patrol.json
```

`probe.py` 是读屏辅助：`com.ispeech.ime` 同是输入法包名与 App 包名（设置页同包），
单看 window 里的 package 会把设置页当键盘；因此按「含空格键 + 可点节点最多」挑键盘窗口，
再按键面文案定位坐标。macOS 的 awk 在 UTF-8 下对多字节 `==` 比较不可靠（实测「符」命中「⌨」），
标签匹配统一放在 Python 里做。

## 口径与风险

1. **模拟器层，非真机**：本轮 `adb devices -l` 只有 `emulator-5554` 与本单 `emulator-5574`，
   无 USB 真机。真机回归归测试工程师（MStudio 侧真机 `MRR-W29` 当前未开 USB 调试/未授权）。
2. **versionCode 抬到 10 仅为 SIT 覆盖安装**：落地前需与合并窗口对齐最终 versionCode，
   避免与后续交付撞号（vc8 / vc9 已被 VOCA-884 / VOCA-885 占用）。
3. **后端 404 属既有状态**：`/api/v1/health`、`/api/auth/login`、`/api/sync/all` 实测 404，
   `/api/ai/generate` 405，与本次改动无关（纯前端键盘布局）。
4. 本次**零环境配置变化**：只改 Kotlin 布局、文档、静态检查脚本断言与 `versionCode` 常量。

## 回滚

装回上一交付包：`adb -s emulator-5574 install -r ~/ispeech-artifacts/ispeech-sit-voca885-vc9-20261205-1307.apk`（回到 vc9）。
代码回滚：revert `9e500cb`。
## 质检 PASS 后复跑（2026-12-05 14:57–15:06 CST / 06:57–07:06Z）

质检裁决 PASS-WITH-CAVEAT，把「APK 字节 / 模拟器在装态本机不可复测」列为无法核实项。
本轮 SRE 在同一 commit `e7b3620` 上重跑一遍，补上这两项的现场证据，并刷新全部截图与读数：

| 复跑项 | 结果 |
|---|---|
| 实例 | 新建 AVD `voca872sit2`（同 android-34 google_apis arm64-v8a / pixel_5），起在 `emulator-5574`；原 `voca872_sit` AVD 残留 `multiinstance.lock` 导致启动即 `snapshot operation pending`，故克隆同配置重建实例，包与脚本未变 |
| 安装 | `adb -s emulator-5574 install -r ~/ispeech-artifacts/ispeech-sit-voca872-vc10-20261205-1346.apk` → `Success`；`versionCode=10 versionName=1.5` |
| APK 字节 | 设备回拉 `base.apk` sha256 `52d619ce…af4cc9a`，与交付包逐字一致 |
| 冒烟 | `run_voca872_sit.sh` 全量重跑：符号1/符号2 底行 `123 / ABC / 空格 / ⌫ / 换行`，`，`→⌫→空，`＋×÷`→⌫×3→空，8 页底行均含 ⌫，字母/数字页未变 |
| 静态门禁 | `check_input_logic` 40/0、`check_t9` 87/0（1 既有 WARN）、`check_static` 6/0 |
| 版本显示 | `check_version_display` passed=3 failed=0 |
| 稳定性 | logcat `FATAL EXCEPTION` / `ANR in` 计数 0 |
| Chrome 巡检 | Chrome 158.0.8127.108 实时重跑六端点，6/6 `pageerror=0`；404/405 为后端既有未实现路由 |

冒烟脚本的实例标注改为读设备 `ro.boot.qemu.avd_name`，不再写死 AVD 名，避免换实例后读数与实际不符。

## 真机反馈后重出 vc11（2026-12-06 18:11–18:33 CST / 10:11–10:33Z）

人类 12-06 07:40Z 反馈「真机装了还是没有删除键」。修复方（快车道）定位到两个与 PR #64 逻辑无关的原因，
提交 `e742722`：①键面用 `⌫`（U+232B）字形画，缺该码位的 ROM 会画成空白键面；②versionCode 停在 5，
低于在装 vc10，`install -r` 被拒后真机跑的一直是旧包。本轮 SRE 用该提交重出包、重装、重跑巡检。

| 项 | 值 |
|---|---|
| 分支 / commit | `agent/sre/voca-872` @ `e3991f5`（cherry-pick `e742722`；`build.gradle.kts` 冲突按「vc 必须高于在装」解，保留 11） |
| 包 | `ispeech-sit-voca872-vc11-release-20261206-1826.apk`（139,229,938 B，release + 原型自签证书） |
| 落点 | `~/ispeech-artifacts/ispeech-sit-voca872-vc11-release-20261206-1826.apk` |
| sha256 | `5819923da7886b66f5498594166625e0251c4588536f4ae9401ef7c38d628102` |
| versionCode / versionName | `11` / `1.5`（10 → 11） |
| 设备 | `emulator-5574`（AVD `voca872_sit`，启动前清掉残留 `multiinstance.lock`） |

### 结论

| 用例 | 判定 | 读数 |
|---|---|---|
| 符号1 / 符号2 底行 | pass | `123 / ABC / 空格 / ⌫ / 换行` |
| 回删键键面可见 | pass | 层级节点 `class=android.widget.ImageView content-desc=⌫`；键面深色像素 968/21164 = **4.57%**（vc10 是 TextView 字形 2.08%；空白键面为 0%）。`check_icon_render.py` 阈值 2% |
| 符号1 功能 | pass | 上屏 `，` → ⌫ → 宿主栏回空 |
| 符号2 功能 | pass | `＋×÷` → ⌫×3 逐字删空，空栏再 ⌫ 不越删 |
| 8 页底行巡检 | pass | 符号 8 页底行均含 ⌫ |
| 回归：字母 / 数字页 | pass | 底行与基线一致 |
| 包一致性 | pass | 设备回拉 `base.apk` sha256 = `5819923d…628102`，与交付包逐字一致 |
| 静态门禁 | pass | `check_input_logic` 40/0、`check_t9` 87/0（1 既有 WARN）、`check_static` 6/0 |
| 版本显示门禁 | pass | passed=3 failed=0 |
| 稳定性 | pass | 冒烟全程 `FATAL EXCEPTION` / `ANR in` 计数 0 |
| 真实 Chrome 巡检 | pass | Chrome 158.0.8127.108，六端点 `pageerror=0`；404/405 与基线（`d52feca` 的 `patrol.json`）完全一致，属后端既有未实现路由 |

### 本轮工具改动

- 新增 `check_icon_render.py`：从 uiautomator 层级取回删键 bounds，裁图度量深色像素占比，
  低于 2% 判 FAIL —— 把「键在但看不见」变成可自动判定的门禁，已接进 `run_voca872_sit.sh` 第 3/5 节。
- `chrome/patrol.js`：与 `patrol.py` 同口径的 node 版（本机 python 环境无 playwright）。
  本机 Chrome 158 默认 HTTPS-First 升级，会把 `http://api.agentai0.com` 在客户端拦成
  `ERR_BLOCKED_BY_CLIENT`，脚本显式关闭该特性后按交付基线用明文探测。

### 风险

1. **仍是模拟器层，非真机**：本机（MStudio）`ioreg` 未枚举到平板，`adb devices` 只有 `emulator-5574`；
   真机复装需在 MStudio 侧开 USB 调试授权后由装机专员执行，不要用模拟器读数顶替真机验收。
2. 若真机复装 vc11 后键面仍空白，说明问题在图标着色/绘制而非缺字形，需要带机型与截图的回帖再定位。
3. versionCode 11 已被本单占用，后续交付需从 12 起；落地前与合并窗口对齐最终号段。

### 回滚

`adb -s emulator-5574 install -r ~/ispeech-artifacts/ispeech-sit-voca872-vc10-20261205-1346.apk` 前需先
`adb uninstall com.ispeech.ime`（vc10 是 debug 证书，与 release 证书不兼容）；代码回滚 revert `e3991f5`。

## 质检 FAIL 后重出 vc12（2026-12-06 19:08–19:15 CST / 11:08–11:15Z）

质检 12-06 10:51Z 判 FAIL，三条打回项逐条整改后重出 vc12：

1. **符号页 3/8–8/8 仍是字形回删键** —— 这 6 页经 `T9Layouts.moreSymbolPages()` 追加，底行是
   `T9Layouts.bottomRow()` 的字面量，没有 `iconRes`，所以在缺 U+232B 的 ROM 上仍然空白。
   现改为复用 `T9Layouts.backspaceKey()`（统一带 `R.drawable.ic_backspace`），底行五键序不变。
   T9 数字页右上角（`backspaceKey()`，1.2f）与标点页也一并走矢量键面。
2. **渲染门禁无判别力** —— 旧 `check_icon_render.py` 只看深色像素 ≥2%，而 vc10 的坏样本
   （`TextView` 字形）实测 **2.08%**，比阈值还高，等于对真机故障零判别力。现改成
   结构性断言 `class == android.widget.ImageView` + 像素 ≥1% 双证，并在页脚打印 class；
   用 vc10 坏样本对照已由 PASS 翻转为 FAIL（见下方「负样本对照」）。
3. **安装与设备回拉 sha256 的真实输出没进 readings** —— 脚本第 1 节改为：打印本地 `shasum -a 256`、
   `adb install -r -d` 原文、`pm path`、设备 `exec-out cat <base.apk> | shasum -a 256`，
   并自动比对两串给出 `包一致性 : PASS/FAIL`。整段原文留在 `readings.txt`。

| 项 | 值 |
|---|---|
| 分支 / commit | `agent/sre/voca-872` @ 本轮提交（在 `980f39c` 之上） |
| 包 | `ispeech-sit-voca872-vc12-release-20261206-1108.apk`（139,229,938 B，release + 原型自签证书） |
| 落点 | `~/ispeech-artifacts/ispeech-sit-voca872-vc12-release-20261206-1108.apk` |
| sha256 | `b3cf01a3276ec570db2b94ec19fc4770f0ef3a4e141c077165e4dbaf9c37e689` |
| versionCode / versionName | `12` / `1.5`（11 → 12；vc11 已被 VOCA-65/885 占用） |
| 设备 | `emulator-5574`（AVD `voca872_sit`） |

### 结论

| 用例 | 判定 | 读数 |
|---|---|---|
| 符号 8 页底行 + 键面 | **pass 8/8** | 每页层级节点 `class=android.widget.ImageView content-desc=⌫`；键面深色像素 4.57% |
| 符号1 / 符号2 功能 | pass | `，` → ⌫ 删空；`＋×÷` → ⌫×3 逐字删空，空栏再删不越删 |
| **3/8「数学」功能（原故障页）** | **pass** | 上屏 `∑∏` → ⌫#1 `∑` → ⌫#2 空 → 空栏再 ⌫ 不越删 |
| 回归：字母 / 数字页 | pass | 底行与基线一致，未动 |
| 包一致性 | pass | 交付包与设备在装 `base.apk` sha256 同为 `b3cf01a3…37e689` |
| 静态门禁 | pass | `check_input_logic` 40/0、`check_t9` 87/0（1 既有 WARN）、`check_static` 6/0、`check_keyboard_ui` 19/0、`check_crosscut` 192/0 |
| 版本显示门禁 | pass | passed=3 failed=0 |
| 稳定性 | pass | 冒烟全程 `FATAL EXCEPTION` / `ANR in` 计数 0 |
| 真实 Chrome 巡检 | pass（后端态同基线） | Chrome 158.0.8127.108 六端点 `pageerror=0`；404/405 与基线一致 |

### 负样本对照（证明门禁有判别力）

```
$ python3 qa-evidence/voca872-sit/check_icon_render.py <vc10 旧截图> <vc10 旧层级>
FAIL: 回删键键面 class=android.widget.TextView（要求 android.widget.ImageView；字形渲染 —— 真机缺字体即空白） bounds=(752, 2046, 900, 2189) 深色像素 2.08%（要求 ≥1%）
```

同一份坏样本在旧阈值下是 PASS —— 这就是打回项 2 说的问题。

### 风险

1. **仍是模拟器层，非真机**：本轮 `adb devices` 只有 `emulator-5574`，无 USB 真机枚举。
   本单的根因（缺 U+232B 字形）在模拟器字体里不存在，所以「真机空白」无法在模拟器上结构性复现；
   本轮改用「键面必须是矢量 ImageView + 图标已入包」的结构性判据替代，不再依赖模拟器字形差异。
   **真机复装验收仍待 MStudio 侧开 USB 调试授权后由装机专员执行**，不要用模拟器读数顶替。
2. vc11 被 VOCA-65/885 占用、vc12 已被本单占用，后续交付从 13 起。
3. 若真机装 vc12 后键面仍空白，则问题在图标着色/绘制（如 tint 与键底色相同），需带机型 + 截图回帖再定位。

### 回滚

代码回滚 revert 本轮提交即可（回到 `980f39c` 的 vc11 状态）。环境侧回滚安装上一个 SIT 包需先
`adb uninstall com.ispeech.ime`（vc10 是 debug 证书，与 release 证书不兼容）。

## 质检 PASS 后部署 SIT（2026-12-06 19:52–20:03 CST / 11:52–12:03Z）

质检 11:50Z 判 **PASS-WITH-CAVEAT**，两条非阻断项已在本轮一并整改，vc12 包在 `emulator-5574`
全新启动的实例上重装并全量重跑：

1. **`logcat -c` 位置**：从第 7 节移到第 1 节（安装前清空），第 7 节的 `FATAL/ANR` 计数现在覆盖
   第 1–6b 节全程，不再只覆盖最后三次点键。
2. **Chrome 巡检**：空 `patrol.err` 后原样重跑 `patrol.js`（Chrome 158.0.8127.108，六端点），
   `patrol.json` 与截图时间戳刷新为 20:02，读数与基线一致：`pageerror=0`，404/405 均为后端既有未实现路由。

| 项 | 值 |
|---|---|
| 装包 | `~/ispeech-artifacts/ispeech-sit-voca872-vc12-release-20261206-1108.apk`（139,229,938 B） |
| sha256 | `b3cf01a3276ec570db2b94ec19fc4770f0ef3a4e141c077165e4dbaf9c37e689` |
| 设备回拉 sha256 | 同上（逐字一致，`readings.txt` 第 1 节原文） |
| versionCode / versionName | `12` / `1.5` |
| 签名 | `CN=iSpeech Prototype`，证书 SHA-256 `70b4f4a2…2ac7`（release，非 debug） |
| 设备 | `emulator-5574`（AVD `voca872_sit`，启动前清 `multiinstance.lock`），Android 14 / sdk 34 |

### 结论（本轮实跑读数，见 `readings.txt`）

| 用例 | 判定 |
|---|---|
| 符号 8 页底行 + 键面必须是 ImageView | **pass 8/8**（`键面门禁汇总: 8/8 页 PASS`） |
| 3/8「数学」页 `∑∏` → ⌫ 逐字删空、空栏不越删 | pass |
| 符号1 `，` → ⌫ 删空；符号2 `＋×÷` → ⌫×3 | pass |
| 回归：字母 / 数字页底行 | pass（与基线一致） |
| 包一致性 | pass |
| 冒烟全程 `FATAL EXCEPTION` / `ANR in` | 0（基线在第 1 节清空） |
| 静态门禁 | `check_input_logic` 40/0、`check_t9` 87/0（1 既有 WARN）、`check_static` 6/0、`check_keyboard_ui` 19/0、`check_crosscut` 192/0 |
| 版本显示门禁 | passed=3 failed=0 |
| 真实 Chrome 巡检 | Chrome 158.0.8127.108，六端点 `pageerror=0` |
| 环境配置变化 | **零**（只换 APK 字节，无环境变量/配置文件/Flag 变更） |

### 回滚

`adb -s emulator-5574 install -r -d ~/ispeech-artifacts/ispeech-sit-voca872-vc12-release-20261206-1108.apk`
为向前覆盖；回到上一 SIT 状态需 `adb uninstall com.ispeech.ime` 后装 vc11 release 包（同为 release 证书。
vc10 及更早为 debug 证书 `857CE6…`，与 release 证书 `70B4F4…` 不兼容，必须先 uninstall）。代码回滚 revert `c13b6c4`。

## 督导员回派后现场复验（2026-12-06 20:25–20:40 CST / 12:25–12:40Z）

督导员 12:24Z 判「状态流转但没人起跑」并把单拉回 `in_progress` 回派 SRE。核查结果：部署其实已在
12:05Z 完成（`sit_accept` 就是那一轮的合法去向），本轮不再重出包，只做**同一份 vc12 字节的现场复验**，
把「在装态 / 键面 / 功能 / Chrome 巡检」四项从自述改成可当场重放的读数。

| 项 | 本轮实测 |
|---|---|
| SIT 实例 | `emulator-5554`（AVD `voca872_sit`，`ro.kernel.qemu=1`；旧帖写的 5574 是同一 AVD 上一轮占用的端口） |
| 在装版本 | `versionCode=12 versionName=1.5`，`lastUpdateTime=2026-12-06 19:56:52` |
| 在装字节 | 设备回拉 `base.apk` sha256 `b3cf01a3…c37e689`，与交付包逐字一致 |
| 签名 | `CN=iSpeech Prototype`，证书 SHA-256 `70b4f4a2…2ac7`（release） |
| 冒烟 | `run_voca872_sit.sh` 全量 1–8 节重跑：`键面门禁汇总: 8/8 页 PASS`；3/8 `∑∏` → ⌫ → 空；`FATAL/ANR 0`；版本门禁 3/0 |
| Chrome 巡检 | Playwright `channel=chrome`，真实 Chrome 158.0.8127.108 六端点实时重跑，`pageerror=0`；404/405 与基线一致 |
| 真机 | 本机 `ioreg` IOUSB 无 HUAWEI/`12d1`，`adb devices` 只有模拟器 —— 真机仍未接上，**不拿模拟器顶替真机验收** |

真机复验仍归 qiaozhou：需要平板上开「开发者选项 → USB 调试」并授权，之后由装机专员装同一份
`ispeech-sit-voca872-vc12-release-20261206-1108.apk`（release 证书；若机上为 vc10 及更早的 debug 证书，
先 `adb uninstall com.ispeech.ime` 再装，否则 `UPDATE_INCOMPATIBLE`）。
