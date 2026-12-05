package com.ispeech.input

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.inputmethodservice.InputMethodService
import android.graphics.Paint
import android.net.Uri
import android.provider.Settings
import android.text.SpannableString
import android.text.Spanned
import android.text.style.UnderlineSpan
import android.util.Log
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.FrameLayout
import com.ispeech.R
import com.ispeech.data.AiLearningStore
import com.ispeech.data.ClipboardHistory
import com.ispeech.data.CommitType
import com.ispeech.data.CsBabyAuthStore
import com.ispeech.data.DirectLlmClient
import com.ispeech.data.HanConversion
import com.ispeech.data.InputStats
import com.ispeech.data.PhraseUsageStore
import com.ispeech.data.Punctuation
import com.ispeech.data.PunctuationConverter
import com.ispeech.data.UserDictStore
import com.ispeech.data.UserDictMode
import com.ispeech.data.FunAsrModelStore
import com.ispeech.data.codePointLength
import com.ispeech.data.VoskModelStore
import com.ispeech.di.AppContainer
import com.ispeech.engine.AssociationCommit
import com.ispeech.engine.CompositeEngine
import com.ispeech.engine.CommitSource
import com.ispeech.engine.LookupCandidate
import com.ispeech.engine.LookupEngine
import com.ispeech.engine.LookupKind
import com.ispeech.engine.PhraseLearnGate
import com.ispeech.engine.PhraseLearningDecision
import com.ispeech.engine.PhraseLearningTracker
import com.ispeech.engine.PhraseSkipReason
import com.ispeech.engine.PinyinEngine
import com.ispeech.engine.QuickEntry
import com.ispeech.engine.QuickLocator
import com.ispeech.engine.WubiEngine
import com.ispeech.engine.phraseLearnGate
import com.ispeech.engine.phraseLearnGateLog
import com.ispeech.engine.shouldInterruptOnSelection
import com.ispeech.input.keyboard.KeyAction
import com.ispeech.input.keyboard.KeyDef
import com.ispeech.input.keyboard.KeyboardLayoutKind
import com.ispeech.input.keyboard.T9Layouts
import com.ispeech.settings.REQUEST_MIC_EXTRA
import com.ispeech.settings.store.AsrEngine
import com.ispeech.settings.store.AsrSettings
import com.ispeech.settings.store.ChineseInputMethod
import com.ispeech.settings.store.KeyboardSettings
import com.ispeech.settings.store.SettingsStore
import com.ispeech.settings.store.readPersistedLearning
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * 智语 iSpeech 输入法服务。
 *
 * 输入状态机：
 * - [InputMode.WUBI]：a-z 进五笔缓冲码（最多 4 位）→ 查询候选 → 空格 / 回车 / 数字键上屏
 * - [InputMode.PINYIN]：a-z 进拼音组合串（最多 12 位）→ 拼音引擎（全拼 / 简拼）出候选
 * - [InputMode.ENGLISH]：字母直接上屏，Shift 出大写
 * - 数字 / 符号 / 表情布局：按键直接上屏（不经缓冲）
 * - 上屏后按设置给出「联想」候选（词库词组 + 快捷短语 + 用户词）
 *
 * 输入来源：
 * 1. 软键盘面板（[SoftKeyboardView]）—— 统一走 [handleSoftKey]
 * 2. 硬件键盘（蓝牙 / OTG）—— 走 [onKeyDown]，与软键盘共用同一批 handler
 *
 * 面板：[Panel.QUICK_PHRASE]（csBaby 快捷短语）、[Panel.CLIPBOARD]（剪贴板历史）、
 * [Panel.SWITCH_IME]（切换到系统里其他已启用的输入法）。
 * 面板打开时软键盘隐藏，硬件键盘按键用于筛选短语。
 */
class IspeechImeService : InputMethodService() {

    companion object {
        private const val TAG = "IspeechIme"

        /** 五笔编码最长 4 位 */
        private const val MAX_CODE_LENGTH = 4

        /**
         * 拼音组合串长度上限。
         *
         * 拼音比五笔长得多（全拼 `zhuang` 6 位、多字词更长），取 12 位覆盖常见输入；
         * [com.ispeech.engine.PinyinEngine] 自身上限为 32，这里先截断避免无谓的超长扫描。
         */
        private const val MAX_PINYIN_LENGTH = 12

        /** 设置入口（由设置模块提供，这里用类名解耦，避免强依赖） */
        private const val SETTINGS_ACTIVITY = "com.ispeech.settings.MainActivity"

        /**
         * 候选池倍数：候选条不再分页，一次取「每屏候选数 × 该倍数」条，
         * 让用户左右拖动时能浏览到与旧版三页相同数量的候选。
         */
        private const val CANDIDATE_POOL_FACTOR = 3

        /** AI 生成时从输入框读取的最大字符数 */
        private const val AI_MAX_MESSAGE_CHARS = 1000

        /** AI 结果面板的生成中占位文案（面板与候选条同一句，避免两处不同步）。 */
        private const val AI_STATUS_GENERATING = "AI 生成中…"

        /** AI 键一次最多给出的快捷短语候选数 */
        private const val QUICK_REPLY_LIMIT = 20

        /** 只有较短的词才写进用户词库；长文本说明是快捷短语内容 */
        private const val MAX_LEARN_TEXT_LENGTH = 8

        /** 九宫格（T9）数字串最长 9 位 */
        private const val T9_MAX_DIGITS = 9

        /** 联想词去重兜底时回看的已上屏字数（与 AssociationCommit 的锚点窗口一致） */
        private const val ASSOCIATION_ANCHOR_CHARS = 16

        /**
         * 本服务写完 InputConnection 后的光标宽限窗：窗内不带组合区的 `onUpdateSelection`
         * 一律视为自因，不算「用户移动光标」（ADR-0001 §1、F1）。
         */
        private const val SELF_WRITE_GRACE_MILLIS = 300L

        /**
         * 九宫格一次最多展开的字母组合数。
         *
         * 每个组合都要过一次词库，9 位数字理论上 4^9 组；截断保证长数字串下的单次查询可控，
         * 配合 `candidatePageSize` 的候选池上限（见 [lookupT9]）实际开销远低于上限。
         */
        private const val T9_PATTERN_LIMIT = 192

        /** 字形缓存上限（超出整体清空，见 renderable） */
        private const val GLYPH_CACHE_LIMIT = 1024

        /** 九宫格候选排序：来源档位 → 权重降序 → 文本升序（与词库候选同一套排序哲学） */
        private val T9_RANK: Comparator<LookupCandidate> = Comparator { a, b ->
            val byKind = a.kind.order.compareTo(b.kind.order)
            if (byKind != 0) {
                byKind
            } else {
                val byWeight = b.weight.compareTo(a.weight)
                if (byWeight != 0) byWeight else a.display.compareTo(b.display)
            }
        }
    }

    /**
     * 输入态：五笔 / 拼音 / 英文。定义见 [InputMode]；五笔与拼音都是「中文态」，
     * 字母进组合缓冲再由候选上屏；英文态字母直接上屏。
     */

    /** 当前展示的辅助面板 */
    private enum class Panel { NONE, QUICK_PHRASE, CLIPBOARD, SWITCH_IME, SETTINGS, AI_REPLY }

    private var engine: CompositeEngine? = null

    /**
     * 五笔词库引擎：词组学习的编码推导（[WubiEngine.fullCodeOf]）与「系统已有不学」都要用它。
     *
     * 跟着 [engine] 走而不是另存一份：引擎在 onCreate 同步建、设置变更时后台重建，
     * 存副本会让学习链路在新引擎就绪前拿到旧词库或 null。
     */
    private val wubiEngine: WubiEngine?
        get() = engine?.engines?.filterIsInstance<WubiEngine>()?.firstOrNull()

    /** 键盘设置（高度、候选数、标点、联想、学习…），随 DataStore 实时更新 */
    private var settings: KeyboardSettings = KeyboardSettings()

    /** 中文输入法设置（拼音 / 五笔）：中文态默认用哪种，也是中/英切回中文的目标 */
    private var chineseInputMethod: ChineseInputMethod = ChineseInputMethod.PINYIN

    /** 语音识别设置（引擎 / 语言 / 模型…），随 DataStore 实时更新 */
    private var asr: AsrSettings = AsrSettings()

    /** 标点转换器（内部有引号配对状态） */
    private val punctor = PunctuationConverter()

    private var mode: InputMode = InputMode.WUBI
    private var panel: Panel = Panel.NONE

    /** 当前组合中的五笔编码，只含 a-z，最多 4 位 */
    private var buffer: String = ""

    /** 九宫格（T9）数字串；与 [buffer] 互斥，非空时当前处于九宫格组合态 */
    private var t9Digits: String = ""

    /** 九宫格查询序号：数字串变化后旧查询结果作废 */
    private var t9Seq: Int = 0

    /** 引擎代次：设置页 [AppContainer.invalidateEngine] 后据此重取引擎 */
    private var engineGeneration: Int = -1

    /** 当前候选（候选条横向滑动浏览的全部候选） */
    private var candidates: List<LookupCandidate> = emptyList()

    /** 单次查询取回的候选条数：每屏候选数 × [CANDIDATE_POOL_FACTOR]，替代旧版三页候选池。 */
    private val candidatePoolLimit: Int
        get() = settings.candidatePageSize * CANDIDATE_POOL_FACTOR

    /** 当前候选是否为「联想」（buffer 为空但候选有效） */
    private var associationActive: Boolean = false

    /** 最近一次上屏文本，用于撤销上屏 */
    private var lastCommit: String = ""

    /**
     * 快捷短语面板的 `(keyword, cursor)` 双状态，唯一事实源（VOCA-65 条目 1 / VOCA-68 §3.2）。
     *
     * 光标单位是**码点**，与 [SearchCaret] 同一口径：emoji 等代理对算 1 个，任何持有方都不得
     * 用 UTF-16 码元当下标（否则退格会拆半留孤立代理）。四条写入路径（软键 / 硬件键盘 /
     * 候选上屏 / ✕）与 `◀ ▶` 全部汇到 [applyPanelState]，视图只读渲染，不得自己拼串（R1-15）。
     */
    private var panelKeyword: PanelKeywordState = PanelKeywordState.EMPTY

    // ── 视图 ──

    private var candidateView: CandidateView? = null
    private var softKeyboard: SoftKeyboardView? = null
    private var quickPhrasePanel: QuickPhrasePanel? = null
    private var clipboardPanel: ClipboardPanel? = null
    private var inputMethodPanel: InputMethodPanel? = null
    private var settingsPanel: SettingsPanel? = null

    /**
     * AI 参考结果面板（VOCA-65 条目 5a）。
     *
     * 历史上这块 UI 存在但没接线（`AiReplyPanel` 只在布局里声明、服务侧从未 findViewById），
     * 所以「一步填入」在接线前不是一个可测的行为：AI 结果只走候选条一条路径。
     * 现在重新接上：点行 = [commitAiReply]，长按行 / 点行尾「…」= 详情页。
     */
    private var aiReplyPanel: AiReplyPanel? = null

    /** 输入统计（字数 / 命中率 / Top 词），落盘在 filesDir/input_stats.txt */
    private val stats: InputStats by lazy { InputStats.get(this) }

    /** 短语正文 → 规则条目，用于面板上屏时记一次「使用」 */
    private var quickByContent: Map<String, QuickEntry> = emptyMap()

    /** AI 学习库（生成 / 采纳计数 + few-shot 语料），落盘在 filesDir */
    private val aiLearning by lazy { AiLearningStore(this) }

    // ── AI 回复状态 ──

    /** 服务级协程作用域（AI 请求、面板数据加载） */
    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    /** 是否有 AI 请求进行中 */
    private var aiBusy = false

    /** 当前候选是否为 AI 回复 */
    private var aiReplyActive = false

    /** 当前 AI 候选是否来自模型产出或历史复用（false = 快捷短语命中，不计入采纳率） */
    private var aiReplyFromModel = false

    /** 生成 AI 回复时输入框的原文（用于替换语义） */
    private var aiSourceText = ""
    private var aiSourceLen = 0

    /** 请求序号：用户继续输入 / 切换输入框后使旧结果失效 */
    private var aiRequestSeq = 0

    /** 候选条编码区状态提示（如「AI 生成中…」），非空时优先展示 */
    private var statusText: String? = null

    /** 候选条编码区覆盖显示（如「AI回复」「联想」「语音」） */
    private var codeOverride: String? = null

    /**
     * 词组自学习状态机（ADR-0001）：只认「刚上屏了一段文本」，成词判定与编码推导全在这里。
     * 服务侧只负责喂事件、写库与打日志，不含任何判定逻辑。
     */
    private val phraseTracker = PhraseLearningTracker(
        codeOf = { char -> wubiEngine?.fullCodeOf(char) },
        systemHasWord = { word -> wubiEngine?.hasWord(word) == true },
    )

    /** 本次进程内词组学习的跳过计数（只存内存，见 ADR-0001 §10）。 */
    private val phraseSkips = java.util.concurrent.ConcurrentHashMap<PhraseSkipReason, Int>()

    /**
     * 自因过滤的容差：本服务每次写 InputConnection 都会触发一次 `onUpdateSelection`，
     * 用「与上次已知光标的距离」判断是不是自己造成的。默认 0 即只比 `newSelStart`；
     * 真机若发现同一 commit 会连着回多次且位置有偏移，再调大（ADR-0001 §1 降级口径）。
     */
    private var selectionTolerance: Int = 0

    /** 最近一次已知的宿主光标位置；-1 表示尚未观测到（此时不判中断）。 */
    private var lastKnownCursor: Int = -1

    /**
     * 本服务上一次写 InputConnection 的时刻（`SystemClock.uptimeMillis()`）。
     *
     * 上屏后光标必然前移、组合区被替换成汉字时光标还可能后移（`klge` → `喂`），
     * 只比位置会把每一次正常上屏都误判成「用户移动光标」，于是词组永远学不到（ADR-0001 F1）。
     * 因此自己的写操作后留一个短宽限窗：窗内不带组合区的回调一律视为自因。
     */
    private var selfWriteAt: Long = 0

    // ── 语音输入状态 ──

    /** 系统语音识别封装（onCreate 主线程创建，onDestroy 释放） */
    private var voiceController: VoiceInputController? = null

    /** 内置 FunASR 离线识别引擎，与 [voskVoice] / [voiceController] 按「识别引擎」设置三选一 */
    private var funasrVoice: FunAsrSpeechEngine? = null

    /** 端侧离线识别（Vosk）引擎，与 [funasrVoice] / [voiceController] 按「识别引擎」设置三选一 */
    private var voskVoice: VoskSpeechEngine? = null

