package com.ispeech.settings.store

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 键高默认值回归（VOCA-1052「每个键尽量弄大一点」）。
 *
 * 档位由 46/52/58 提到 48/56/64，默认 56dp；默认值只允许一处字面量
 * （[KeyboardSize.DEFAULT_HEIGHT_DP]），SettingsStore 兜底与 SoftKeyboardView 都引用它。
 */
class KeyboardHeightDefaultTest {

    @Test
    fun `默认设置 keyHeightDp 为 56`() {
        assertEquals(56, KeyboardSettings().keyHeightDp)
    }

    @Test
    fun `档位阶梯为 48_56_64 且默认标准`() {
        assertEquals(KeyboardSize.STANDARD, KeyboardSize.DEFAULT)
        assertEquals(listOf(48, 56, 64), KeyboardSize.entries.map { it.heightDp })
        assertEquals(56, KeyboardSize.DEFAULT_HEIGHT_DP)
        assertEquals(KeyboardSize.STANDARD, KeyboardSettings().size)
    }

    @Test
    fun `读盘兜底与键盘视图引用同一默认常量`() {
        val settingsStore = sourceOf("com/ispeech/settings/store/SettingsStore.kt")
        assertFalse(
            "SettingsStore 的键高兜底不能写死数字（必须引用 KeyboardSize.DEFAULT_HEIGHT_DP）",
            Regex("""KEY_KEY_HEIGHT_DP\]\s*\?:\s*\d+""").containsMatchIn(settingsStore),
        )
        assertTrue(settingsStore.contains("KeyboardSize.DEFAULT_HEIGHT_DP"))

        val keyboard = sourceOf("com/ispeech/input/SoftKeyboardView.kt")
        assertFalse(
            "SoftKeyboardView.DEFAULT_KEY_HEIGHT_DP 不能是 const 数字字面量",
            Regex("""const val DEFAULT_KEY_HEIGHT_DP\s*=\s*\d+""").containsMatchIn(keyboard),
        )
        assertTrue(keyboard.contains("KeyboardSize.DEFAULT_HEIGHT_DP"))
    }

    private fun sourceOf(packagePath: String): String {
        val relative = "src/main/java/$packagePath"
        val file = listOf(File(relative), File("app/$relative")).firstOrNull { it.isFile }
            ?: error("找不到 $packagePath，工作目录 ${File(".").absolutePath}")
        return file.readText()
    }
}
