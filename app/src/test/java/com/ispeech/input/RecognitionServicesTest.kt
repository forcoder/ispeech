package com.ispeech.input

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 识别服务枚举与筛选规则（VOCA-310）。
 *
 * `PackageManager.queryIntentServices` 只能在真机跑，所以这里守住的是它两侧都能静态判定的部分：
 * 查询用的 action 取值、以及「绑得上 ≠ 能用」的桩过滤判据。action 写错的代价不对称——
 * 它不会崩、不会报错，只是每次都静默返回 0 条，语音键于是永远进不到「识别中」。
 *
 * 判据口径（2026-12-02 代码审查官裁决 + 本机 API 34 镜像实测）：
 * - 真识别服务（`AiAiSpeechRecognitionService` / `GoogleTTSRecognitionService`）`permission=null`；
 * - 系统 `pm list permissions` 里**没有** `BIND_RECOGNITION_SERVICE`（旧实现写在代码里的那个字符串），
 *   所以「权限等于 BIND_RECOGNITION_SERVICE」恒假，会把任何正常机器都判成「无可用服务」；
 * - 唯一要挡的是挂在 `BIND_VOICE_INTERACTION` 上的语音助手桩（华为 `FakeRecognitionService`）。
 */
class RecognitionServicesTest {

    @Test
    fun `枚举服务用服务方声明的 action`() {
        assertEquals("android.speech.RecognitionService", RecognitionServices.SERVICE_INTERFACE)
    }

    @Test
    fun `调用方发起识别的 action 不能拿来枚举服务`() {
        // VOCA-310 的原始缺陷就是把这两个 action 混为一谈：后者没有任何服务用来声明 filter，
        // 拿它查得到 0 条，前置判定于是把有服务的机器也判成「无可用服务」。
        assertNotEquals(
            RecognitionServices.SERVICE_INTERFACE,
            "android.speech.action.RECOGNIZE_SPEECH",
        )
    }

    @Test
    fun `真识别服务 permission 为 null 必须放行`() {
        // 2026-12-02 API 34 镜像实测：两条真服务都是 permission=null。
        // 旧判据要求「权限恰好等于 BIND_RECOGNITION_SERVICE」，在这里恒为 false ——
        // usable 永远是 0，1(a) 那条「进入识别中」的验收口径在正常机器上永远到不了。
        assertTrue(isUsableRecognitionService(null))
        assertTrue(isUsableRecognitionService(""))
        assertTrue(isUsableRecognitionService("   "))
    }

    @Test
    fun `语音助手桩服务（实测华为 ALN-AL00 的 FakeRecognitionService）判不可用`() {
        assertFalse(isUsableRecognitionService(STUB_RECOGNITION_PERMISSION))
    }

    @Test
    fun `判不准时一律放行——误拦的代价是功能永久不可用，误放的代价由 AsrTiming 时限兜住`() {
        assertTrue(isUsableRecognitionService("com.some.vendor.permission.RECOGNITION"))
        // 声明了系统里并不存在的那条（历史实现比对的值）也只是「不知道」，不是「不可用」
        assertTrue(isUsableRecognitionService("android.permission.BIND_RECOGNITION_SERVICE"))
    }

    @Test
    fun `BIND_RECOGNITION_SERVICE 只作记录、不作判据`() {
        // 它存在于常量里只为让历史取证能对上（docs/voice-input.md 的 grep），
        // 拿它当过滤判据就是恒假 —— 判据只能是 STUB_RECOGNITION_PERMISSION 的黑名单。
        assertEquals("android.permission.BIND_RECOGNITION_SERVICE", RecognitionServices.BIND_PERMISSION)
        assertTrue(isUsableRecognitionService(null))
    }

    @Test
    fun `有可绑定的可用服务时放行`() {
        assertNull(RecognitionServices.blockedReason(recognitionAvailable = true, usableServices = 1))
    }

