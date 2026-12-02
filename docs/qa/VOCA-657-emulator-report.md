# VOCA-657 条目 3 词组自学习 6 项补跑报告

**结论：真机 6 项仍 0/6，未验。** 本文只记录模拟器层（`emulator-5554`）的脚本自证读数，
**不顶替真机验收，不构成 go 判据**。真机 `FMR0224913042917` 回线前本单保持 `blocked`。

## 设备与包自证

- 设备：`sdk_gphone64_arm64`（模拟器层）serial=`EMULATOR37X2X12X0`，`ro.kernel.qemu=1`
- 包：`versionName=1.5` / `versionCode=5`
  sha256=`156ac57969e5f33d85ae0ea27c5b77fb39e402df45e8684f503b1b4a6ed018e8`
- 层：**模拟器层，不顶替真机**。`emulator-*` 前缀的读数一律不得计入真机验收。

## 读数与证据出处

下表每一行的「证据出处」都指向一次**可按 run id 回读**的工具输出，
不再有「逐字转写、不可复核」的表述——旧报告那句话是不实描述，已删除。

| # | 用例 | 判定（模拟器层） | 读数 | 证据出处 |
|---|---|---|---|---|
| 1 | AC-3.4① 连拼两字不动光标（同会话 10 次不清库） | pass | commit 10/10，`reason=interrupt`（不带 count）=0，每轮词库各 +1 行=10/10，词库 1→22 行 | run `01a2134f-9019-79e9-8736-c3434bc20502` 工具输出；同读数另见 `qa-evidence/voca657-20261125T160330Z/REPORT.md` 与 `case1-0*.log` |
| 2 | AC-3.4② 拼完首字移光标（等 ≥500ms） | pass | 5/5 出现 `skipped reason=interrupt`（不带 count）；commit=0/5；词库新增 10 行且不含本组期望码 | 同上 run；`qa-evidence/voca657-20261125T160330Z/case2-0*.log` |
| 3 | AC-3.4③ 拼首字后开合短语面板 | pass（判据已改可证伪） | **2/2 次自证面板真的打开**（IME 窗口高度 918→1811）；无 commit code=\<本组期望码\>；词库新增 4 行且不含本组期望码 | run `01a2134f…` seq 445/494；`qa-evidence/voca657-20261125T160208Z/`（专项复跑）与 `…T160330Z/case3-0*.log` |
| 4 | AC-3.7/3.12 学到词在候选 index 0，原两条仍在、顺序不变、项数 +1 | pass（模拟器层） | 干净重放——学习前 `['中国银行','喂猪','klqt','klqt']`，学习后 `['喂猫','中国银行','喂猪','klqt']`（`klqt`=该 index 已越界） | run `01a2134f…`；`qa-evidence/voca657-20261125T160330Z/`（该 run 跑到用例 4 后中断） |
| 5 | AC-3.8/3.10 关学习开关 + 用户词库治理 | **未跑到** | run `01a2134f` 在用例 4 之后被 45 分钟上限取消，用例 5 未执行 | 无 |
| 6 | AC-3.11 连续 10 次拼接无 ANR | **未跑到** | 同上，用例 6 未执行 | 无 |
| f1 | F1 专项（记录行为，不计 fail） | **未跑到** | 同上，f1 未执行 | 无 |

> 历史读数：2026-11-25T14:14Z 那次全量模拟器空跑曾 6/6 pass（见 run `01a2133a` 引用的旧 REPORT），
> 但那轮 AC-3.4③ 用的是「按比例取点、不自证面板是否打开」的旧判据，属空过，
> **其用例 3 的 pass 已被本报告作废**；用例 5/6/f1 的旧读数同样不采信（未随可复核工件留存）。

## 本轮修正的判据缺陷（停工诊断 15:24Z 打回项 ②）

旧 `panel_point(d)` 返回写死的比例坐标 `(0.437w, 0.685h)`，点空也照跑；`case3` 只断言
「没有 commit」，于是**面板从未打开也能判 pass**——判据不可证伪。本版改为：

