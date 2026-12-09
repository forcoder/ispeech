# VOCA-657 A 段（vc11）真机取证 · 2026-12-09

## 设备与包自证

```
serial   FMR0224913042917          (ioreg USB: MRR-W29@00100000 / UDTGK22212000004)
model    ALN-AL00    qemu ""   release 12   wm 1260x2720
versionCode=11  versionName=1.5   lastUpdate=2026-12-09 15:44:28 (CST)
apk sha256 (机内 pm path 回拉 base.apk 实算)
  eb747b794cbc50cbf31a0c9ef825c13c2eec5b2fdb0f143330caaae8975a85f1
  = 送装包 ~/ispeech-artifacts/ispeech-sit-voca65-vc11-20261206-0653.apk 逐字节相同
安装: adb install -r **-d**（vc12 在机，降级安装；无 uninstall / 无 pm clear）
```

## 判据（延续 12-08 批准口径）

- ①⑤ 以「用户词库条目数 N」为主判据，候选 index0 为辅；logcat 在本 ROM 被抑制（实测 `logcat -d | grep -ci ispeech` = 3 条且全为系统级，无应用日志行），不作判据。
- N 由「设置 → 键盘与输入 → 用户词库」全量滚动枚举得出，基线 **N=50**（`dict-N0.json`）。
- 候选 index0 由「拼码 → 空格上屏 → 读宿主 EditText」取得，已验证 `klqt → 喂猫` 与词库一致。

## 逐项

| 项 | 判定 | 证据 |
|---|---|---|
| ① AC-3.4① | **未定** | 5 组连拼里 cand0 命中 2 组（klpw→喂窗、klfg→喂雨），2 组未命中，1 组读数被污染；词库 N 50→50 **无增长**。见 `case1-candidate-readings-firstrun.txt`、`c1-r{1..5}-*.png` |
| ③ AC-3.4③ | **pass（弱判据）** | 切离后回宿主再拼第二字，`klim` cand0 仍为编码本身（未学），N 50→50。`c3-after-return.png` |
| ⑤ AC-3.8 | 未跑 | 设备在跑到该项前掉线 |
| ⑥ AC-3.11 | 未跑 | 同上 |
| ② | 沿用 12-08 vc11 读数 | 按唤醒指令残余风险条，930 不在任何包内，不重开 |
| ④ | 未做 | 属 B 段（vc12 081e7df5），A 段不跑 |

## 阻塞

2026-12-09T08:01Z（CST 16:01）起 `FMR0224913042917` 从 USB 消失：
`ioreg` USB 产品名只剩 `MRR-W29`/`B01`/Hub/Studio Display，无 `ALN-AL00`；
`adb devices` 5037 仅 `emulator-5554`，5040 空，`mdns services` 空。
08:01–08:04Z 每 10–12s 复采 11 次，0 命中。→ 手机被物理拔离，非 adb/端口问题。

## 待补（设备回线后同一 run 内续跑）

A 段 ⑤⑥ + A 段 ① 的重跑（修掉 c1/c2 切分 bug，改用「词库 N +1」为主判据）；
B 段 vc12 081e7df5 只跑 ④。
