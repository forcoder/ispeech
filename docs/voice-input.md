# 语音输入（复刻搜狗五笔）

本页记录「复刻搜狗五笔语音输入」的事实来源、本实现接线、复刻义务清单与已知差异。
状态以 `app/src/main/java/com/ispeech/` 下的实际代码为准；**没有证据的行为一律写「未观测」**，
不用推测补齐。

## 一、原产品侧（搜狗五笔）

| 事实 | 证据 | 状态 |
| --- | --- | --- |
| 搜狗五笔有「语音」功能入口（功能图标 `ime_function_voice.png` / 按下态 `_p`） | 本机制品 `/Library/Input Methods/SogouWBInput.app` 内资源清单，见 `docs/icon-replication.md` 的 `ime_function_*` 行 | 已观测（仅证明入口存在） |
| 搜狗的语音交互形态（面板 / 波形 / 松手自动上屏 / 实时上屏候选） | — | **未观测**（未取到可回溯的运行时证据） |
| 搜狗语音使用的识别引擎 / 是否端侧 | — | **未观测** |

> 结论：目前能证明的只有「搜狗有语音入口」。面板级交互细节没有证据，因此本实现按
> 「系统识别器 + 候选条」落地，并在下表中显式记为「有差异」，不假装对齐。

## 二、本实现接线（零第三方 SDK）

```
工具栏语音键（KeyAction.VOICE + ic_voice）
  └─ 按住 / 抬起（SoftKeyboardView.installVoiceGesture；上滑到取消区 = 丢弃）
       └─ IspeechImeService.onVoicePressDown / onVoicePressUp
            ├─ FunASR：startFunAsrListening() / funasrVoice.finish()
            └─ 系统引擎：toggleVoiceInput() / VoiceInputController.finish()
                 ├─ 未授权：showMicPermissionPrompt() 只出候选条提示，不跳页；用户点「去授权」才 openMicAuthorization()
                 │    ├─ 系统还会弹框：拉起设置页 MainActivity（extra REQUEST_MIC_EXTRA）代弹授权框
                 │    └─ 已永久拒绝：拉起本应用「系统设置 → 应用 → 智语 iSpeech → 权限」页
                 │         └─ 会话结束 MainActivity.finish() 回到原输入框（不停在设置页）
                 ├─ 开始收音：Panel.VOICE（VoicePanelView：实时文字 + 音量波形）
                 ├─ onPartialResults -> voicePanel.setListeningText()（只进面板，不占候选条）
                 ├─ onResults       -> closeVoicePanel() + commitVoiceText()（松手即上屏）
                 └─ 6s 无回调       -> finishWatchdog 复位状态并提示「没听清」
```

| 关注点 | 位置 |
| --- | --- |
| 识别器封装 | `app/src/main/java/com/ispeech/input/VoiceInputController.kt` |
| 链路埋点 | `app/src/main/java/com/ispeech/input/AsrTrace.kt`（见 §七） |
| 服务状态机 | `app/src/main/java/com/ispeech/input/IspeechImeService.kt`（`toggleVoiceInput` / `showVoiceCandidate` / `commitVoice` / `cancelVoice` / `applyAsrChange`） |
| 设置模型 | `app/src/main/java/com/ispeech/settings/store/AsrSettings.kt`（`AsrEngine` / `AsrLanguage` / `AsrSettings` / `ASR_MODEL_EXTRA`） |
| 持久化 | `SettingsStore`（`asrSettingsFlow` / `asrSettings` / `setAsrSettings`） |
| 设置页 | `settings/asr/AsrSettingsScreen.kt` + `AsrSettingsViewModel.kt`（导航路由 `IspeechRoutes.ASR`，首页 ASR 卡片） |
| 输入法内面板 | `input/SettingsPanel.kt`（引擎 / 语言 / 参数分项，`onAsrChange -> applyAsrChange`） |
| 权限 | `AndroidManifest.xml`（`RECORD_AUDIO` + `queries/RecognitionService`，`MainActivity` 需 `singleTask`）、`input/MicGrantAction.kt`（提示态该显示哪个动作：纯决策，可单测）、`settings/MainActivity.kt`（`REQUEST_MIC_EXTRA` 代申请 + 会话结束 `finish()` 回场）、`SettingsStore.micPermanentlyDeniedFlow`（永久拒绝提示，仅作文案提示，是否可授权一律以 `checkSelfPermission` 实时结果为准） |
| 文案 | `res/values/strings.xml` / `values-en/strings.xml`（`voice_*` 6 项 + `asr_*` 19 项，中英同名） |

健壮性（真机踩坑后加）：

- `ERROR_RECOGNIZER_BUSY`：识别器在系统侧未完全释放时**原地重建重试一次**，避免「点了没反应」。
- 松手收尾的兜底：`finish()` 后 6s 仍未收到 `onResults` / `onError` 时由 `finishWatchdog` 复位并提示「没听清」——按住-说话没有「再点一次」可用于恢复，不复位就会卡在「收音中」。
- 取消即 `destroy()`：只 `stopListening()` 会让系统继续占麦克风，导致下一次 `ERROR_RECOGNIZER_BUSY`；因此取消 / 销毁都释放识别器。
- `EXTRA_CALLING_PACKAGE`：输入法不是宿主，部分 ROM 缺该 extra 会直接回 `ERROR_CLIENT`，故透传 `currentInputEditorInfo.packageName`。

### 前置判定：为什么这一按没进「识别中」（VOCA-310）

判定收在一处、打点有两个出口：`IspeechImeService.toggleVoiceInput()` 问 `controller.probeBlockedReason(asr, voiceSessionId)`，非空就走 `traceVoiceBlocked(reason)` 拦下（控制器为空的分支同走这个入口）；第三个 reason `service_bind_failed` 在 `VoiceInputController.startListening()` 里经控制器侧统一出口 `traceBlocked(reason, asr)` 打出——探测放行、识别器却建不起来时已经不在服务侧代码路径上，`start()` 里那条 `isRecognitionAvailable()` 兜底也走同一个出口。所以「点了语音键却没进识别中、日志里却什么都查不到」这条路是被门禁堵住的，不是被单一出口堵住的：`tools/verify/check_crosscut.py` 8.2b 逐处钉住这两个出口（删掉任一处调用、或把某一处换成注释，离线门禁即 FAIL），再加三条断言把「新出口绕过上面这条」的路堵死：出口集合按**发射器**采集——`app/src/main` 下每个 `AsrTrace.w(` / `AsrTrace.i(` / `AsrTrace.line(` 调用点都算一个出口，把点号折下一行（`AsrTrace` 换行 `.w(…)`）也算（第二实参在 `w` / `i` / `line` 里形参同序，就是事件名；把事件名写成裸串 `"blocked"` 还是引用 `AsrTrace.EV_BLOCKED`，编出来的字节码与 logcat 一模一样，只按常量 token 采集会漏掉后者），集合必须恰好等于这两处，且只统计三词契约的 reason（`already_listening` / `model_not_ready` / `no_mic_permission` 属另一轴，不计入）；ev 实参一律要由 `AsrTrace.EV_*` 常量给出——出现字符串字面量（含 `if/else` 里混一条裸串）或整个实参不引用任何 `EV_*` 常量（绕本地 `val`）即 FAIL，`if (ok) AsrTrace.EV_EMPTY else AsrTrace.EV_RESULT` 这种纯常量条件是合法的，门禁按括号配平取实参，不会把它切半截误报；第三条拦绕过封装的写法——`app/src/main` 里出现 `Log.x(AsrTrace.TAG, …)` 即 FAIL，因为这种调用点的事件名不经过任何形参，前两条都读不到它（`AsrTrace.kt` 内部的 `Log.w(TAG, line(…))` 不带限定名，是发射器本体，不在这条范围里）。上面这些只覆盖**带限定名**的调用点：经 `import … as` 别名发射（`ASR.w(null, ASR.EV_BLOCKED, …)`）、把 TAG 存进变量再发（`Log.w(tag, …)`）、把 TAG 写成字面串（`Log.w("AsrTrace", …)`）这三种写法实测走得出采集，**不在采集范围**，覆盖面到此为止——走得出的是「日志行照样有 ev=blocked、只是没进采集」，破的是覆盖面被写成全称，不是「拦下必有归类」这条契约。采集范围与上面这几句措辞是否一致、变异条数是否漂了，由 `python3 tools/verify/check_voca310_gate.py` 逐只在副本里复跑核对（同一张表里 M-B / M-B2 把「常量值写调用方 action」的两种读法各钉一条，2 条与 1 条不是矛盾，是两只变异）。三个 reason 是日志契约（同一节钉住字面量，改名即 FAIL）：

