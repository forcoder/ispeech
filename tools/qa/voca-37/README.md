# VOCA-37 · M4 就绪门（`ppcompare.py`）

M4「真机 pp 定稿」连续 3 轮（11-24 / 12-05 / 12-10）停在**同一个地方**：
设备不在线、搜狗对照物不在机上。每次复查都要人重新判断「现在到底差哪一件」。

本工具把这两条压成**机器可判的退出码**，并把测量→判定串成一条命令。

## 用法

命令一律从**仓库根**跑。`--replay` 的路径按「先 cwd、再仓库根」解析，
所以下面这种仓库根相对写法在任意目录下都成立：

```bash
python3 tools/qa/voca-37/ppcompare.py --check                 # 只判就绪，不动设备
python3 tools/qa/voca-37/ppcompare.py --run --tiers 520:1.15 --panel 1260x2720
python3 tools/qa/voca-37/ppcompare.py --replay tools/qa/voca-37/evidence/ev_r7_pp_target_geom.txt
python3 tools/qa/voca-37/test_ppcompare.py                    # 23 条离线单测
```

复算用的两份证据（`ev_r7_pp_target_geom.txt`、`ev_r8_pp_window.txt`）随本交付入库，
原文逐字取自 PR #25 `test/voca-37-stage3-regression`，未改一个字节：

| 文件 | sha256 |
|---|---|
| `ev_r7_pp_target_geom.txt` | `280eb1e8c721899d578ccf758febd4e2b27218f6868685b57987669443a41706` |
| `ev_r8_pp_window.txt` | `fedc74daae8cd5c2c9861bbc8eeadaebd9bb49be667a9e5a4daf9c3ad4fe97f0` |

## 退出码（不要把它们压成同一码）

| rc | 含义 | 谁解 |
|---:|---|---|
| 0 | 就绪 / Δpp 达标 | — |
| 10 | 无任何设备 | 人类：接平板 |
| 11 | 枚举到真机但未授权/离线 | 人类：平板上允许 USB 调试 |
| 12 | **只有模拟器** | 人类：接真机（模拟器口径不作 M4 证据） |
| 13 | **缺搜狗对照物** | 人类：给搜狗 APK 路径 |
| 14 | 缺 iSpeech | 装机专员：装本包 |
| 15 | 键盘没起来 | 自查环境（测量未发生，不是产品缺陷） |
| 30 | 有读数但 Δpp > 1.0 | 前端：键盘高度 |
| 40 | 复算缺一侧 | 证据文件问题，重取 |
| 41 | 复算读不出帧 / **证据文件不可读** | 证据文件问题，重取 |

「文件读不到」是 rc=41，**不抛回溯**：证据路径写错时调用方拿到的仍是可判的退出码。

## 判据（不在这里另立一套）

- 达标线：`docs/keyboard-ux-spec.md:430`「相对搜狗 ≤ 1 个百分点」；
- 分母：**该帧自己的 ime inset 帧底**（可用高），不是面板物理高；
- 档界：`371.0dp`（与 `band.TIER_SPLIT_DP` 同值）；
- `R21_SIGNED` 只披露，**不参与 pp 判定**（两条轴互不嵌套，12-05 已复核）。

## 与 A 支（`test/voca-37-m4-harness`）的合并契约

本仓库**没有 `develop`**，两条测试支线最终都合 `main`。A 支的 `m4_gate.py`
（rc 0/31/32）与本工具的 `--check`（rc 10–15）是**同一件事的两套切口**，
不能各留一套，否则后合入者会静默覆盖先合入者。合并时按下表归一，**只保留一套就绪门**：

| A `m4_gate.py` | 本工具 `--check` | 归一后 |
|---|---|---|
| 0 READY | 0 | 0 |
| 31 NOT_READY `no_device_online` | 10 无设备 / 11 未授权 | 10 / 11（保留细分） |
| 32 emulator_only | 12 | 12 |
| —（A 未区分） | 13 缺搜狗 / 14 缺 iSpeech | 13 / 14 |
| — | 15 键盘没起来 | 15 |
| 50 不达标 | 30 Δpp 不达标 | 30 |

契约：**归一后以本表为准，A 的 31/32/50 视为旧码**，两者不得同时出现在 `main`。
`README.md` 同名冲突以本文件为准（A 的 README 覆盖的是 `m4_gate`/`m4_run.sh` 用法，
合并时并入本文件的「与 A 支合并契约」一节）。

## 边界：这是薄子集，不是第二个实现

完整测量链是 PR #25 的 `ppwin.py` + `ppsum.py`（`tools/qa/voca-37/`）。
那两笔合入后应删掉本文件的测量部分、只留就绪门。反漂移由 `--replay` 兜着：
它对同一批已入库记录必须复现出与 `ppsum.py` 逐位相同的 Δpp
（`evidence/ev_m4_readiness_ppcompare.txt` §E：+0.92 / +7.09 / +0.43 / +0.43）。