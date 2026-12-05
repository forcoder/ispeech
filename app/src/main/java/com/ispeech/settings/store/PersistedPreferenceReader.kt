package com.ispeech.settings.store

import android.content.Context
import androidx.datastore.preferences.PreferencesProto
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

/**
 * 从磁盘读「用户词频学习」开关，不经过 DataStore 的内存快照（VOCA-885 / AC-3.8）。
 *
 * 为什么不能用 `DataStore.data.first()` 代替：`SingleProcessDataStore` 的 `data` 由
 * `MutableStateFlow` 支撑，`first()` 立即返回**进程内缓存**，全程不碰磁盘。首版修复把
 * `keyboardSettingsFlow().first()` 当作「重读持久化」，实际仍是同一份缓存，缓存滞后时
 * 判定照旧放行 —— 真机 vc10 因此仍打 `phrase_learn commit`。
 *
 * 只读不写：不创建 DataStore、不改写文件，因此不与运行中的 DataStore 争写锁，
 * 也不会把损坏文件顺手「修复」掉 —— 诊断需要看到原始状态。
 */
internal suspend fun readPersistedLearning(
    context: Context,
    dataStoreName: String = ISPEECH_SETTINGS_DATASTORE_NAME,
): PersistedLearning = withContext(Dispatchers.IO) {
    val file: File = settingsDataStoreFile(context, dataStoreName)
    // 读盘本身也要兜住：权限 / 并发截断都可能抛，这时按「读不到」处理而不是让 learnPhrase 崩。
    val bytes: ByteArray? = runCatching {
        if (file.exists()) file.readBytes() else null
    }.getOrNull()

    decodePersistedLearning(bytes = bytes) { raw ->
        // 用 DataStore 自己的 protobuf 定义解码（Java 生成的公开类），不引第三方依赖；只读不写。
        PreferencesProto.PreferenceMap.parseFrom(raw).preferencesMap
    }
}

/**
 * 设置 DataStore 的文件位置。
 *
 * 与 DataStore 自身的推导逐字一致：`context.filesDir/datastore/<name>.preferences_pb`
 * （`DataStoreFile.dataStoreFile` 拼 `datastore/` 目录，`preferencesDataStore(name)` 拼
 * `.preferences_pb` 后缀）。这两个辅助在 Kotlin 里是 internal，但路径是本模块的磁盘契约，
 * 这里显式写出来并配单测锁定，避免以后静默漂移。
 */
internal fun settingsDataStoreFile(
    context: Context,
    dataStoreName: String = ISPEECH_SETTINGS_DATASTORE_NAME,
): File = File(File(context.applicationContext.filesDir, DATASTORE_DIR_NAME), "$dataStoreName.preferences_pb")

/** DataStore 在 filesDir 下的固定子目录名。 */
internal const val DATASTORE_DIR_NAME = "datastore"

/** DataStore Preferences 的固定文件后缀。 */
internal const val PREFERENCES_FILE_SUFFIX = ".preferences_pb"