| `ev=blocked reason=` | 判定条件 | 候选条文案 |
| --- | --- | --- |
| `no_recognition_available` | `SpeechRecognizer.isRecognitionAvailable()` 为 false：系统侧没有可绑定的识别服务 | `voice_unavailable`（设备不支持语音输入） |
| `no_usable_service` | 服务查到了，但按桩过滤筛完剩 0 个：机型只预置了语音助手桩 | `voice_service_unavailable` |
| `service_bind_failed` | 前置判定放行，`createSpeechRecognizer` 却建不起来（绑定失败 / CUSTOM 组件串解不开） | `voice_service_unavailable` |

**桩过滤判据（2026-12-02 代码审查官裁决 + 本机 API 34 镜像实测纠正）**：原来的「权限恰好等于 `android.permission.BIND_RECOGNITION_SERVICE`」是**恒假**判据——该权限在系统里根本不存在（`pm list permissions` 命中 0），实测两条真服务 `AiAiSpeechRecognitionService` / `GoogleTTSRecognitionService` 都是 `permission=null`，于是 `usable` 永远是 0，1(b) 能过、1(a) 永远到不了。现在判据反过来：`isUsableRecognitionService(permission) = permission != STUB_RECOGNITION_PERMISSION`（`BIND_VOICE_INTERACTION` 黑名单），只挡明确挂在语音助手权限上的桩（华为 `FakeRecognitionService`），其余一律放行——判错的代价从「功能永久不可用」降为「由 `AsrTiming` 的时限在 10 秒内复位并给出可读文案」。`RecognitionServices.BIND_PERMISSION` 常量保留只为对上历史取证，**不作判据**，门禁专门拦「又拿它当过滤条件」的写法。

拦下会话**之前**先打一行 `ev=bind`，字段是 `engine=` / `services=`（枚举到几条）/ `usable=`（筛完剩几条）/ `dropped=`（被过滤几条）/ `requested=`（CUSTOM 指定的组件，SYSTEM 为 `system_default`）/ `first_usable=`。只有 `ev=blocked` 分不出「真没服务」和「查询写错了 action」，那正是本单最初的排查困境。

取证两条命令，**先跑 ② 再读 ①**（② 不装包、不改机器，回答的是「这台机到底有没有可用服务」这个前提）：

```bash
# ① 会话侧：这一按被判成了什么（ev=bind 给计数，ev=blocked 给归类）
adb -s <serial> logcat -d -s AsrTrace | grep -E 'ev=(bind|blocked)'
# ② 机型侧：设备上声明了识别服务的组件与各自的保护权限
adb -s <serial> shell cmd package query-services -a android.speech.RecognitionService
```

② 里 `permission=null` 的服务是**正常真服务**（API 34 镜像实测两条都如此），要过滤的是 `permission=android.permission.BIND_VOICE_INTERACTION` 的语音助手桩——实测华为 ALN-AL00 唯一命中 `com.huawei.vassistant.voiceui.service.FakeRecognitionService`（该权限），这种机器上 `usable=0` 并提示 `voice_service_unavailable` 是**预期结果**，不是本缺陷复发。换成 `android.speech.action.RECOGNIZE_SPEECH` 查会得到 `No services found`，那正是 VOCA-310 修掉的错法。

## 三、复刻义务清单

| # | 类别 | 义务（要做成什么） | 原产品行为 | 证据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| O-01 | 功能 | 工具栏提供语音入口 | 有语音入口（图标 `ime_function_voice.png`） | `docs/icon-replication.md` | 已复刻（`KeyAction.VOICE` + `ic_voice` 矢量图标） |
| O-02 | 识别 | 语音转文字 | 未观测 | 系统 `SpeechRecognizer`；真机 logcat 绑定识别服务见 `docs/v1.5-verify-log.md` §5 | 已复刻（依赖系统识别服务） |
| O-03 | 交互时序 | 识别结果如何上屏 | 未观测（推测为面板 / 松手自动上屏） | `SoftKeyboardView.installVoiceGesture` + `IspeechImeService.onVoicePressDown` / `onVoicePressUp` | 已对齐（按住说话 → 语音面板实时文字 + 波形 → 松手自动上屏；上滑进取消区丢弃）。**系统引擎与 FunASR 同形态**，部分结果只进面板、不再占候选条 |
| O-04 | 边界与错误 | 未授权 / 无匹配 / 识别器忙 | 未观测 | `VoiceInputController.errorMessage`、BUSY 重试；§5 记录 5s 超时优雅收尾 | 已复刻 |
| O-05 | 功能 | 识别配置（引擎 / 语言 / 参数） | 未观测 | `AsrSettings` + 设置页 + 输入法内面板 | 已复刻（含指定服务组件 / 优先离线 / 模型名透传） |
| O-06 | 文案 | 中英文案 | 未观测 | `strings.xml` / `values-en`（`voice_*` + `asr_*` 同名） | 已复刻 |
| O-07 | 图标与视觉 | 语音入口图标 | `ime_function_voice.png` / `_p` | `docs/icon-replication.md` 记录原始尺寸与形态 | 已复刻（`ic_voice` 矢量图标 + 键样式着色；原厂 PNG 仅作证据，不复用分发） |
| O-08 | 数据 | 语音上屏是否计入统计 | 未观测 | `commit()` -> `recordCommit(CANDIDATE)` | 已复刻（按候选档计入字数） |
| O-09 | 验收 | 真实语音转写准确率 | 未观测 | — | **未观测**（真机未朗读话筒，需补真机朗读用例） |

## 四、证据

| 事实 | 证据 |
| --- | --- |
| 语音链路真的起来了、麦克风真的被采集 | `docs/v1.5-verify-log.md` ①（真机 Huawei：`phone8.png` 状态条「语音识别中...」、`logcat` 绑定 `com.huawei.vassistant/.voiceui.service.FakeRecognitionService`）与 §5（模拟器：候选条「Listening…」+ 系统麦克风指示） |
| 状态机能优雅收尾、不卡「聆听中」 | 同上 §5：5 秒后候选条变「Voice recognition failed」、麦克风指示消失、输入法未崩溃 |
| 中英文案齐全 | `tools/verify/check_crosscut.py` 第 8 节（`voice_*` / `asr_*` 中英键名一致性断言） |

