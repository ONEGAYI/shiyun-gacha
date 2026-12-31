package com.suian.shiyungacha

import android.content.ContentResolver
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.OpenDocument
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember

/** 补齐只取当前缺少的餐品定义。签面差异、包名、作者地址都不是下载指令。 */
internal val MenuAvailability.missingIds: Set<String>
    get() = buildSet {
        for (group in missing + missingPresets) for (item in group.items) add(item.foodId)
    }

@Composable
internal fun MarketEntry(session: MarketSession, resolver: ContentResolver) {
    val picker = rememberLauncherForActivityResult(remember { OpenDocument() }) { uri ->
        if (uri == null) session.pickedZip(null)
        else session.pickedZip {
            if (uri.scheme != ContentResolver.SCHEME_CONTENT)
                throw PackError("请使用系统文件选择器打开本机的离线目录 ZIP。")
            resolver.openInputStream(uri)
        }
    }
    LaunchedEffect(session, session.needsPicker) {
        session.launchPicker { picker.launch(arrayOf("*/*")) }
    }
    FoodMarket(session.view, session)
}
