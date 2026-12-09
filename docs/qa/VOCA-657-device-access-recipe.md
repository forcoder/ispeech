# VOCA-657 真机取证：设备访问配方与三处门（MStudio 平面）

**结论：设备在 02:32–02:56Z 确实枚举在线、shell 可执行，但被安全锁屏挡住；
03:00Z 复测已物理断开（`ioreg` 手机计数 0）。且没有任何一个包同时含三处修复。
三处门没全部解除之前，6 项取证不可执行。**

2026-12-08T02:32–03:0xZ 在 MStudio 复测，`FMR0224913042917`（ALN-AL00）一度枚举在线、
`ro.kernel.qemu` 为空、shell / `input` / `dumpsys` 均可执行。此前多轮
「真机未回线 / USB 无 HUAWEI / adb 只有 emulator」的读数，根因是**取设备的姿势**
（见 §1–§2），不是硬件缺失——但**枚举到 ≠ 能取证**：
锁屏这一关仍未过（§3），且设备随后被拔走（§3 末）。

## 1. 症状与根因

默认 adb server（127.0.0.1:5037）**看不到**这台真机：

```text
$ adb devices -l
emulator-5554          device product:sdk_gphone64_arm64 model:sdk_gphone64_arm64
                       ← 0 台物理机
```

但 `ioreg` 侧设备与 ADB 端点都在：

```text
$ ioreg -p IOUSB -l -w 0 | grep -cE 'HUAWEI|ALN-AL00|FMR0224913042917'
7
$ ioreg -c IOUSBHostInterface -w0 -l | grep -A3 'ADB Interface'
+-o ADB Interface@2  ...  "bInterfaceClass" = 255  "bInterfaceSubClass" = 66
```

起一次带 trace 的 server 就能看到真正的失败点：

```text
$ ADB_TRACE=all adb nodaemon server
usb_osx.cpp:294 Found vid=12d1 pid=107e serial=FMR0224913042917
usb_osx.cpp:425 Could not open interface: e00002c5      ← 接口被别的进程独占
usb_osx.cpp:316 Could not find device interface
```

`e00002c5` = `kIOReturnExclusiveAccess`。macOS 的 USB 接口一次只允许一个进程占用，
**另一个 worktree 起的 adb server 已经把 ADB 接口攥住了**：

```text
$ lsof -nP -iTCP:5040 -sTCP:LISTEN
adb  52844  cookie  ...  TCP 127.0.0.1:5040 (LISTEN)
$ pgrep -fl adb
52844 adb -L tcp:5040 fork-server server --reply-fd 4
```

也就是说：5037 的 server 连不上，并不代表平板没插；只要**复用那个已经在跑、并且已经握住接口的 server**，
设备就是可达的。

## 2. 正确取法（可复制）

```bash
export PATH=/opt/homebrew/share/android-commandlinetools/platform-tools:$PATH

# 先看有没有别人已经握住设备（有则直接复用，不要 kill 它：那是别的任务在用的 server）
ADB_SERVER_SOCKET=tcp:127.0.0.1:5040 adb devices -l
#   FMR0224913042917  device usb:1048576X product:ALN-AL00 model:ALN_AL00 device:HWALN
```

若上面那条连不上（502 就没人握接口），再用默认 server 自己握：

```bash
adb kill-server && adb start-server && adb devices -l
```

两种姿势二选一即可，**不要同时起两个 server**——第二个必然拿到 `e00002c5`，
然后被误读成「设备不在线」。

## 3. 设备自证（2026-12-08T02:53Z 实采）

```text
$ ADB_SERVER_SOCKET=tcp:127.0.0.1:5040 adb -s FMR0224913042917 shell ...
ro.serialno             FMR0224913042917
ro.product.model        ALN-AL00
ro.kernel.qemu          (空)                        ← 真机，非模拟器
ro.build.version.release 12
ro.build.display.id     ALN-AL00 4.2.0.226(C00E215R10P2)
versionCode             11
versionName             1.6-voca173
$ ... shell input keyevent KEYCODE_WAKEUP → rc=0     ← shell 可执行
```

注意机上这版 `1.6-voca173`（回拉 sha256 `2218c7d6…`）**三个修复都不含**
（`shouldInterruptOnSelection` / `PersistedLearning` / `SelectionInterrupt` 计数均为 0），
不能拿它取证。

## 3. 第一处门：安全锁屏未解除（人做一次）

枚举到设备之后仍然取不了证，因为**锁屏没解**，UI 层被挡在外面：