## 五、已知差异与限制

- **交互形态**：两种引擎统一为搜狗式「按住说话 + 语音面板（实时文字 / 波形）+ 松手上屏」，上滑进取消区丢弃本次识别。**残留差异**：面板额外占一行、放在软键盘**上方**（而非替换键盘区域）——被按住的语音键 View 一旦 GONE，系统会立刻补发 `ACTION_CANCEL`，`ACTION_UP` 永远到不了，表现为「松手什么都不上屏」，因此键盘必须保持可见。原产品面板行为未观测，不做逐像素对齐。
- **识别能力**：取决于设备上的 `RecognitionService`；设备无识别服务时入口直接提示「设备不支持语音输入」；离线能力取决于该服务是否支持 `EXTRA_PREFER_OFFLINE`。
- **模型名**：走应用自有 extra `com.ispeech.extra.ASR_MODEL`（非 Android 标准常量），仅识别服务主动读取时生效。
- **待补验收**：真机朗读一段话，验证转写文本与准确率（O-09）。

### 麦克风授权入口（VOCA-166）

按语音键时**没有录音权限**，过去的做法是立刻 `startActivity` 拉起设置页，宿主随之被切到后台、
整个输入法消失，用户还没说话就断了输入场景。现在的规则：

| 场景 | 行为 | 代码位置 |
| --- | --- | --- |
| 未授权（系统还会弹框） | 候选条显示合并提示文案 + 右侧「去授权」，**不跳页**；用户点按钮才代申请 | `IspeechImeService.showMicPermissionPrompt` / `openMicAuthorization` |
| 永久拒绝（不再弹框） | 同一提示补「系统设置 → 应用 → 智语 iSpeech → 权限」路径，按钮转「去设置」，跳本应用应用信息页；该页起不来才回落设置页代申请桥 | `MicGrantAction.jumpPlan` + `launchMicIntent` + `SettingsStore.micPermanentlyDeniedFlow` |
| 授权结束（允许 / 拒绝 / 返回） | `MainActivity.finish()` 回到原输入框，不停在设置页；输入法重新显示时按实时权限清提示 | `MainActivity.finishMicSession` / `IspeechImeService.onWindowShown` |
| 授权成功后回到键盘（S8） | 候选条给一次性指引「麦克风权限已开启，点击麦克风开始说话」，任何按键即清；ADR-001 决策 4 不承诺宿主重显键盘，这一句是用户回来后的下一步 | `onWindowShown` + `voice_permission_granted` |
| 提示期间用户打字 / 切面板 / 上屏 | 提示与按钮立即消失（提示文案与 `statusText` 同生命周期，无需额外清理钩子） | `CandidateView.update` |
| 跳转失败（ROM 拦截 / 无应用信息页） | 提示改为「打不开授权页面…」并保留按钮可再点，同时打一条含异常类型、带栈的 `mic_auth_jump_failed` | `launchMicIntent` 的 `catch (Throwable)` → `showMicJumpFailure` |

跳转的三条不变量：① **只由用户点击发起**，语音键本身永不改前台（AC-1）；② 一次点击**最多成功跳一次**
——按 `jumpPlan` 逐项尝试、首个成功即止，且 in-flight 期间按钮转灰，连点不会叠出两个授权框（AC-8）；
③ 跳转包在 `catch (Throwable)` 里——这些调用跑在**输入法进程**的点击回调上，未捕获的 `SecurityException` /
`IllegalArgumentException`（EMUI 后台弹窗拦截）就是一次 IME 崩溃、键盘整个消失，正是本 issue 要修的症状。
按钮的文案与可用性只从 `CandidateView.update()` 一个入口渲染，视图侧不另开状态写入通道。

「永久拒绝」标志只是**文案提示**，不作为能否授权的门槛：能不能录音每次都以
`checkSelfPermission` 实时结果为准，标志写错也不会挡住已经授权好的用户。

未覆盖（另议，不在本 issue 范围）：键盘内设置面板的常驻权限行（E2）、设置页语音识别处的
「开启麦克风」入口（E3）。

## 六、中文输入法（拼音 / 五笔）

| 关注点 | 说明 |
| --- | --- |
| **默认行为** | 中文场景下，默认使用拼音输入法。 |
| **可选输入法** | 「设置」→「键盘与输入」→「中文输入法」卡片，单选「拼音」或「五笔」；键盘内置「设置」面板顶部也有同一选项。 |
| **中/英切换** | 中/英键只在「中文态 ⇄ 英文态」之间切换；从英文切回中文时固定使用设置选定的中文输入法。设为五笔后，切换顺序是「五笔 ⇄ 英文」，不会再经过拼音。 |
| **生效时机** | 在设置页或键盘内置面板切换后立即生效；中文态会立刻切到新输入法，英文态保持到下次切回中文。 |
| **五笔候选** | 五笔态仍加载五笔词库 / 用户词库，候选以五笔编码优先；「拼音混输」开关打开时保留拼音兜底候选。 |
| **影响范围** | 仅决定中文态默认输入法与中/英切换目标，不影响英文态、语音识别、符号面板等其他功能。 |

> 回归用例：`InputModePolicyTest` 覆盖「默认五笔 ⇄ 英文」「默认拼音 ⇄ 英文」以及从英文回到中文时以设置为准。

## 七、ASR 业务埋点（`AsrTrace`）

**为什么有这一节**（VOCA-231）：真机上语音键卡在「语音识别中…」长时间不复位，而 `logcat` 里
**一条 ASR 业务打点都没有** —— 既有日志全在 `catch` 分支，而「卡住」不抛异常，于是不可诊断。
埋点把「选了哪个引擎 → 服务 / 模型是否就绪 → 开始收音 → 首个结果 → 结束 / 出错 / 超时 → UI 是否复位」
逐段落成一行，**只加日志、不改任何行为**。

- **TAG**：`AsrTrace`（全链路单 TAG，一条命令抓完整会话）
- **实现**：`app/src/main/java/com/ispeech/input/AsrTrace.kt`
- **会话 id**：`voiceSessionId`，每次按键（含被拦下的按键）新开一个，串起同一次语音输入的所有行

```
adb logcat -d -s AsrTrace:* | grep -c 'session='          # 有没有打点（0 行即为缺陷本身）
adb logcat -d -s AsrTrace:* | grep 'session=v3'           # 追一次会话
adb logcat -d -s AsrTrace:* | grep -E 'ev=(timeout|error|blocked)'   # 只看异常
```

