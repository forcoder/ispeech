# VOCA-657 条目 3 词组自学习 6 项（真机 release 包）

```
serial     UDTGK22212000004
model      MRR-W29
qemu       
release    12
display    MRR-W29 4.2.0.213(C00E100R3P4)
wm_size    Physical size: 1600x2560
versionCode 11
versionName 1.5
lastUpdate  2026-12-08 13:51:04
apk_sha256 eb747b794cbc50cbf31a0c9ef825c13c2eec5b2fdb0f143330caaae8975a85f1
host_utc   2026-12-08T05:52:51Z
```

| 项 | 判定 | 读数 |
|---|---|---|
| ① AC-3.4① 连续拼两个不同单字不动光标（同会话 10 组） | **fail** | commit 0/10，reason=interrupt(不带 count)=0，persisted=true 0/10 |
