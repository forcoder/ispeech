# VOCA-930 SIT 部署与巡检（vc12）

- 时间：2026-12-06T12:32Z 装机 / 12:36–12:45Z 冒烟与巡检（MStudio，host UTC）
- 前置：质检裁决 `01a24b4a` = **PASS-WITH-CAVEAT**（代码侧判据 3/4 与 4 条打回项全部闭环；真机两项 0 读数）
- 本轮只做发布门禁那一段：**用质检 PASS 的同一份代码**（`fix/voca-930-ac3.4-interrupt-criteria@34fdb54`）
  出 release 包、部署 SIT、跑 AC-3.4 ①②、版本门禁、真实 Chrome 巡检、界面巡检。
  未改业务代码（唯一改动是 `versionCode` 5 → 12 的发布准备），未合并 `main`，未部署 UAT/生产。

> **层声明**：SIT = Android 模拟器实例（`ro.kernel.qemu=1`，AVD `voca930_sit`），**不顶替真机**。
> 本单 AC-3.4② 的真机读数（`MRR-W29` / `ALN-AL00`）仍归 VOCA-657 复跑，本节不替代。

## 1. 交付包

| 项 | 值 |
|---|---|
| 包 | `~/ispeech-artifacts/ispeech-sit-voca930-vc12-20261206-2032.apk`（139,229,278 B） |
| sha256 | `bc967080036ea8f27e2a0ae2dc832237f0087bf2c278d099a98122a7767cc701` |
| versionCode / versionName | **12** / `1.5`（release，自签 `CN=iSpeech Prototype`） |
| 代码来源 | `fix/voca-930-ac3.4-interrupt-criteria@34fdb54`（质检 PASS 的同一份，无业务改动） |
| 设备回拉 `base.apk` sha256 | 与上行逐字一致 |
| 覆盖升级路径 | 机上原 vc11（`ispeech-sit-voca885-vc11`）→ vc12 `install -r` 成功，未卸载 |

`versionCode` 5 → 12 的理由：机上现装 vc11，5 会被 `INSTALL_FAILED_VERSION_DOWNGRADE` 拒装。
这是**发布准备**改动（与 VOCA-883 7 / VOCA-885 11 同口径），不改变任何业务行为。

## 2. SIT 实例

`emulator-5576`，本单专用 AVD `voca930_sit`（android-34 google_apis arm64-v8a，pixel_5，
1080x2340@440dpi）。不复用他人实例 `emulator-5554`（现装 VOCA-872 相关包）与 `voca885_sit`。

设备读数见 `device.txt`。

## 3. AC-3.4 两项（vc12 实跑，`run_smoke.sh`）

判据按质检回写后的 **v2 口径**（`docs/requirements/VOCA-65-acceptance.md` §3.5）：
主判据 = `user_dict.txt` 前后两次 dump **行级 diff**，不新增 `klqt<TAB>喂猫<TAB>n<TAB>wb` 行；logcat 为辅。

| 用例 | 判定 | 读数 |
|---|---|---|
| **② 移光标 → 不学** | **PASS** | `phrase_learn skipped reason=interrupt`（1 次）；词库 diff **无 `klqt` 行**，只有 `klge 喂` / `qtal 猫` 两条单字词频；`klqt` 行数 0 → 0 |
| **① 不移光标 → 学 +1** | **PASS** | `phrase_learn commit code=klqt text=喂猫`；词库 diff **新增 `klqt\t喂猫\t1\twb`**；`klqt` 行数 0 → 1 |

**「光标真的移开了」的自证**（这是上一轮判据被查出恒真的地方，必须给物理证据）：

- ② 轮最终字段文本 = **`猫喂`** —— 「猫」插在「喂」**前面**，证明第二字上屏时宿主光标在「喂」左侧；
- ① 轮最终字段文本 = **`喂猫`** —— 顺序正常，证明光标未动。

两轮的字符相同、只有光标位置不同，因此 `klqt` 行的有/无只能由「光标是否被移开」解释。
截图：`ac34-2-move-shot.png`（`猫喂`）、`ac34-1-nomove-shot.png`（`喂猫`）。

工装说明：
- 移光标用 `KEYCODE_MOVE_HOME`(122) 在同一输入框内移到行首。真机故障复现用的是
  `KEYCODE_DPAD_LEFT`，但在模拟器上 DPAD_LEFT 会跨「First name → Last name」跳焦（实测字段文本变成
  `qta国` 之类），不是「同一框内移光标」；MOVE_HOME 等价且可自证。**真机口径仍以 DPAD_LEFT 为准，归 VOCA-657。**
- 整轮重试而非轮内重打：轮内补打会把两跳拉开到 >5 s 窗口，产生 `skipped reason=window` 的假读数
  （本轮实测到过一次，已丢弃）。每轮 `pm clear` 独立起点，`attempt()` 回读字段文本自证两字都真上屏。

## 4. 版本显示门禁