| 事件 `ev=` | 打点位置 | 说明 |
| --- | --- | --- |
| `begin` | `IspeechImeService.startVoiceTrace` | 一次**真正开始**的语音会话：`via`（`voice_key` / `press_down`）、引擎、进入时的 UI 与收音状态 |
| `blocked` | `IspeechImeService.traceVoiceBlocked` / `VoiceInputController.traceBlocked`（识别服务侧，三词契约）、`toggleVoskVoice` / `onVoicePressDown`、两个离线引擎的 `start`（无麦克风权限 / 模型未就绪 / 已在收音，属另一轴） | 被拦下。**识别服务侧只允许三个 reason**（`no_recognition_available` / `no_usable_service` / `service_bind_failed`，见 §二）；其余 reason 属权限 / 模型 / 并发轴。被拦下的按键沿用上一个没结束的 id，所以「再按也没反应」会打在卡住那条会话上 |
| `bind` | `VoiceInputController.probeUsableServices`（拦下会话**之前**、以及每次 `start` 里各打一次） | 五字段：`services=` 枚举到几条 / `usable=` 桩过滤后剩几条 / `dropped=` 被过滤几条 / `requested=` CUSTOM 配置的组件（SYSTEM 记 `system_default`）/ `first_usable=` 第一个可用组件。`effective=`（实际会绑到谁）在 `ev=start` 里，取值口径是 CUSTOM 配置组件、否则读 `Settings.Secure.voice_recognition_service` |
| `press` | `IspeechImeService.onVoicePressUp` | 按住说话的**抬起**（按下由 `begin via=press_down` 表示）；只有按下没有抬起 = 手势没回来、收尾没触发 |
| `start` | `VoiceInputController.startListening`、`VoskSpeechEngine.start` / `FunAsrSpeechEngine.start`、`startVoskModelDownload` | 已下发开始收音；带 `lang` / `partial` / `offline` / `model` / `calling` / `watchdog` |
| `first_result` | 三个引擎的中间结果首条 + `IspeechImeService.showVoiceCandidate` | **本次会话有没有回调过文本**（只打首条，不刷屏） |
| `end` | `VoiceInputController.finish` / `stopListening` 分支、离线引擎 `finish` | 进入「等收尾结果」阶段，带 `limit_ms` |
| `result` / `empty` | `VoiceInputController.onResults`、离线引擎收尾、模型下载收尾 | 会话闭环；`empty` = 回调了但没有文本 |
| `error` | `VoiceInputController.onError`（带 `code` + `name`）、离线引擎各失败阶段 | 失败原因类别 |
| `timeout` | `VoiceInputController` 的 `startWatchdog` / `sessionWatchdog` / `finishWatchdog`、两个离线引擎的 `startWatchdog` / `finishWatchdog` + 收音循环、`IspeechImeService.armVoiceSessionGuard` | 兜底超时触发并复位；`stage=` 区分是哪一段超时（取值见 §八） |
| `retry` | `VoiceInputController.onError`（识别器忙）、CUSTOM 建识别器失败回退 | 原地重试 / 静默回退不再静默 |
| `cancel` | `VoiceInputController.stop` / `destroy`、`IspeechImeService.cancelVoice` / `resetState` | 会话被丢弃 |
| `commit` | `IspeechImeService.commitVoiceText` | 最终结果写入输入框（只记长度） |
| `ui_reset` | `IspeechImeService.endVoiceSession`（语音会话的单一出口，见 §十一） | **UI 是否离开「识别中」——卡住的直接判据**；`reason=` 取值 `candidate_commit`（点候选条上屏）/ `space_commit` / `engine_result` / `engine_error` / `user_stop` / `backspace` / `escape` / `session_timeout` / `reset_state` |

隐私：只记长度（`chars=`）与状态位，**绝不**记录识别文本、输入框内容或宿主编辑字段（共享规程 §8 / §9）。

单测：`app/src/test/java/com/ispeech/input/AsrTraceTest.kt`（行格式、缺省占位、空白压平、id 递增）。

**判读口径**（真机采集时直接分辨触发源）：

| 日志形态 | 结论 |
| --- | --- |
| 有 `begin` 无 `press` / `end` | 抬起事件没回来、收尾没被触发（现在会由 `timeout stage=session` 兜住） |
| 有 `start` 无 `first_result` | 识别服务收了会话不回话（现在会由 `timeout stage=start` 在 10 秒内复位） |
| 有 `first_result` 无 `result` / `ui_reset` | 只回中间结果、收尾不来（现在会由 `timeout stage=finish` 兜住） |
| 有 `ui_reset` 且 `ok=true` | 链路正常，UI 已离开「识别中」 |

`grep -c 'session='` 仍是「这个包到底有没有埋点」的判据；`grep -E 'ev=(timeout|error|blocked)'` 直接列出异常。

## 八、语音「识别中」的超时收敛（VOCA-231）

§七 的定位结论是「卡住 = UI 状态机没复位」，根因是**全链路只有一处超时**（松手后等收尾 6 秒），
而且它只在收到抬起事件之后才挂表 —— 抬起事件丢失、识别服务不回话、离线引擎卡在 `AudioRecord.read()`
三种情况都没有任何时限，语音键于是永久卡在「识别中」，之后每次按键再开始的尝试又被「已在收音」挡回。

**时限集中在一处**：`app/src/main/java/com/ispeech/input/AsrTiming.kt`（共享规程 §7：不散落魔法值）。

| 常量（毫秒） | 覆盖的阶段 | 到点做什么 |
| --- | --- | --- |
| `FIRST_CALLBACK_TIMEOUT_MS = 10_000` | 已下发开始收音 → 第一个回调（系统识别的 `onReadyForSpeech` 等 / 离线引擎真正开始收音） | 复位 + `voice_timeout_service` |
| `SESSION_TIMEOUT_MS = 60_000` | 系统识别「收音中」硬上限（覆盖按住不放、抬起事件丢失） | 自动按松手处理（走 `finish()`，已说的话还能上屏） |
| `FINISH_TIMEOUT_MS = 6_000` | 松手 / 二次点击 → 最终结果 | 复位 + `voice_timeout_result` |
| `UI_SESSION_TIMEOUT_MS = SESSION + FINISH` | UI 侧最后一道（引擎彻底没接住时） | 丢弃会话 + `voice_timeout_session` |
| `NO_AUDIO_TIMEOUT_MS = 10_000` | 离线引擎收音循环连续拿不到样本 | 退出自旋 + `voice_audio_error` |

任何一条超时都必须做满三件事：①复位状态 ②给用户可读文案（`AsrTiming.messageFor(stage)`）
③打 `ev=timeout` + `stage=`。缺任一件视为未完成（角色规程：禁止静默失败）。

分层：引擎管**自己阶段**的时限（`VoiceInputController` 三段、两个离线引擎各两段 + 收音循环内的
无音频判定）；`IspeechImeService.armVoiceSessionGuard` 管**整段 UI**，比引擎侧晚一个收尾窗口，
所以「自动收尾让已说的话落地」这条正常路径不会被 UI 抢先掐断。离线引擎的 `cancel()` / `destroy()`
与超时复位都**就地**把 `isListening` 置回 false —— 工作线程可能永远不返回，等它收尾等于永远等不到。

`start` 埋点里的 `watchdog=` 字段就是这一节的接线状态：系统识别 `start+session+finish`、
离线引擎 `start+finish`；`watchdog=none` 已经不再出现（静态检查会拦住回退）。

回归：`AsrTimingTest`（时限层级、UI 兜底与收尾窗口的关系、每类超时都有独立可读文案）
+ `check_crosscut.py` 8b 段（时限只在 AsrTiming 定义、三段都挂表、收尾都摘表、中英文案齐全）。

**仍未覆盖（下一步）**：抬起事件丢失的护栏目前是「60 秒后自动收尾」，没有把「再按一次 = 结束上一次」
改成显式语义；桩识别服务（华为 `FakeRecognitionService`）仍需用户在设置里换引擎，代码只能早 10 秒
告知，不能替它出结果。

## 九、真机复测前置核查（2026-11-16 实测，设备 `FMR0224913042917`）

原始报障机回来了，但**装不上本单的诊断包**，且**这台机器跑不到 §八 的超时分支**。两条都是先跑
只读命令得到的，不是推断；复测前先把这一节的两道门禁过掉，否则会像上一轮那样「包身份四项全对却装不上」。

