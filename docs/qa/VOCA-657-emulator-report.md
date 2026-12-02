# VOCA-657 条目 3 词组自学习 6 项 —— 模拟器空跑报告（合并版）

- 层：**模拟器层，不顶替真机**。本报告**不是**真机验收凭据，真机 6 项仍 0/6。
- 设备：`sdk_gphone64_arm64`，serial=`EMULATOR37X2X12X0`（`ro.kernel.qemu=1`）
- 包：`com.ispeech.ime` versionName=1.5 versionCode=5，debug 包（run-as 可用）
  sha256=`156ac57969e5f33d85ae0ea27c5b77fb39e402df45e8684f503b1b4a6ed018e8`
- 脚本：`scripts/qa/voca657/device_6cases.py`（一条命令跑完 6 项 + F1）
- 生成：2026-11-25T14:14:16Z（run `01a212dd-30b2-7d55-bcfa-ec78e8436f8a`）

## 关于原始证据文件

生成该报告的那次 run 以 `cancelled` 终态结束，其 workdir（连同 `qa-evidence/voca657-emulator-run/`
下的 logcat 段与截图）已被回收销毁。下表读数是从该 run 的工具输出**逐字转写**，不是重新跑的；
`caseN-*.log` / `*.png` / `user_dict-*.txt` 文件本身**已不存在**，不可复核。

## 6 项判定

| # | 用例 | 判定 | 读数（转写） |
|---|---|---|---|
| 1 | AC-3.4① 连拼两字不动光标（同会话 10 次不清库） | pass | commit 10/10，interrupt(不带 count)=0，每轮词库各 +1 行=10/10，词库 1→22 行 |
| 2 | AC-3.4② 拼完首字移光标（等 ≥500ms） | pass | 5/5 出现 skipped reason=interrupt（不带 count）；commit=0/5 |
| 3 | AC-3.4③ 拼首字后开合短语面板 | pass（**弱判据，见风险 R1**） | 2 次均无 commit code=<本组期望码>；词库新增不含本组期望码 |
| 4 | AC-3.7/3.12 学到词在候选 index 0，原两条在、顺序不变 | pass | 学后 index 0/1/2/3 = ['喂猫','中国银行','喂猪','klqt']（学后项数 +1） |
| 5 | AC-3.8/3.10 关学习开关 + 用户词库治理 | pass | 关闭态 reason=disabled=True 且无新增；设置页可见/单条删除/清空后「暂无学习记录」均 True；删除后 index 0 回到「中国银行」 |
| 6 | AC-3.11 连续 10 次拼接无 ANR | pass | commit=10；同一 pid 全程（9729）；ANR 命中=0；`dumpsys` not responding=False；StrictMode=0 |
| f1 | F1 专项（记录行为，不计 fail） | info | A 组(<300ms) 中断 5/5；B 组(500~1000ms) 中断 5/5 |

GO/NO-GO：**不判定**（模拟器层）。

## 风险

- **R1（关键）** AC-3.4③ 的判据是弱判据（只断「无 commit + 无新增」）。旧实现里「短语」键的落点靠
  写死比例坐标，点空也判 pass，属空过。现行脚本已改为 `find_phrase_key()`：以 IME 窗口高度变化
  自证面板真的被打开，任一轮打不开即判 fail（不再空过）。**但该自证只在模拟器上验过，
  真机键盘布局不同，回线后仍需先看一次命中日志再采信本项读数。**
- **R2** 用例 4 的候选条靠逐 index 上屏枚举推断，`klqt` 原样上屏即表示该 index 已越界，
  不能据此断言「项数恰好 +1」。
- **R3** F1 专项 A/B 两组都 5/5 触发中断，说明 300ms 宽限在模拟器上不构成区分度，
  该读数对真机无参考价值。

## 脚本段加固（2026-12-02，不改判据、不动产品代码）

`01a23469` 那次 run 的复核结论：本表 case5/case6/f1 在 `388642e` 上是以
`RuntimeError('宿主输入框没起来（无 EditText）')` 收场的，那是**工装没接住 UI 状态**，
不是产品 fail。四处加固已落回本文件对应的脚本，回归样本见 `tests/voca657/`：

| # | 缺陷 | 修法 |
|---|---|---|
| 1 | `fresh_host()` 只认 `Cancel`/`Discard`；中文机的草稿确认框是「您的更改尚未保存 / 舍弃 / 保存」，6 次轮询一次都点不掉，EditText 永远读不到 | 按文案精确点「舍弃」，仍拉不起则重发 INSERT，最终抛 `HarnessBlocked`（判 blocked，不再判 fail） |
| 2 | 单例异常一律记 `fail`，把工装问题算成产品 red | `HarnessBlocked` → `blocked`，其它异常才是 `fail` |
| 3 | `logs()` 不过滤进程，别的 App 的 `StrictMode` 会污染 case6「无主线程写盘」判定 | 默认只留本产品进程行（`IspeechIme`） |
| 4 | `field_text()` 单次读取，focused 标记抖动就返回 `None`，被 case4/5 当成「候选越界 / 删除没生效」 | 读不到就重新点输入框重试，仍读不到返回 `None` 由上层判 blocked |

另一处读数上报 bug：case2 的 detail 曾写死「5/5 出现 skipped」，读数 0/5 时也照印，
报告会自相矛盾；现改为按实测计数。

## 真机跑法

真机 `FMR0224913042917` 回线后，去掉 `--emulator`，其余不变：

```bash
python3 scripts/qa/voca657/device_6cases.py \
  --serial FMR0224913042917 --expect-model ALN-AL00
```

每份证据自证机型：序列号 + `ro.kernel.qemu` 为空 + 包 sha256 + 截图状态栏时间与 logcat 行时间对齐。