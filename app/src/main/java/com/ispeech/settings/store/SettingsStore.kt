package com.ispeech.settings.store

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.MutablePreferences
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.runBlocking

/** 主题模式：浅色 / 深色 / 跟随系统。 */
enum class ThemeMode {
    SYSTEM,
    LIGHT,
    DARK,
}

/** 应用级 DataStore：存放设置界面的偏好项（与 csbaby_auth 分开）。 */
private val Context.ispeechSettingsDataStore: DataStore<Preferences> by preferencesDataStore(name = "ispeech_settings")

/**
 * 设置项统一读写入口（DataStore Preferences）。
 *
 * - 词典页三个规则开关：启用快捷短语 / 启用远程规则 / 单字母不触发快捷规则；
 * - 主题模式（浅色 / 深色 / 跟随系统）；
 * - 键盘与输入：高度、每页候选数、震动、标点、全角、联想、词频学习；
 * - 语音识别（ASR）：引擎、服务组件、模型名、语言、部分结果、离线优先。
 * - 麦克风授权：是否被永久拒绝（供输入法决定「去授权 / 去设置」）。
 */
object SettingsStore {

    private val KEY_ENABLE_QUICK_PHRASES = booleanPreferencesKey("enable_quick_phrases")
    private val KEY_ENABLE_REMOTE_RULES = booleanPreferencesKey("enable_remote_rules")
    private val KEY_SINGLE_LETTER_NO_TRIGGER = booleanPreferencesKey("single_letter_no_trigger")
    private val KEY_THEME_MODE = stringPreferencesKey("theme_mode")

    // —— 键盘与输入 ——
    private val KEY_KEY_HEIGHT_DP = intPreferencesKey("key_height_dp")
    private val KEY_CANDIDATE_PAGE_SIZE = intPreferencesKey("candidate_page_size")
    private val KEY_VIBRATE = booleanPreferencesKey("keyboard_vibrate")
    private val KEY_CHINESE_PUNCTUATION = booleanPreferencesKey("chinese_punctuation")
    private val KEY_FULL_WIDTH = booleanPreferencesKey("full_width")
    private val KEY_ASSOCIATION = booleanPreferencesKey("association")
    private val KEY_LEARNING = booleanPreferencesKey("learning")
    private val KEY_PINYIN_MIXED = booleanPreferencesKey("pinyin_mixed")
    private val KEY_FUZZY_PINYIN = booleanPreferencesKey("fuzzy_pinyin")
    private val KEY_TRADITIONAL_OUTPUT = booleanPreferencesKey("traditional_output")

    // —— 中文输入法 ——
    /** 历史键名保持不变，老用户已选的「五笔」不会被重置。 */
    private val KEY_CHINESE_INPUT_METHOD = stringPreferencesKey("input_method_mode")

    // —— 语音识别（ASR）——
    private val KEY_ASR_ENGINE = stringPreferencesKey("asr_engine")
    private val KEY_ASR_SERVICE_COMPONENT = stringPreferencesKey("asr_service_component")
    private val KEY_ASR_MODEL = stringPreferencesKey("asr_model")
    private val KEY_ASR_LANGUAGE = stringPreferencesKey("asr_language")
    private val KEY_ASR_PARTIAL = booleanPreferencesKey("asr_partial_results")
    private val KEY_ASR_PREFER_OFFLINE = booleanPreferencesKey("asr_prefer_offline")
    private val KEY_ASR_VOICE_AUTOCORRECT = booleanPreferencesKey("asr_voice_autocorrect")
    private val KEY_VOICE_SPACE_LONG_PRESS_MS = intPreferencesKey("voice_space_long_press_ms")

    // —— 麦克风授权 ——
    private val KEY_MIC_PERMANENTLY_DENIED = booleanPreferencesKey("mic_permanently_denied")