### 9.1 现装包身份与签名门禁

| 项 | 机上现装 | 本单诊断包 |
| --- | --- | --- |
| versionCode / versionName | `6` / `1.6` | `5` / `1.5` |
| base.apk sha256 | `9cddcec5a88d53017c5680eb07ba52e643d523d273f5d3649180df44f8d43f42` | `1f21e23c21b95ae580619be5558e560a85f4ac5aad6b128d2a3277c191f17621` |
| 签名证书 | `CN=Android Debug` → `857ce64e…a0ed` | `CN=iSpeech Prototype` → `70b4f4a2…2ac7` |
| `lastUpdateTime` | 2026-11-15 10:29:20 | — |
| 是否含 §七/§八 代码 | **否**：dex 里 `AsrTrace` / `AsrTiming` / `armVoiceSessionGuard` / `voice_timeout_result` 全 0 命中，`FunAsrSpeechEngine` 7 命中 | 是 |

分支归属（推断，非包内构建元数据坐实）：`origin/main` 是 `versionCode 5 / 1.5`，只有
`origin/release/voca-186-v1.6` 是 `6 / 1.6` 且 `AsrSettings` 默认引擎仍为 `FUNASR` —— 与上表的版本号
和 dex 符号同时吻合，所以判定机上装的是 186 那条发布线的包。要坐实只需在出包机上比对 `dist` 产物的 sha256。

- 签名者不同 → `adb install -r` 必失败（`INSTALL_FAILED_UPDATE_INCOMPATIBLE`）；再叠加 6→5 是降级，
  还需 `-d`。**唯一可行路径是先卸载现装包 = 清空应用数据**（学习词库、设置、剪贴板），属生产操作，
  需要人类批准后才执行；换包后 `RECORD_AUDIO` 会回到未授权状态。
- EMUI 的 `pm install` 不支持 `--dry-run`（实测 `Unknown option --dry-run`），**没法在不改设备状态的前提下
  预验可安装性**；只读预验只能做到上表：`pm path` → `adb pull` → `apksigner verify --print-certs` + `dumpsys package`。
- 注意：dex 在 APK 里是压缩存储的，直接对 `.apk` 做 `grep` 只能命中 zip 条目名（`assets/…sherpa-onnx…`），
  **判类名/字符串必须先 `unzip classes*.dex`**。用 `pm path` 的结果直接 `grep` 会得出假的「0 命中」。

### 9.2 这台机器上 `ev=timeout` 跑不到（服务清单实测）

| 命令 | 实测结果 |
| --- | --- |
| `cmd package query-services -a android.speech.action.RECOGNIZE_SPEECH` | `No services found`（0 个） |
| `cmd package query-services -a android.speech.RecognitionService` | 1 个：`com.huawei.vassistant.voiceui.service.FakeRecognitionService`，`permission=android.permission.BIND_VOICE_INTERACTION` |
| `settings get secure default_speech_recognizer` | `null` |
| `dumpsys package com.ispeech.ime`（权限） | `RECORD_AUDIO: granted=true (USER_SET)` |

∴ `VoiceInputController.hasUsableService()` 在这台机器上恒为 false —— 唯一的服务声明的是
`BIND_VOICE_INTERACTION`（语音助手桩特征），按现行桩过滤判据它就是该挡的那一个。**含义**：即使 VOCA-310
把查询 action 修对，这里仍然是 `services=1 usable=0`，`SYSTEM` 引擎只会出 `ev=blocked`。
要验 §八 的 `timeout stage=start/finish/session` 三条分支，只有两条路：① 有真实识别服务的机器（基线机
`23F0224224000950` / ALN-AL10，验收口径要求的正是它）；② 离线引擎路径（`model_not_ready` / 无音频判定）。
看到 `ev=blocked` 不算 §八 的超时分支被验证，也不算回归。

### 9.3 报障现象的根因链（补齐）

报障包 `agent/agent/voca-121@e8dc6f1` 的默认引擎是 `AsrEngine.FUNASR`（`AsrSettings.kt:57`，离线
sherpa-onnx），它的模型源 `http://cvm.agentai0.com/funasr/sherpa-onnx-paraformer-zh-small-2024-03-09.tar.bz2`
实测返回 **HTTP 502**（域名可解析 43.136.44.72，源站挂着）→ 模型下不来；而当时的离线引擎路径**没有任何
时限**，UI 于是停在「语音识别中…」不动。`voca-186-v1.6` 起模型源已换成阿里云 OSS，实测 Range 请求返回
**206 / 1KB 可读** —— 换源这件事不在本单范围，本单解的是「源挂了、服务不回话、引擎卡住时必须按时复位并把
原因打进日志」，对应 §七 的 `blocked reason=model_not_ready model_dir=`。

仍未解释的一条：报障截图里那个单候选「饭」。模型若从未下成，离线引擎不该出字；但现装包非 debuggable
（`run-as: package not debuggable`），拿不到 `filesDir` 去证明模型在不在。复测时按日志判，不要靠猜——
`ev=start model_ready=true` 与 `ev=first_result` 同时出现才说明那次出字来自 ASR。

## 十、`hasUsableService()` 恒为假：语音键根本进不到「识别中」（2026-11-16 实测坐实并修复）

§九 只解释了「这台华为机器为什么跑不到超时分支」。本轮在 API 34 `google_apis` 镜像（AVD
`ispeech_test`，`sdk_gphone64_arm64`）上用只读的 PackageManager 查询复核，发现判据本身是错的，
而且**不止华为那一台**：

```
$ adb -s emulator-5554 shell cmd package query-services -a android.speech.action.RECOGNIZE_SPEECH
No services found                                    ← 旧代码查的就是这个 action，恒空

$ adb -s emulator-5554 shell cmd package query-services -a android.speech.RecognitionService
2 services found:
  AiAiSpeechRecognitionService   (com.google.android.as)   permission=null
  GoogleTTSRecognitionService    (com.google.android.tts)  permission=null

$ adb -s emulator-5554 shell pm list permissions | grep -iE 'speech|recogn'
permission:android.permission.MANAGE_SPEECH_RECOGNITION
permission:android.permission.BIND_MUSIC_RECOGNITION_SERVICE      ← 没有 BIND_SPEECH_RECOGNITION_SERVICE
$ … | grep -c BIND_RECOGNITION_SERVICE  → 0                        ← 旧代码比对的字符串在系统里不存在
```

**结论**：修复前 `hasUsableService()` = 「用 Activity 的 action 查服务」∩「权限恰好等于一个不存在的
字符串」，两个条件各自都恒假，所以它在**任何**机器上都返回 false。`IspeechImeService.kt:1585` 拿它当
语音键的前置门禁，于是每次点麦克风都直接落到 `blocked reason=no_usable_service` + 「服务不可用」，
`SYSTEM` 引擎永久不可用，本单要复测的 `ev=timeout stage=` 三条分支也就永远复测不到。

判据不能反过来写成「权限必须等于 `BIND_SPEECH_RECOGNITION_SERVICE`」——实测真服务声明的是
`permission=null`，那样写还是恒假。现在的规则只拦**实测唯一确认的桩特征**（语音助手的
`BIND_VOICE_INTERACTION`，见 §9.2），其余一律放行：误拦的代价是功能永久不可用且没有日志可循，
误放的代价由 §八 的 `FIRST_CALLBACK_TIMEOUT_MS` 在 10 秒内复位并给出可读文案，是可恢复的错误。
判据抽成纯函数 `isUsableRecognitionService()`，四种实测取值都有单测
（`RecognitionServiceUsabilityTest`）。

