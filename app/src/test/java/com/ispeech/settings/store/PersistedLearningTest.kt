package com.ispeech.settings.store

import androidx.datastore.preferences.PreferencesProto
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * 设置文件字节 → 「用户词频学习」真实状态（VOCA-885 / AC-3.8）。
 *
 * 这里锁的是**数据层**契约：文件不存在、0 字节、解析失败、没有键，四种情况必须彼此可分。
 * 旧实现靠 `keyboardSettingsFlow()` 一个 flow 全揉成默认 `true`，才让 AC-3.8 在真机上失守。
 */
class PersistedLearningTest {

    private fun boolValue(v: Boolean): PreferencesProto.Value =
        PreferencesProto.Value.newBuilder().setBoolean(v).build()

    private fun mapOf(vararg pairs: Pair<String, PreferencesProto.Value>): Map<String, PreferencesProto.Value> =
        pairs.toMap()

    @Test
    fun `文件不存在——全新安装，不是用户的关`() {
        assertEquals(
            PersistedLearning.AbsentFile,
            decodePersistedLearning(bytes = null) { mapOf() },
        )
    }

    @Test
    fun `0 字节文件是写入丢失的现场，不能读成关闭也不能读成打开`() {
        // 真机 vc10：preferences_pb 变 0 字节 → 键全丢。旧实现回默认 true 放行写库。
        assertEquals(
            PersistedLearning.Corrupted,
            decodePersistedLearning(bytes = ByteArray(0)) { mapOf() },
        )
    }

    @Test
    fun `解析失败按损坏处理`() {
        assertEquals(
            PersistedLearning.Corrupted,
            decodePersistedLearning(bytes = byteArrayOf(9, 9, 9)) { error("解析失败") },
        )
    }

    @Test
    fun `磁盘上明确写着关`() {
        assertEquals(
            PersistedLearning.Value(false),
            decodePersistedLearning(bytes = byteArrayOf(1)) {
                mapOf(LEARNING_PREFERENCE_KEY to boolValue(false))
            },
        )
    }

    @Test
    fun `磁盘上明确写着开`() {
        assertEquals(
            PersistedLearning.Value(true),
            decodePersistedLearning(bytes = byteArrayOf(1)) {
                mapOf(LEARNING_PREFERENCE_KEY to boolValue(true))
            },
        )
    }

    @Test
    fun `文件完好但没有 learning 键——用户从没改过，可回退默认`() {
        assertEquals(
            PersistedLearning.NoKey,
            decodePersistedLearning(bytes = byteArrayOf(1)) {
                mapOf("input_method_mode" to PreferencesProto.Value.newBuilder()
                    .setString("WUBI").build())
            },
        )
    }

    @Test
    fun `learning 键存在但不是布尔——类型漂移也不能靠猜`() {
        assertEquals(
            PersistedLearning.Corrupted,
            decodePersistedLearning(bytes = byteArrayOf(1)) {
                mapOf(LEARNING_PREFERENCE_KEY to PreferencesProto.Value.newBuilder()
                    .setString("yes").build())
            },
        )
    }

    @Test
    fun `键名与设置文件常量必须与 SettingsStore 一致`() {
        // 这两个常量是磁盘契约：改了就会读错键，且编译不报错。用字面量锁住。
        assertEquals("ispeech_settings", ISPEECH_SETTINGS_DATASTORE_NAME)
        assertEquals("learning", LEARNING_PREFERENCE_KEY)
    }
}