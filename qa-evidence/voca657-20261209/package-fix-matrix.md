# VOCA-657 包-修复矩阵（2026-12-09T02:2xZ 实算，MStudio）

判定目的：确认「设备回线后探针要装的那个包」是否足以支撑条目 3 的 6 项判定。

```
$ ispeech-sit-voca65-vc11-20261206-0653.apk
  package: name='com.ispeech.ime' versionCode='11' versionName='1.5' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 eb747b794cbc50cbf31a0c9ef825c13c2eec5b2fdb0f143330caaae8975a85f1
  shouldInterruptOnSelection     1
  cursorFollowsLastCommit        1
  PersistedLearning              17
  CandidateCommitPolicy          0

$ ispeech-sit-voca885-vc11-20261205-1738.apk
  package: name='com.ispeech.ime' versionCode='11' versionName='1.5' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 c474493cc944043e5a66d013e67a9df6fbc5fed0668b3eb9784310e6552a9b65
  shouldInterruptOnSelection     1
  cursorFollowsLastCommit        1
  PersistedLearning              17
  CandidateCommitPolicy          0

$ ispeech-voca173-mainplus650-vc12.apk
  package: name='com.ispeech.ime' versionCode='12' versionName='1.5-voca173' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 081e7df5f26da80788ef614af9ff4ea094d08d65e591aa1240ec697310cb0f6b
  shouldInterruptOnSelection     0
  cursorFollowsLastCommit        0
  PersistedLearning              0
  CandidateCommitPolicy          2

$ ispeech-sit-voca121-vc13-20261208-0800.apk
  package: name='com.ispeech.ime' versionCode='13' versionName='1.6' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 fb6b0f66d0357133a8bceb43fd075ef232f88f23b44abafb78df6e237a7223c4
  shouldInterruptOnSelection     0
  cursorFollowsLastCommit        0
  PersistedLearning              0
  CandidateCommitPolicy          2

$ ispeech-voca121-main-fd1d686-vc12-20261208.apk
  package: name='com.ispeech.ime' versionCode='12' versionName='1.6' platformBuildVersionName='14' platformBuildVersionCode='34' compileSdkVersion='34' compileSdkVersionCodename='14'
  sha256 0f47aa3ce557af7a17efd3b4cdd09d40962ccdd70c708308c06a3d422d6d7fca
  shouldInterruptOnSelection     0
  cursorFollowsLastCommit        0
  PersistedLearning              0
  CandidateCommitPolicy          0

```

## 结论

- `883` = `shouldInterruptOnSelection` + `cursorFollowsLastCommit`（词组中断判定），`885` = `PersistedLearning`，`650` = `CandidateCommitPolicy`。
- **vc11**（`eb747b79`）含 883 + 885，**无 650** → ①③⑤⑥ 可判，④（AC-3.7/3.12 候选序）不可信。
- **vc12**（`081e7df5`，即探针指定的待装包）只含 650，**883 与 885 全缺** → 在其上跑 ①⑤ 必出假 fail，②③ 亦不可信。
- 因此**不存在**一个包能一次判完 6 项；探针原指令「装 vc12 跑全部 6 项」会产出错误 no-go。

## 设备读数（同轮）

```
  List of devices attached
  192.168.111.204:5555   offline transport_id:2
  emulator-5554          device product:sdk_gphone64_arm64 model:sdk_gphone64_arm64 device:emu64a transport_id:1
  
  ioreg 华为/ALN/MRR/FMR/UDTGK 命中数: 0
```