`ev=bind` 因此按五字段打：`services=2 usable=2 dropped=0` 说明这台机器该正常出字，
`services=1 usable=0 dropped=1` 说明命中的是助手桩、该换引擎——这两种情况以前在日志里长得一模一样。
（`stubs=` 是 VOCA-231 时期的旧字段名，按 310 的验收口径已并入 `dropped=`。）

**与 VOCA-310 的关系**：310 登记的是「查询 action 用错」，两半都已并入本分支：action 换成服务方声明的
`android.speech.RecognitionService`，桩过滤判据按本节实测改成 `BIND_VOICE_INTERACTION` 黑名单
（2026-12-02 代码审查官裁决：先前的「权限 == BIND_RECOGNITION_SERVICE」恒假，1(b) 能过、1(a) 永远到不了）。
剩下的是真机 FMR 上的 1(a) / 1(b) 取证。

### 10.1 判据改向后的运行时取证（2026-12-02，独占 AVD `emulator-5556`）

前面几节都是 `query-services` 这类只读读数；本节是**改判据之后真正点了一次语音键**的会话原文，
用来证明 1(a)「进入识别中」在新判据下首次可达——此前口径 1 只有 1(b)（拦得有据）的样本。

**装置**：独占实例 `emulator-5556`（`emulator-5554` 被别的自动化反复抢前台，UI dump 会串台，
「点了语音键」与「日志里那次会话」对不上，证据链不成立）；包为本分支 `assembleDebug` 产物，
sha256 `7b6584dd9fa02b9d8ecea0aabd01dc816bec9c9c4079f488d26a6f500719b28a`，`adb pull` 机上
`base.apk` 逐字节相同；`versionCode=5 / versionName=1.5`（按 §九 基线口径，不按 >6 判）。
引擎设为 `SYSTEM`（`AsrEngine` 默认 `FUNASR`，不切引擎走不到本单改的前置判定），宿主为联系人编辑页输入框。

```
$ adb -s emulator-5556 shell cmd package query-services -a android.speech.RecognitionService
  3 services found:
    AiAiSpeechRecognitionService              permission=null
    GoogleTTSRecognitionService               permission=null
    com.ispeech.debug.StubRecognitionService  permission=android.permission.BIND_RECOGNITION_SERVICE
```

两条真服务 `permission=null`，正是旧判据（`== BIND_RECOGNITION_SERVICE`）会把它们全筛掉、只放行
仓库自带测试桩的那组读数；新判据 `!= BIND_VOICE_INTERACTION` 下三条全部放行 ⇒ `usable=3`。

```
$ adb -s emulator-5556 logcat -c && adb -s emulator-5556 shell input tap 883 1605
$ adb -s emulator-5556 logcat -d -s AsrTrace
I AsrTrace: session=v5 ev=bind t=278123 engine=SYSTEM services=3 usable=3 dropped=0 \
  requested=system_default first_usable=com.google.android.as/…AiAiSpeechRecognitionService ms=2
I AsrTrace: session=v5 ev=start t=278123 engine=SYSTEM lang=zh-CN partial=true offline=false model=- \
  calling=com.google.android.contacts effective=com.google.android.tts/…GoogleTTSRecognitionService \
  busy_retry=false watchdog=start+session+finish first_limit_ms=10000 session_limit_ms=60000 ms=2
I AsrTrace: session=v5 ev=error t=… code=2 name=ERROR_NETWORK ms=5033 first_result=false
I AsrTrace: session=v5 ev=ui_reset t=… reason=engine_error ok=false ms=5035
```

**判读**：`ev=bind` 五字段齐全且 `usable=3 > 0`，紧跟 `ev=start` 且带 `effective=` —— 这就是口径 1(a)
要求的「先 bind 后 start」。会话随后因 **AVD 无声学输入**（`ERROR_NETWORK`）在 5.03 s 收尾，
与本单前置判定无关：`ev=start` 已打出，说明「点语音键进不进得到识别中」这一环通了。
1(a) / 1(b) 因此都有本机样本；**真机 FMR 读数仍缺**（该机自 11-19 起离线），真机项按口径 1/3
继续挂 VOCA-127/228 设备窗口。

## 十一、语音会话的单一出口（VOCA-231，架构复审 §一 的行为回归）

**现象**（静态可达路径，2026-11-17 架构复审提出）：一次已经上屏成功的语音会话，66 秒后仍会打出
`ev=timeout stage=session`，把用户当时正在看的候选（很可能是拼音联想）清空、
覆盖成「说话时间过长，本次语音输入已自动结束」。

**根因**：UI 侧兜底表按 `voiceActive || 系统识别器 isListening || 离线引擎 isListening` 判「还卡在识别中」，
而「结束一次语音会话」这件事在旧实现里散落在 7 处改写里，其中点候选条上屏那条——
`bar.onCandidatePicked → pickCandidate() → commit()`——只写了 `voiceActive = false`：
既没停识别器，也没摘兜底表。识别器在 `onResults` 之前 `isListening` 恒为真，于是三个条件里剩下的两个
仍把这次会话算成进行中。空格的 `commitVoice()` 摘了表、点选没摘，两条并存的出口长得不一样。

**修法**：收成一个出口 `endVoiceSession(reason, ok)`，一次做完五件事——停两路识别器、清 `voiceActive`、
摘兜底表、清 `codeOverride`、打 `ev=ui_reset reason=`。七处收尾全部改走它，
`cancelVoice(reason)` 的 `reason` 改为必填（谁结束的会话必须能从日志判读）。
判据抽成纯函数 `voiceSessionOccupied(voiceActive, systemListening, voskListening)`，
兜底表与出口共用同一个判据，避免「出口认为自己收完了、兜底表却还觉得卡着」。

**非语音态是 no-op**：`commit()` 是每条候选上屏的必经路（拼音 / T9 / 联想都走它），
出口先用 `voiceSessionOccupied` 判有没有会话在进行，没有就直接返回，不给正常打字刷埋点。

**顺带消失的两个副作用**（同一处的连带修复，不是新需求）：
1. 空格上屏语音候选后，识别器随之停掉，晚到的 `onFinal` 不会再往输入框补第二次同样的文本；
2. 语音会话结束后的下一次点语音键，不再因为 `isListening` 残留而先走「取消」分支。

**门禁**：`tools/verify/check_crosscut.py` 8b.3 从「数 disarm 出现几次」改成守结构与行为——
出口必须含五步、`voiceActive = false` 只许出现在出口内、`cancelVoice()` 调用必须带 reason、
`commit()` / `cancelVoice` / `commitVoice` / `commitVoiceText` 必须调用 `endVoiceSession`。
把 `commit()` 改回旧写法会立刻红 2 条（本轮实测：`passed=174 failed=2`），旧断言当时是绿的——
这就是复审说的「门禁守得住字符串，守不住行为」。

**单测**：`app/src/test/java/com/ispeech/input/VoiceSessionExitTest.kt`（3 例）钉住判据：
只清 `voiceActive` 不停识别器 = 仍算进行中（正是漏网那条）、只清识别器不清 UI = 仍算进行中、
三个全清 = 结束。判据之外的「每条出口都走单一出口」由上面的静态门禁守。

