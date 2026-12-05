package com.ispeech.settings.store

import androidx.datastore.preferences.PreferencesProto

/**
 * 磁盘上「用户词频学习」开关的真实状态（VOCA-885 / AC-3.8）。
 *
 * 为什么需要四态而不是 `Boolean?`：`SettingsStore.keyboardSettingsFlow()` 读缺键时补默认值
 * `true`，把三种完全不同的情况揉成同一个 `true`：
 *
 *  1. 用户明确开着；
 *  2. 全新安装 / 用户从没碰过这个键（沿用默认，开）；
 *  3. 设置文件被写坏（真机 vc10 是 `preferences_pb` 变 0 字节），键全丢。
 *
 * 1 和 2 可以照常学；3 说明用户的选择已经丢失，此时若用默认值 `true` 冒充用户意图，
 * 就会出现「设置页显示关、日志却 commit」——正是 AC-3.8 的现场。
 */
internal sealed interface PersistedLearning {
    /** 磁盘上明确写了值。 */
    data class Value(val learning: Boolean) : PersistedLearning

    /** 设置文件根本不存在：全新安装，沿用默认（开）。 */
    data object AbsentFile : PersistedLearning

    /** 文件可正常解析，但没有 `learning` 键：用户从没改过，沿用默认（开）。 */
    data object NoKey : PersistedLearning

    /** 文件存在却读不出来（0 字节 / 解析失败）：写入丢了，用户的选择不可信。 */
    data object Corrupted : PersistedLearning
}

/** 设置 DataStore 的文件名（与 `SettingsStore` 的 `preferencesDataStore(name=…)` 必须一致）。 */
internal const val ISPEECH_SETTINGS_DATASTORE_NAME = "ispeech_settings"

/** 「用户词频学习」在磁盘上的键名（与 `SettingsStore.KEY_LEARNING` 必须一致）。 */
internal const val LEARNING_PREFERENCE_KEY = "learning"

/**
 * 把设置文件字节解析成 [PersistedLearning]（纯函数，可 JVM 单测）。
 *
 * @param bytes `null` = 文件不存在；空数组 = 文件在但 0 字节（写入丢失的现场）。
 * @param parsePreferences 字节 → 「键 → 值」映射的解码函数；测试可注入假解码器，
 *        生产走 [PreferencesProto.PreferenceMap]（DataStore 自己的定义，见 reader）。
 */
internal fun decodePersistedLearning(
    bytes: ByteArray?,
    keyName: String = LEARNING_PREFERENCE_KEY,
    parsePreferences: (ByteArray) -> Map<String, PreferencesProto.Value>,
): PersistedLearning {
    if (bytes == null) return PersistedLearning.AbsentFile
    if (bytes.isEmpty()) return PersistedLearning.Corrupted
    val prefs = runCatching { parsePreferences(bytes) }.getOrNull()
        ?: return PersistedLearning.Corrupted
    val value = prefs[keyName] ?: return PersistedLearning.NoKey
    // 键在但不是布尔（历史脏数据 / 类型漂移）：同样当作读不到，不能靠猜。
    if (!value.hasBoolean()) return PersistedLearning.Corrupted
    return PersistedLearning.Value(value.boolean)
}