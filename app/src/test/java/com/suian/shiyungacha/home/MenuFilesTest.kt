package com.suian.shiyungacha

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.io.InputStream
import java.io.RandomAccessFile
import kotlin.coroutines.ContinuationInterceptor

class MenuFilesTest {
    @get:Rule val temp = TemporaryFolder()
    private val oldName = "9b9ae224-54e4-460e-8153-22c46372ae14.jpg"

    private fun parcel(vararg keys: String): MenuParcel {
        val dishes = keys.mapIndexed { i, key -> MenuDish("dish$i", "糖饼", photo = key) } +
            MenuDish("egg", "荷包蛋")
        return MenuParcel(
            MealMenu("copy", Meal.BREAKFAST, "上班路上", emptyList(), dishes),
            keys.associateWith { it.toByteArray() },
        )
    }

    @Test fun exportRejectsMissingOversizedAndIncompletePhotosBeforeDecoding() {
        assertThrows(MenuFileError::class.java) { DishPhoto.forExport(temp.root, oldName) }
        val file = temp.newFile(oldName)
        RandomAccessFile(file, "rw").use { it.setLength(2 * 1024 * 1024 + 1L) }
        assertThrows(MenuFileError::class.java) { DishPhoto.forExport(temp.root, oldName) }
        file.writeBytes(byteArrayOf(0xff.toByte(), 0xd8.toByte(), 1, 2, 3))
        val failure = assertThrows(MenuFileError::class.java) { DishPhoto.forExport(temp.root, oldName) }
        assertFalse(failure.message.orEmpty().contains(oldName))
        assertTrue(file.isFile)
    }

    @Test fun aLocalLookingNameCannotStandInForAnAttachment() {
        val old = temp.newFile(oldName).apply { writeText("原图") }
        val missing = parcel(oldName).copy(photos = emptyMap())
        assertThrows(MenuFileError::class.java) {
            runBlocking {
                MenuFiles.installPhotos(temp.root, missing, Dispatchers.Unconfined, { _, _ -> error("不能读本地") }) {
                    error("缺签面不能提交")
                }
            }
        }
        assertEquals("原图", old.readText())
    }

    @Test fun failedSecondPhotoRollsBackThePartialAndCompletedOnesButNotAnOldPhoto() {
        val old = temp.newFile(oldName).apply { writeText("原图") }
        val input = parcel("photos/1.jpg", "photos/2.jpg")
        var written = 0
        assertThrows(IOException::class.java) {
            runBlocking {
                MenuFiles.installPhotos(temp.root, input, Dispatchers.Unconfined, { bytes, output ->
                    output.write(bytes)
                    if (++written == 2) throw IOException("磁盘满")
                }) { error("未写完不能保存菜单") }
            }
        }
        assertEquals(2, written)
        assertEquals(listOf(old), temp.root.listFiles()!!.toList())
        assertEquals("原图", old.readText())
    }

    @Test fun installReencodesEachAttachmentOnceAndCommitsOnlyFreshPrivateNames() = runBlocking {
        val old = temp.newFile(oldName).apply { writeText("旧桌") }
        val input = parcel(oldName, oldName, "photos/2.jpg")
        val main = coroutineContext[ContinuationInterceptor] as CoroutineDispatcher
        val mainThread = Thread.currentThread()
        var calls = 0
        val ok = withContext(Dispatchers.IO) {
            MenuFiles.installPhotos(temp.root, input, main, { bytes, output ->
                output.write("新签面:".toByteArray())
                output.write(bytes)
            }) { menu ->
                calls++
                assertSame(mainThread, Thread.currentThread())
                val (first, second, other, plain) = menu.dishes
                assertEquals(first.photo, second.photo)
                assertNotEquals(first.photo, other.photo)
                assertNull(plain.photo)
                for ((dish, key) in listOf(first to oldName, other to "photos/2.jpg")) {
                    val photo = DishPhoto.resolve(temp.root, dish.photo)!!
                    assertNotEquals(old, photo)
                    assertEquals("新签面:$key", photo.readText())
                }
                true
            }
        }
        assertTrue(ok)
        assertEquals(1, calls)
        assertEquals(oldName, input.menu.dishes.first().photo)
        assertEquals("旧桌", old.readText())
        assertEquals(3, temp.root.list()!!.size)
    }