    /** 离线模型是否正在下载（FunASR / Vosk 共用同一把闸门，避免重复触发下载任务） */
    private var offlineModelDownloading: Boolean = false

    /** 当前候选是否为语音识别结果（空格 / 点选上屏后复位） */
    private var voiceActive = false

    /**
     * 挂在候选条上的麦克风授权提示文本（VOCA-166）。
     *
     * 只有它仍是候选条第 1 行文本时才显示「去授权」按钮：任何按键 / 上屏 / 切面板都会改写
     * [statusText]，提示与按钮因此一起消失，不需要额外的清除钩子，也不靠「文本非空」推断
     * （常态那一行是用户正在打的组合码）。
     */
    private var micPromptText: String? = null

    /** 麦克风权限是否被永久拒绝（设置页授权回调写入）；只影响文案与跳转目标，不作为权限门禁 */
    private var micPermanentlyDenied = false

    /** 授权跳转在途：连点两次会弹两个授权框，返回输入法（onWindowShown）后复位 */
    private var micJumpInFlight = false

    override fun onCreate() {
        super.onCreate()
        engineGeneration = AppContainer.engineGeneration()
        engine = AppContainer.compositeEngine(this)
        settings = SettingsStore.keyboardSettings(this)
        asr = SettingsStore.asrSettings(this)
        chineseInputMethod = SettingsStore.chineseInputMethod(this)
        // SpeechRecognizer 必须在主线程创建，onCreate 即在主线程
        voiceController = VoiceInputController(applicationContext)
        funasrVoice = FunAsrSpeechEngine(applicationContext)
        voskVoice = VoskSpeechEngine(applicationContext)
        // 预热拼音引擎：切到拼音态后首键即用，避免首次上屏时在主线程加载拼音词表造成卡顿
        serviceScope.launch(Dispatchers.Default) {
            runCatching { AppContainer.pinyinEngine(this@IspeechImeService) }
        }
        observeSettings()
    }

    override fun onCreateInputView(): View {
        val root = layoutInflater.inflate(R.layout.ime_input_view, null) as ViewGroup

        // 候选条
        val bar = root.findViewById<CandidateView>(R.id.candidate_bar)
        bar.onCandidatePicked = { index -> pickCandidate(index) }
        bar.onCandidateLongPressed = { index -> rememberCandidate(index) }
        bar.vibrate = settings.vibrate
        // 授权跳转只由这一次点击发起：语音键本身不再改前台 Activity（VOCA-166 AC-1/AC-6）
        bar.onMicActionClicked = { openMicAuthorization() }
        candidateView = bar

        // 软键盘
        val keyboard = root.findViewById<SoftKeyboardView>(R.id.soft_keyboard)
        keyboard.onKey = { key -> handleSoftKey(key) }
        keyboard.onAltPick = { entry -> commitPickedChar(entry) }
        // 空格键按住 ≥ 设置阈值直接进入语音输入：与语音键共用同一套按下 / 抬起语义
        keyboard.onSpaceLongPress = { onVoicePressDown() }
        keyboard.onSpaceLongPressEnd = { onVoicePressUp() }
        keyboard.keyHeightDp = settings.keyHeightDp
        keyboard.vibrate = settings.vibrate
        keyboard.setEnglishMode(mode == InputMode.ENGLISH)
        keyboard.setPinyinMode(mode == InputMode.PINYIN)
        keyboard.setLayout(KeyboardLayoutKind.LETTER)
        softKeyboard = keyboard

        // 快捷短语面板（csBaby）
        val phrases = root.findViewById<QuickPhrasePanel>(R.id.quick_phrase_panel)
        phrases.onInsert = { content -> insertFromPanel(content) }
        phrases.onClose = { closePanel() }
        phrases.onToggleStar = { entry -> togglePhraseStar(entry) }
        // ✕ 清空：文本与光标一起归 0（R1-19 / AC-1.6）
        phrases.onClearKeyword = { setPanelKeyword("") }
        // `◀ ▶`：面板只上报「要移」，位置仍由服务侧 (keyword, cursor) 决定（R1-15 单一事实源）
        phrases.onMoveCursorLeft = { movePanelCursor(-1) }
        phrases.onMoveCursorRight = { movePanelCursor(1) }
        quickPhrasePanel = phrases

        // 剪贴板面板
        val clipboard = root.findViewById<ClipboardPanel>(R.id.clipboard_panel)
        clipboard.onInsert = { text -> insertFromPanel(text) }
        clipboard.onClose = { closePanel() }
        clipboard.onRefresh = { refreshClipboard() }
        clipboard.onUndo = { undoLastCommit() }
        clipboard.onClear = { clearClipboardHistory() }
        clipboardPanel = clipboard

        // 输入法切换面板
        val imeSwitcher = root.findViewById<InputMethodPanel>(R.id.input_method_panel)
        imeSwitcher.onPick = { id -> switchToInputMethod(id) }
        imeSwitcher.onClose = { closePanel() }
        imeSwitcher.onSystemPicker = { showSystemImePicker() }
        inputMethodPanel = imeSwitcher

        // 输入法内置配置面板（搜狗风格功能设置）：不离开键盘即可改设置
        val panelSettings = root.findViewById<SettingsPanel>(R.id.settings_panel)
        panelSettings.onClose = { closePanel() }
        panelSettings.onOpenFullSettings = { launchSettingsActivity() }
        panelSettings.onToggle = { key, value -> applySettingsToggle(key, value) }
        panelSettings.onAsrChange = { next -> applyAsrChange(next) }
        panelSettings.onChineseInputMethodChange = { next -> applyChineseInputMethodChange(next) }
        settingsPanel = panelSettings

        // AI 参考结果面板（VOCA-65 条目 5a）：点行一步上屏，长按行 / 点「…」看全文。
        // 两个入口都收敛到 commitAiReply —— 生成前原文的替换校验只此一份，不在面板里复制。
        val replyPanel = root.findViewById<AiReplyPanel>(R.id.ai_reply_panel)
        replyPanel.onPick = { index -> commitAiReply(index) }
        replyPanel.onClose = { closePanel() }
        aiReplyPanel = replyPanel

        root.layoutParams = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.WRAP_CONTENT,
            android.view.Gravity.BOTTOM,
        )