```
$ python3 tools/deploy/check_version_display.py -s emulator-5576
PASS: 包管理器版本（emulator-5576）：versionName=1.5
PASS: 主页展示版本 = 1.5（与包一致）
PASS: 「关于智语」页展示版本 = 1.5（与包一致）
SUMMARY: passed=3 failed=0 warned=0
```

## 5. 真实 Chrome 巡检（`chrome/patrol.json`）

Google Chrome **158.0.8127.108**，`channel: 'chrome'`，headless。本单交付是 Android 输入法（无 Web 前端面），
后端 `api.agentai0.com` 是应用内 csBaby 同步 / AI 建议的依赖，故 Chrome 段打后端可达性与方法契约。

| 路径 | HTTP | 正文 | 结论 |
|---|---|---|---|
| `/` | 404 | 131 B | 后端根不可浏览（非产品面） |
| `/api/v1/health` | 404 | 131 B | 未实现 |
| `/api/v1/platform/status` | 404 | 131 B | 未实现 |
| `/api/auth/login` | 404 | 131 B | 未实现 |
| `/api/sync/all` | 404 | 131 B | 未实现 |
| `/api/ai/generate` | 405 | 30 B JSON | **在线**：GET 不允许（POST 需鉴权） |

0 `pageerror`、0 白屏（每页 `bodyLen>0` 且渲染出正文）。4xx 全部来自后端未实现的路由或方法预期，
与本次发布无关（本单不改后端、不改网络层）。与上一轮 VOCA-883 SIT 巡检同读数，无回归。

> **Chrome 启动必须带** `--disable-features=HttpsUpgrades,HttpsFirstBalancedModeAutoEnable,HttpsFirstModeV2`：
> 本机 Chrome 会对明文 http 强升 https 并前端拦截，报 `ERR_BLOCKED_BY_CLIENT`（本轮实测 6/6 全拦）。
> 关掉这三项后与 `curl` 对同一 URL 的读数逐条一致（404×5 / 405×1），故拦截是本机浏览器策略而非站点故障。

## 6. 界面巡检（`settings/`）

设置页逐页抓层级 + 截图，菜单项与上一轮 SIT 基线（`qa-evidence/voca883-vc7-sit2/settings/`）逐项对比：

| 页 | 菜单项数 | 结论 |
|---|---|---|
| 设置首页 | 10 | PASS，与基线一致（`引擎与词典`/`键盘与输入`/`Quick Phrases`/`csBaby 账号与同步`/`输入统计`/`Theme`/`About iSpeech`/`ASR Model`/`AI 建议`） |
| 键盘与输入 | 17 | PASS，含「用户词频学习」开关与「输入行为」组 |
| 键盘与输入（下滚） | — | PASS，`键盘高度`(紧凑/标准/加高)、`候选显示数量`(5/7/9)、`输入行为` 齐全 |
| 设置首页（下滚） | 10 | PASS，与首屏同一组，无缺失 |

- 菜单项**只增未减**：与基线相比无删除项；
- `logcat | grep -cE 'FATAL EXCEPTION|NullPointerException|ANR in'` = **0**（`settings/crash-count.txt`）。

## 7. 单测

```
$ ./gradlew :app:testDebugUnitTest
225 tests completed, 1 failed
failed: com.ispeech.agent.AgentDispatcherTest.initializationError
```

唯一失败是 `AgentDispatcherTest`，与本单判据 3 一致（该用例在 `main` 基线即红，不计回归；
质检第二轮自跑 `34fdb54` 同为 225/1）。**本单新增的 4 条用例全绿**：
`SelectionInterruptWiringTest`（表驱动锁住三条判据的支配关系）、`UserDictPersistedLineTest`（3 例钉住落盘行判据）。

## 8. 未证 / 风险

1. **真机 ② 仍未验**：本机 `adb devices -l` 只有模拟器，`ioreg` 无 HUAWEI USB 设备。真机复跑
   （五笔态 `klge`→喂 →≥500 ms→`DPAD_LEFT`→`qtal`→猫，按新判据看 `klqt\t喂猫\t1\twb` 行）**归 VOCA-657**。
2. **模拟器不顶替真机**：本节只证明「判定逻辑接线与落盘判据在真实 Android 运行时上成立」，
   不证明该 ROM 的迟到回调时序；真机时序是 VOCA-883 已修的内容，本单未回退它。
3. **合入顺序**：本基线不含 883（`shouldInterruptOnSelection` 缺席）。合入时按
   `SelectionInterrupt.kt` 的说明把 883 的内容判据接成本函数第 4 个前置参数；否则 883 的修复会被本单的
   三参数版本覆盖。这是合并窗口要盯的一处，已在交接里写明。
4. 本次**零环境配置变化**：未改任何环境变量 / 配置文件 / Feature Flag / 密钥 / 证书 / 第三方参数；
   `versionCode` 是包内构建常量，不是环境配置。