package com.suian.shiyungacha

import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import java.io.InputStream
import java.io.OutputStream

internal object MenuFiles {
    suspend fun export(context: Context, uri: Uri, menu: MealMenu, library: PackLibrary) =
        withContext(Dispatchers.IO) {
            val document = MenuDocument(context.cacheDir, uri.scheme)
            document.write({ context.contentResolver.openOutputStream(uri, "wt") }) { output ->
                MenuArchive.write(output, menu, library) { name ->
                    ensureActive()
                    DishPhoto.forExport(DishPhoto.folder(context), name)
                }
            }
        }

    suspend fun preview(context: Context, uri: Uri, catalog: List<Food>): MenuParcel =
        withContext(Dispatchers.IO) {
            val document = MenuDocument(context.cacheDir, uri.scheme)
            document.read({ context.contentResolver.openInputStream(uri) }) { file ->
                val parcel = MenuArchive.read(file, catalog)
                for (bytes in parcel.photos.values) {
                    ensureActive()
                    DishPhoto.verify(bytes)
                }
                parcel
            }
        }

    suspend fun install(context: Context, parcel: MenuParcel, commit: (MealMenu) -> Boolean): Boolean =
        withContext(Dispatchers.IO) {
            installPhotos(DishPhoto.folder(context), parcel, Dispatchers.Main.immediate, DishPhoto::reencode, commit)
        }

    /** 附件名只用作内存索引，文件名一律本地新建。菜单提交前所有新签面都由本次操作负责。 */
    suspend fun installPhotos(
        folder: File, parcel: MenuParcel, main: CoroutineDispatcher,
        encode: (ByteArray, OutputStream) -> Unit, commit: (MealMenu) -> Boolean,
    ): Boolean {
        val referenced = parcel.menu.dishes.mapNotNullTo(mutableSetOf()) { it.photo }
        if (referenced != parcel.photos.keys) throw MenuFileError("菜品和照片不对应，请重新导出")
        val files = mutableMapOf<String, File>()
        var committed = false
        try {
            for ((key, bytes) in parcel.photos) {
                currentCoroutineContext().ensureActive()
                files[key] = DishPhoto.writeNew(folder) { encode(bytes, it) }
            }
            val dishes = parcel.menu.dishes.map { dish ->
                dish.copy(photo = dish.photo?.let { files.getValue(it).name })
            }
            return withContext(main) {
                // 主线程提交后，切回 IO 的途中也可能取消。此时照片已归新菜单，不能回滚。
                committed = commit(parcel.menu.copy(dishes = dishes))
                committed
            }
        } finally {
            if (!committed) files.values.forEach { it.delete() }
        }
    }
}

/** 文件提供方可能不给长度，也可能只提供不能回退的管道。只解析本次的有界副本。 */
internal class MenuDocument(private val cache: File, scheme: String?) {
    init {
        if (scheme != ContentResolver.SCHEME_CONTENT) throw MenuFileError("请从系统文件中选择菜单")
    }

    private inline fun <T> staged(action: (File) -> T): T {
        val file = File.createTempFile("menu-", ".zip", cache)
        try {
            return action(file)
        } finally {
            file.delete()
        }
    }

    suspend fun <T> read(open: () -> InputStream?, parse: (File) -> T): T = staged { file ->
        val source = open() ?: throw MenuFileError("无法打开菜单文件，请重新选择")
        source.use { input -> file.outputStream().use { copy(input, it) } }
        currentCoroutineContext().ensureActive()
        parse(file)
    }

    /** 全部照片和归档都生成成功后，才让提供方打开目标文档。 */
    suspend fun write(open: () -> OutputStream?, generate: (OutputStream) -> Unit) = staged { file ->
        file.outputStream().buffered().use(generate)
        file.inputStream().use { input ->
            checkSize(input.channel.size())
            currentCoroutineContext().ensureActive()
            val target = open() ?: throw MenuFileError("无法保存菜单，请重新选择位置")
            target.use { copy(input, it) }
        }
    }

    private fun checkSize(length: Long) {
        if (length > MenuArchive.MAX_FILE_BYTES) throw MenuFileError("菜单文件不能超过 32 MiB")
    }

    private suspend fun copy(input: InputStream, output: OutputStream) {
        val buffer = ByteArray(32 * 1024)
        var total = 0L
        while (true) {
            currentCoroutineContext().ensureActive()
            val count = input.read(buffer)
            if (count < 0) return
            if (count == 0) throw MenuFileError("无法读取菜单文件，请重新选择")
            total += count
            checkSize(total)
            output.write(buffer, 0, count)
        }
    }
}
