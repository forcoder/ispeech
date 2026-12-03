package com.ispeech.data

import okhttp3.OkHttpClient
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.net.ServerSocket
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * 下载判定逻辑回归测试（纯函数，不联网、不依赖 Android 运行时）。
 *
 * 覆盖真实故障链：托管站返回 HTTP 200 的 HTML 拦截页被当成模型写入 `.part`，
 * 之后对这段 HTML 打 Range 永远 416。这里断言每一类响应都被正确分类，
 * 且坏 `.part` 会触发「删除后从 0 重来」而不是继续续传。
 *
 * 第 5 节用本机 `ServerSocket` 起一个一次性 HTTP 桩，直接驱动 [AsrModelDownloader.fetch]，
 * 断言「坏 `.part` 场景下发出的请求**不带 `Range`**」——只看函数返回值不足以证明流量没白花。
 */
class FunAsrModelStoreTest {

    @get:Rule
    val tmp = TemporaryFolder()

    private val expected = AsrDownloadPolicy.EXPECTED_BYTES

    // ── 1. 响应校验 ────────────────────────────────────────────

    @Test
    fun `首次请求返回 200 的 HTML 判为 NOT_MODEL_PAYLOAD 且不写入`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 200,
            contentType = "text/html; charset=utf-8",
            contentLength = 16_780,
            existingBytes = 0,
        )

        assertEquals(AsrDownloadPolicy.Action.REJECT, plan.action)
        assertEquals("NOT_MODEL_PAYLOAD", plan.category)
    }

    @Test
    fun `Content-Type 大小写与参数不影响 HTML 判定`() {
        assertTrue(AsrDownloadPolicy.isHtml("Text/HTML; Charset=UTF-8"))
        assertTrue(AsrDownloadPolicy.isHtml("text/html"))
        assertFalse(AsrDownloadPolicy.isHtml("application/octet-stream"))
        assertFalse(AsrDownloadPolicy.isHtml(null))
    }

    @Test
    fun `首次请求 Content-Length 与预期总长不符判为 SIZE_MISMATCH`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 200,
            contentType = "application/octet-stream",
            contentLength = 16_780,
            existingBytes = 0,
        )

        assertEquals(AsrDownloadPolicy.Action.REJECT, plan.action)
        assertEquals("SIZE_MISMATCH", plan.category)
    }

    @Test
    fun `首次请求长度未知时放行（由摘要兜底）`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 200,
            contentType = "application/octet-stream",
            contentLength = -1,
            existingBytes = 0,
        )

        assertEquals(AsrDownloadPolicy.Action.WRITE_FROM_START, plan.action)
    }

    @Test
    fun `首次请求长度等于预期总长时从头写`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 200,
            contentType = "application/octet-stream",
            contentLength = expected,
            existingBytes = 0,
        )

        assertEquals(AsrDownloadPolicy.Action.WRITE_FROM_START, plan.action)
        assertEquals(0L, plan.startAt)
    }

    @Test
    fun `续传回 206 时从已下载字节处追加`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 206,
            contentType = "application/octet-stream",
            contentLength = expected - 16_780,
            existingBytes = 16_780,
        )

        assertEquals(AsrDownloadPolicy.Action.APPEND, plan.action)
        assertEquals(16_780L, plan.startAt)
    }

    @Test
    fun `续传时服务端忽略 Range 回 200 则清空重写而不是续接`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 200,
            contentType = "application/octet-stream",
            contentLength = expected,
            existingBytes = 16_780,
        )

        assertEquals(AsrDownloadPolicy.Action.WRITE_FROM_START, plan.action)
        assertEquals(0L, plan.startAt)
    }

    // ── 2. `.part` 自愈（416 死循环）────────────────────────────

    @Test
    fun `垃圾 part 触发 416 时删除后从 0 重试`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 416,
            contentType = null,
            contentLength = -1,
            existingBytes = 16_780,
        )

        assertEquals(AsrDownloadPolicy.Action.RETRY_FROM_START, plan.action)
        assertEquals("HTTP_416", plan.category)
    }

    @Test
    fun `没有 part 时收到 416 属于普通 HTTP 失败`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 416,
            contentType = null,
            contentLength = -1,
            existingBytes = 0,
        )

        assertEquals(AsrDownloadPolicy.Action.REJECT, plan.action)
        assertEquals("HTTP_416", plan.category)
    }

    // ── 3. 错误可诊断 ──────────────────────────────────────────

    @Test
    fun `其他非 2xx 状态码归为 HTTP 加状态码`() {
        val plan = AsrDownloadPolicy.planForResponse(
            code = 503,
            contentType = "text/plain",
            contentLength = 0,
            existingBytes = 0,
        )

        assertEquals(AsrDownloadPolicy.Action.REJECT, plan.action)
        assertEquals("HTTP_503", plan.category)
    }

    @Test
    fun `四类失败类别都是机器可识别的固定字符串`() {
        val notPayload = AsrDownloadPolicy.planForResponse(
            code = 200,
            contentType = "text/html",
            contentLength = 1,
            existingBytes = 0,
        )
        val sizeMismatch = AsrDownloadPolicy.planForCompletedFile(
            bytes = 16_780,
            expectedSha256 = "abc",
        )
        val digestMismatch = AsrDownloadPolicy.planForDigest(
            actualSha256 = "deadbeef",
            expectedSha256 = "abc",
        )

        assertEquals("NOT_MODEL_PAYLOAD", notPayload.category)
        assertEquals("SIZE_MISMATCH", sizeMismatch.category)
        assertEquals("DIGEST_MISMATCH", digestMismatch.category)
        assertTrue(
            AsrDownloadPolicy.planForResponse(500, "text/plain", 0, 0)
                .category!!.startsWith("HTTP_"),
        )
    }

    // ── 4. 大小 / 摘要校验 ─────────────────────────────────────

    @Test
    fun `有摘要时以权威总长判定完成`() {
        assertEquals(
            AsrDownloadPolicy.Action.ACCEPT,
            AsrDownloadPolicy.planForCompletedFile(bytes = expected).action,
        )
        val short = AsrDownloadPolicy.planForCompletedFile(bytes = expected - 1)
        assertEquals(AsrDownloadPolicy.Action.REJECT, short.action)
        assertEquals("SIZE_MISMATCH", short.category)
    }

    @Test
    fun `无摘要时回落到最小长度下限`() {
        val tooSmall = AsrDownloadPolicy.planForCompletedFile(
            bytes = AsrDownloadPolicy.MIN_ARCHIVE_BYTES - 1,
            expectedSha256 = "",
        )
        val bigEnough = AsrDownloadPolicy.planForCompletedFile(
            bytes = AsrDownloadPolicy.MIN_ARCHIVE_BYTES,
            expectedSha256 = "",
        )

        assertEquals(AsrDownloadPolicy.Action.REJECT, tooSmall.action)
        assertEquals("SIZE_MISMATCH", tooSmall.category)
        assertEquals(AsrDownloadPolicy.Action.ACCEPT, bigEnough.action)
    }

    @Test
    fun `摘要一致才通过且大小写不敏感`() {
        assertEquals(
            AsrDownloadPolicy.Action.ACCEPT,
            AsrDownloadPolicy.planForDigest(
                actualSha256 = AsrDownloadPolicy.EXPECTED_SHA256.uppercase(),
                expectedSha256 = AsrDownloadPolicy.EXPECTED_SHA256,
            ).action,
        )
        assertEquals(
            AsrDownloadPolicy.Action.ACCEPT,
            AsrDownloadPolicy.planForDigest(
                actualSha256 = AsrDownloadPolicy.EXPECTED_SHA256,
            ).action,
        )
    }

    @Test
    fun `摘要不符判为 DIGEST_MISMATCH（调用方据此删包并返回 false）`() {
        val plan = AsrDownloadPolicy.planForDigest(actualSha256 = "deadbeef")

        assertEquals(AsrDownloadPolicy.Action.REJECT, plan.action)
        assertEquals("DIGEST_MISMATCH", plan.category)
    }

    @Test
    fun `未配置期望摘要时跳过摘要校验`() {
        assertEquals(
            AsrDownloadPolicy.Action.ACCEPT,
            AsrDownloadPolicy.planForDigest(actualSha256 = null, expectedSha256 = "").action,
        )
    }

    // ── 5. 坏 `.part` 的魔数预检（VOCA-478）──────────────────────
    // 坏 `.part` → 206 老实追加 → 凑满字节 → 摘要不符 → 删包整包重下，实测 77.9 MB → 155.8 MB。
    // 续传前先看本地头 3/4 字节：不是模型包就不发 Range、直接从头写。

    private fun bytesOf(vararg values: Int): ByteArray = ByteArray(values.size) { values[it].toByte() }

    @Test
    fun `bzip2 与 zip 包头都判为模型包`() {
        assertTrue(AsrDownloadPolicy.looksLikeArchiveHeader(bytesOf(0x42, 0x5A, 0x68, 0x39), 4))
        assertTrue(AsrDownloadPolicy.looksLikeArchiveHeader(bytesOf(0x50, 0x4B, 0x03, 0x04), 4))
        // bzip2 只读得到 3 字节也算数（文件短于 4 字节时该判据仍然成立）
        assertTrue(AsrDownloadPolicy.looksLikeArchiveHeader(bytesOf(0x42, 0x5A, 0x68), 3))
    }

    @Test
    fun `HTML 拦截页与随机字节都不算模型包`() {
        assertFalse(AsrDownloadPolicy.looksLikeArchiveHeader(bytesOf(0x3C, 0x21, 0x44, 0x4F), 4)) // <!DO
        assertFalse(AsrDownloadPolicy.looksLikeArchiveHeader(bytesOf(0x00, 0x01, 0x02, 0x03), 4))
        // 「PK」但缺 zip 后续两字节（例如普通文本以 PK 开头）
        assertFalse(AsrDownloadPolicy.looksLikeArchiveHeader(bytesOf(0x50, 0x4B, 0x41, 0x42), 4))
    }

    @Test
    fun `头不足 3 字节视为不可续传`() {
        assertFalse(AsrDownloadPolicy.looksLikeArchiveHeader(bytesOf(0x42, 0x5A), 2))
        assertFalse(AsrDownloadPolicy.looksLikeArchiveHeader(ByteArray(0), 0))
    }

    @Test
    fun `resumableBytes 对不存在或空的 part 返回 0`() {
        val missing = File(tmp.root, "missing.part")
        val empty = tmp.newFile("empty.part")

        assertEquals(0L, resumableBytes(missing))
        assertEquals(0L, resumableBytes(empty))
    }

    @Test
    fun `resumableBytes 对合法模型头返回文件长度`() {
        val good = tmp.newFile("good.part").apply {
            writeBytes(bytesOf(0x42, 0x5A, 0x68, 0x39) + ByteArray(1020))
        }

        assertEquals(good.length(), resumableBytes(good))
    }

    @Test
    fun `resumableBytes 对 HTML 垃圾 part 返回 0`() {
        val junk = tmp.newFile("junk.part").apply {
            writeBytes("<!DOCTYPE html><html>blocked</html>".toByteArray())
        }

        assertEquals(0L, resumableBytes(junk))
    }

    // ── 6. 真实请求头断言：坏 `.part` 不得发起 Range（VOCA-478 验收）──────
    // 用本机一次性 HTTP 桩记录 `AsrModelDownloader.fetch` 真正发出的请求头。
    // 断言的是网络行为，不是函数返回值：坏 `.part` 场景必须省掉那 77.9 MB 的整包重下。

    @Test
    fun `坏 part 场景发起的请求不带 Range`() {
        val stub = StubHttpServer(body = ByteArray(4096), status = "200 OK", contentLength = 4096)
        stub.start()
        val part = tmp.newFile("bad.part").apply {
            writeBytes("<!DOCTYPE html><html>blocked by icp</html>".toByteArray())
        }

        runCatching { stub.fetchInto(part, expectedBytes = 4096, expectedSha256 = "") }
        stub.await()

        assertNull("坏 .part 不得带 Range 续传（否则会白下一整包）", stub.requestedRange)
        assertEquals(0L, stub.requestedFromBytes)
    }

    @Test
    fun `合法 part 场景发起的请求带 Range 且从已有长度续传`() {
        val stub = StubHttpServer(body = ByteArray(3072), status = "206 Partial Content", contentLength = 3072)
        stub.start()
        val part = tmp.newFile("good.part").apply {
            writeBytes(byteArrayOf(0x42, 0x5A, 0x68, 0x39) + ByteArray(1020)) // BZh9 + 1020 字节
        }

        runCatching { stub.fetchInto(part, expectedBytes = 4096, expectedSha256 = "") }
        stub.await()

        assertEquals("bytes=1024-", stub.requestedRange)
    }

    /** 一次性 HTTP 桩：只接受一个连接，记录请求头后回一段定长响应。 */
    private class StubHttpServer(
        private val body: ByteArray,
        private val status: String,
        private val contentLength: Long,
    ) {
        private val server = ServerSocket(0)
        private val done = CountDownLatch(1)

        /** 请求里的 `Range` 头（没有则为 null）。 */
        @Volatile
        var requestedRange: String? = null

        /** `Range: bytes=<n>-` 里的 n；无 Range 时为 0。 */
        @Volatile
        var requestedFromBytes: Long = 0

        fun start() {
            Thread {
                try {
                    server.accept().use { socket ->
                        val input = socket.getInputStream()
                        val headers = readHeaders(input)
                        requestedRange = headers["range"]
                        requestedFromBytes = requestedRange
                            ?.substringAfter("bytes=", "")
                            ?.substringBefore('-')
                            ?.toLongOrNull() ?: 0L

                        val out = socket.getOutputStream()
                        out.write(
                            buildString {
                                append("HTTP/1.1 $status\r\n")
                                append("Content-Type: application/octet-stream\r\n")
                                append("Content-Length: $contentLength\r\n")
                                append("Connection: close\r\n\r\n")
                            }.toByteArray(),
                        )
                        out.write(body)
                        out.flush()
                    }
                } finally {
                    done.countDown()
                    server.close()
                }
            }.apply { isDaemon = true }.start()
        }

        fun await() {
            assertTrue("HTTP 桩未在 10s 内收到请求", done.await(10, TimeUnit.SECONDS))
        }

        /** 按生产路径调用 [AsrModelDownloader.fetch]，只发一次请求。 */
        fun fetchInto(part: File, expectedBytes: Long, expectedSha256: String) {
            val artifact = AsrModelArtifact(
                url = "http://127.0.0.1:${server.localPort}/model.tar.bz2",
                fileName = part.name.removeSuffix(".part"),
                expectedBytes = expectedBytes,
                expectedSha256 = expectedSha256,
                logTag = "FunAsrModelStoreTest",
            )
            AsrModelDownloader.fetch(part, artifact, OkHttpClient(), onProgress = {})
        }

        private fun readHeaders(input: java.io.InputStream): Map<String, String> {
            val text = StringBuilder()
            while (!text.endsWith("\r\n\r\n")) {
                val b = input.read()
                if (b < 0) break
                text.append(b.toChar())
            }
            return text.lineSequence()
                .drop(1) // 请求行
                .mapNotNull { line ->
                    val idx = line.indexOf(':')
                    if (idx <= 0) return@mapNotNull null
                    line.substring(0, idx).trim().lowercase() to line.substring(idx + 1).trim()
                }
                .toMap()
        }
    }
}