**仍未坐实的部分**：本条是静态可达路径 + 判据单测，不是运行时日志。
`ev=timeout stage=session` 至今零运行时样本，要等基线机 `23F0224224000950` 接线后按 §八 的判读表复测。

## 十二、`ev=timeout stage=start` 的运行时取证（VOCA-231，2026-11-24 实测）

§八 的时限此前只有单测与静态门禁，`ev=timeout` 零运行时样本。本节补上**第一条真实日志**，
并把「怎么稳定造出这个分支」固化成可复跑装置。

**为什么需要装置**：AVD 上的系统识别服务即使被 `kill -STOP` 冻住，`SpeechRecognizer` 客户端框架
仍会在约 5 秒时自己回 `ERROR_NETWORK`（实测 5.03 s），于是走的是 `ev=error` 而不是 `stage=start`。
不造一个「绑得上、一个回调都不回」的服务，`FIRST_CALLBACK_TIMEOUT_MS` 这条在任何可用机器上都验证不到。

- **装置**：`app/src/debug/java/com/ispeech/debug/StubRecognitionService.kt` +
  `app/src/debug/AndroidManifest.xml`。`onStartListening` / `onStopListening` / `onCancel` 全部只打一行日志、不回回调。
- **隔离**：在 `src/debug/`，release 变体不编译。实测 release 包 dex `StubRecognitionService` = 0 命中、debug 包 = 5 命中。
- **复跑**：

```
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell settings put secure voice_recognition_service \
    com.ispeech.ime/com.ispeech.debug.StubRecognitionService
# 点语音键，等 10 秒
adb logcat -d -s AsrTrace:* StubRecognitionService:*
adb shell settings put secure voice_recognition_service \
    com.google.android.as/com.google.android.apps.miphone.aiai.app.AiAiSpeechRecognitionService   # 复跑完还原
```

**实测原文**（Android 14 / `emulator-5554`，包 `versionCode 5`，2026-11-24 10:14 CST）：

```
W StubRecognitionService: ev=stub_start 已收下会话，故意不回任何回调（VOCA-231 复现装置）
W AsrTrace: session=v1 ev=timeout t=10872220 stage=start limit_ms=10000 ms=10013 vad_began=false vad_ended=false
I AsrTrace: session=v1 ev=ui_reset t=10872222 reason=engine_error ok=false ms=10016
```

三条都到位：`stage=start`（判读表里「有 `start` 无 `first_result`」那一行）、`limit_ms=10000`（时限来自
`AsrTiming`，不是散落常量）、`ui_reset` 在 **10.016 秒**离开「识别中」。连按两次得到 `session=v2` 同样是
`timeout stage=start → ui_reset`，即「卡住后越点越没反应」不再成立。

**`ui_reset reason=` 的口径**（判错会把人带去改错地方；本节初稿写成 `session_timeout`，已订正）：
上面那次复位走的是 **`engine_error`** —— 超时文案经 `VoiceInputController.resetOnTimeout() → onError` 上抛，
`IspeechImeService` 的 `onError` 打 `endVoiceSession("engine_error", ok = false)`。
`session_timeout` 只属于 `IspeechImeService.armVoiceSessionGuard` 那条 66 秒 UI 兜底（`IspeechImeService.kt:395` 的
`cancelVoice("session_timeout")`）；本装置 10 秒就复位，永远走不到它。两条路径的区别就是「谁先到点」。

**`effective=` 打在哪**（同一轮订正；VOCA-310 起口径再收一次）：`effective=` 只在 `ev=start` 里，
打**实际生效**的识别服务 —— `CUSTOM` 取配置里的组件，其余读 `Settings.Secure.voice_recognition_service`
（设了桩就指向桩）。`ev=bind` 现在固定五字段（`services` / `usable` / `dropped` / `requested` /
`first_usable`），不再带「查询列表第一项」那种会被 PackageManager 顺序带偏的字段：它是判定依据，
不是绑定结果，混淆两件事会让人误判「桩没生效」。

### 12.1 覆盖边界：两条装置日志分别产在哪棵树上

判读前必须先看清「这份日志是哪棵树、哪个引擎采的」，否则会把「已证」放大成「全路径已证」。
本节现在有**两组**样本，分别覆盖 rebase 前树的 `engine=SYSTEM` 与 rebase 后树的 `engine=FUNASR`：

- **样本 A（rebase 前树 `13bd530`，`engine=SYSTEM`）**：2026-11-24 10:14 CST 采，见本节上文原文。
  那棵树 `AsrEngine` 只有 `SYSTEM / CUSTOM / VOSK`、默认 `SYSTEM`，全树没有 `FunAsrSpeechEngine(` 构造点，
  所以离线引擎的 `stage=start` / `stage=finish` / `NO_AUDIO` 兜底在那棵树上**不可达、运行时样本为 0**。
- **样本 B（rebase 后树 `2aba816`，`engine=FUNASR`）**：2026-11-24 14:05 CST 在同一台 `emulator-5554` 采。
  这棵树 `AsrEngine { SYSTEM, CUSTOM, FUNASR, VOSK }`、默认 `FUNASR`（`AsrSettings.kt:70`），
  `IspeechImeService.kt:459` 构造 `FunAsrSpeechEngine` —— **`engine=FUNASR` 是本树实际出厂默认路径**，
  样本 B 走的就是它，不是系统识别。

**样本 B 的装置**（可复跑；模型用真包，不 mock 识别结果）：

```
# 用真实模型包（77,920,048 B / sha256 da92b3db…1450，与 AsrDownloadPolicy 常量一致）
curl -o /tmp/asr-model.tar.bz2 \
  https://delivery-service-smzk.oss-cn-guangzhou.aliyuncs.com/models/asr/sherpa-onnx-paraformer-zh-small-2024-03-09.tar.bz2
bsdtar -xjf /tmp/asr-model.tar.bz2 -C /tmp/asr-x
adb push /tmp/asr-x/*/model.int8.onnx /data/local/tmp/model.int8.onnx && adb push /tmp/asr-x/*/tokens.txt /data/local/tmp/tokens.txt
# 直接落到 filesDir，绕开下载（下载链路属 VOCA-33/34/35，不在本 issue 范围）
adb shell "run-as com.ispeech.ime sh -c 'mkdir -p files/funasr/model \
  && cp /data/local/tmp/model.int8.onnx files/funasr/model/ \
  && cp /data/local/tmp/tokens.txt files/funasr/model/ \
  && printf \"model=b77920048-sda92b3db5218\n\" > files/funasr/model/.ready-b77920048-sda92b3db5218'"
adb shell pm grant com.ispeech.ime android.permission.RECORD_AUDIO
# 宿主输入框 → 点工具栏语音键（约 1029,1692）→ 只点这一次、不点第二次结束，等过 UI 兜底
# 注意 FUNASR 是「点一次开始、再点一次结束」的开关式交互，不是按住说话
adb logcat -c && adb shell input tap 1029 1692
adb logcat -d -s AsrTrace:*
```

**实测原文**（14:05:47 开始，只点了这一次开始、全程未点第二次结束；`ms=` 基线为会话起点）：

