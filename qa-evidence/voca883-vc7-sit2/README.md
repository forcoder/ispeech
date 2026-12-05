# VOCA-883 SIT 部署 + 巡检（2026-12-05 12:26–12:50 CST / 04:26–04:50Z）

前置：质检裁决 `01a24471` = PASS-WITH-CAVEAT（vc7 证据已推库；caveat 为 APK 落点与测试工程师读数冲突）。
本轮只做发布门禁那一段：**用质检 PASS 的同一交付包**在新 SIT 实例上重装、重跑 AC-3.4 三段、跑真实 Chrome 巡检与界面巡检。
未重出包、未改代码、未合并任何分支、未部署生产。

层：**SIT = Android 模拟器实例**（`ro.kernel.qemu=1`），**不顶替真机**。真机装机与真机 AC 归 VOCA-657。

## 交付包（与质检 PASS 的完全同一份，sha 未变）

| 项 | 值 |
|---|---|
| 包 | `ispeech-sit-voca883-vc7-20261205-1131.apk` |
| 落点（SRE 侧实测可达） | `~/ispeech-artifacts/ispeech-sit-voca883-vc7-20261205-1131.apk`（MStudio，139,229,278 B） |
| sha256 | `1b53fcefb24457504c166f46b5334733000523a9a123311a22e453ad3666ba0b` |
| versionCode / versionName | **7** / `1.5` |
| 设备回拉 `base.apk` sha256 | 同上，逐字一致 |
| 分支 / commit | `agent/sre/voca-883` @ `2890e2c`（唯一代码改动 `app/build.gradle.kts` vc 5→7） |

> 质检 caveat「测试工程师 04:08Z 报 `~/ispeech-artifacts/` 查无此文件」本轮已消除：
> 该文件在本机实测存在且 sha 相符（证据见 `deploy-readings.txt` §1）。此前应是查询时机早于出包落盘。

## SIT 实例

`emulator-5570`，本单专用 AVD（`voca883_sit`，android-34 google_apis arm64-v8a，pixel_5）。
不再复用他人实例 `emulator-5562`（其现装 vc8 为他人交付，与本单无关）。

## AC-3.4 三段（vc7 交付包实跑）

| 用例 | 判定 | 读数 |
|---|---|---|
| ① 同会话不清库连拼 10 组不同第二字 | **pass** | `commit` 10/10、`reason=interrupt`（不带 count）0、词库每轮 +1（共 +10 行，1→22 行），10 轮同一 pid `9656` |
| ② 首字后 MOVE_HOME 真移光标、等 0.9s 再拼第二字 | **pass** | `skipped reason=interrupt` 5/5、期望码 `commit` 0/5、期望码词库新增 0/5 |
| ③ 首字后开合短语面板再拼第二字 | **pass** | 面板开合自证（IME 窗口 h 1020→1913→1020）2/2、期望码 `commit` 0/2、期望码词库新增 0/2 |

口径声明（写清以免复验者误判）：
1. **必须点数字角标 1 的单字候选**。若点中多字词组候选，`source=word_candidate` 会按设计清掉上一跳 —— 这不是本单缺陷（测试工程师 04:08Z 已就同一现象自我更正）。
2. **每轮必须独立 reset**。③ 若沿用上一轮残留的 pending，会把上一轮末字与本轮首字拼成反向词组（实测出现过 `pwkl 窗喂`），属工装污染，不是产品行为。
3. 只数**不带 `count=`** 的 `reason=interrupt`；带 `count=` 的来自非单字上屏。

## 真实 Chrome 巡检

`chrome/patrol.json`（Google Chrome 158.0.8127.108，channel=chrome headless）：

| 路径 | HTTP | 正文 | 结论 |
|---|---|---|---|
| `/` | 404 | 131B HTML | 后端根不可浏览（非产品面） |
| `/api/v1/health` | 404 | 131B | 未实现 |
| `/api/v1/platform/status` | 404 | 131B | 未实现 |
| `/api/auth/login` | 404 | 131B | 未实现 |
| `/api/sync/all` | 404 | 131B | 未实现 |
| `/api/ai/generate` | 405 | 30B JSON | **在线**：GET 方法不允许（POST 需鉴权） |

0 pageerror、0 白屏。4xx 全部来自后端未实现的路由或方法预期，与本次发布无关（本单只改 versionCode）。

**Chrome 启动必须带** `--disable-features=HttpsUpgrades,SafeBrowsing`：默认配置下 Chrome 会对本机明文 http
强行升级/https 并前端拦截，报 `ERR_BLOCKED_BY_CLIENT`——实测 `http://neverssl.com/` 同样被拦，
`curl` 与 `chrome(flag)` 对同一 URL 读数一致（`/api/ai/generate` 均 405），故拦截是本机浏览器策略而非站点故障。

## 界面巡检（`settings/`）

设置首页、键盘与输入（含下滚）、引擎与词典、Quick Phrases 共 5 页全部 PASS；
菜单项与 `qa-evidence/voca883-vc7/settings/` 基线逐项一致（5 项，0 缺失）；
`logcat | grep -cE 'FATAL EXCEPTION|NullPointerException|ANR in'` = **0**。

## 版本显示门禁

`tools/deploy/check_version_display.py -s emulator-5570` → `passed=3 failed=0 warned=0`（包管理器 / 主页 / 关于页均 1.5）。

## 未证 / 风险

1. **真机装机与真机 AC 未取**：本机 `adb devices -l` 无 USB 真机（仅模拟器），归 VOCA-657。vc=7 已高于真机曾装 vc6/vc7，具备覆盖升级条件。
2. 后端契约与 README §228–232 不符（`/api/auth/login`、`/api/sync/all` 实测 404），属既有后端状态，建议单开 issue 给后端核对；本单不改。
3. 本次**零环境配置变化**（仅使用包内既有配置）。