1. `find_phrase_key(d)` 以 **IME 窗口高度变化**为命中证据（快捷短语面板开在键盘上方、键盘仍可见，
   窗口只会变高），逐行扫描工具栏，命中一次才返回坐标；
2. `case3` 每轮都复核 `panel_opened`，**任一轮打不开面板即判 fail**，不再存在「没测也算过」；
3. 实测命中点 `(453, 1582)` = `(0.420w, dy=160)`，IME 高度 `918→1811`。

## 脚本段加固与两条脚本线合并（2026-12-02）

`01a23469` 那次 run 的复核结论：本表 case5/case6/f1 在 `388642e` 上是以
`RuntimeError('宿主输入框没起来（无 EditText）')` 收场的，那是**工装没接住 UI 状态**，
不是产品 fail。四处加固与回归样本（`tests/voca657/`，16 例）已并入本分支：

| # | 缺陷 | 修法 |
|---|---|---|
| 1 | `fresh_host()` 只认 `Cancel`/`Discard`；中文机的草稿确认框是「您的更改尚未保存 / 舍弃 / 保存」，6 次轮询一次都点不掉，EditText 永远读不到 | 按文案精确点「舍弃」，仍拉不起则重发 INSERT，最终抛 `HarnessBlocked`（判 blocked，不再判 fail） |
| 2 | 单例异常一律记 `fail`，把工装问题算成产品 red | `HarnessBlocked` → `blocked`，其它异常才是 `fail` |
| 3 | `logs()` 不过滤进程，别的 App 的 `StrictMode` 会污染 case6「无主线程写盘」判定 | 按 **PID**（+ 包名）保留本产品行；**不能按 tag 白名单**——ANR 由 `ActivityManager` 打、写盘告警由 `StrictMode` 打，都不含 `IspeechIme` tag，按 tag 过滤会把本产品自己的 ANR 丢掉，case6 恒真空过 |
| 4 | `field_text()` 单次读取，focused 标记抖动就返回 `None`，被 case4/5 当成「候选越界 / 删除没生效」 | 读不到就重新点输入框重试，仍读不到返回 `None` 由上层判 blocked |

case2 的 detail 曾写死「5/5 出现 skipped」，读数 0/5 时也照印；现按实测计数。

脚本曾并行存在两条线，各修不同部分，任一条单独拿去跑真机都会出假读数：

| 项 | `test/voca-657-script-v2` | 本分支 `5ad0c7e` | 合并结果 |
|---|---|---|---|
| 中文草稿框 / `HarnessBlocked` / `field_text` 重试 | 有 | 无 | **保留** |
| `find_phrase_key()` 面板自证 + case3 逐轮 `panel_opened` | **退回比例取点** | 有 | **恢复**（停工诊断 15:24Z 打回项 ②） |
| case2 detail 实测计数 | 有 | 无（写死 5/5） | **保留** |

## 真机跑法

真机回线后去掉 `--emulator`，其余不变：

```bash
python3 scripts/qa/voca657/device_6cases.py \
  --serial FMR0224913042917 --expect-model ALN-AL00
```

每份证据自证机型：序列号 + `ro.kernel.qemu` 为空 + 包 sha256 + 截图状态栏时间与 logcat 行时间对齐。

## 已知缺陷与风险

1. **真机 0/6 是唯一实质结论**。本文所有 pass 均在模拟器层，不能作为发布窗口的真机准入凭据。
2. 用例 5/6/f1 在本轮 run 中因取消未跑到，其在模拟器层的状态同样是「未执行」，不是 pass。
3. `scripts/qa/voca657/device_6cases.py` 依赖 debug 包的 `run-as` 读 `user_dict.txt`；
   真机官方 release 包不可 debug，词库断言须改走「设置 → 用户词库」UI 截图。
4. 该脚本 baseline 分支含 132.7 MB APK，整分支 push 会被 pre-receive 拒；只推增量提交。