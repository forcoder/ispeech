# VOCA-657 ⑤ vc11 复跑 · 包认证 + 第 0 步读数（MStudio 平面）

日期：2026-12-05T15:4xZ ｜ 宿主：`MStudio`（Darwin 27.2.0 / arm64）
看守：`01a24560-40f9-7a9a-9458-fb7de60bf9b8`（督导员 14:2xZ 改挂 MStudio 侧测试工程师）

## 第 0 步：设备门不成立 → 判据不跑

```
$ adb devices -l
List of devices attached
192.168.111.204:5555   offline transport_id:1        ← 已判定的假端点（端口通、握手不过）

$ adb devices | grep -c 'device$'          → 0
$ adb mdns services                        → 空
$ ioreg -p IOUSB -l -w 0 | grep -ciE 'HUAWEI|ALN-AL00|FMR0224913042917|MRR-W29|UDTGK22212000004'
                                            → 0
$ ioreg -p IOService -l -w 0 | grep -ciE 'HUAWEI|ALN-AL00|MRR-W29|UDTGK22212000004'
                                            → 0
$ system_profiler SPUSBDataType | grep -iE 'HUAWEI|MRR|ALN'   → 空
```

补充动作：`adb kill-server` 重启后复测同读数；连续 3 轮探针（间隔 4 s）均为
`192.168.111.204:5555 offline`，`ioreg` 手机类计数恒 0。

`UDTGK22212000004` 在本平面**不存在**，`versionCode` / `ro.kernel.qemu` 两项无法读取。
按看守纪律「任一不满足 → 回一行读数结束，不跑判据」，第 2 步、第 3 步**未执行**。

> `emulator-5554` 本平面亦不在线；即便在线也不作为真机证据（硬约束）。
> `192.168.111.204:5555` 不计入回线证据（硬约束，本轮实测仍 `offline`）。

## 第 1 步：包能力自证 —— **pass**

```
$ A=~/ispeech-artifacts/ispeech-sit-voca885-vc11-20261205-1738.apk
$ stat -f%z "$A"               → 139233374
$ shasum -a 256 "$A"           → c474493cc944043e5a66d013e67a9df6fbc5fed0668b3eb9784310e6552a9b65
$ unzip -p "$A" 'classes*.dex' | strings | grep -c PersistedLearning   → 17
$ unzip -p "$A" 'classes*.dex' | strings | grep -c PhraseLearnGate     → 4
$ unzip -p "$A" 'classes*.dex' | strings | grep -o 'Lcom/ispeech/settings/store/PersistedLearning;' | head -1
                               → Lcom/ispeech/settings/store/PersistedLearning;

$ aapt2 dump badging "$A" | head -1
package: name='com.ispeech.ime' versionCode='11' versionName='1.5'

$ unzip -t "$A"                → zip OK
$ apksigner verify --print-certs "$A"
Signer #1 certificate DN: CN=iSpeech Prototype, OU=iSpeech, O=iSpeech, L=Guangzhou, ST=Guangdong, C=CN
```

- `versionCode=11` 达成看守门槛；sha256 `c474493c…` 与 SRE 09:47Z 在 VOCA-885 公布的值**逐字一致**。
- `PersistedLearning` 计数 17（≥1），四态实现类在包内 → 满足第 1 步「能力自证」。
- 全盘无第二个 vc11 包（遍历 `~/ispeech-artifacts/*.apk` 仅此一个 `versionCode=11`）。

## 结论

- 第 1 步 **pass**；第 0 步 **不成立**（设备不在 MStudio 平面）。
- 第 2 步（`Corrupted` / `NoKey`）、第 3 步（① 连拼回归）**未跑，无读数，不判 go**。
- 卡的已不是包：包在 MStudio 身份完整、sha256 可复核；缺的是**设备与包在同一平面**。

## 附：本 plane 侧已备好的搭桥物

包已切 ≤60 MB 分片并逐一校验，供能看见设备的平面直接拼装：

| 分片 | 字节 | sha256 |
|---|---|---|
| `voca885vc11.part-aa` | 62914560 | `fbd83fe8a21929bc1cc70fd6e33beca518165290b9b1f36ba5403f49056ca6ba` |
| `voca885vc11.part-ab` | 62914560 | `c1a005f2ae1a029c843604f78f45d5113f6031453d6b5039e5238ba21983d7d7` |
| `voca885vc11.part-ac` | 13404254 | `ecc11c0f71636bc47c5530605feea71256cd8a83e54624bc74113d0c27ff2068` |

```
cat voca885vc11.part-aa voca885vc11.part-ab voca885vc11.part-ac > voca885vc11.apk
shasum -a 256 voca885vc11.apk   # 须为 c474493cc944043e5a66d013e67a9df6fbc5fed0668b3eb9784310e6552a9b65
```

本机实测：三片拼接后与源包 `cmp` 逐字节一致（BYTE-IDENTICAL），sha256 同为 `c474493c…`。