```
I AsrTrace: session=v1 ev=begin t=24728301 via=voice_key engine=FUNASR mode=PINYIN ...
I AsrTrace: session=v1 ev=start t=24728301 engine=FUNASR model_ready=true watchdog=start+finish start_limit_ms=10000 finish_limit_ms=6000 ms=0
I AsrTrace: session=v1 ev=start t=24729122 engine=FUNASR stage=recording ms=821
I AsrTrace: session=v1 ev=first_result t=24730683 engine=FUNASR kind=partial chars=5 ms=2382
W AsrTrace: session=v1 ev=timeout t=24794302 stage=session limit_ms=66000 voice_active=true ... ms=66001
I AsrTrace: session=v1 ev=cancel t=24794302 stage=service ms=66001
I AsrTrace: session=v1 ev=cancel t=24794303 engine=FUNASR listening=true first_result=true ms=66001
I AsrTrace: session=v1 ev=end t=24794303 engine=FUNASR stage=decode reads=255 empty_reads=0 ms=66002
I AsrTrace: session=v1 ev=ui_reset t=24794315 reason=session_timeout ok=false ms=66014
I AsrTrace: session=v1 ev=result t=24794916 engine=FUNASR kind=final chars=8 ms=66615
```

判读要点：
- **`engine=FUNASR` 的 start 兜底真实可走**：`ev=start ... watchdog=start+finish` + `stage=recording` 证明
  手表是引擎侧挂上的，不是系统识别那条链；`model_ready=true` 证明模型就绪判定放行。
- **`stage=session` 的第一条运行时样本**：一次会话未结束、持续 66.001 s 触发 `UI_SESSION_TIMEOUT_MS`，
  `limit_ms=66000` 来自 `AsrTiming`（非散落常量），随后 `ui_reset reason=session_timeout` 在 66.014 s
  离开「识别中」——这正是本条判据要的「有界复位」证据。
- **超时后仍会把已收音的音频解完，但结果不上屏**：`cancel` 之后工作线程照旧跑 `ev=end stage=decode`
  （`reads=255`），并在 `ui_reset` 之后打出 `ev=result chars=8`；但这一行**后面没有 `ev=commit`**
  —— 会话已经在 66 s 被判定超时，回调已被 `cancel()` 清掉，这段文字不会落进输入框。
  这是这道兜底的既定语义（超时即丢弃本次会话），不是丢字的缺陷；"先收尾再上屏" 只发生在样本 C 那条正常路径上。
- **`reason=session_timeout` 在这里是达标而非缺陷**：它来自 66 s 那道 UI 兜底（本装置就是一直不结束会话），
  与样本 A 里 10 s 的 `engine_error` 是不同路径；§12.2 判读口径里「真机若见 session_timeout
  说明引擎侧时限没生效」指的是**用户正常结束会话**的场景，此处是刻意不结束，不适用。

| 分支 / 阶段 | 判据 | 结论 |
| --- | --- | --- |
| `engine=SYSTEM` + 识别服务零回调 | `ev=timeout stage=start` → `ev=ui_reset` ≤ 10.02 s | **已证**（样本 A，rebase 前树） |
| `engine=FUNASR` + 一次会话不结束、过 66 s | `ev=timeout stage=session limit_ms=66000` → `ev=ui_reset` ≤ 66.02 s | **已证**（样本 B，rebase 后树） |
| `engine=FUNASR` + 正常收音→松手→上屏 | `ev=start stage=recording` → `ev=end stage=decode` → `ev=result` → `ui_reset reason=engine_result` | **已证**（样本 C，19.568 s，见下） |
| `engine=SYSTEM` + 回了中间结果、收尾不回 | `ev=timeout stage=finish` | 未证（`stage=finish` 零运行时样本） |
| `engine=FUNASR` + `NO_AUDIO` 自旋上限 | `ev=timeout stage=audio limit_ms=10000` | 未证（本轮 4 次尝试均未造出「`read()` 持续返回 ≤0」：`killall -9 audioserver` 与 `kill -STOP` 后 `AudioRecord.read()` 仍返回数据，`appops set RECORD_AUDIO ignore` 只影响新开会话） |
| `engine=VOSK` | start / finish 两条兜底 | 未证（本树可达，本轮未跑） |
| 真机 `FMR0224913042917` / `23F0224224000950` | 复位时间 + 可读文案 + `stage=session`/`stage=finish` | 未达成（`adb devices -l` 无该机） |

**样本 C（同树，正常一步到底：点开始 → 说一段 → 再点一次结束）**，证明样本 B 的 `session_timeout` 不是「链路坏了」：

```
I AsrTrace: session=v1 ev=begin ... engine=FUNASR
I AsrTrace: session=v1 ev=start engine=FUNASR model_ready=true watchdog=start+finish ...
I AsrTrace: session=v1 ev=start engine=FUNASR stage=recording ms=930
I AsrTrace: session=v1 ev=end engine=FUNASR listening=true limit_ms=6000 first_result=true ms=19129
I AsrTrace: session=v1 ev=end engine=FUNASR stage=decode reads=72 empty_reads=0 ms=19467
I AsrTrace: session=v1 ev=result engine=FUNASR kind=final chars=13 ms=19566
I AsrTrace: session=v1 ev=ui_reset reason=engine_result ok=true ms=19568
I AsrTrace: session=v1 ev=commit chars=13 ms=19568
```

还在缺的（按 §八 判读表）：`engine=FUNASR` 的 `stage=finish` 与 `NO_AUDIO` 两条、`engine=VOSK` 两条，
以及真机三类产物。前两类属 AVD 可继续补的，真机项要等设备回线。

### 12.2 真机回线后的采集步骤（未执行，设备当前不可达）

本节是**待执行清单**，不是结果。2026-11-24 实测 `adb devices -l` 只列出 `emulator-5554`，
`FMR0224913042917` / `23F0224224000950` 均未出现（USB 总线无 ADB 接口，`adb connect <手机IP>:5555` 也拿不到地址）。
设备一回到线上，按下面四步一次采完，产物直接贴进本 issue：

```
# 1. 先坐实设备与包身份（VOCA-228 的 A0 口径：serial + sha256 + lastUpdateTime 一起记）
adb devices -l
adb -s <serial> shell dumpsys package com.ispeech.ime | grep -E 'versionCode|versionName|lastUpdateTime'

# 2. 清屏 → 点语音键 → 每 10 秒截一张，连截 6 张，同时记开始时刻
adb -s <serial> logcat -c
# …点语音键，间隔截图…

# 3. 取业务打点：判读只看 AsrTrace，不用系统日志兜
adb -s <serial> logcat -d -s AsrTrace:* StubRecognitionService:*

# 4. UI 侧兜底状态（判「是否真的离开识别中」的最后一道）
adb -s <serial> shell dumpsys input_method | grep -E 'mCurMethodId|mInputShown'
```

判读口径（配 §八 表）：
- 出 `ev=begin` 后 **10 秒内**必须有 `ev=timeout stage=start` + `ev=ui_reset` —— 这是「有界复位」的判据，缺任一即未达标。
- 出 `ev=first_result` 但收尾不回 → 期望 `ev=timeout stage=finish`（6 秒）；一次会话始终不结束、过 60 秒 → `ev=timeout stage=session`。
- **用户正常结束会话后** `ui_reset reason=` 若仍为 `session_timeout`，说明走的是 66 秒 UI 兜底而不是引擎侧时限 —— 那是超时链路没生效的证据，不是达标。反过来，用户就是不结束会话（一直让它跑）时看到 `session_timeout` 是这条兜底**按设计生效**，见 §12.1 样本 B。
- 打点行数为 **0** 时，先判包是不是本分支（`AsrTrace` 只在本分支引入），再判 §9.1 的分支归属；不要直接归因到引擎。
