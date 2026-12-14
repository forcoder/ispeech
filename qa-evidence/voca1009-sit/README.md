# VOCA-1009 SIT 部署与巡检（release vc5 / 1.5）

- 部署时间：2026-12-14T10:14Z（装机）/ 10:07–10:19Z（冒烟、巡检、版本门禁）｜MStudio 本机，host UTC
- 前置：质检裁决 `01a2722c` = PASS-WITH-CAVEAT（9 行删除独立复现为真不可达；台账 3 处证据错误为 docs-only 打回项）
- 本轮只做发布门禁那一段：用**质检 PASS 的同一份树**（`agent/voca-1009`@`c10180d`，与本分支 `08ee8ab` 树哈希同为 `5b3fd1a0`）出 release 包、部署 SIT、跑冒烟与巡检。未改业务代码、未合并 main、未部署 UAT/生产。
- **本次零环境配置变化**：交付 diff 仅 4 个 `.kt`（删 import/私有成员）+ 1 个 `docs/*.md`；无 `build.gradle.kts` / `gradle.properties` / `.yml` / `.toml` / `.env` 改动，`docs/` 不入 APK。

## 1. 交付包

| 项 | 值 |
|---|---|
| 包 | `~/ispeech-artifacts/ispeech-sit-voca1009-vc5-20261214-1019.apk`（139,229,278 B） |
| sha256 | `23f8a806273613e0cfa8f4bf183e0f215a0caefe1f1347fa3f4ba9c47f554916` |
| versionCode / versionName | **5** / `1.5`（release，自签 `CN=iSpeech Prototype`） |
| 代码来源 | `agent/voca-1009`@`c10180d`（质检 PASS 的同一份树，树哈希 `5b3fd1a0`） |
| 设备回拉 `base.apk` sha256 | 与上行**逐字一致** |

> versionCode 未改（保持 5）：SIT 实例为本单新建空 AVD，无旧包，不需要 `INSTALL_FAILED_VERSION_DOWNGRADE` 规避；本单无业务代码改动，不占用后续发布窗口的 vc 序号。

## 2. SIT 实例

`emulator-5578`，本单专用 AVD `voca1009_sit`（android-34 google_apis arm64-v8a，pixel_5，1080x2340@440dpi，4G RAM）。
不复用他人实例 `emulator-5554`（现装他单 vc6/1.6）。设备读数见 `device-os.txt`。

## 3. 冒烟（`run_smoke.sh`）

本单唯一代码改动是「删 3 处无引用 import + 2 个无调用私有成员」，其中 `InputMethodPanel.solidFill` 与
`SettingsPanel.textSecondary` 属输入法自绘面板，故冒烟必须覆盖到这两个面板真的还能渲染。

| 用例 | 判定 | 读数 |
|---|---|---|
| ① 五笔上屏通路 | PASS | 键 `wqkl`(45/33/35/40) → 候选条出现 → `KEYCODE_1` → 宿主字段出现 `qegl` |
| ② 设置面板（SettingsPanel） | PASS | 面板页 9 条文字带、ink 41765 px，非空白；与主键盘帧差异 bbox `(0,168,1080,2283)` |
| ③ 切换输入法面板（InputMethodPanel） | PASS | ink 39473 px；与设置面板帧差异 bbox `(0,1320,1080,2286)` → 两面板确实各自渲染 |
| ④ FATAL / ANR | PASS | `grep -cE "FATAL EXCEPTION\|ANR in"` = **0** |

## 4. 与 main 基线的行为等价（`run_parity.sh`）

在**同一 SIT 实例**上装 `main`@`fd1d686` 基线包（本仓从 `git archive fd1d686` 现出，sha256 `d5cb67a3…`）与
交付包，各跑一串固定输入（`wqkl` → 选首条 → 开设置面板 → 返回 → 开切换输入法面板），逐帧比对：

```
f1-keyboard-wubi  f2-candidates  f3-committed  f4-panel-gear  f5-panel-back  f6-panel-ime-switch
diff bbox 全为 (234, 53, 962, 88)   # 仅状态栏时钟像素，键盘与面板区逐像素相同
字段文本 两轮同为 qegl             # 上屏行为一致
FATAL/ANR 两轮同为 0
```

## 5. 界面巡检（`ui_patrol.sh`，逐页截图 + 菜单项清单）

| 页 | 基线项数 | 交付项数 | 结论 |
|---|---|---|---|
| 主页 | 14 | 14 | 逐行相同 |
| 键盘与输入 | 39（6 次增量滚动并集） | 39 | **并集逐行相同** |
| 输入统计 | 14 | 14 | 逐行相同 |
| 关于智语 | 10 | 10 | 逐行相同（含 `Version 1.5`、词典条数 165599） |
| 崩溃/ANR | 0 | 0 | — |

> 单帧抓取时「候选显示数量」在两组截图里各出现一次（滚动位置差 1 行），故改用「逐次滚动并集」比对；
> 并集 39 vs 39 完全一致，不构成菜单缺项。

## 6. 真实 Chrome 巡检（`chrome/patrol.json`）

Google Chrome **158.0.8127.108**，`channel: 'chrome'`，headless。本单交付是 Android 输入法（无 Web 前端面），
后端 `api.agentai0.com` 是应用内 csBaby 同步 / AI 建议的依赖，故 Chrome 段打后端可达性与方法契约：

| 路径 | HTTP | 正文 | pageerror |
|---|---|---|---|
| `/` | 404 | 131 B | 0 |
| `/api/v1/health` | 404 | 131 B | 0 |
| `/api/v1/platform/status` | 404 | 131 B | 0 |
| `/api/auth/login` | 404 | 131 B | 0 |
| `/api/sync/all` | 404 | 131 B | 0 |
| `/api/ai/generate` | 405 | 30 B JSON | 0 |

404/405 为后端既有未实现路由，与 main 基线同读数（非本单引入）。

## 7. 门禁

```
python3 tools/verify/check_static.py        → passed=6   failed=0 warned=0
check_input_logic 40/0 ｜ check_t9 87/0(warn 1 既存) ｜ check_stats 53/0 ｜ check_phrase_usage 31/0
check_pinyin 66/0 ｜ check_crosscut 192/0 ｜ check_quick_trigger 82/0(warn 1 既存)
check_keyboard_ui 19/0 ｜ check_ai_suggest 39/0 ｜ check_phrase_csv_import 49/0 ｜ check_dist_manifest 7/0
python3 tools/deploy/check_version_display.py -s emulator-5578 → passed=3 failed=0
```

单测未重跑：交付树 `app/src` 与质检已实跑 `218 tests / 1 failed`（唯一失败 `AgentDispatcherTest
initializationError`，main 基线既有）的树哈希相同；本轮再跑不产生新信息（R3 复用）。

## 8. 回滚

```
adb -s emulator-5578 uninstall com.ispeech.ime
git revert 6f94831   # 纯删除 commit，质检已用 git apply -R --check 验过
```