```text
$ ... shell dumpsys trust | grep deviceLocked
User "机主" (id=0 ...): trusted=0, trustManaged=0, deviceLocked=1
$ ... shell dumpsys window | grep -E 'isKeyguardShowing|mDreamingLockscreen'
    mDreamingLockscreen=true
    isKeyguardShowing=true
$ ... shell wm dismiss-keyguard        # 无效
$ ... shell input swipe 630 2300 630 700 200   # 多次无效
$ ... shell input keyevent 3 / 4 / 82 / 26     # 均无效，焦点仍停在 NotificationShade
$ ... shell am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact
Starting: Intent { act=... }                   # 已启动，但焦点拿到的是
  mCurrentFocus=Window{...u0 NotificationShade}  ← 通知栏，不是宿主输入框
$ ... shell am start -n com.ispeech.ime/com.ispeech.settings.MainActivity
Warning: Activity not started, its current task has been brought to the front
  mCurrentFocus=Window{...u0 NotificationShade}  ← 设置页同样起不来
```

**`deviceLocked=1` + `isKeyguardShowing=true` + `wm dismiss-keyguard` 无效**
＝ 设了 PIN/密码类安全锁屏，adb 侧无法绕过（这是 Android 的设计，不是本机配置问题）。
所以：

- 设备**在**，但键盘 UI 起不来 → `fresh_host()` 必拿不到 EditText，
  `device_6cases.py` 会抛 `HarnessBlocked`；
- **需要人在平板上解锁一次**（输 PIN / 密码），并把「屏幕超时」调长或保持常亮；
- 解锁后 `dumpsys trust` 应变为 `deviceLocked=0`，再跑脚本才有意义。

这不是「设备缺失」，是**一次人工解锁动作**。

**补充（03:00Z）：设备随后又被拔掉。** 02:56Z 还能读 `versionCode=11`，
03:00Z 同一 server 返回 `device 'FMR0224913042917' not found`、`ioreg` 手机计数回到 0。
也就是说这台机在 MStudio 上的 USB 连接**本身就不稳定**（02:32 在线 → 02:56 在线 → 03:00 掉）。
所以真实卡点是两条：USB 要稳定插着（且 5037 那侧别抢接口），**并且**解锁屏。

## 4. 第二处门：~~没有一个包同时含 883+885+930~~（已订正：这不是门）

> **订正（2026-12-09T16:1xZ，质检第 4 轮打回项 1/2）**：本节原称「卡点是包，要出一版同时含
> 883+885+930 的包」。**这一条不成立**：VOCA-930 是把 `main` 上内联的三条中断判据抽成
> `selectionInterruptsLearning`/`applySelectionChange` 的**纯重构**，判据集合与真值表与 `main`
> 逐条相同（8/8 同值，凭据 `qa-evidence/voca657-vc13-final2/930-refactor-proof.txt`）。
> 所以 ②（AC-3.4② 移开光标必须中断）**不需要 930**，任何 `main` 派生包都跑的是同一套判据。
> **本单真正的门只剩一道：真机回线**（USB 稳定 + 解锁 + USB 调试授权）。
> 以下为原始记录，保留作留痕。

锁屏解除后，原以为卡点是「包」——当时记录称**没有任何一个 APK 同时含 883+885+930**：

| 产物 / 分支 | sha8 | 883 | 884 | 885 | 930 |
|---|---|---|---|---|---|
| `ispeech-sit-voca65-vc11-20261206-0653.apk` | `eb747b79` | Y | Y | Y | – |
| `ispeech-sit-voca930-vc12-20261206-2032.apk` | `bc967080` | – | – | – | Y |
| 机上现装 `1.6-voca173` | `2218c7d6` | – | – | – | – |
| 分支 `origin/fix/voca-883-phrase-interrupt` | — | Y | – | – | – |
| 分支 `origin/fix/voca-885-learning-gate-v3` | — | Y | – | Y | – |
| 分支 `origin/fix/voca-930-ac3.4-interrupt-criteria` | — | Y | – | – | Y |
| 分支 `origin/pyt/merge/voca-65-tree-v5.5` | — | Y | Y | Y | – |

~~所以「等真机回线」这句不是本单的卡点；真正要的是**出一版同时含 883+885+930 的包**
（vc11 加 930，或 merge tree v5.5 加 930），然后一轮跑完 6 项。~~
~~在此之前可以分两段取：vc11 出 ①③④⑤⑥，vc12 出 ②，并在 vc12 上复验 ①（930 改了中断判据，
理论上可能让 ① 回归，必须一起看）。~~

**以上两句已作废（见本节顶部订正）**：930 不改判据、② 不需要它，「等真机回线」**才是**
本单的卡点。分两段取的做法只对 ①④⑤⑥ 有参考价值（883/885/650 的差异是真的），对 ② 无意义。

## 5. 载荷注意

- 真机上是 **release 包**，`run-as` 不可用 → `scripts/qa/voca657/device_6cases.py` 的
  `snap_dict()` 直接返回 `None`，case1 的「词库 +1」逐轮核对会全部落空并误判 fail。
  在这台机上跑 ①/⑤，词库增长要改走「设置 → 键盘与输入 → 用户词库」条目数截图，
  或换 debug 包。
- 该 ROM 抑制 uid 级 logcat（`persist.log.tag=M`），`IspeechIme` 有时整段读不到；
  判据要能退回到词库条目数 / 系统级 ANR，不要只依赖 `phrase_learn` 那几行。