    // —— 建议回复（大模型）——
    private val KEY_AI_PROVIDER = stringPreferencesKey("ai_provider")
    private val KEY_AI_BASE_URL = stringPreferencesKey("ai_base_url")
    private val KEY_AI_MODEL = stringPreferencesKey("ai_model")
    private val KEY_AI_API_KEY = stringPreferencesKey("ai_api_key")
    private val KEY_AI_LEARNING = booleanPreferencesKey("ai_learning")

    /** 读取时统一兜底，避免 IO 异常导致界面崩溃。 */
    private fun Context.safeData(): Flow<Preferences> =
        applicationContext.ispeechSettingsDataStore.data.catch { emit(emptyPreferences()) }

    private suspend fun Context.editSettings(block: (MutablePreferences) -> Unit) {
        applicationContext.ispeechSettingsDataStore.edit(block)
    }

    // —— 词典页规则开关 ——

    /** 启用快捷短语（默认开）。 */
    fun enableQuickPhrasesFlow(context: Context): Flow<Boolean> =
        context.safeData().map { it[KEY_ENABLE_QUICK_PHRASES] ?: true }

    suspend fun setEnableQuickPhrases(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_ENABLE_QUICK_PHRASES] = enabled }

    /** 启用远程规则（默认开）。 */
    fun enableRemoteRulesFlow(context: Context): Flow<Boolean> =
        context.safeData().map { it[KEY_ENABLE_REMOTE_RULES] ?: true }

    suspend fun setEnableRemoteRules(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_ENABLE_REMOTE_RULES] = enabled }

    /** 单字母不触发快捷规则（默认开，避免打字中途误触）。 */
    fun singleLetterNoTriggerFlow(context: Context): Flow<Boolean> =
        context.safeData().map { it[KEY_SINGLE_LETTER_NO_TRIGGER] ?: true }

    suspend fun setSingleLetterNoTrigger(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_SINGLE_LETTER_NO_TRIGGER] = enabled }

    // —— 主题 ——

    /** 主题模式（默认跟随系统）。 */
    fun themeModeFlow(context: Context): Flow<ThemeMode> =
        context.safeData().map { prefs ->
            val raw = prefs[KEY_THEME_MODE] ?: ThemeMode.SYSTEM.name
            runCatching { ThemeMode.valueOf(raw) }.getOrDefault(ThemeMode.SYSTEM)
        }

    suspend fun setThemeMode(context: Context, mode: ThemeMode) =
        context.editSettings { it[KEY_THEME_MODE] = mode.name }

    // —— 键盘与输入 ——

    /** 每页候选数只允许 5 / 7 / 9，其它值一律回落到 9。 */
    private fun normalizeCandidatePageSize(size: Int): Int =
        if (size == 5 || size == 7 || size == 9) size else 9

    /** 键盘高度限制在 40..72 dp 之间，避免异常值把键盘压扁或撑爆。 */
    private fun normalizeKeyHeightDp(heightDp: Int): Int = heightDp.coerceIn(40, 72)

    /** 键盘相关设置（含默认值兜底），输入法服务与设置页共用。 */
    fun keyboardSettingsFlow(context: Context): Flow<KeyboardSettings> =
        context.safeData().map { prefs ->
            KeyboardSettings(
                keyHeightDp = normalizeKeyHeightDp(prefs[KEY_KEY_HEIGHT_DP] ?: 52),
                candidatePageSize = normalizeCandidatePageSize(prefs[KEY_CANDIDATE_PAGE_SIZE] ?: 9),
                vibrate = prefs[KEY_VIBRATE] ?: true,
                chinesePunctuation = prefs[KEY_CHINESE_PUNCTUATION] ?: true,
                fullWidth = prefs[KEY_FULL_WIDTH] ?: false,
                association = prefs[KEY_ASSOCIATION] ?: true,
                learning = prefs[KEY_LEARNING] ?: true,
                pinyinMixed = prefs[KEY_PINYIN_MIXED] ?: true,
                fuzzyPinyin = prefs[KEY_FUZZY_PINYIN] ?: false,
                traditionalOutput = prefs[KEY_TRADITIONAL_OUTPUT] ?: false,
            )
        }

    /** 阻塞读取一次，供输入法服务 onStartInputView 使用（内部 runBlocking + first()）。 */
    fun keyboardSettings(context: Context): KeyboardSettings =
        runBlocking { keyboardSettingsFlow(context).first() }

    suspend fun setKeyHeightDp(context: Context, heightDp: Int) =
        context.editSettings { it[KEY_KEY_HEIGHT_DP] = normalizeKeyHeightDp(heightDp) }

    suspend fun setCandidatePageSize(context: Context, size: Int) =
        context.editSettings { it[KEY_CANDIDATE_PAGE_SIZE] = normalizeCandidatePageSize(size) }

    suspend fun setVibrate(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_VIBRATE] = enabled }

    suspend fun setChinesePunctuation(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_CHINESE_PUNCTUATION] = enabled }

    suspend fun setFullWidth(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_FULL_WIDTH] = enabled }

    suspend fun setAssociation(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_ASSOCIATION] = enabled }

    suspend fun setLearning(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_LEARNING] = enabled }

    /** 拼音混输开关（改后需重建引擎，见 AppContainer.invalidateEngine）。 */
    suspend fun setPinyinMixed(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_PINYIN_MIXED] = enabled }

    /** 模糊音开关（改后需重建引擎）。 */
    suspend fun setFuzzyPinyin(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_FUZZY_PINYIN] = enabled }

    /** 繁体输出开关（只影响上屏瞬间的转换，不需要重建引擎）。 */
    suspend fun setTraditionalOutput(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_TRADITIONAL_OUTPUT] = enabled }

    // —— 中文输入法 ——

    /** 中文输入法（默认拼音）：中文态默认使用哪种输入法。 */
    fun chineseInputMethodFlow(context: Context): Flow<ChineseInputMethod> =
        context.safeData().map { prefs ->
            ChineseInputMethod.parse(prefs[KEY_CHINESE_INPUT_METHOD])
        }

    /** 阻塞读取一次，供输入法服务 onCreate / onStartInputView 使用。 */
    fun chineseInputMethod(context: Context): ChineseInputMethod =
        runBlocking { chineseInputMethodFlow(context).first() }

    suspend fun setChineseInputMethod(context: Context, method: ChineseInputMethod) =
        context.editSettings { it[KEY_CHINESE_INPUT_METHOD] = method.name }

    // —— 语音识别（ASR）——

    /** 语音识别设置（含默认值兜底），输入法服务与设置页共用。 */
    fun asrSettingsFlow(context: Context): Flow<AsrSettings> =
        context.safeData().map { prefs ->
            AsrSettings(
                engine = AsrEngine.parse(prefs[KEY_ASR_ENGINE]),
                serviceComponent = prefs[KEY_ASR_SERVICE_COMPONENT] ?: "",
                model = prefs[KEY_ASR_MODEL] ?: "",
                language = AsrLanguage.parse(prefs[KEY_ASR_LANGUAGE]),
                partialResults = prefs[KEY_ASR_PARTIAL] ?: true,
                preferOffline = prefs[KEY_ASR_PREFER_OFFLINE] ?: false,
                voiceAutoCorrect = prefs[KEY_ASR_VOICE_AUTOCORRECT] ?: true,
            )
        }

    /** 阻塞读取一次，供输入法服务 onStartInputView 使用。 */
    fun asrSettings(context: Context): AsrSettings =
        runBlocking { asrSettingsFlow(context).first() }

    /** 整体覆盖语音识别设置（字段做去空白处理，避免误存空格导致组件串解析失败）。 */
    suspend fun setAsrSettings(context: Context, settings: AsrSettings) = context.editSettings {
        it[KEY_ASR_ENGINE] = settings.engine.name
        it[KEY_ASR_SERVICE_COMPONENT] = settings.serviceComponent.trim()
        it[KEY_ASR_MODEL] = settings.model.trim()
        it[KEY_ASR_LANGUAGE] = settings.language.tag
        it[KEY_ASR_PARTIAL] = settings.partialResults
        it[KEY_ASR_PREFER_OFFLINE] = settings.preferOffline
        it[KEY_ASR_VOICE_AUTOCORRECT] = settings.voiceAutoCorrect
    }

    /** 语音端侧纠错开关（键盘内设置面板用；不重建识别引擎）。 */
    suspend fun setVoiceAutoCorrect(context: Context, enabled: Boolean) =
        context.editSettings { it[KEY_ASR_VOICE_AUTOCORRECT] = enabled }

    /** 空格长按语音触发时长（毫秒），默认 500ms。 */
    fun voiceSpaceLongPressMsFlow(context: Context): Flow<Int> =
        context.safeData().map { it[KEY_VOICE_SPACE_LONG_PRESS_MS] ?: 500 }

    suspend fun setVoiceSpaceLongPressMs(context: Context, ms: Int) =
        context.editSettings { it[KEY_VOICE_SPACE_LONG_PRESS_MS] = ms }

    // —— 麦克风授权（VOCA-166）——

    /**
     * 麦克风权限是否被**永久拒绝**（系统不再弹授权框）。
     *
     * 只记这一个状态：「拒绝一次」不落盘，它落回默认态、用户再点「去授权」本该重弹系统框，
     * 记住它只是多余 bookkeeping，还会引入记忆态与系统真实态漂移（ADR-001 决策 2）。
     * 该标志只决定候选条的按钮文案与跳转目标，**不作为权限门禁**：授予与否一律以
     * `checkSelfPermission` 实时判定为准。
     */
    fun micPermanentlyDeniedFlow(context: Context): Flow<Boolean> =
        context.safeData().map { it[KEY_MIC_PERMANENTLY_DENIED] ?: false }

    suspend fun setMicPermanentlyDenied(context: Context, denied: Boolean) =
        context.editSettings { it[KEY_MIC_PERMANENTLY_DENIED] = denied }

    // —— 建议回复（大模型）——

    /** AI 建议回复配置（模型来源 / Base URL / 模型名 / Key / 学习开关）。 */
    fun aiSettingsFlow(context: Context): Flow<AiSettings> =
        context.safeData().map { prefs ->
            AiSettings(
                provider = AiProvider.parse(prefs[KEY_AI_PROVIDER]),
                baseUrl = prefs[KEY_AI_BASE_URL] ?: "",
                model = prefs[KEY_AI_MODEL] ?: "",
                apiKey = prefs[KEY_AI_API_KEY] ?: "",
                learning = prefs[KEY_AI_LEARNING] ?: true,
            )
        }

    /** 阻塞读取一次，供输入法服务点击 AI 键时使用。 */
    fun aiSettings(context: Context): AiSettings =
        runBlocking { aiSettingsFlow(context).first() }

    /** 整体覆盖 AI 设置（Key 与 URL 去首尾空白，避免复制粘贴带换行导致鉴权失败）。 */
    suspend fun setAiSettings(context: Context, settings: AiSettings) = context.editSettings {
        it[KEY_AI_PROVIDER] = settings.provider.name
        it[KEY_AI_BASE_URL] = settings.baseUrl.trim()
        it[KEY_AI_MODEL] = settings.model.trim()
        it[KEY_AI_API_KEY] = settings.apiKey.trim()
        it[KEY_AI_LEARNING] = settings.learning
    }

    /** 阻塞读取一次，供输入法服务 onStartInputView 推给键盘。 */
    fun voiceSpaceLongPressMs(context: Context): Int =
        runBlocking { voiceSpaceLongPressMsFlow(context).first() }
}
