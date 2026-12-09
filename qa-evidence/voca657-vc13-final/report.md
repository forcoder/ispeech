# VOCA-657 条目 3 六项复跑（vc13 / 1.6，真机）

```
serial       UDTGK22212000004
model        MRR-W29
device       HWMRR-Q
qemu         
release      12
display      MRR-W29 4.2.0.213(C00E100R3P4)
wm           Physical size: 1600x2560
versionCode  13
versionName  1.6
apk_sha256   fb6b0f66d0357133a8bceb43fd075ef232f88f23b44abafb78df6e237a7223c4
host_utc     2026-12-09T13:26:25Z
```

| 项 | 判定 | 读数 |
|---|---|---|
| case1 | **pass** | commit=10/10，interrupt=0，pid=6659（同会话单 pid=True），宿主失败=0 |
| case4 | **fail** | 候选序=['中国银行', '喂猪', '喂猫']（index0=中国银行；中国银行=True；喂猪=True；项数=3） |
| case6 | **pass** | 逐次 not responding=[0, 0, 0, 0, 0, 0, 0, 0, 0, 0]，ANR=0，StrictMode=0 |
