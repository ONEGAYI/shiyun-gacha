package com.suian.shiyungacha

import kotlinx.coroutines.*
import java.io.InputStream

/** 本机资源包与离线目录都可能来自阻塞的文件管道，不能等下一块数据到了才响应取消。 */
internal fun <T> CoroutineScope.readWhileActive(stream: InputStream, read: (InputStream) -> T): T {
    val closer = launch(start = CoroutineStart.UNDISPATCHED) {
        try { awaitCancellation() } finally { stream.close() }
    }
    try {
        ensureActive()
        return read(stream)
    } finally {
        closer.cancel()
    }
}
