# VOCA-477 签名凭据暴露面结论 · 构建时注入 · 轮换建议

结论（三行）：① `keystore/keystore.properties` 的明文口令与同名 jks **此刻仍在 `main` 顶端**（不只是历史），仓库自 2026-11-07 起公开，证书按已泄露处理；② 构建时注入已随 PR #54 提交，本机三场景实跑通过；③ **必须重签**（换口令无效），历史重写建议不做，由人类签字。

## 1 暴露面

- **不是历史遗留，是当前状态**：`origin/main` = `fd1d686` 仍跟踪 `keystore/keystore.properties`（`storeFile` / `storePassword` / `keyAlias` / `keyPassword` 四项明文）与 `keystore/ispeech-release.jks`。该文件自 `72bb547`（2026-10-17）引入后从未修改。
- **公开窗口**：`gh repo view forcoder/ispeech` → `visibility=PUBLIC`、`createdAt=2026-11-07T03:11:32Z`（当前 0 fork / 0 star，但不影响匿名克隆）。即口令与私钥自 2026-11-07 起全网可读约 32 天。
- **私钥可解出（已实测）**：用历史口令对该 jks 执行 `keytool -list -v` 成功，输出 `SHA256: 70:B4:F4:A2:…:2A:C7` —— 口令只是保护层，私钥本身已在仓库里。
- **已交付包签名对照（`apksigner verify --print-certs`）**：

| 包集合 | 证书 SHA-256 | 判定 |
|---|---|---|
| `dist/` 6 个 release 包（v1.0 / v1.1 / v1.2 / v1.3-build1 / v1.3 / v1.5） | `70b4f4a2…2ac7` | **全部由泄露证书签名** |
| `dist/` 2 个 debug 包 | `857ce64e…a0ed` | Android 默认 debug key（同样不可用于分发） |
| SIT 交付包 `~/ispeech-artifacts/ispeech-sit-*`（12-04～12-08，16 个） | 14 个 `70b4f4a2…`，2 个 `857ce64e…` | 含 `ispeech-sit-voca33-20261205-0755.apk` |

- **清单可信度**：`dist/SHA256SUMS`（main 版本）逐字节复算 8/8 `OK`，可直接作为上表的包集合依据。注意本任务分支上的 `dist/SHA256SUMS` 是过期副本（v1.5 / debug 两行与实际字节不符），排查时以 main 为准。
- **影响**：任何拿到仓库的人都能用该私钥签出「同发行者」APK，Android 视为合法升级 → 已装设备会被静默覆盖信任，无需 root、无需用户授权签名。

## 2 构建时注入（PR #54）

优先级：`ISPEECH_STORE_FILE/PASSWORD/KEY_ALIAS/KEY_PASSWORD` → `keystore/keystore.properties`（已 gitignore）→ `~/.gradle/ispeech-signing.properties`；全缺时 release 产出未签名包并告警，debug 不受影响。

本机 2026-12-09 实跑（`gradle --offline :app:assembleRelease`）：

| 场景 | 产出 | 签名 |
|---|---|---|
| 环境变量注入 | `app-release.apk` 139,194,682 B，sha256 `7eb0428a86ef…` | `70b4f4a2…2ac7` |
| 机器级 `~/.gradle/ispeech-signing.properties` | `app-release.apk` 139,194,682 B | `70b4f4a2…2ac7` |
| 三路全缺 | `app-release-unsigned.apk` 139,182,394 B | 无 |

即：出包流程未被写坏，且**不存在「凭据缺失时静默回落到仓库内残留 keystore」**这条退化路径。

新人最小改动：`cp keystore/keystore.properties.example keystore/keystore.properties` 后填入真实值，或直接设 4 个环境变量；两者都不需要改 `app/build.gradle.kts`。

配套静态门禁：`python3 tools/verify/check_secrets.py`（新增，纯标准库、不联网）——跟踪文件中出现非占位口令、或 `keystore/*.properties` 被 commit，即 `FAIL` 退出码 1；`--self-test` 自带正负样本。

## 3 轮换结论：必须重签

- 仅改口令（`keytool -storepasswd`）**无效**：旧口令在公开历史里，私钥已可解出。
- 步骤：`keytool -genkeypair` 生成新对 → 新 keystore **只放构建机/密钥托管，不进仓库** → 按第 2 节三路之一注入 → 重打包 → `apksigner verify --print-certs` 记录新指纹。详见 `keystore/README.md`。
- 影响面：旧证书签名的已装包无法覆盖安装（`INSTALL_FAILED_UPDATE_INCOMPATIBLE`），需先卸载 —— **属预期，不是事故**；卸载会丢本地数据（输入统计、登录态、自学习词库）。当前受影响设备为模拟器 + SIT AVD + 真机 `MRR-W29`，可接受。
- 时限：**首次对外/生产分发前必须完成**。SIT 内部循环可暂用现证书，但这属人类明确接受的残余风险，需书面留痕。

## 4 历史清理：建议不做

①重写历史需 force push，会打断全部 task 分支/worktree 与在途 PR；②公开仓库已存在匿名克隆，删不净；③轮换后旧私钥即失效，重写的收益趋零。→ 由人类签字确认「不做」。