# VOCA-657 停摆核查：设备读数 + 包-修复矩阵（2026-12-09T02:2xZ，MStudio）

目的：核对「设备掉线，条目 3 未跑」这条停摆理由是否成立，并检查设备回线后现有包能否一次判完 6 项。

## 1. 设备读数（本轮实采）

```
$ ioreg -p IOUSB -w0 | grep -oE '\+-o [^<]*'   # USB 总线上的设备节点
  +-o Root  
  +-o AppleT6050USBXHCIAUSS@08000000  
  +-o AppleT8142USBXHCI@00000000  
  +-o AppleT8142USBXHCI@02000000  
  +-o AppleT8142USBXHCI@01000000  
  +-o B01@01100000  
  +-o AppleT8142USBXHCI@03000000  
  +-o USB2.0 Hub@03100000  
  +-o Studio Display@03130000  
  +-o USB3 HUB@03200000  
  +-o USB3.1 Hub@03240000  
  +-o AppleEmbeddedUSBXHCIASMedia3142@10000000  
  +-o USB3.1 Hub@10100000  
  +-o USB2.0 Hub@10300000  
  +-o USB Receiver@10330000  

$ ioreg -p IOUSB -l -w 0 | grep -ciE 'HUAWEI|MRR-W29|ALN-AL00|FMR0224913042917|UDTGK'
  0

$ adb -P 5037 devices -l
  List of devices attached
  192.168.111.204:5555   offline transport_id:2
  emulator-5554          device product:sdk_gphone64_arm64 model:sdk_gphone64_arm64 device:emu64a transport_id:1
  

$ adb -P 5038 devices -l
  List of devices attached
  emulator-5554          device product:sdk_gphone64_arm64 model:sdk_gphone64_arm64 device:emu64a transport_id:1
  

$ adb -P 5039 devices -l
  List of devices attached
  emulator-5554          device product:sdk_gphone64_arm64 model:sdk_gphone64_arm64 device:emu64a transport_id:1
  

$ adb -P 5040 devices -l
  List of devices attached
  

$ adb -P 5041 devices -l
  List of devices attached
  emulator-5554          device product:sdk_gphone64_arm64 model:sdk_gphone64_arm64 device:emu64a transport_id:1
  

$ adb mdns services
  List of discovered mdns services
  adb-2VD0223C27007625	_adb._tcp	192.168.111.220:5555
  

$ ping -c1 192.168.111.204        # 历史无线端点，端口通但 adb 握手失败
  1 packets transmitted, 1 packets received, 0.0% packet loss
  round-trip min/avg/max/stddev = 3.525/3.525/3.525/0.000 ms
$ adb connect 192.168.111.204:5555
  already connected to 192.168.111.204:5555
$ adb -s 192.168.111.204:5555 shell getprop ro.serialno
  adb: device offline
```

读数结论：USB 总线上 0 台手机（只有 Studio Display / USB Hub / USB Receiver），5 个 adb 端口全部只有 emulator-5554，
mdns 空。192.168.111.204:5555 是已判定的假端点（ping 通、端口开、adb 握手不过，恒 offline），不构成真机证据。
→ **物理断开成立**，不是取设备姿势问题。

## 2. 包-修复矩阵（逐个 APK 实算 dex 符号）

修复符号映射：883 = `shouldInterruptOnSelection` + `cursorFollowsLastCommit`；885 = `PersistedLearning`；650 = `CandidateCommitPolicy`；930 = `SelectionInterrupt`。