    @Test fun callerMayRetryAfterCommitRejectionOrExceptionWithoutLeakingPhotos() {
        val input = parcel("photos/1.jpg")
        fun attempt(commit: (MealMenu) -> Boolean) = runBlocking {
            MenuFiles.installPhotos(temp.root, input, Dispatchers.Unconfined,
                { bytes, output -> output.write(bytes) }, commit)
        }
        assertFalse(attempt { false })
        assertTrue(temp.root.list()!!.isEmpty())
        assertThrows(IllegalStateException::class.java) { attempt { error("提交失败") } }
        assertTrue(temp.root.list()!!.isEmpty())
        assertTrue(attempt { true })
        assertEquals(1, temp.root.list()!!.size)
    }

    @Test fun cancellationRollsBackBeforeCommitButKeepsAlreadyCommittedPhotos() = runBlocking {
        val input = parcel("photos/1.jpg")
        val main = coroutineContext[ContinuationInterceptor] as CoroutineDispatcher
        val before = launch(Dispatchers.IO) {
            MenuFiles.installPhotos(temp.root, input, main, { bytes, output ->
                output.write(bytes)
                cancel()
            }) { error("已取消不应提交") }
        }
        before.join()
        assertTrue(before.isCancelled)
        assertTrue(temp.root.list()!!.isEmpty())
        val after = launch(Dispatchers.IO) {
            MenuFiles.installPhotos(temp.root, input, main, { bytes, output -> output.write(bytes) }) {
                cancel()
                true
            }
        }
        after.join()
        assertTrue(after.isCancelled)
        assertEquals(1, temp.root.list()!!.size)
    }

    @Test fun onlySystemDocumentsAreAcceptedAndPreviewAndExportUseShortLivedCopies() {
        for (scheme in listOf(null, "", "file", "android.resource", "https")) {
            assertThrows(MenuFileError::class.java) { MenuDocument(temp.root, scheme) }
        }
        val document = MenuDocument(temp.root, "content")
        val bytes = "早餐".toByteArray()
        val result = ByteArrayOutputStream()
        runBlocking {
            document.write({ result }) { it.write(bytes) }
            assertTrue(temp.root.list()!!.isEmpty())
            val preview = document.read({ result.toByteArray().inputStream() }) { it.readBytes() }
            assertArrayEquals(bytes, preview)
        }
        assertTrue(temp.root.list()!!.isEmpty())
    }

    @Test fun cancellationDuringStagingNeverOpensTheTargetOrParsesTheCopy() = runBlocking {
        val document = MenuDocument(temp.root, "content")
        val export = launch {
            document.write({ error("已取消不应打开目标文档") }) {
                it.write(1)
                cancel()
            }
        }
        export.join()
        assertTrue(export.isCancelled)
        val preview = launch {
            val source = object : ByteArrayInputStream(byteArrayOf(1)) {
                override fun close() { cancel() }
            }
            document.read({ source }) { error("已取消不应解析") }
        }
        preview.join()
        assertTrue(preview.isCancelled)
        assertTrue(temp.root.list()!!.isEmpty())
    }

    @Test fun noDestinationIsOpenedWhenPhotoOrArchiveGenerationFails() {
        val document = MenuDocument(temp.root, "content")
        assertThrows(MenuFileError::class.java) {
            runBlocking {
                document.write({ error("不能提前截断原文件") }) {
                    it.write(1)
                    throw MenuFileError("照片缺失")
                }
            }
        }
        assertTrue(temp.root.list()!!.isEmpty())
    }

    @Test fun providerCloseFailureIsNotReportedAsACompletedExport() {
        val document = MenuDocument(temp.root, "content")
        val failed = object : ByteArrayOutputStream() {
            override fun close() = throw IOException("存储空间不足")
        }
        assertThrows(IOException::class.java) {
            runBlocking { document.write({ failed }) { it.write(1) } }
        }
        assertEquals(1, failed.size())
        assertTrue(temp.root.list()!!.isEmpty())
    }

    @Test fun oversizedDocumentIsStoppedBeforeParsingAndThePrivateCopyIsDiscarded() {
        val source = object : InputStream() {
            var left = 32 * 1024 * 1024 + 1
            var closed = false
            override fun read(): Int = error("应分块读取")
            override fun read(buffer: ByteArray, off: Int, len: Int): Int {
                if (left == 0) return -1
                return minOf(left, len).also { left -= it }
            }
            override fun close() { closed = true }
        }
        val document = MenuDocument(temp.root, "content")
        assertThrows(MenuFileError::class.java) {
            runBlocking { document.read({ source }) { fail("超限文件不应解析") } }
        }
        assertTrue(source.closed)
        assertTrue(temp.root.list()!!.isEmpty())
    }
}