        updatePanelVisibility()
        renderCandidateView()
        return root
    }

    /** 候选条 + 软键盘始终随输入法窗口展示 */
    override fun onEvaluateInputViewShown(): Boolean = true

    /**
     * 输入法窗口重新可见（从授权页 / 系统框回到键盘）：复位「跳转在途」，按钮重新可点，
     * 权限已开好则直接撤掉提示 —— 不该让用户再按一次语音键才发现权限已经生效（AC-4）。
     */
    override fun onWindowShown() {
        super.onWindowShown()
        micJumpInFlight = false
        if (micPromptText == null) return
        if (isMicPermissionGranted()) {
            // S8 授权成功回场：ADR-001 决策 4 不承诺宿主自动重显键盘，「回来该干什么」全靠这一句
            // 一次性指引兜着，否则用户回到输入框却没有下一步（BA 反向风险 #5）。
            // 任何一次按键都会经 dismissAiState() 改写 statusText，所以它天然只出现一次。
            clearMicPrompt()
            statusText = getString(R.string.voice_permission_granted)
        }
        renderCandidateView()
    }

    override fun onStartInputView(info: EditorInfo?, restarting: Boolean) {
        super.onStartInputView(info, restarting)
        refreshEngineIfStale()
        // 空格长按进语音的阈值由设置页决定（0.5s / 1s），每次打开键盘时同步一次
        softKeyboard?.spaceLongPressMs = SettingsStore.voiceSpaceLongPressMs(this).toLong()
        // 设置页「中文输入法」决定中文态默认输入法（默认五笔）；英文态是临时状态，不覆盖
        chineseInputMethod = SettingsStore.chineseInputMethod(this)
        if (mode != InputMode.ENGLISH) {
            mode = InputModePolicy.chineseMode(chineseInputMethod)
            softKeyboard?.setPinyinMode(mode == InputMode.PINYIN)
        }
        punctor.reset()
        renderCandidateView()
    }

    override fun onStartInput(attribute: EditorInfo?, restarting: Boolean) {
        super.onStartInput(attribute, restarting)
        resetState()
    }

    override fun onFinishInput() {
        // 切换输入框前先把组合内容上屏，避免丢字（对应 macOS 版 deactivateServer）
        if (buffer.isNotEmpty()) {
            commitTop()
        }
        resetState()
        super.onFinishInput()
    }

    /**
     * 旋转 / 屏幕配置变化：浮层锚的是变化前的按键位置，而框架接下来会重排甚至销毁输入视图，
     * 留下一层游离 PopupWindow 就违反 AC-2.10，所以先主动收掉再交给框架继续处理。
     */
    override fun onConfigurationChanged(newConfig: Configuration) {
        softKeyboard?.dismissAltPopup()
        super.onConfigurationChanged(newConfig)
    }

    override fun onDestroy() {
        voiceController?.destroy()
        voiceController = null
        funasrVoice?.destroy()
        funasrVoice = null
        voskVoice?.destroy()
        voskVoice = null
        serviceScope.cancel()
        super.onDestroy()
    }

    /** 订阅键盘设置：设置页改动后键盘高度 / 候选数 / 标点策略立即生效 */
    private fun observeSettings() {
        serviceScope.launch {
            SettingsStore.keyboardSettingsFlow(this@IspeechImeService).collect { latest ->
                // settings 是本服务读学习开关的缓存来源：订阅若因副作用抛异常而中断，
                // 之后关掉开关也不会再刷新，写库判定就退化到陈旧值（VOCA-885）。
                // 副作用必须就地兜住，保住订阅本身。
                settings = latest
                runCatching {
                    softKeyboard?.keyHeightDp = latest.keyHeightDp
                    softKeyboard?.vibrate = latest.vibrate
                    candidateView?.vibrate = latest.vibrate
                    if (panel == Panel.SETTINGS) settingsPanel?.submit(latest, asr, chineseInputMethod)
                    refreshCandidates()
                }.onFailure { Log.w(TAG, "应用键盘设置失败，已忽略以保订阅存活", it) }
            }
        }
        serviceScope.launch {
            SettingsStore.asrSettingsFlow(this@IspeechImeService).collect { latest ->
                asr = latest
                if (panel == Panel.SETTINGS) settingsPanel?.submit(settings, latest, chineseInputMethod)
            }
        }
        serviceScope.launch {
            SettingsStore.micPermanentlyDeniedFlow(this@IspeechImeService).collect { denied ->
                micPermanentlyDenied = denied
                // 提示还挂着时立刻换按钮文案：刚被标记成永久拒绝，「去授权」已经问不出系统框，
                // 要马上变成「去设置」，而不是等用户再按一次语音键
                if (micPromptText != null) renderCandidateView()
            }
        }
        serviceScope.launch {
            SettingsStore.chineseInputMethodFlow(this@IspeechImeService).collect { latest ->
                val changed = latest != chineseInputMethod
                chineseInputMethod = latest
                if (panel == Panel.SETTINGS) {
                    settingsPanel?.submit(settings, asr, chineseInputMethod)
                }
                // 中文态下立即切到新默认；英文态保持不变，下次切回中文时生效
                if (changed && mode != InputMode.ENGLISH) {
                    val target = InputModePolicy.chineseMode(chineseInputMethod)
                    if (target != mode) enterMode(target)
                }
            }
        }
    }

    // ──────────────────────────────────────────────
    //  软键盘入口
    // ──────────────────────────────────────────────

    /** 软键盘按键统一入口：视图只上报 KeyDef，语义在这里决定 */
    private fun handleSoftKey(key: KeyDef) {
        // 快捷短语面板：软键盘与面板同屏，字母进筛选框、退格删字符、空格上屏第一条。
        // 其余动作（MODE_SWITCH / LAYOUT / 面板键等）放行到下方原有逻辑。
        if (panel == Panel.QUICK_PHRASE) {
            when (key.action) {
                KeyAction.CHAR -> {
                    // 写到光标处，不是追加到末尾（R1-12 / AC-1.9）。
                    // **面板打开时字母一律直接进搜索框，不经过编码缓冲**（本分支 return，
                    // 后面的 `buffer += lower` / `t9Digits += digit` 走不到）；只有九宫格态的
                    // 数字键会 fall-through 进编码缓冲。所以 AC-1.7「组合中先删编码」在
                    // 快捷短语面板内只对九宫格态可达——真机轮测 AC-1.7 必须先切九宫格。
                    insertPanelText(key.output)
                    return
                }
                KeyAction.BACKSPACE -> {
                    // 组合中先删编码（R1-22 / AC-1.7），缓冲空后才编辑搜索词
                    if (buffer.isNotEmpty() || t9Digits.isNotEmpty()) {
                        handleBackspace()
                    } else {
                        backspacePanelKeyword()
                    }
                    return
                }
                KeyAction.MOVE_LEFT -> {
                    movePanelCursor(-1)
                    return
                }
                KeyAction.MOVE_RIGHT -> {
                    movePanelCursor(1)
                    return
                }
                KeyAction.SPACE -> {
                    insertPanelFirstMatch()
                    return
                }
                else -> Unit
            }
        }
        // 九宫格（T9）：2-9 是编码键，数字先进 T9 缓冲再由空格上屏，不能直接上屏数字
        if (softKeyboard?.layoutKind == KeyboardLayoutKind.T9) {
            val digit = T9Layouts.codeDigitOf(key)
            if (digit != null) {
                handleT9Digit(digit)
                return
            }
        }
        when (key.action) {
            KeyAction.CHAR -> handleChar(key.output)
            KeyAction.PUNCTUATE -> commitPunctuation(key.output)
            KeyAction.SHIFT -> softKeyboard?.toggleShift()
            KeyAction.BACKSPACE -> handleBackspace()
            KeyAction.SPACE -> handleSpace()
            KeyAction.ENTER -> handleEnter()
            KeyAction.TAB -> sendKey(KeyEvent.KEYCODE_TAB)
            KeyAction.MOVE_LEFT -> sendKey(KeyEvent.KEYCODE_DPAD_LEFT)
            KeyAction.MOVE_RIGHT -> sendKey(KeyEvent.KEYCODE_DPAD_RIGHT)
            KeyAction.MODE_SWITCH -> toggleMode()
            KeyAction.LAYOUT -> key.layout?.let { switchLayout(it, key.pageOffset) }
            KeyAction.PAGE_NEXT -> softKeyboard?.movePage(1)
            KeyAction.PAGE_PREV -> softKeyboard?.movePage(-1)
            KeyAction.PANEL_QUICK_PHRASE -> openPanel(Panel.QUICK_PHRASE)
            KeyAction.PANEL_CLIPBOARD -> openPanel(Panel.CLIPBOARD)
            KeyAction.SWITCH_IME -> openPanel(Panel.SWITCH_IME)
            KeyAction.AI -> startAiReply()
            KeyAction.SETTINGS -> openSettings()
            KeyAction.HIDE_KEYBOARD -> requestHideSelf(0)
            KeyAction.CLEAR -> handleEscape()
            KeyAction.SELECT_ALL -> contextAction(android.R.id.selectAll)
            KeyAction.COPY -> contextAction(android.R.id.copy)
            KeyAction.PASTE -> contextAction(android.R.id.paste)
            KeyAction.UNDO_COMMIT -> undoLastCommit()
            KeyAction.TOGGLE_PUNCT -> toggleChinesePunctuation()
            KeyAction.TOGGLE_FULL_WIDTH -> toggleFullWidth()
            KeyAction.VOICE -> toggleVoiceInput()
        }
    }

    /**
     * 按住说话：按下开始收音（空格长按进语音走这里）。
     *
     * 引擎选择沿用 [toggleVoiceInput] 的既有判定：内置离线识别（[AsrEngine.FUNASR] /
     * [AsrEngine.VOSK]）与系统识别是完全不同的链路，这里只负责「开始」，结束交给 [onVoicePressUp]。
     */
    private fun onVoicePressDown() {
        if (asr.engine == AsrEngine.FUNASR) {
            if (funasrVoice?.isListening == true) return
            toggleFunAsrVoice()
            return
        }
        if (asr.engine == AsrEngine.VOSK) {
            if (voskVoice?.isListening == true) return
            toggleVoskVoice()
            return
        }
        if (voiceController?.isListening == true) return
        toggleVoiceInput()
    }

    /**
     * 按住说话：松手结束收音并上屏。
     *
     * 系统识别走 [VoiceInputController.finish]（保留回调，收尾结果仍经 onFinal 上屏）；
     * FunASR 走 [FunAsrSpeechEngine.finish]、Vosk 走 [VoskSpeechEngine.finish]
     * （工作线程读最终结果后回调）。
     */
    private fun onVoicePressUp() {
        if (asr.engine == AsrEngine.FUNASR) {
            funasrVoice?.finish()
            return
        }
        if (asr.engine == AsrEngine.VOSK) {
            voskVoice?.finish()
            return
        }
        voiceController?.finish()
    }

    /** 切换键盘布局；离开字母页前先把未完成的组合上屏，避免丢字。[page] 为直达页（如九宫格 `#`）。 */
    private fun switchLayout(kind: KeyboardLayoutKind, page: Int = 0) {
        if (buffer.isNotEmpty() && kind != KeyboardLayoutKind.LETTER) {
            commitTop()
        }
        // 离开九宫格（或九宫格内跳页）时数字串要么已上屏、要么不再可编辑，先落定
        if (t9Digits.isNotEmpty() && kind != KeyboardLayoutKind.T9) {
            commitT9()
        }
        statusText = null
        if (kind == KeyboardLayoutKind.LETTER) {
            softKeyboard?.setEnglishMode(mode == InputMode.ENGLISH)
            softKeyboard?.setPinyinMode(mode == InputMode.PINYIN)
        }
        softKeyboard?.setLayout(kind, page)
        renderCandidateView()
    }

    // ──────────────────────────────────────────────
    //  硬件键盘入口
    // ──────────────────────────────────────────────

    override fun onKeyDown(keyCode: Int, event: KeyEvent): Boolean {
        // Ctrl / Alt / Meta 组合键放行给宿主应用，避免抢快捷键
        if (event.isCtrlPressed || event.isAltPressed || event.isMetaPressed) {
            return false
        }

        // 浮层已弹出时返回键只关浮层、不上屏（R2-22 / AC-2.6）。浮层是不可聚焦窗口（R2-26），
        // 键事件到不了它，只能在键盘侧消费；排在关面板分支之前，「返回不关面板」才成立。
        if (keyCode == KeyEvent.KEYCODE_BACK && softKeyboard?.dismissAltPopup() == true) {
            return true
        }

        // 面板打开时：字母进筛选框，退格删筛选字符，空格上屏第一条，返回键关面板
        if (panel != Panel.NONE) {
            when {
                keyCode == KeyEvent.KEYCODE_BACK -> {
                    closePanel()
                    return true
                }
                // 以下键只在快捷短语面板内消费（R1-38~R1-44）；其余面板维持原样。
                // 顺序有讲究：DPAD / FORWARD_DEL / MOVE_HOME / MOVE_END 必须在块末
                // `return false` 之前，否则会落到面板分支之后的宿主方向键分支（R1-38）。
                panel == Panel.QUICK_PHRASE && keyCode == KeyEvent.KEYCODE_DPAD_LEFT -> {
                    movePanelCursor(-1)
                    return true
                }
                panel == Panel.QUICK_PHRASE && keyCode == KeyEvent.KEYCODE_DPAD_RIGHT -> {
                    movePanelCursor(1)
                    return true
                }
                // 注意用的是 MOVE_HOME / MOVE_END，不是 KEYCODE_HOME（系统桌面键）/ KEYCODE_END（不存在）
                panel == Panel.QUICK_PHRASE && keyCode == KeyEvent.KEYCODE_MOVE_HOME -> {
                    setPanelKeyword(panelKeyword.keyword, 0)
                    return true
                }
                panel == Panel.QUICK_PHRASE && keyCode == KeyEvent.KEYCODE_MOVE_END -> {
                    setPanelKeyword(panelKeyword.keyword, SearchCaret.length(panelKeyword.keyword))
                    return true
                }
                panel == Panel.QUICK_PHRASE && keyCode == KeyEvent.KEYCODE_FORWARD_DEL -> {
                    forwardDeletePanelKeyword()
                    return true
                }
                // 组合中先删编码，缓冲空后才编辑搜索词（R1-42 / R1-25，与软键盘同口径）
                panel == Panel.QUICK_PHRASE && keyCode == KeyEvent.KEYCODE_DEL -> {
                    if (buffer.isNotEmpty() || t9Digits.isNotEmpty()) {
                        handleBackspace()
                    } else {
                        backspacePanelKeyword()
                    }
                    return true
                }
                panel == Panel.QUICK_PHRASE && keyCode == KeyEvent.KEYCODE_SPACE -> {
                    insertPanelFirstMatch()
                    return true
                }
                panel == Panel.QUICK_PHRASE && keyCode == KeyEvent.KEYCODE_ESCAPE -> {
                    setPanelKeyword("")
                    return true
                }
                panel == Panel.QUICK_PHRASE && keyCode in KeyEvent.KEYCODE_A..KeyEvent.KEYCODE_Z -> {
                    val letter = 'a' + (keyCode - KeyEvent.KEYCODE_A)
                    // 写到光标处，不再追加到末尾（R1-44 修掉原 `panelKeyword + letter` 的绕过）
                    insertPanelText(letter.toString())
                    return true
                }
            }
            return false
        }

        // 方向键：组合中吞掉，避免误提交
        if (keyCode == KeyEvent.KEYCODE_DPAD_LEFT || keyCode == KeyEvent.KEYCODE_DPAD_RIGHT ||
            keyCode == KeyEvent.KEYCODE_DPAD_UP || keyCode == KeyEvent.KEYCODE_DPAD_DOWN
        ) {
            return buffer.isNotEmpty() || associationActive
        }

        // 退格
        if (keyCode == KeyEvent.KEYCODE_DEL) {
            if (buffer.isEmpty() && !aiReplyActive && !associationActive) return false
            handleBackspace()
            return true
        }

        // Esc：清空组合
        if (keyCode == KeyEvent.KEYCODE_ESCAPE) {
            if (buffer.isEmpty() && !aiReplyActive && !associationActive && statusText == null) return false
            handleEscape()
            return true
        }

        // 空格 / 回车：上屏首选（无候选则上屏原始编码）
        if (keyCode == KeyEvent.KEYCODE_SPACE || keyCode == KeyEvent.KEYCODE_ENTER ||
            keyCode == KeyEvent.KEYCODE_NUMPAD_ENTER
        ) {
            if (buffer.isEmpty() && !aiReplyActive && !associationActive) return false
            if (keyCode == KeyEvent.KEYCODE_SPACE) handleSpace() else handleEnter()
            return true
        }

        // 数字 1-9：选第 N 个候选
        if (keyCode in KeyEvent.KEYCODE_1..KeyEvent.KEYCODE_9) {
            if (buffer.isEmpty() && !associationActive) return false
            val index = keyCode - KeyEvent.KEYCODE_1
            when {
                index < candidates.size -> pickCandidate(index)
                candidates.isEmpty() && buffer.isNotEmpty() ->
                    commit(buffer, allowAssociation = false, source = CommitSource.DIRECT)
            }
            return true
        }

        // - / = 左右滚动候选条（候选条不再分页，对齐桌面输入法的「翻候选」习惯）
        if (keyCode == KeyEvent.KEYCODE_MINUS || keyCode == KeyEvent.KEYCODE_EQUALS) {
            if (candidates.size <= 1) return false
            candidateView?.scrollCandidates(if (keyCode == KeyEvent.KEYCODE_MINUS) -1 else 1)
            return true
        }

        // 字母键 a-z
        if (keyCode in KeyEvent.KEYCODE_A..KeyEvent.KEYCODE_Z) {
            val letter = 'a' + (keyCode - KeyEvent.KEYCODE_A)
            handleChar(if (event.isShiftPressed) letter.uppercaseChar().toString() else letter.toString())
            return true
        }

        // 其他按键：先上屏已选候选，再把按键放行给应用
        if (buffer.isNotEmpty()) commitTop()
        return false
    }

    // ──────────────────────────────────────────────
    //  统一 handler（硬件键盘 & 软键盘共用）
    // ──────────────────────────────────────────────

    /**
     * 处理字符输入。
     * - 非字母（数字 / 符号 / emoji）：直接上屏（按全角设置转换）
     * - 英文态：直接上屏，Shift / Caps 生效
     * - 中文态字母：进入五笔缓冲；Shift / Caps 开启时改上屏大写英文字母
     */
    /** 当前输入态的组合串长度上限：拼音比五笔长（全拼 / 多字词）。 */
    private fun maxComposeLength(): Int =
        if (mode == InputMode.PINYIN) MAX_PINYIN_LENGTH else MAX_CODE_LENGTH

    private fun handleChar(raw: String) {
        if (raw.isEmpty()) return
        val ch = raw[0]
        dismissAiState()

        // 只有「单个字符」才可能是编码字母：emoji 等是一个或多个码点（代理对），
        // 必须整串上屏，绝不能只取 raw[0] 把代理对截成半个字符。
        val isLetter = raw.length == 1 && ((ch in 'a'..'z') || (ch in 'A'..'Z'))
        if (!isLetter) {
            // 直接上屏的字符会顶掉输入框里的组合区，先把未完成的编码上屏，避免 buffer 残留
            if (buffer.isNotEmpty()) commitTop()
            clearAssociation()
            commitDirect(applyFullWidth(raw), directCommitType(raw))
            return
        }

        val upper = softKeyboard?.shiftOn == true || softKeyboard?.capsLock == true
        if (mode == InputMode.ENGLISH || upper) {
            clearAssociation()
            if (buffer.isNotEmpty()) commitTop()
            val out = if (upper || ch.isUpperCase()) {
                ch.uppercaseChar().toString()
            } else {
                ch.lowercaseChar().toString()
            }
            commitDirect(applyFullWidth(out), CommitType.ENGLISH)
            if (softKeyboard?.capsLock != true) softKeyboard?.resetShift()
            return
        }

        clearAssociation()
        val lower = ch.lowercaseChar()
        if (buffer.length >= maxComposeLength()) {
            commitTop()
        }
        buffer += lower
        refreshCandidates()
    }

    /** 退格：缓冲有内容时删码，否则删应用侧光标前字符 */
    private fun handleBackspace() {
        if (t9Digits.isNotEmpty()) {
            t9Digits = t9Digits.substring(0, t9Digits.length - 1)
            refreshT9Candidates()
            return
        }
        if (buffer.isNotEmpty()) {
            buffer = buffer.substring(0, buffer.length - 1)
            refreshCandidates()
            return
        }
        if (voiceActive) {
            cancelVoice()
            renderCandidateView()
            return
        }
        if (aiReplyActive || statusText != null) {
            dismissAiState()
            renderCandidateView()
            return
        }
        if (associationActive) {
            clearAssociation()
            renderCandidateView()
            return
        }
        val ic = currentInputConnection ?: return
        // 有选区时 deleteSurroundingText 只删光标前一个字符、不会删掉选中内容，
        // 交给应用处理 ⌫ 才会删选区；无选区（或查询失败）时保持原逻辑
        val hasSelection = runCatching { !ic.getSelectedText(0).isNullOrEmpty() }.getOrDefault(false)
        if (hasSelection) sendKey(KeyEvent.KEYCODE_DEL) else ic.deleteSurroundingText(1, 0)
    }

    /** 空格：缓冲有内容时上屏首选，否则输出空格 */
    private fun handleSpace() {
        if (t9Digits.isNotEmpty()) {
            commitT9()
            return
        }
        if (buffer.isNotEmpty()) {
            commitTop()
            return
        }
        if (aiReplyActive) {
            commitAiReply()
            return
        }
        if (voiceActive) {
            commitVoice()
            return
        }
        if (associationActive) {
            pickCandidate(0)
            return
        }
        commitDirect(" ", CommitType.PUNCTUATION)
    }

    /** 回车：缓冲有内容时上屏首选，否则输出换行 */
    private fun handleEnter() {
        if (buffer.isNotEmpty()) {
            commitTop()
            return
        }
        if (aiReplyActive) {
            commitAiReply()
            return
        }
        clearAssociation()
        commitDirect("\n", CommitType.PUNCTUATION)
    }

    /** 输入态切换：中文态 ⇄ 英文态；回到中文时用设置页选定的默认中文输入法（见 [InputModePolicy]）。 */
    private fun toggleMode() {
        enterMode(InputModePolicy.toggle(mode, chineseInputMethod))
    }

    /** 落到指定输入态：落定未完成的组合，刷新键面 / 面板 / 状态。 */
    private fun enterMode(target: InputMode) {
        if (buffer.isNotEmpty()) commitTop()
        // 换输入态后上一跳与下一跳不再同属一套编码空间，词组学习状态作废
        phraseTracker.reset()
        mode = target
        softKeyboard?.resetShift()
        softKeyboard?.setEnglishMode(mode == InputMode.ENGLISH)
        softKeyboard?.setPinyinMode(mode == InputMode.PINYIN)
        // 短语面板搜索框的「中/英」徽标复用同一个 mode，切换时同步刷新
        quickPhrasePanel?.setInputLanguage(mode == InputMode.ENGLISH)
        clearAssociation()
        statusText = when (mode) {
            InputMode.PINYIN -> "拼音输入"
            InputMode.ENGLISH -> "英文输入"
            InputMode.WUBI -> null
        }
        renderCandidateView()
    }

    /** 清空组合（Esc / 清键）：依次关面板 → 清 AI / 状态 → 清联想 → 清编码 */
    private fun handleEscape() {
        if (panel != Panel.NONE) {
            closePanel()
            return
        }
        if (voiceActive) {
            cancelVoice()
            renderCandidateView()
            return
        }
        if (aiReplyActive || statusText != null) {
            dismissAiState()
            renderCandidateView()
            return
        }
        if (t9Digits.isNotEmpty()) {
            t9Digits = ""
            refreshT9Candidates()
            return
        }
        if (buffer.isEmpty()) {
            clearAssociation()
            renderCandidateView()
            return
        }
        clear()
    }

    /** 切换中文标点（工具栏 / 符号页的标点键） */
    private fun toggleChinesePunctuation() {
        val next = !settings.chinesePunctuation
        serviceScope.launch { SettingsStore.setChinesePunctuation(this@IspeechImeService, next) }
        statusText = if (next) "中文标点" else "英文标点"
        renderCandidateView()
    }

    /** 切换全角 / 半角输出 */
    private fun toggleFullWidth() {
        val next = !settings.fullWidth
        serviceScope.launch { SettingsStore.setFullWidth(this@IspeechImeService, next) }
        statusText = if (next) "全角" else "半角"
        renderCandidateView()
    }

    // ──────────────────────────────────────────────
    //  上屏
    // ──────────────────────────────────────────────

    /**
     * 九宫格（T9）数字键：数字进独立缓冲，不直接上屏。
     *
     * 与五笔缓冲互斥——九宫格里不存在五笔编码，遇到残留组合先落定，避免两种状态打架。
     */
    private fun handleT9Digit(digit: Char) {
        if (buffer.isNotEmpty()) commitTop()
        if (t9Digits.length >= T9_MAX_DIGITS) commitT9()
        dismissAiState()
        clearAssociation()
        t9Digits += digit
        refreshT9Candidates()
    }

    /**
     * 九宫格数字串 → 候选。
     *
     * 展开字母组合后逐个查词库，放在后台线程（长数字串下组合数可达数百，主线程查会卡键盘），
     * 结果回来时校验序号与数字串，避免旧查询覆盖新输入。
     */
    private fun refreshT9Candidates() {
        val digits = t9Digits
        val seq = ++t9Seq
        associationActive = false
        statusText = null
        if (digits.isEmpty()) {
            codeOverride = null
            candidates = emptyList()
            currentInputConnection?.setComposingText("", 0)
            renderCandidateView()
            return
        }
        codeOverride = digits
        currentInputConnection?.setComposingText(digits, 1)
        val limit = candidatePoolLimit
        serviceScope.launch {
            val found = withContext(Dispatchers.Default) { lookupT9(digits, limit) }
            if (seq != t9Seq || t9Digits != digits) return@launch
            candidates = found
            renderCandidateView()
        }
    }

    /**
     * 数字串 → 候选池。
     *
     * 数字本身不是编码，所以按字母组合展开（[T9Layouts.t9ToLetterPatterns]）逐个查词。
     * 查询源用九宫格专用拼音引擎（数字 → 拼音才是九宫格语义），拼音词表不可用时退回
     * 复合引擎（五笔 / 短语），保证九宫格至少能出候选。
     * 命中的候选按「来源档位 → 权重」重排：展开顺序是字典序，不重排会让低频词压住高频词。
     * 同一候选可能在多个组合下命中，按 display 去重。
     */
    private fun lookupT9(digits: String, limit: Int): List<LookupCandidate> {
        val composite = engine ?: return emptyList()
        if (limit <= 0) return emptyList()
        val pinyin = runCatching { AppContainer.pinyinEngine(this) }.getOrNull()?.takeIf { it.available }
        val source: LookupEngine = pinyin ?: composite
        val perPattern = settings.candidatePageSize.coerceAtLeast(1)
        val pool = ArrayList<LookupCandidate>()
        val seen = HashSet<String>()
        for (pattern in T9Layouts.t9ToLetterPatterns(digits).take(T9_PATTERN_LIMIT)) {
            for (candidate in source.lookup(pattern, perPattern)) {
                if (candidate.insertText.isEmpty()) continue
                if (seen.add(candidate.display)) pool += candidate
            }
            // 池子已经够几页了就停，别为了长数字串把整个组合空间查完
            if (pool.size >= limit * 4) break
        }
        if (pool.isEmpty()) return emptyList()
        val visible = pool.withoutTofu().toMutableList()
        visible.sortWith(T9_RANK)
        return if (visible.size > limit) visible.subList(0, limit).toList() else visible
    }

    /** 九宫格上屏：有候选上首选，没有就让数字原样上屏（电话号 / 验证码场景） */
    private fun commitT9() {
        if (t9Digits.isEmpty()) return
        val top = candidates.firstOrNull()
        val text = top?.insertText ?: t9Digits
        commit(text)
    }

    /** 上屏首选候选；无候选时上屏原始编码 */
    private fun commitTop() {
        if (buffer.isEmpty()) return
        val top = candidates.firstOrNull()
        if (top == null) {
            // 无候选时上屏的是 `klge` 这样的原始编码，不是「选了一个单字」——按中断处理
            commit(buffer, allowAssociation = false, source = CommitSource.DIRECT)
            return
        }
        learn(top)
        commit(top.insertText, source = sourceOf(top), candidateKind = top.kind)
    }

    /** 上屏文本，清空组合状态；[allowAssociation] 为真时接着给联想候选 */
    private fun commit(
        text: String,
        allowAssociation: Boolean = true,
        source: CommitSource = CommitSource.WORD_CANDIDATE,
        candidateKind: LookupKind? = null,
    ) {
        if (text.isEmpty()) return
        // 只有「单字候选上屏」可能参与词组学习；两跳之间出现任何其它上屏都算中断
        onPhraseCommit(text, source, candidateKind)
        markSelfWrite()
        val out = convertHan(text)
        currentInputConnection?.commitText(out, 1)
        buffer = ""
        t9Digits = ""
        t9Seq++
        lastCommit = out
        candidates = emptyList()
        associationActive = false
        voiceActive = false
        codeOverride = null
        statusText = null
        recordCommit(CommitType.CANDIDATE, out)
        if (allowAssociation) startAssociation(out) else renderCandidateView()
    }

    /** 直接上屏（不经过组合），用于英文、标点、符号、emoji、空格、换行 */
    private fun commitDirect(text: String, type: CommitType = CommitType.PUNCTUATION) {
        if (text.isEmpty()) return
        // 标点 / 空格 / 换行 / 英文 / emoji / 语音与「拼」无关，出现即让词组学习失效（AC-3.3）
        phraseTracker.onInterrupt()
        markSelfWrite()
        val out = convertHan(text)
        currentInputConnection?.commitText(out, 1)
        lastCommit = out
        recordCommit(type, out)
        renderCandidateView()
    }

    /** 标点上屏：按「中文标点 / 全角」设置转换，先提交未完成的组合 */
    private fun commitPunctuation(raw: String) {
        if (raw.isEmpty()) return
        if (buffer.isNotEmpty()) commitTop()
        dismissAiState()
        clearAssociation()
        // 中文标点只在中文态（五笔 / 拼音）生效：英文态字母页给的是半角标点，不该被翻成「，」「。」
        val chinese = settings.chinesePunctuation && mode != InputMode.ENGLISH
        val text = punctor.convert(raw, chinese, settings.fullWidth)
        commitDirect(text, CommitType.PUNCTUATION)
    }

    /** 全角转换（仅作用于直接上屏的字符；标点键走 [PunctuationConverter]） */
    private fun applyFullWidth(raw: String): String =
        if (settings.fullWidth) Punctuation.toFullWidth(raw) else raw

    /**
     * 长按浮层的「精确取字符」通道（VOCA-65 条目 2 / R2-13、R2-14、R2-17）。
     *
     * 与 [handleChar] / [commitPunctuation] 的区别只有一句话：浮层选的是**一个字符**，
     * 不是**一次按键** —— 所以原样上屏，既不过 [PunctuationConverter] 也不过 [applyFullWidth]，
     * 也不碰 Shift / 中英 / 布局。缓冲里还有未完成的编码时先按现有规则落定再上屏，
     * 不能把用户打到一半的码悄悄丢掉。
     */
    private fun commitPickedChar(raw: String) {
        if (raw.isEmpty()) return
        if (buffer.isNotEmpty()) commitTop()
        dismissAiState()
        clearAssociation()
        val letter = raw.length == 1 && ((raw[0] in 'a'..'z') || (raw[0] in 'A'..'Z'))
        commitDirect(raw, if (letter) CommitType.ENGLISH else directCommitType(raw))
    }

    /** 放弃当前组合，不往应用里写任何文字 */
    private fun clear() {
        buffer = ""
        candidates = emptyList()
        associationActive = false
        codeOverride = null
        currentInputConnection?.setComposingText("", 0)
        renderCandidateView()
    }

    /** 撤销上一次上屏（剪贴板面板「撤销上屏」） */
    private fun undoLastCommit() {
        val text = lastCommit
        if (text.isEmpty()) {
            statusText = "没有可撤销的内容"
            renderCandidateView()
            return
        }
        val ic = currentInputConnection
        val before = ic?.getTextBeforeCursor(text.length, 0)?.toString().orEmpty()
        if (before == text) {
            ic?.deleteSurroundingText(text.length, 0)
            lastCommit = ""
            statusText = "已撤销上屏"
        } else {
            statusText = "光标位置已变化，无法撤销"
        }
        renderCandidateView()
    }

    /**
     * 用户词频学习：把用户选中的词记进用户词典，下次该编码下排更前。
     *
     * 模式按候选来源决定（拼音候选写 `cn` 库、五笔候选写 `wb` 库），因此拼音态也能学习了；
     * 短语 / 快速应用的 code 是触发码而不是词库编码，一律不学，避免污染编码空间。
     */
    private fun learn(candidate: LookupCandidate) {
        if (!settings.learning) return
        if (t9Digits.isNotEmpty()) return
        val dictMode = dictModeOf(candidate.kind) ?: return
        if (candidate.code.isEmpty() || candidate.insertText.isEmpty()) return
        if (candidate.insertText.length > MAX_LEARN_TEXT_LENGTH) return
        if (candidate.code.length > maxCodeLengthOf(dictMode)) return
        val store: UserDictStore = AppContainer.userDict(this)
        serviceScope.launch(Dispatchers.IO) {
            store.record(candidate.code, candidate.insertText, dictMode)
        }
    }

    /**
     * 自造词：长按候选把它记进用户词库（对齐搜狗 `AddPhrase:Pinyin:` / `pfnAddPhrase`）。
     *
     * 与「词频学习」开关无关——那是自动行为，这是用户的显式动作。记完立刻重查候选，
     * 新词带用户权重排到最前，候选条自身就是「已记住」的反馈。
     */
    private fun rememberCandidate(index: Int) {
        val candidate = candidates.getOrNull(index) ?: return
        if (t9Digits.isNotEmpty()) return
        val dictMode = dictModeOf(candidate.kind) ?: return
        val code = candidate.code.ifEmpty { buffer }
        if (code.isEmpty() || candidate.insertText.isEmpty()) return
        if (candidate.insertText.length > MAX_LEARN_TEXT_LENGTH) return
        if (code.length > maxCodeLengthOf(dictMode)) return
        val store: UserDictStore = AppContainer.userDict(this)
        serviceScope.launch {
            withContext(Dispatchers.IO) { store.record(code, candidate.insertText, dictMode) }
            refreshCandidates()
        }
    }

    /** 候选来源 → 用户词库模式；短语 / 快速应用不是词库词，返回 null（不学习、不记词）。 */
    private fun dictModeOf(kind: LookupKind): UserDictMode? = when (kind) {
        LookupKind.WUBI -> UserDictMode.WUBI
        LookupKind.WUBIPHRASE -> UserDictMode.WUBI
        LookupKind.PINYIN -> UserDictMode.PINYIN
        LookupKind.PHRASE -> null
        LookupKind.QUICKAPPLY -> null
    }

    /** 候选 → 词组学习的上屏来源：只有「五笔单字候选」算 [CommitSource.SINGLE_CHAR]（ADR-0001 §1）。 */
    private fun sourceOf(candidate: LookupCandidate): CommitSource =
        if (candidate.kind == LookupKind.WUBI && codePointLength(candidate.insertText) == 1) {
            CommitSource.SINGLE_CHAR
        } else {
            CommitSource.WORD_CANDIDATE
        }

    // ──────────────────────────────────────────────
    //  词组自学习（VOCA-65 条目 3 / ADR-0001）
    // ──────────────────────────────────────────────

    /** 把一次上屏喂给 tracker；成词则由 [learnPhrase] 写库。判定逻辑全在 tracker 内。 */
    private fun onPhraseCommit(text: String, source: CommitSource, candidateKind: LookupKind?) {
        val decision = phraseTracker.onCommit(text, source)
        if (decision != null) {
            learnPhrase(decision)
            return
        }
        val skipped = phraseTracker.lastSkip ?: return
        val count = phraseSkips.merge(skipped.reason, 1, Int::plus) ?: 1
        // 原始候选档位：source 只区分到「单字 / 词候选」，非候选上屏（标点 / 语音 / 编码）记 unknown
        val kind = candidateKind?.name?.lowercase() ?: "unknown"
        val len = codePointLength(text)
        // 推导不出是 ADR §9 A3 风险的早期信号（推导规则与词库口径漂移），用 WARN
        if (skipped.reason == PhraseSkipReason.UNDECIDABLE) {
            Log.w(
                TAG,
                "phrase_learn undecidable first=${skipped.first} second=${skipped.second} " +
                    "count=$count candidate_kind=$kind len=$len",
            )
        } else {
            // source 用于区分「真中断」（标点/单词候选/面板）与上屏链路异常（VOCA-883 复盘口径）
            Log.d(
                TAG,
                "phrase_learn skipped reason=${skipped.reason.name.lowercase()} count=$count " +
                    "source=${source.name.lowercase()} candidate_kind=$kind len=$len " +
                    "first=${skipped.first} second=${skipped.second}",
            )
        }
    }

    /**
     * 成词写库：复用 [UserDictStore.record]，写 `code<TAB>text<TAB>count<TAB>mode` 4 列（count 从 1 起；
     * 历史 3 列行读入时按 `wb` 模式回退）。
     *
     * 学习开关只在「决定写库」这一刻检查——开关语义是「要不要落盘」，不是「要不要识别」，
     * 在事件入口短路会让切换瞬间的状态不自洽（ADR-0001 §1 失败分支）。
     * 写盘必须走 `Dispatchers.IO`：这是 AC-3.11「连续 10 次学习无 ANR」的实现前提。
     *
     * 判定不能只看 [settings] 这层内存快照：它是 DataStore 订阅的缓存，可能滞后，也可能
     * 因为设置文件被写坏而被默认值填成「开」（真机 vc10 现场：`preferences_pb` 变 0 字节，
     * 设置页显示关、日志却 commit）。所以写库前必须从磁盘读一次真实值再判定（VOCA-885）。
     */
    private fun learnPhrase(decision: PhraseLearningDecision) {
        val cached = settings
        val store: UserDictStore = AppContainer.userDict(this)
        serviceScope.launch(Dispatchers.IO) {
            val persisted = readPersistedLearning(this@IspeechImeService)
            val gate = phraseLearnGate(cached.learning, persisted)
            val gateText = phraseLearnGateLog(cached.learning, persisted, gate)
            if (gate == PhraseLearnGate.SKIP_DISABLED) {
                Log.d(TAG, "phrase_learn skipped reason=disabled $gateText")
                return@launch
            }
            Log.i(TAG, "phrase_learn commit code=${decision.code} text=${decision.text} $gateText")
            store.record(decision.code, decision.text, UserDictMode.WUBI)
        }
    }

    /**
     * 宿主光标移动：非本服务自因的变化一律让词组学习失效（AC-3.4 后半）。
     *
     * 本服务每次 commit / setComposingText 都会触发一次回调，所以不能「收到回调就中断」，
     * 必须用 [lastKnownCursor] 区分自因与他因；判定本身抽在纯函数
     * [shouldInterruptOnSelection] 里，可 JVM 表驱动单测。
     */
    override fun onUpdateSelection(
        oldSelStart: Int,
        oldSelEnd: Int,
        newSelStart: Int,
        newSelEnd: Int,
        candidatesStart: Int,
        candidatesEnd: Int,
    ) {
        super.onUpdateSelection(
            oldSelStart, oldSelEnd, newSelStart, newSelEnd, candidatesStart, candidatesEnd,
        )
        // 带组合区（candidatesStart >= 0）的回调必然是本服务自己 setComposingText 造成的：
        // 用户正在打下一个字的编码，不能当成「移动光标」把上一跳清掉。
        // 刚写完 InputConnection 的宽限窗内同理——那是上屏本身的光标前移，不是用户操作。
        val composing = candidatesStart >= 0
        val withinSelfWrite =
            android.os.SystemClock.uptimeMillis() - selfWriteAt <= SELF_WRITE_GRACE_MILLIS
        // 真机回调常迟于宽限窗，且组合区（`klge`）折成一个汉字后光标相比基线是后退的，
        // 只比时间/位置会把每次正常上屏都判成「用户移动光标」（VOCA-883）。再按内容认一次：
        // 无选区且光标前文本正是最近一次自写上屏的原文，就是自己的上屏，与回调时间无关。
        val cursorFollowsLastCommit = !composing && newSelStart == newSelEnd &&
            lastCommit.isNotEmpty() && runCatching {
                currentInputConnection?.getTextBeforeCursor(lastCommit.length, 0)?.toString() == lastCommit
            }.getOrDefault(false)
        if (shouldInterruptOnSelection(
                composing = composing,
                withinSelfWriteGrace = withinSelfWrite,
                newSelStart = newSelStart,
                lastKnownCursor = lastKnownCursor,
                tolerance = selectionTolerance,
                cursorFollowsLastCommit = cursorFollowsLastCommit,
            )
        ) {
            phraseTracker.onInterrupt()
            Log.d(TAG, "phrase_learn skipped reason=interrupt pos=$newSelStart prev=$lastKnownCursor")
        }
        lastKnownCursor = newSelStart
    }

    /** 记下「刚写了一笔」，供 [onUpdateSelection] 的自因判定使用。 */
    private fun markSelfWrite() {
        selfWriteAt = android.os.SystemClock.uptimeMillis()
    }

    /** 词库编码长度上限：五笔码 4 位、拼音串最多 12 位（与 [MAX_PINYIN_LENGTH] 一致）。 */
    private fun maxCodeLengthOf(mode: UserDictMode): Int =
        if (mode == UserDictMode.PINYIN) MAX_PINYIN_LENGTH else MAX_CODE_LENGTH

    // ──────────────────────────────────────────────
    //  候选与分页
    // ──────────────────────────────────────────────

    /**
     * 当前输入态对应的候选来源。
     *
     * 五笔态走复合引擎（词库 + 短语 + 快速应用，含可选拼音混输）；
     * 拼音态走拼音引擎 + 用户词库 cn（[AppContainer.pinyinLookupEngine]），
     * 拼音词表缺失时回退复合引擎。
     */
    private fun lookupSource(): LookupEngine? {
        if (mode != InputMode.PINYIN) return engine
        val lookup = runCatching { AppContainer.pinyinLookupEngine(this) }.getOrNull()
        val hasDict = lookup?.engines?.any { it is PinyinEngine && it.available } == true
        return if (hasDict) lookup else engine
    }

    /**
     * 查询候选条内容。
     *
     * 复合引擎要知道「首屏几格」才能做单字格位兜底（VOCA-651）：导入大批快捷短语后，
     * 2 码触发码会占满首屏，把同码单字（`hx`→此 / `yp`→这 / `dt`→帮）挤出可见区。
     */
    private fun lookupCandidates(source: LookupEngine, code: String, limit: Int): List<LookupCandidate> =
        if (source is CompositeEngine) {
            source.lookup(code, limit, settings.candidatePageSize)
        } else {
            source.lookup(code, limit)
        }

    /** 组合码 / 联想文本变化后重新查询候选 */
    private fun refreshCandidates() {
        // 设置页 / 同步页改动引擎相关项后，下一次候选刷新即重建引擎，无需重启输入法
        refreshEngineIfStale()
        if (buffer.isEmpty()) {
            if (associationActive && lastCommit.isNotEmpty()) {
                // 联想可能因词库/设置变化查不到：查空时要复位联想状态，
                // 否则候选条会一直挂着「联想」且空格键点了没反应
                if (!lookupRelated(lastCommit)) clearAssociation()
                renderCandidateView()
            } else if (aiReplyActive) {
                // AI 回复候选展示中：设置变化不该把它清掉（清了空格键就点不动了）
                renderCandidateView()
            } else {
                // 既没有组合码也没有联想：顺手复位联想状态，避免残留导致空格变成死键
                clearAssociation()
                candidates = emptyList()
                currentInputConnection?.setComposingText("", 0)
                renderCandidateView()
            }
            return
        }
        val limit = candidatePoolLimit
        val source = lookupSource()
        candidates = if (source != null) {
            lookupCandidates(source, buffer, limit)
        } else {
            emptyList()
        }.withoutTofu()
        recordQuery()
        associationActive = false
        codeOverride = null
        currentInputConnection?.setComposingText(markedCode(), 1)
        renderCandidateView()
    }

    /** 上屏一段文字后的联想候选 */
    private fun startAssociation(text: String) {
        val related = lookupRelated(text)
        if (!related) {
            renderCandidateView()
            return
        }
        associationActive = true
        codeOverride = "联想"
        renderCandidateView()
    }

    /** 查询联想候选；返回是否命中 */
    private fun lookupRelated(text: String): Boolean {
        if (!settings.association) return false
        val tail = text.trim().takeLast(1)
        candidates = if (tail.isEmpty()) {
            emptyList()
        } else {
            engine?.related(tail, candidatePoolLimit).orEmpty().withoutTofu()
        }
        return candidates.isNotEmpty()
    }

    /** 点击候选条第 [index] 项：上屏其 insertText */
    private fun pickCandidate(index: Int) {
        if (aiReplyActive) {
            commitAiReply(index)
            return
        }
        val candidate = candidates.getOrNull(index) ?: return
        // 快捷短语面板内选候选：上屏目标是搜索框而不是宿主输入框（R1-11 / AC-1.9）。
        // 整段插入光标处、光标前移该文本的码点数；缓冲清空但不 commitText，
        // 否则字符会同时漏进聊天框（AC-1.5「不向宿主上屏任何字符」的同一类缺陷）。
        if (panel == Panel.QUICK_PHRASE) {
            insertPanelText(candidate.insertText)
            buffer = ""
            t9Digits = ""
            t9Seq++
            candidates = emptyList()
            associationActive = false
            codeOverride = null
            runCatching { currentInputConnection?.setComposingText("", 0) }
            renderCandidateView()
            return
        }
        val wasAssociation = associationActive
        if (!wasAssociation) {
            learn(candidate)
            val source = sourceOf(candidate)
            commit(
                candidate.insertText,
                allowAssociation = false,
                source = source,
                candidateKind = candidate.kind,
            )
            return
        }
        // 联想词按已上屏的末字查出来，开头就是这个字，整词上屏会把它重复一遍：
        // 「你」+「你好」→「你你好」，「指导老师」+「师专」→「指导老师师专」。
        // 只上屏与已上屏文本不相重的部分，靠已上屏的字接续
        val beforeCursor = runCatching {
            currentInputConnection?.getTextBeforeCursor(ASSOCIATION_ANCHOR_CHARS, 0)?.toString().orEmpty()
        }.getOrDefault("")
        val text = AssociationCommit.textToCommit(lastCommit, candidate.insertText, beforeCursor)
        if (text.isEmpty()) {
            clearAssociation()
            renderCandidateView()
            return
        }
        commit(
            text,
            allowAssociation = false,
            source = CommitSource.ASSOCIATION,
            candidateKind = candidate.kind,
        )
    }

    /** 组合码带下划线，等价于 macOS 版的 marked text 样式 */
    private fun markedCode(): CharSequence {
        val spanned = SpannableString(buffer)
        spanned.setSpan(UnderlineSpan(), 0, buffer.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        return spanned
    }

    /** 同步候选条：高亮组合码 + 候选列表 */
    private fun renderCandidateView() {
        // codeOverride（「联想」「语音」「快捷短语」「AI回复」等）仍作为状态机参与上屏判断，
        // 但不再渲染到候选条左侧，避免候选区出现来源标识。
        val code = statusText ?: buffer
        // 按钮可用性与 in-flight 同一个真相源：任何一次渲染都按当前状态决定，
        // 不存在「看着能点、点了没反应」的第二条写入通道
        candidateView?.update(code, candidates, micActionLabel(), actionEnabled = !micJumpInFlight)
    }

    /**
     * 未授权提示态下「去授权 / 去设置」按钮的文案；不在提示态时返回 null（按钮隐藏）。
     *
     * 判断条件是「授权提示仍是候选条那一行文本」：其它状态（组合码、别的通知）一律不带按钮，
     * 因此不会把用户正在打的码读成授权态。
     */
    private fun micActionLabel(): String? {
        val action = MicGrantAction.resolve(
            prompt = micPromptText,
            line = statusText,
            granted = isMicPermissionGranted(),
            permanentlyDenied = micPermanentlyDenied,
        )
        return when (action) {
            MicGrantAction.NONE -> null
            MicGrantAction.REQUEST -> getString(R.string.voice_action_grant)
            MicGrantAction.OPEN_SETTINGS -> getString(R.string.voice_action_open_settings)
        }
    }

    private fun isMicPermissionGranted(): Boolean =
        checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

    /** 清掉联想候选（用户继续输入时调用） */
    private fun clearAssociation() {
        if (!associationActive) return
        associationActive = false
        codeOverride = if (codeOverride == "联想") null else codeOverride
        candidates = emptyList()
    }

    /** 上屏未完成的组合（切面板、按其他键之前调用） */
    private fun commitPending() {
        if (buffer.isNotEmpty()) commitTop()
    }

    // ──────────────────────────────────────────────
    //  面板：快捷短语 / 剪贴板
    // ──────────────────────────────────────────────

    /** openPanel 前先让词组学习失效：面板切换算中断（AC-3.4） */
    private fun openPanel(target: Panel) {
        if (panel == target) {
            closePanel()
            return
        }
        phraseTracker.onInterrupt()
        commitPending()
        clearAssociation()
        panel = target
        // 开面板即复位 `(keyword, cursor)`：AC-1.10 / R1-31 要求「收起重开光标回末尾」，
        // 而这里是「重开」的唯一入口。绕过 setPanelKeyword 的四处之一，光标必须一起清。
        panelKeyword = PanelKeywordState.EMPTY
        updatePanelVisibility()
        when (target) {
            Panel.QUICK_PHRASE -> {
                quickPhrasePanel?.setKeyword("", 0)
                quickPhrasePanel?.submit(emptyList())
                // 搜索框复用键盘左下角「中/英」键的当前输入状态，并把输入焦点落在搜索框
                quickPhrasePanel?.setInputLanguage(mode == InputMode.ENGLISH)
                quickPhrasePanel?.requestSearchFocus()
                statusText = "快捷短语 加载中…"
                renderCandidateView()
                loadQuickPhrases()
            }
            Panel.CLIPBOARD -> {
                clipboardPanel?.submit(emptyList())
                statusText = "剪贴板"
                renderCandidateView()
                refreshClipboard()
            }
            Panel.SWITCH_IME -> {
                inputMethodPanel?.submit(emptyList())
                statusText = "切换输入法"
                renderCandidateView()
                refreshInputMethods()
            }
            Panel.SETTINGS -> {
                settingsPanel?.submit(settings, asr, chineseInputMethod)
                statusText = getString(R.string.settings_panel_title)
                renderCandidateView()
            }
            Panel.AI_REPLY -> {
                // 结果由 startAiReply 灌入；这里只清空占位，避免上一轮结果闪一下再被替换
                aiReplyPanel?.submit(emptyList())
                aiReplyPanel?.setStatus(AI_STATUS_GENERATING)
            }
            Panel.NONE -> Unit
        }
    }

    private fun closePanel() {
        if (panel == Panel.NONE) return
        phraseTracker.onInterrupt()
        panel = Panel.NONE
        // 关面板同样复位光标：AC-1.10「收起重开光标回末尾」依赖「关闭即清」，
        // 不能让光标停在上次的中间位置（否则 R1-31 的「不记忆」不成立）。
        panelKeyword = PanelKeywordState.EMPTY
        quickPhrasePanel?.setKeyword("", 0)
        statusText = null
        updatePanelVisibility()
        renderCandidateView()
    }

    /** 各内容视图显示切换：快捷短语面板与软键盘同屏，其余面板独占内容区 */
    private fun updatePanelVisibility() {
        // 开 / 关 / 换面板是浮层唯一还可能留在屏上的路径，在这里收一次就够（R2-23 / AC-2.10）：
        // 快捷短语面板与键盘同屏，收不到就会浮在搜索框上；其余面板连键盘一起隐藏。
        softKeyboard?.dismissAltPopup()
        // 快捷短语面板打开时保持软键盘可见（面板在上、键盘在下），以便用软键盘在面板内搜索；
        // 剪贴板 / 切换输入法 / AI 结果面板打开时隐藏软键盘（维持原行为）。
        val showKeyboard = panel == Panel.NONE || panel == Panel.QUICK_PHRASE
        softKeyboard?.visibility = if (showKeyboard) View.VISIBLE else View.GONE
        quickPhrasePanel?.visibility = if (panel == Panel.QUICK_PHRASE) View.VISIBLE else View.GONE
        clipboardPanel?.visibility = if (panel == Panel.CLIPBOARD) View.VISIBLE else View.GONE
        inputMethodPanel?.visibility = if (panel == Panel.SWITCH_IME) View.VISIBLE else View.GONE
        settingsPanel?.visibility = if (panel == Panel.SETTINGS) View.VISIBLE else View.GONE
        aiReplyPanel?.visibility = if (panel == Panel.AI_REPLY) View.VISIBLE else View.GONE
    }

    /** 读取全部快捷规则（内置 + csBaby 远端 + 用户），IO 线程解析后交给面板渲染 */
    private fun loadQuickPhrases() {
        serviceScope.launch {
            val entries: List<QuickEntry> = withContext(Dispatchers.IO) {
                runCatching {
                    val enableQuick = SettingsStore.enableQuickPhrasesFlow(this@IspeechImeService).first()
                    val enableRemote = SettingsStore.enableRemoteRulesFlow(this@IspeechImeService).first()
                    val singleNoTrigger = SettingsStore.singleLetterNoTriggerFlow(this@IspeechImeService).first()
                    QuickLocator.loadAll(
                        this@IspeechImeService,
                        includeLocal = enableQuick,
                        includeRemote = enableRemote,
                        includeUser = true,
                        minTriggerLength = if (singleNoTrigger) 2 else 1,
                    )
                }.getOrElse { emptyList() }
            }
            if (panel != Panel.QUICK_PHRASE) return@launch
            quickPhrasePanel?.submit(entries)
            refreshPhraseUsage(entries)
            statusText = if (entries.isEmpty()) "快捷短语为空" else "快捷短语 ${entries.size} 条"
            renderCandidateView()
        }
    }

    /** 面板点选的文本直接上屏，并关闭面板回到键盘 */
    private fun insertFromPanel(text: String) {
        if (text.isEmpty()) return
        val entry = quickByContent[text]
        if (entry != null) {
            val store = AppContainer.phraseUsage(this)
            serviceScope.launch { withContext(Dispatchers.IO) { store.recordUse(entry) } }
        }
        val out = convertHan(text)
        currentInputConnection?.commitText(out, 1)
        lastCommit = out
        recordCommit(CommitType.PHRASE, out)
        closePanel()
    }

    /**
     * 面板 `(keyword, cursor)` 的**唯一写入口**（VOCA-68 §3.3 R1-15）。
     *
     * 四条写入路径（软键、硬件键盘、候选上屏、✕）与 `◀ ▶` 全部汇到这里，视图不得自行拼串；
     * 也正因如此，光标复位只需在这一个函数和三个「整串置空」处各写一次。
     * 入参 [state] 已由 [PanelKeywordState] 的纯变换夹紧过，这里只负同步视图与候选条。
     */
    private fun applyPanelState(state: PanelKeywordState) {
        panelKeyword = state
        quickPhrasePanel?.setKeyword(state.keyword, state.safeCursor)
        statusText = if (state.keyword.isEmpty()) "快捷短语" else "筛选：${state.keyword}"
        renderCandidateView()
    }

    /** 整体替换（`✕` 清空 / 硬件 Home、End / Esc 共用）。 */
    private fun setPanelKeyword(keyword: String, cursor: Int = SearchCaret.length(keyword)) {
        applyPanelState(panelKeyword.replace(keyword, cursor))
    }

    /** 在光标处插入 [text]（软键字母 / 硬件键盘 / 候选整段上屏共用，R1-11 / R1-12 / R1-13）。 */
    private fun insertPanelText(text: String) {
        if (text.isEmpty()) return
        applyPanelState(panelKeyword.insert(text))
    }

    /** 删除光标前一个码点；光标在 0 时无变化、不向宿主上屏任何字符（AC-1.2 / AC-1.5 / R1-5）。 */
    private fun backspacePanelKeyword() {
        applyPanelState(panelKeyword.backspace())
    }

    /** 删除光标后一个码点（硬件键盘 `FORWARD_DEL`，R1-43）；空词 / 末尾时无变化。 */
    private fun forwardDeletePanelKeyword() {
        applyPanelState(panelKeyword.deleteAfter())
    }

    /** 光标左 / 右移 [delta] 个码点（`◀ ▶` 与硬件方向键共用，R1-6 / R1-7 / R1-38 / R1-39）。 */
    private fun movePanelCursor(delta: Int) {
        val next = panelKeyword.moveBy(delta)
        // 到头不动时直接返回：不重渲染、不发键盘连发、不改变任何可见状态（R1-17）
        if (next == panelKeyword) return
        applyPanelState(next)
    }

    /** 面板内空格：上屏第一条匹配的短语 */
    private fun insertPanelFirstMatch() {
        val match = quickPhrasePanel?.firstMatch()
        if (match.isNullOrEmpty()) {
            statusText = "没有匹配的快捷短语"
            renderCandidateView()
            return
        }
        insertFromPanel(match)
    }

    /** 读取系统剪贴板并合并进历史（输入法窗口有焦点时系统才允许读取） */
    private fun refreshClipboard() {
        serviceScope.launch {
            val history: ClipboardHistory = AppContainer.clipboardHistory(this@IspeechImeService)
            val current = runCatching {
                val manager = getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                val clip = manager?.primaryClip
                if (clip == null || clip.itemCount == 0) {
                    null
                } else {
                    clip.getItemAt(0).coerceToText(this@IspeechImeService)?.toString()
                }
            }.getOrNull()
            val items = withContext(Dispatchers.IO) {
                if (!current.isNullOrBlank()) history.record(current)
                history.items()
            }
            if (panel != Panel.CLIPBOARD) return@launch
            clipboardPanel?.submit(items)
            statusText = if (items.isEmpty()) "剪贴板为空" else "剪贴板 ${items.size} 条"
            renderCandidateView()
        }
    }

    private fun clearClipboardHistory() {
        serviceScope.launch {
            val history = AppContainer.clipboardHistory(this@IspeechImeService)
            withContext(Dispatchers.IO) { history.clear() }
            clipboardPanel?.submit(emptyList())
            statusText = "剪贴板已清空"
            renderCandidateView()
        }
    }

    // ──────────────────────────────────────────────
    //  切换输入法
    // ──────────────────────────────────────────────

    // ──────────────────────────────────────────────
    //  简繁转换 / 输入统计 / 短语使用记录
    // ──────────────────────────────────────────────

    /** 繁体输出：按设置把上屏文本做简 → 繁转换（未装载映射时原样返回）。 */
    private fun convertHan(text: String): String =
        if (settings.traditionalOutput && text.isNotEmpty()) HanConversion.toTraditional(text) else text

    /** 直接上屏字符的统计分类：emoji 与数字符号分开记，统计页才能区分。 */
    private fun directCommitType(raw: String): CommitType {
        for (ch in raw) {
            val code = ch.code
            if (ch.isSurrogate() ||
                code in 0x1F300..0x1FAFF ||
                code in 0x2600..0x27BF ||
                code in 0x2190..0x21FF ||
                code in 0x2B00..0x2BFF
            ) {
                return CommitType.EMOJI
            }
        }
        return CommitType.PUNCTUATION
    }

    /** 记一次上屏（IO 线程，失败不影响输入） */
    private fun recordCommit(type: CommitType, text: String) {
        if (text.isEmpty()) return
        serviceScope.launch(Dispatchers.IO) {
            runCatching { stats.recordCommit(type, text) }
        }
    }

    /** 记一次候选查询（命中率的分母） */
    private fun recordQuery() {
        serviceScope.launch(Dispatchers.IO) {
            runCatching { stats.recordQuery() }
        }
    }

    /** 把规则集合与使用记录灌给面板：正文索引 + 收藏 / 最近两个筛选集 + 使用次数（联想排序） */
    private fun refreshPhraseUsage(entries: List<QuickEntry>) {
        quickByContent = entries.associateBy({ it.content }, { it })
        val store = AppContainer.phraseUsage(this)
        serviceScope.launch {
            val (starred, recent, counts) = withContext(Dispatchers.IO) {
                val known = entries.map { PhraseUsageStore.idOf(it) }.toSet()
                val starredIds = known.filter { store.isStarred(it) }.toSet()
                val recentIds = store.recentIds().filter { it in known }.toSet()
                // 使用次数只保留 > 0 的条目，面板按它给搜索联想加权
                val usageCounts = known.associateWith { store.countOf(it) }.filterValues { it > 0 }
                Triple(starredIds, recentIds, usageCounts)
            }
            quickPhrasePanel?.submitUsage(starred, recent, counts)
        }
    }

    /** 面板星标点击：切换收藏并刷新面板状态 */
    private fun togglePhraseStar(entry: QuickEntry) {
        val store = AppContainer.phraseUsage(this)
        serviceScope.launch {
            withContext(Dispatchers.IO) { store.toggleStar(entry) }
            statusText = if (store.isStarred(PhraseUsageStore.idOf(entry))) "已收藏" else "已取消收藏"
            renderCandidateView()
            refreshPhraseUsage(quickByContent.values.toList())
        }
    }

    /** 系统里已启用的输入法（当前项排最前，其余按名称排序） */
    private fun enabledInputMethods(): List<InputMethodPanel.InputMethodItem> {
        val manager = getSystemService(Context.INPUT_METHOD_SERVICE) as? InputMethodManager
            ?: return emptyList()
        val current = runCatching {
            Settings.Secure.getString(contentResolver, Settings.Secure.DEFAULT_INPUT_METHOD)
        }.getOrNull()
        val items = ArrayList<InputMethodPanel.InputMethodItem>()
        for (info in manager.enabledInputMethodList) {
            val id = info.id ?: continue
            val label = runCatching { info.loadLabel(packageManager).toString() }.getOrNull()
                ?: info.packageName
            items.add(InputMethodPanel.InputMethodItem(id, label, id == current))
        }
        items.sortWith(
            compareByDescending<InputMethodPanel.InputMethodItem> { it.current }.thenBy { it.label }
        )
        return items
    }

    /** 刷新切换面板：输入法列表是本地数据，主线程查询即可，不走 IO */
    private fun refreshInputMethods() {
        val items = runCatching { enabledInputMethods() }.getOrElse { emptyList() }
        inputMethodPanel?.submit(items)
        statusText = when {
            items.isEmpty() -> "读不到输入法列表"
            items.size == 1 -> "没有其他输入法"
            else -> "输入法 ${items.size} 个"
        }
        renderCandidateView()
    }

    /**
     * 切换到指定输入法。
     *
     * [InputMethodManager.setInputMethod] 只允许当前输入法用自己窗口的 token 调用，
     * 个别 ROM 会拦截；失败就退回系统自带的输入法选择器，保证用户总能切走。
     */
    private fun switchToInputMethod(id: String) {
        val manager = getSystemService(Context.INPUT_METHOD_SERVICE) as? InputMethodManager
        if (manager == null) {
            statusText = "无法切换输入法"
            renderCandidateView()
            return
        }
        val token = window?.window?.attributes?.token
        val switched = token != null && runCatching { manager.setInputMethod(token, id) }
            .onFailure { Log.w(TAG, "setInputMethod 失败: ${it.message}") }
            .isSuccess
        if (switched) closePanel() else showSystemImePicker()
    }

    /** 系统输入法选择器（切换失败时的兜底） */
    private fun showSystemImePicker() {
        val manager = getSystemService(Context.INPUT_METHOD_SERVICE) as? InputMethodManager
        val shown = manager != null && runCatching { manager.showInputMethodPicker() }
            .onFailure { Log.w(TAG, "showInputMethodPicker 失败: ${it.message}") }
            .isSuccess
        if (shown) {
            closePanel()
        } else {
            statusText = "系统不允许切换输入法"
            renderCandidateView()
        }
    }

    // ──────────────────────────────────────────────
    //  语音输入（系统 SpeechRecognizer）
    // ──────────────────────────────────────────────

    /**
     * 点击语音键：未授权则在候选条提示（不跳页）→ 识别中则取消 → 否则开始识别。
     *
     * 识别文本**说完即上屏**（最终结果直接提交到输入框）：语音是一次到位的整句，
     * 不像五笔 / 拼音还要从候选里挑，若只放进候选条等用户再按空格，就会显得「说完不出字」。
     * 中间结果（partial）仍先作为候选实时展示。
     */
    private fun toggleVoiceInput() {
        // 内置离线识别（FunASR / Vosk）与系统识别是完全不同的链路，分开处理
        if (asr.engine == AsrEngine.FUNASR) {
            toggleFunAsrVoice()
            return
        }
        if (asr.engine == AsrEngine.VOSK) {
            toggleVoskVoice()
            return
        }
        val controller = voiceController
        if (controller == null || !controller.isAvailable) {
            statusText = getString(R.string.voice_unavailable)
            renderCandidateView()
            return
        }
        // 有的 ROM 只预置了桩识别服务（华为 ALN-AL00 的 FakeRecognitionService）：
        // isRecognitionAvailable() 为 true 却永远不出结果。这里提前拦截并给出可操作指引，
        // 免得用户反复点麦克风、以为是自己的操作问题。
        if (!controller.hasUsableService()) {
            statusText = getString(R.string.voice_service_unavailable)
            codeOverride = null
            candidates = emptyList()
            renderCandidateView()
            return
        }
        if (!isMicPermissionGranted()) {
            showMicPermissionPrompt()
            return
        }
        if (controller.isListening) {
            controller.stop()
            cancelVoice()
            statusText = getString(R.string.voice_cancel)
            renderCandidateView()
            return
        }
        if (panel != Panel.NONE) closePanel()
        commitPending()
        clearAssociation()
        dismissAiState()
        voiceActive = true
        statusText = getString(R.string.voice_listening)
        codeOverride = "语音"
        candidates = emptyList()
        renderCandidateView()
        controller.start(
            asr = asr,
            // 宿主应用包名：输入法自身不是宿主，部分 ROM 的识别服务据此归属录音会话与结果，
            // 缺失时会立刻回 ERROR_CLIENT（表现为「点语音键没反应」）
            callingPackage = currentInputEditorInfo?.packageName,
            onPartial = { text -> showVoiceCandidate(text) },
            onFinal = { text ->
                // 最终结果直接上屏（见 [commitVoiceText]），不再等用户按空格
                statusText = null
                commitVoiceText(text)
            },
            onError = { message ->
                voiceActive = false
                if (codeOverride == "语音") codeOverride = null
                statusText = message
                candidates = emptyList()
                renderCandidateView()
            },
        )
    }

    /** 把语音识别文本填入候选（点选 / 空格上屏）。 */
    private fun showVoiceCandidate(text: String) {
        if (text.isBlank()) return
        candidates = listOf(
            LookupCandidate(
                code = "voice",
                display = preview(text),
                insertText = text,
                weight = 0,
                kind = LookupKind.QUICKAPPLY,
            ),
        )
        renderCandidateView()
    }

    /** 上屏语音候选（空格 / 语音态直上屏后复位）。 */
    private fun commitVoice() {
        val candidate = candidates.firstOrNull()
        voiceActive = false
        if (candidate == null) {
            renderCandidateView()
            return
        }
        commit(candidate.insertText)
    }

    /**
     * 语音最终结果直接上屏。
     *
     * 中间结果走 [showVoiceCandidate] 当候选实时展示，最终结果则直接提交进输入框
     * （无需再按空格），这是与「候选待选」路径并存的收尾方式。
     */
    private fun commitVoiceText(text: String) {
        voiceActive = false
        if (codeOverride == "语音") codeOverride = null
        candidates = emptyList()
        if (text.isBlank()) {
            renderCandidateView()
            return
        }
        commitDirect(text, CommitType.VOICE)
    }

    // ── 内置离线识别（FunASR / Vosk 端侧引擎）──

    /**
     * FunASR 离线识别开关：模型未就绪先下载；收音中再点一次即「结束并上屏」。
     *
     * FunASR 不做端点检测（没有「说完自动结束」），所以交互是「点一次开始、再点一次结束」，
     * 与 [FunAsrSpeechEngine] 的 [FunAsrSpeechEngine.finish] 语义一致。下载与就绪判定复用
     * [FunAsrModelStore]（本 issue 只恢复接线，不改其下载 / 校验逻辑）。
     */
    private fun toggleFunAsrVoice() {
        val engine = funasrVoice ?: return
        if (!engine.isReady) {
            startFunAsrModelDownload()
            return
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            statusText = getString(R.string.voice_need_permission)
            renderCandidateView()
            requestMicPermission()
            return
        }
        if (engine.isListening) {
            engine.finish()
            return
        }
        if (panel != Panel.NONE) closePanel()
        commitPending()
        clearAssociation()
        dismissAiState()
        voiceActive = true
        statusText = getString(R.string.voice_listening)
        codeOverride = "语音"
        candidates = emptyList()
        renderCandidateView()
        engine.start(
            onPartial = { text -> showVoiceCandidate(text) },
            onFinal = { text ->
                statusText = null
                commitVoiceText(text)
            },
            onError = { message ->
                voiceActive = false
                if (codeOverride == "语音") codeOverride = null
                statusText = message
                candidates = emptyList()
                renderCandidateView()
            },
        )
    }

    /**
     * Vosk 离线识别开关：模型未就绪先下载；收音中再点一次即「结束并上屏」。
     *
     * Vosk 不做端点检测（没有「说完自动结束」），所以交互是「点一次开始、再点一次结束」，
     * 与 [VoskSpeechEngine] 的 [VoskSpeechEngine.finish] 语义一致。
     */
    private fun toggleVoskVoice() {
        val engine = voskVoice ?: return
        if (!engine.isReady) {
            startVoskModelDownload()
            return
        }
        if (!isMicPermissionGranted()) {
            showMicPermissionPrompt()
            return
        }
        if (engine.isListening) {
            engine.finish()
            return
        }
        if (panel != Panel.NONE) closePanel()
        commitPending()
        clearAssociation()
        dismissAiState()
        voiceActive = true
        statusText = getString(R.string.voice_listening)
        codeOverride = "语音"
        candidates = emptyList()
        renderCandidateView()
        engine.start(
            onPartial = { text -> showVoiceCandidate(text) },
            onFinal = { text ->
                statusText = null
                commitVoiceText(text)
            },
            onError = { message ->
                voiceActive = false
                if (codeOverride == "语音") codeOverride = null
                statusText = message
                candidates = emptyList()
                renderCandidateView()
            },
        )
    }

    /** 首次使用 FunASR 离线识别时下载模型（约 74MB）：进度显示在候选条，完成后提示再点一次麦克风。 */
    private fun startFunAsrModelDownload() {
        if (offlineModelDownloading) return
        offlineModelDownloading = true
        statusText = getString(R.string.voice_model_downloading, 0)
        renderCandidateView()
        serviceScope.launch {
            val ok = FunAsrModelStore.ensureModel(this@IspeechImeService) { percent ->
                statusText = getString(R.string.voice_model_downloading, percent)
                renderCandidateView()
            }
            offlineModelDownloading = false
            statusText = getString(if (ok) R.string.voice_model_ready else R.string.voice_model_failed)
            renderCandidateView()
        }
    }

    /** 首次使用 Vosk 离线识别时下载模型（约 42MB）：进度显示在候选条，完成后提示再点一次麦克风。 */
    private fun startVoskModelDownload() {
        if (offlineModelDownloading) return
        offlineModelDownloading = true
        statusText = getString(R.string.voice_model_downloading, 0)
        renderCandidateView()
        serviceScope.launch {
            val ok = VoskModelStore.ensureModel(this@IspeechImeService) { percent ->
                statusText = getString(R.string.voice_model_downloading, percent)
                renderCandidateView()
            }
            offlineModelDownloading = false
            statusText = getString(if (ok) R.string.voice_model_ready else R.string.voice_model_failed)
            renderCandidateView()
        }
    }

    /** 取消语音识别并复位语音状态（不负责渲染）。 */
    private fun cancelVoice() {
        if (voiceController?.isListening == true) voiceController?.stop()
        funasrVoice?.cancel()
        voskVoice?.cancel()
        voiceActive = false
        if (codeOverride == "语音") codeOverride = null
        candidates = emptyList()
        statusText = null
    }

    /**
     * 未授权提示态（VOCA-166 AC-1 / AC-5）：只写候选条文本与「去授权」按钮，**不改前台 Activity**。
     *
     * 旧实现在这里直接拉设置页，用户刚碰到语音键（还没说话）键盘就被顶掉、宿主退后台，
     * 正在打的字回不去。跳转改由按钮点击发起（[openMicAuthorization]）；提示之前先按其它
     * 语音入口的既有语义上屏未完成的组合，免得提示盖住已经打出来的字。
     */
    private fun showMicPermissionPrompt() {
        commitPending()
        codeOverride = null
        candidates = emptyList()
        val prompt = getString(R.string.voice_need_permission)
        micPromptText = prompt
        statusText = prompt
        renderCandidateView()
    }

    /**
     * 兼容旧调用点：FunASR 接线（VOCA-190 / PR #6）的未授权分支仍按 main 旧名调用
     * `requestMicPermission()`。语义已并入提示流——只出候选条提示，跳转仍仅由
     * [openMicAuthorization] 的用户点击发起；不得在这里恢复自动跳页。
     */
    private fun requestMicPermission() {
        showMicPermissionPrompt()
    }

    /**
     * 用户点「去授权 / 去设置」才发起的唯一一次跳转（AC-6：从按语音键起 ≤2 步可达授权界面）。
     *
     * - 非永久拒绝：走设置页代申请桥（extra 键见 [REQUEST_MIC_EXTRA]），由设置页弹系统授权框；
     * - 永久拒绝（USER_FIXED）：系统不再弹框，直达「系统设置 → 应用 → 智语 iSpeech → 权限」。
     *
     * 权限实时判定优先：已经授予就只撤提示，不跳页（ADR-001 决策 2「flag 是提示、不是门禁」）。
     */
    private fun openMicAuthorization() {
        if (isMicPermissionGranted()) {
            clearMicPrompt()
            renderCandidateView()
            return
        }
        if (micJumpInFlight) return
        micJumpInFlight = true
        // 按钮立刻转灰：可见状态与 micJumpInFlight 同源，不给 UI 开第二条写入通道
        renderCandidateView()
        // 首个成功即止：一次点击最多把前台切走一次
        val jumped = MicGrantAction.jumpPlan(micPermanentlyDenied).firstOrNull { launchMicIntent(it) }
        if (jumped == null) showMicJumpFailure()
    }

    /** 撤掉授权提示；那一行文本只在仍是提示时清，不覆盖用户之后打出的组合码。 */
    private fun clearMicPrompt() {
        val prompt = micPromptText ?: return
        micPromptText = null
        if (statusText == prompt) statusText = null
    }

    /**
     * 发起一次跳转尝试，返回是否已交给系统。
     *
     * 跳转目标是跨进程系统组件，ROM（EMUI「后台弹出界面」拦截等）可抛 SecurityException /
     * IllegalArgumentException，而这里跑在**输入法进程**的点击回调里：未捕获就是 IME 崩溃、
     * 键盘整个消失——正是本 issue 要修的 P1 症状本身。因此按 ADR-001 决策 3 兜到 Throwable：
     * 记一条带异常类型的日志（保留栈）后交给 [showMicJumpFailure]，绝不外抛。
     * 只包跳转，识别链路有它自己的错误边界，不在这里动。
     */
    private fun launchMicIntent(target: MicJumpTarget): Boolean = try {
        startActivity(
            when (target) {
                MicJumpTarget.APP_DETAILS -> Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).apply {
                    data = Uri.fromParts("package", packageName, null)
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }

                MicJumpTarget.SETTINGS_BRIDGE -> Intent().apply {
                    setClassName(this@IspeechImeService, SETTINGS_ACTIVITY)
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    putExtra(REQUEST_MIC_EXTRA, true)
                }
            },
        )
        true
    } catch (t: Throwable) {
        Log.w(TAG, "mic_auth_jump_failed target=$target type=${t.javaClass.name} msg=${t.message}", t)
        false
    }

    /**
     * 跳转全部失败的兜底（X1）。旧实现只 `Log.w` 一行，用户面对的是一次彻底静默的点击。
     *
     * 提示换成失败文案、按钮保留可重试（下一次点击同样最多跳一次）；不自动重试、不循环弹。
     */
    private fun showMicJumpFailure() {
        micJumpInFlight = false
        val message = getString(R.string.voice_permission_open_failed)
        micPromptText = message
        statusText = message
        renderCandidateView()
    }

    // ──────────────────────────────────────────────
    //  AI 回复（对接 csBaby 后端已配置的 LLM）
    // ──────────────────────────────────────────────

    /** 点击 AI 键：以输入框当前文本为消息，调用后端生成回复候选。 */
    private fun startAiReply() {
        if (aiBusy) return
        // 参考结果同时进列表面板（一行一条，点行即上屏）与候选条（空格 / 回车仍可上屏首位）：
        // 候选条是既有入口，保留；面板是「一步填入」的主路径（VOCA-65 条目 5a）。
        if (panel != Panel.AI_REPLY) openPanel(Panel.AI_REPLY)
        aiReplyPanel?.submit(emptyList())
        aiReplyPanel?.setStatus(AI_STATUS_GENERATING)
        // 空结果 / 失败一律只清列表、不覆盖标题：面板标题留在「无结果」这一档（AC-5a.4），
        // 具体原因（未登录 / AI失败）继续走 statusText 显示在候选条上，两边各说各的。
        commitPending()
        clearAssociation()
        val message = currentInputConnection
            ?.getTextBeforeCursor(AI_MAX_MESSAGE_CHARS, 0)
            ?.toString()
            .orEmpty()
        if (message.isBlank()) {
            statusText = "请先输入要回复的内容"
            aiReplyPanel?.submit(emptyList())
            Log.i(TAG, "ai_skip reason=blank_input panelOpen=${panel == Panel.AI_REPLY}")
            candidates = emptyList()
            aiReplyActive = false
            renderCandidateView()
            return
        }
        aiBusy = true
        aiReplyActive = false
        candidates = emptyList()
        statusText = "AI 生成中…"
        renderCandidateView()
        val seq = ++aiRequestSeq
        serviceScope.launch {
            try {
                // 1. 先找快捷短语：命中就直接当建议回复展示，不再调后端
                val phrases = matchQuickPhrases(message)
                if (seq != aiRequestSeq) return@launch
                if (phrases.isNotEmpty()) {
                    aiSourceText = message
                    aiSourceLen = message.length
                    aiReplyActive = true
                    // 快捷短语命中：不是模型产出，不计入采纳率与学习语料
                    aiReplyFromModel = false
                    statusText = null
                    codeOverride = "快捷短语"
                    candidates = phrases
                    // 面板与候选条同源：面板一行一条供「点行即上屏」，候选条保留空格 / 回车上屏
                    submitAiResults(phrases.map { it.insertText }, "quick_phrase")
                    renderCandidateView()
                    return@launch
                }
                // 2. 没命中：按设置调用大模型生成建议回复
                val aiSettings = SettingsStore.aiSettingsFlow(this@IspeechImeService).first()
                if (!aiSettings.isReady()) {
                    if (seq == aiRequestSeq) {
                        statusText = if (aiSettings.provider.isDirect) {
                            "请先在设置页配置大模型"
                        } else {
                            "未登录：请先在设置页登录 csBaby"
                        }
                        aiReplyPanel?.submit(emptyList())
                        candidates = emptyList()
                        renderCandidateView()
                    }
                    return@launch
                }
                // 2.5 学习复用：这次输入与某条已采纳的回复高度相似时，直接用那条。
                // 命中率高（是用户自己写过的），零延迟零成本；相似度不够还是走模型。
                if (aiSettings.learning) {
                    val reusable = withContext(Dispatchers.IO) { aiLearning.findReusable(message) }
                    if (seq != aiRequestSeq) return@launch
                    if (reusable != null) {
                        withContext(Dispatchers.IO) { aiLearning.recordGenerated() }
                        aiSourceText = message
                        aiSourceLen = message.length
                        aiReplyActive = true
                        // 复用历史回复同样计入采纳统计（用来强化高频回复）
                        aiReplyFromModel = true
                        statusText = null
                        codeOverride = "常用回复"
                        candidates = listOf(
                            LookupCandidate(
                                code = "learned",
                                display = preview(reusable.reply),
                                insertText = reusable.reply,
                                weight = 0,
                                kind = LookupKind.QUICKAPPLY,
                            ),
                        )
                        submitAiResults(listOf(reusable.reply), "learned")
                        renderCandidateView()
                        return@launch
                    }
                }
                val reply = if (aiSettings.provider.isDirect) {
                    // 学习用户输入：把过去采纳过的回复作为 few-shot 例子带进提示词
                    val examples = if (aiSettings.learning) {
                        withContext(Dispatchers.IO) {
                            aiLearning.examples(DirectLlmClient.MAX_FEW_SHOT, message)
                        }
                    } else {
                        emptyList()
                    }
                    DirectLlmClient(this@IspeechImeService).generate(aiSettings, message, examples)
                } else {
                    val auth = CsBabyAuthStore.load(this@IspeechImeService)
                    if (auth == null) {
                        if (seq == aiRequestSeq) {
                            statusText = "未登录：请先在设置页登录 csBaby"
                            aiReplyPanel?.submit(emptyList())
                            candidates = emptyList()
                            renderCandidateView()
                        }
                        return@launch
                    }
                    AppContainer.csBabyClient(this@IspeechImeService)
                        .generateReply(auth, message)
                        .reply
                }
                if (seq != aiRequestSeq) return@launch
                withContext(Dispatchers.IO) { aiLearning.recordGenerated() }
                aiSourceText = message
                aiSourceLen = message.length
                aiReplyActive = true
                aiReplyFromModel = true
                statusText = null
                codeOverride = "AI回复"
                candidates = listOf(
                    LookupCandidate(
                        code = "ai",
                        display = preview(reply),
                        insertText = reply,
                        weight = 0,
                        kind = LookupKind.QUICKAPPLY,
                    ),
                )
                // 面板与候选条同一份结果：点行 = 一步上屏，候选条仍可空格 / 回车
                submitAiResults(listOf(reply), "model")
                renderCandidateView()
            } catch (e: Exception) {
                if (seq == aiRequestSeq) {
                    statusText = "AI失败：" + shortText(e.message ?: "未知错误", 60)
                    aiReplyPanel?.submit(emptyList())
                    candidates = emptyList()
                    renderCandidateView()
                }
            } finally {
                aiBusy = false
            }
        }
    }

    /**
     * 在快捷短语里找与 [message] 相关的条目（内置 + 远端 + 用户）。
     *
     * 双向包含：短语正文出现在用户输入里（输入提到「发票」→ 发票类短语），
     * 或用户输入是短语正文的一段（话没说完也先给出整句）。
     * 单字正文（如「好」）几乎能命中任何句子，会造成噪声，直接排除。
     *
     * 读规则文件是 IO 活，必须离开主线程：本方法自带 [Dispatchers.IO]。
     */
    private suspend fun matchQuickPhrases(message: String): List<LookupCandidate> =
        withContext(Dispatchers.IO) {
            val needle = message.trim().lowercase()
            if (needle.isEmpty()) return@withContext emptyList()
            val entries = runCatching {
                val enableQuick = SettingsStore.enableQuickPhrasesFlow(this@IspeechImeService).first()
                val enableRemote = SettingsStore.enableRemoteRulesFlow(this@IspeechImeService).first()
                val singleNoTrigger = SettingsStore.singleLetterNoTriggerFlow(this@IspeechImeService).first()
                QuickLocator.loadAll(
                    this@IspeechImeService,
                    includeLocal = enableQuick,
                    includeRemote = enableRemote,
                    includeUser = true,
                    minTriggerLength = if (singleNoTrigger) 2 else 1,
                )
            }.getOrElse { emptyList() }
            if (entries.isEmpty()) return@withContext emptyList()
            entries.asSequence()
                .filter { it.content.length >= 2 }
                .filter { entry ->
                    val content = entry.content.lowercase()
                    val label = entry.label.lowercase()
                    content.contains(needle) || needle.contains(content) ||
                        label.contains(needle) || needle.contains(label)
                }
                .sortedByDescending { it.weight }
                .distinctBy { it.content }
                .take(QUICK_REPLY_LIMIT)
                .map { entry ->
                    LookupCandidate(
                        code = entry.trigger,
                        display = preview(entry.content),
                        insertText = entry.content,
                        weight = entry.weight,
                        kind = LookupKind.QUICKAPPLY,
                    )
                }
                .toList()
        }

    /**
     * 上屏 AI 回复（或第 [index] 条快捷短语候选）；若输入框仍是生成前原文，先删除原文（替换语义）。
     *
     * 全部入口共用这一条路径：面板点行（一步填入，VOCA-65 AC-5a.1）、详情页「上屏」、
     * 候选条点击 / 空格 / 回车。生成前原文的替换校验走 [AiSourceGuard]（AC-5a.3）：
     * 用户改过输入框就只插入、不删除，绝不会因为点了 AI 结果而抹掉刚写的字。
     */
    private fun commitAiReply(index: Int = 0) {
        val candidate = candidates.getOrNull(index) ?: return
        // AI 回复是整段文本上屏，且不经过 [commit]：显式中断，避免它与上一跳单字凑成词
        phraseTracker.onInterrupt()
        markSelfWrite()
        val ic = currentInputConnection
        if (ic != null && AiSourceGuard.shouldReplace(
                ic.getTextBeforeCursor(aiSourceLen, 0)?.toString(),
                aiSourceText,
                aiSourceLen,
            )
        ) {
            ic.deleteSurroundingText(aiSourceLen, 0)
        }
        ic?.commitText(candidate.insertText, 1)
        lastCommit = candidate.insertText
        // 用户采纳了模型建议：本地记一条「输入 → 采纳的回复」，下次作为 few-shot
        if (aiReplyFromModel) {
            val source = aiSourceText
            val reply = candidate.insertText
            serviceScope.launch(Dispatchers.IO) {
                runCatching { aiLearning.recordAccepted(source, reply) }
            }
        }
        // AC-5a.5 的可观测点：采纳与生成走同一对计数，一步填入与详情页「上屏」等价
        Log.i(TAG, "ai_adopt index=$index fromModel=$aiReplyFromModel len=${candidate.insertText.length}")
        dismissAiState()
        buffer = ""
        candidates = emptyList()
        // 上屏后收起参考结果面板，回到键盘（AC-5a.1「面板关闭」）
        if (panel == Panel.AI_REPLY) closePanel()
        renderCandidateView()
    }

    /**
     * 把参考结果灌进面板，并留一条结构化日志。
     *
     * 面板与候选条是同一份结果的两种呈现，必须同一时刻一起变；日志用来在真机上确认
     * 「点位到的是哪条路径」（快捷短语 / 学习复用 / 模型），不打印正文——只记条数与来源。
     */
    private fun submitAiResults(list: List<String>, source: String) {
        aiReplyPanel?.submit(list)
        Log.i(TAG, "ai_results source=$source count=${list.size} panelOpen=${panel == Panel.AI_REPLY}")
    }

    /** 清空 AI 提示 / 候选；有请求进行中时使旧结果失效。 */
    private fun dismissAiState() {
        if (aiBusy) {
            aiRequestSeq++
        }
        statusText = null
        if (codeOverride == "AI回复" || codeOverride == "快捷短语" || codeOverride == "常用回复") {
            codeOverride = null
        }
        if (aiReplyActive) {
            candidates = emptyList()
        }
        aiReplyActive = false
        aiReplyFromModel = false
        aiSourceText = ""
        aiSourceLen = 0
        // 面板里的结果与 aiSourceText / candidates 同生命周期：状态一清，旧结果不能再点
        aiReplyPanel?.submit(emptyList())
    }

    // ──────────────────────────────────────────────
    //  内部方法
    // ──────────────────────────────────────────────

    /** 发送按键给宿主应用（Tab / 方向键） */
    private fun sendKey(keyCode: Int) {
        val ic = currentInputConnection ?: return
        ic.sendKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, keyCode))
        ic.sendKeyEvent(KeyEvent(KeyEvent.ACTION_UP, keyCode))
    }

    /** 触发编辑区上下文菜单动作（全选 / 复制 / 粘贴） */
    private fun contextAction(actionId: Int) {
        runCatching { currentInputConnection?.performContextMenuAction(actionId) }
    }

    /**
     * 设置页改过拼音混输 / 模糊音 / 词库后会 [AppContainer.invalidateEngine]，
     * 这里比对代次重取引擎——运行中的输入法服务不会自动看到新设置，
     * 不重取就会出现「改了开关但键盘还是老行为」。
     */
    private fun refreshEngineIfStale() {
        val generation = AppContainer.engineGeneration()
        if (generation == engineGeneration) return
        engineGeneration = generation
        serviceScope.launch {
            val latest = withContext(Dispatchers.Default) { AppContainer.compositeEngine(this@IspeechImeService) }
            // 期间又改了一次设置：以最新代次为准，本次结果丢弃
            if (generation != AppContainer.engineGeneration()) return@launch
            engine = latest
            if (buffer.isNotEmpty()) refreshCandidates()
        }
    }

    // ──────────────────────────────────────────────
    //  字形过滤（豆腐块候选）
    // ──────────────────────────────────────────────

    /** 判断字体能否渲染候选文本（hasGlyph 要求 API 23，minSdk 26 安全） */
    private val glyphPaint by lazy { Paint() }

    /** hasGlyph 每次都要查字体，缓存结果；超过上限整体清空，避免长会话无界增长 */
    private val glyphCache = HashMap<String, Boolean>()

    private fun renderable(text: String): Boolean {
        if (text.isEmpty()) return true
        val cached = glyphCache[text]
        if (cached != null) return cached
        if (glyphCache.size > GLYPH_CACHE_LIMIT) glyphCache.clear()
        // 逐码点查：hasGlyph(String) 对多字符串的语义是「整串压成一个字形」，
        // 直接传「仰泳」这类词会误判成不可渲染（实测会被吃掉），必须拆开查。
        val ok = runCatching {
            var index = 0
            var renderable = true
            while (index < text.length) {
                val codePoint = text.codePointAt(index)
                if (!glyphPaint.hasGlyph(String(Character.toChars(codePoint)))) {
                    renderable = false
                    break
                }
                index += Character.charCount(codePoint)
            }
            renderable
        }.getOrDefault(true)
        glyphCache[text] = ok
        return ok
    }

    /**
     * 剔除本机字体渲染不了的候选。
     *
     * 真实词库里有非 BMP 生僻字（如 `wqiy` 的 `𠉎`），字体缺字形时候选条会显示豆腐块，
     * 用户点它只会得到乱码，所以展示前直接过滤掉。
     */
    private fun List<LookupCandidate>.withoutTofu(): List<LookupCandidate> =
        if (isEmpty()) this else filter { renderable(it.insertText) }

    private fun resetState() {
        // 换输入框 / 换输入态：上一跳作废，且光标基线要重新观测
        phraseTracker.reset()
        lastKnownCursor = -1
        selfWriteAt = 0
        buffer = ""
        t9Digits = ""
        t9Seq++
        candidates = emptyList()
        associationActive = false
        lastCommit = ""
        // 旋转 / 宿主切换 / 换输入框都走到这里：AC-1.10 / R1-33 / R1-34 要求光标回末尾，
        // 因此 `(keyword, cursor)` 必须一起复位，不能只清文本留下旧的中间位置。
        panelKeyword = PanelKeywordState.EMPTY
        panel = Panel.NONE
        softKeyboard?.resetShift()
        dismissAiState()
        if (voiceController?.isListening == true) voiceController?.stop()
        if (funasrVoice?.isListening == true) funasrVoice?.cancel()
        if (voskVoice?.isListening == true) voskVoice?.cancel()
        voiceActive = false
        if (codeOverride == "语音") codeOverride = null
        punctor.reset()
        updatePanelVisibility()
        renderCandidateView()
    }

    /** 状态文本超长截断，避免候选条被撑爆 */
    private fun shortText(text: String, max: Int): String =
        if (text.length <= max) text else text.take(max - 1) + "…"

    /** AI 回复预览：换行转空格并截断 */
    private fun preview(reply: String): String =
        shortText(reply.replace("\n", " ").trim(), 40)

    /** 齿轮 / 候选条设置入口：先在输入法内打开配置面板（搜狗风格，不必离开键盘） */
    private fun openSettings() {
        openPanel(Panel.SETTINGS)
    }

    /** 配置面板「更多设置」：跳转完整设置页（输入法没有自己的任务栈，需要 NEW_TASK 标志） */
    private fun launchSettingsActivity() {
        val intent = Intent().apply {
            setClassName(this@IspeechImeService, SETTINGS_ACTIVITY)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        try {
            startActivity(intent)
        } catch (e: ActivityNotFoundException) {
            Log.w(TAG, "未找到设置页 $SETTINGS_ACTIVITY", e)
        }
    }

    /** 配置面板布尔开关落盘；影响引擎的开关（拼音混输 / 模糊音）顺带重建引擎。 */
    private fun applySettingsToggle(key: String, value: Boolean) {
        serviceScope.launch {
            when (key) {
                "chinesePunctuation" -> SettingsStore.setChinesePunctuation(this@IspeechImeService, value)
                "fullWidth" -> SettingsStore.setFullWidth(this@IspeechImeService, value)
                "association" -> SettingsStore.setAssociation(this@IspeechImeService, value)
                "learning" -> SettingsStore.setLearning(this@IspeechImeService, value)
                "pinyinMixed" -> SettingsStore.setPinyinMixed(this@IspeechImeService, value)
                "fuzzyPinyin" -> SettingsStore.setFuzzyPinyin(this@IspeechImeService, value)
                "traditionalOutput" -> SettingsStore.setTraditionalOutput(this@IspeechImeService, value)
                "vibrate" -> SettingsStore.setVibrate(this@IspeechImeService, value)
            }
            if (key == "pinyinMixed" || key == "fuzzyPinyin") {
                AppContainer.invalidateEngine()
            }
        }
    }

    /** 配置面板语音识别设置落盘（引擎 / 语言）。 */
    private fun applyAsrChange(next: AsrSettings) {
        serviceScope.launch { SettingsStore.setAsrSettings(this@IspeechImeService, next) }
    }

    /** 配置面板切换中文输入法落盘；输入态由 chineseInputMethodFlow 统一驱动。 */
    private fun applyChineseInputMethodChange(next: ChineseInputMethod) {
        serviceScope.launch { SettingsStore.setChineseInputMethod(this@IspeechImeService, next) }
    }
}
