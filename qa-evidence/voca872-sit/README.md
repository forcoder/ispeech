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
