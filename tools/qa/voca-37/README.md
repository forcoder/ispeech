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
python3 tools/qa/voca-37/test_ppcompare.py                    # 29 条离线单测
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

## A 支退役：`test/voca-37-m4-harness` 判 superseded（12-10 打回项 4 的裁定）

打回项 4 给的两条路里，本条走第二条：**A 支确认被本支取代，不重切、不建 PR**。
依据全部可复跑（`gh` 命令附在每行后面）：

| 依据 | 实测 |
|---|---|
| A 从未有 PR，且已与 `main` 脱节 | `gh pr list --head test/voca-37-m4-harness` → `[]`；`gh api .../compare/main...test/voca-37-m4-harness` → `behind_by=16`、`ahead_by=28`、**275 个文件** |
| A 的 28 个提交里 26 个是 PR #25 的 Stage 3 全量 | `gh api .../compare/1b7cf02...1cc42fd` → `ahead_by=2`，即 A 只在 `1b7cf02` 之上加了自己那 2 个提交（`m4_gate` 门禁 + 回归脚本落盘） |
| A 的测量/判据段无法独立成立 | `m4_run.sh` 第 2–4 步直接调 `ppwin.py` / `ppsum.py`；这两个文件只在 PR #25（未合）里，`main` 上 `tools/qa/voca-37/` **一个文件都没有**（`ls-tree main` 计数 0） |
| `main` 侧不引用 A 的三码 | `git grep -nE 'm4_gate|m4_run' main -- .` → 无命中 |

**A 独有的两条防腐纪律已并入本工具，不随 A 退役**：
① 目标几何核对——`--check` 现在打出 `target=1260x2720@520` 与 `geometry_match`，
不同形时 `WARN` 并要求证据写实际读数（不许静默沿用旧参数）；
② 被测包在手性——`--check --apk <path>`，路径不存在落 **rc=16**（旧 docstring 已登记但未接线，本轮接上）。
该判断在**设备闸门之前**执行，所以没有真机时 `--check --apk /nope/x` 也稳定给 16，
不会被 `real_device` 的 rc=12 先截走；复现命令就是原样的 `--check --apk /nope/x`，不需要加 `--allow-emulator`。

退役不改任何数值判据：pp 的达标线、分母、档界一字未动。

关于 A 的 `31/32/50` 三码，准确说法是：**那三个码仍在 A 支文件里**（`m4_gate.py:142/151/160/232`
照样 `return 31/32`），A 支也仍在远端（`1cc42fd`）。退役指的是
**`main` 侧不引用它们、A 支不再送检、本文件是唯一送检入口**，
不是「代码已从所有分支消失」。要让三个码真正消失，只能由 owner 删支。

## 边界：这是薄子集，不是第二个实现

完整测量链是 PR #25 的 `ppwin.py` + `ppsum.py`（`tools/qa/voca-37/`）。
那两笔合入后应删掉本文件的测量部分、只留就绪门。反漂移由 `--replay` 兜着：
它对同一批已入库记录必须复现出与 `ppsum.py` 逐位相同的 Δpp
（`evidence/ev_m4_readiness_ppcompare.txt` §E：+0.92 / +7.09 / +0.43 / +0.43）。