    @Test
    fun `服务不可绑定就判无识别服务而不是无可用服务`() {
        // 两态的 reason 必须分得开：no_recognition_available = 系统侧压根没有可绑的服务，
        // no_usable_service = 枚举到了服务但全是绑得上却永不回结果的桩服务。
        // 用户看到的文案、设备回线后的归因都靠这两个值区分，混成一个就等于没日志。
        assertEquals(
            "no_recognition_available",
            RecognitionServices.blockedReason(recognitionAvailable = false, usableServices = 0),
        )
        assertEquals(
            "no_usable_service",
            RecognitionServices.blockedReason(recognitionAvailable = true, usableServices = 0),
        )
    }

    @Test
    fun `系统说没有服务时优先于候选计数`() {
        // 桩服务能查询到却绑不了：这一按的根因是「没有可绑的服务」，不是「枚举筛空了」
        assertEquals(
            RecognitionServices.REASON_NO_RECOGNITION_AVAILABLE,
            RecognitionServices.blockedReason(recognitionAvailable = false, usableServices = 3),
        )
    }

    @Test
    fun `三个reason字面量是日志契约不许漂移`() {
        // docs/voice-input.md 的取证命令按这些字面量 grep，改名会把线上日志读断
        assertEquals("no_recognition_available", RecognitionServices.REASON_NO_RECOGNITION_AVAILABLE)
        assertEquals("no_usable_service", RecognitionServices.REASON_NO_USABLE_SERVICE)
        assertEquals("service_bind_failed", RecognitionServices.REASON_SERVICE_BIND_FAILED)
    }

    @Test
    fun `设备实测候选集：旧判据只认自己的 debug 桩、把两条真服务全筛掉`() {
        // 2026-12-02 API 34 镜像（emulator-5554）实跑 `cmd package query-services
        // -a android.speech.RecognitionService` 的原文，装的是本仓库 debug 包（自带
        // StubRecognitionService，它声明 BIND_RECOGNITION_SERVICE）。
        val candidates = listOf(
            "com.google.android.as/com.google.android.apps.miphone.aiai.app.AiAiSpeechRecognitionService"
                to null,
            "com.google.android.tts/com.google.android.apps.speech.tts.googletts.service.GoogleTTSRecognitionService"
                to null,
            "com.ispeech.ime/com.ispeech.debug.StubRecognitionService"
                to RecognitionServices.BIND_PERMISSION,
        )

        // 旧判据（permission == BIND_RECOGNITION_SERVICE）在这份真机上只命中 1 条，
        // 而且正是那个**测试桩**：两条真服务被筛掉、桩被放行 —— 1(a) 永远到不了，
        // 就算到得了也绑到桩上（「说完不出字」）。这就是审查官裁决要改判据的实证。
        val byOldJudge = candidates.filter { (_, permission) -> permission == RecognitionServices.BIND_PERMISSION }
        assertEquals(
            listOf("com.ispeech.ime/com.ispeech.debug.StubRecognitionService"),
            byOldJudge.map { (component, _) -> component },
        )

        // 新判据（挡 BIND_VOICE_INTERACTION 黑名单）在这份实测集上放行全部 3 条：
        // 真服务不再被误杀，判定回到「放行 + 由 AsrTiming 的时限兜住」。
        assertEquals(
            candidates.map { (component, _) -> component },
            candidates.filter { (_, permission) -> isUsableRecognitionService(permission) }
                .map { (component, _) -> component },
        )
    }

    @Test
    fun `设备实测候选集：华为桩被挡掉，usable 归零给出 no_usable_service`() {
        // 同一台镜像换上华为 ALN-AL00 的形态（唯一命中是语音助手桩）——这是 1(b) 的判定依据
        val candidates = listOf(
            "com.huawei.vassistant/com.huawei.vassistant.voiceui.service.FakeRecognitionService"
                to STUB_RECOGNITION_PERMISSION,
        )
        val usable = candidates.filter { (_, permission) -> isUsableRecognitionService(permission) }
        assertTrue(usable.isEmpty())
        assertEquals(
            RecognitionServices.REASON_NO_USABLE_SERVICE,
            RecognitionServices.blockedReason(recognitionAvailable = true, usableServices = usable.size),
        )
    }
}
