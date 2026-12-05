# VOCA-885 SIT 部署 + 巡检（2026-12-05 13:07–13:17 CST / 05:07–05:17Z）

前置：本单由质检裁决 PASS-WITH-CAVEAT 放行（`01a24491`）。修复代码原在 `agent/agent/voca-885@92c5011`
（质检核验的分支），本轮 SRE 把同一份改动落到任务分支 `agent/sre/voca-885`，补 `versionCode` 覆盖升级，
出包部署到独立 SIT 实例并跑 AC-3.8 正反两例、界面巡检与真实 Chrome 巡检。

层：**SIT = Android 模拟器实例**（`ro.kernel.qemu=1`），**不顶替真机**。真机 AC-3.8 复跑归 VOCA-657。

## 交付物

| 项 | 值 |
|---|---|
| 分支 / commit | `agent/sre/voca-885` @ `b862c9d`（代码 = 质检核验的 92c5011 同内容 + vc9） |
| PR | https://github.com/forcoder/ispeech/pull/69 （目标 main，未合并，待人类授权） |
| 包 | `ispeech-sit-voca885-vc9-20261205-1307.apk`（139,229,278 B） |
| 落点 | `~/ispeech-artifacts/ispeech-sit-voca885-vc9-20261205-1307.apk` |
| sha256 | `2bb17822ffbe9c3cbb1ffda3e2dd46dfc7c5fb70bf392a9024d19952a6207993` |
| versionCode / versionName | `9` / `1.5` |
| SIT 实例 | `emulator-5572`（AVD `voca885_sit`，android-34 google_apis arm64-v8a，pixel_5） |

## 结论

| 用例 | 判定 | 读数 |
|---|---|---|
| AC-3.8 反例：`learning=false` 连拼两不同单字 | **pass** | `phrase_learn skipped reason=disabled cached=false persisted=false`；词库 1→1 行（无新增） |
| AC-3.8 正例：`learning=true` 同操作 | **pass** | `phrase_learn commit code=klqt text=喂猫`；词库 1→4 行（+klge/+qtal/+klqt） |
| 单测 | pass | 222 例，仅存量 `AgentDispatcherTest` initError（main 基线同红）；`PhraseLearnGateTest` 4/4 |
| 静态门禁 | pass | 8/8 PASS（crosscut 192/0）、`check_dist_manifest` PASS |
| 版本显示门禁 | pass | `passed=3 failed=0 warned=0` |
| 界面巡检 | pass | 8 页 PASS、菜单项 7 项与基线一致 0 缺失、0 FATAL/ANR |
| 真实 Chrome 巡检 | pass（后端态同前） | Chrome 158，6 端点 0 pageerror；404/405 均为后端未实现路由 |

## 口径与风险

1. **本轮对 `check_crosscut.py` 的 AC-3.8 断言做了同步改动**：原断言要求源码字面存在
   `if (!settings.learning)`，而修复把判定换成了 `phraseLearnGate(cached, persisted)`——旧断言会
   把正确修复判红。已改为断言「重读持久化 + 门禁函数」两条实质判据（crosscut 192/0）。
2. **未取真机读数**：`adb devices -l` 仅 `emulator-5572`，`ioreg` 华为计数 0。真机 AC-3.8 复跑
   归 VOCA-657（测试工程师 MBP，`UDTGK22212000004`）。
3. 后端 `/api/auth/login`、`/api/sync/all` 实测 404，属既有后端状态，与本单无关。
4. 本次**零环境配置变化**：只改 App 内 Kotlin 代码、versionCode 常量与静态检查脚本断言。

## 回滚

`adb -s emulator-5572 install -r ~/ispeech-artifacts/ispeech-sit-voca884-vc8-20261205-1245.apk`（回到 vc8）。
代码回滚：revert `b862c9d`。