```
$ ispeech-sit-voca65-vc11-20261206-0653.apk
  package: name='com.ispeech.ime' versionCode='11' versionName='1.5' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 eb747b794cbc50cbf31a0c9ef825c13c2eec5b2fdb0f143330caaae8975a85f1
  shouldInterruptOnSelection     1
  cursorFollowsLastCommit        1
  PersistedLearning              17
  CandidateCommitPolicy          0
  SelectionInterrupt             0

$ ispeech-sit-voca885-vc11-20261205-1738.apk
  package: name='com.ispeech.ime' versionCode='11' versionName='1.5' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 c474493cc944043e5a66d013e67a9df6fbc5fed0668b3eb9784310e6552a9b65
  shouldInterruptOnSelection     1
  cursorFollowsLastCommit        1
  PersistedLearning              17
  CandidateCommitPolicy          0
  SelectionInterrupt             0

$ ispeech-voca173-mainplus650-vc12.apk
  package: name='com.ispeech.ime' versionCode='12' versionName='1.5-voca173' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 081e7df5f26da80788ef614af9ff4ea094d08d65e591aa1240ec697310cb0f6b
  shouldInterruptOnSelection     0
  cursorFollowsLastCommit        0
  PersistedLearning              0
  CandidateCommitPolicy          2
  SelectionInterrupt             0

$ ispeech-sit-voca121-vc13-20261208-0800.apk
  package: name='com.ispeech.ime' versionCode='13' versionName='1.6' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 fb6b0f66d0357133a8bceb43fd075ef232f88f23b44abafb78df6e237a7223c4
  shouldInterruptOnSelection     0
  cursorFollowsLastCommit        0
  PersistedLearning              0
  CandidateCommitPolicy          2
  SelectionInterrupt             0

$ ispeech-voca121-main-fd1d686-vc12-20261208.apk
  package: name='com.ispeech.ime' versionCode='12' versionName='1.6' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 0f47aa3ce557af7a17efd3b4cdd09d40962ccdd70c708308c06a3d422d6d7fca
  shouldInterruptOnSelection     0
  cursorFollowsLastCommit        0
  PersistedLearning              0
  CandidateCommitPolicy          0
  SelectionInterrupt             0

```

| 包 | 883 | 885 | 650 | 930 |
|---|---|---|---|---|
| vc11 `eb747b79` | Y | Y | – | – |
| vc11(885) `c474493c` | Y | Y | – | – |
| vc12 `081e7df5`（探针指定待装包） | – | – | Y | – |
| vc13 `fb6b0f66` | – | – | Y | – |
| main vc12 `0f47aa3c` | – | – | – | – |

**没有任何一个现存 APK 同时含 883 + 885 + 650**，且全部缺 930。

> **订正（2026-12-09T16:1xZ，质检第 4 轮打回项 1/2）**：「全部缺 930」这句不影响 ② 的可判性，
> 当时把它当成一条门是错的。VOCA-930 是把 `main` 上内联的三条中断判据抽成
> `selectionInterruptsLearning`/`applySelectionChange` 的**纯重构**，判据集合与真值表与 `main`
> 逐条相同（8/8 同值，凭据 `qa-evidence/voca657-vc13-final2/930-refactor-proof.txt`）。
> 所以 ② 在任何 `main` 派生包上跑的都是同一套判据；下表把 ② 标成「依赖 883」也只对 883 的
> 内容判据成立，对「移开光标必须中断」不成立。**本单真正的门只有一道：真机回线。**

## 3. 6 项 × 包 判定可行性

| 项 | 依赖修复 | vc11 可判 | vc12 可判 |
|---|---|---|---|
| ① AC-3.4① 连续单字成词 | 883 | ✅ | ❌ 缺 883 → 必出假 fail |
| ② AC-3.4② 移光标中断 | 883（930 为后续收紧） | ✅ | ❌ 缺 883 |
| ③ AC-3.4③ 切面板不新增 | — | ✅ | ✅ |
| ④ AC-3.7/3.12 候选序 index 0 | 650 | ❌ 缺 650 | ✅ |
| ⑤ AC-3.8/3.10 关闭学习开关 | 885 | ✅ | ❌ 缺 885 → 必出假 fail |
| ⑥ AC-3.11 连拼无 ANR | — | ✅ | ✅ |

结论：**必须分两段取证**——vc11 出 ①②③⑥，vc12 出 ④；不存在一轮跑完 6 项的包。
探针原指令「装 vc12 跑全部 6 项」会产出错误的 no-go（①⑤ 假 fail）。
