package com.suian.shiyungacha

import android.content.ClipData
import android.content.ClipboardManager
import android.os.Build
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class MainActivity : ComponentActivity() {
    private lateinit var theatre: Theatre

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT)
        )
        theatre = Theatre(applicationContext)
        setContent {
            MaterialTheme {
                var report by remember { mutableStateOf(false) }
                ShiyunHome(
                    stage = { market, draw, playing, reveal ->
                        if (playing) ClearStatusBar()
                        KitchenStage(theatre, market, draw, playing, reveal)
                    },
                    onReport = { report = true }
                )
                if (report) Report { report = false }
            }
        }
    }

    /** 演出时让出星光上沿；系统手势仍可唤出状态栏，跳过、返回或揭晓后恢复。 */
    @Composable private fun ClearStatusBar() {
        DisposableEffect(window) {
            // 导航栏保持系统原态，避免首次隐藏导航栏触发全屏引导，遮住影片和跳过按钮。
            val status=WindowInsetsCompat.Type.statusBars()
            val controller=WindowCompat.getInsetsController(window,window.decorView)
            controller.hide(status)
            onDispose { controller.show(status) }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        theatre.close()
    }
}

@Composable
private fun Report(close: () -> Unit) {
    val context = LocalContext.current
    val body by produceState<String?>(null, context) {
        value = withContext(Dispatchers.IO) { RunMeter.report(context) }
    }
    val clock = remember { DateTimeFormatter.ofPattern("HH:mm:ss").withZone(ZoneId.systemDefault()) }
    val report = body
    Sheet("演出性能记录", close, {
        if (report != null && report.contains("#")) {
            LacquerButton("复制记录", true) {
                context.getSystemService(ClipboardManager::class.java)
                    ?.setPrimaryClip(ClipData.newPlainText("食运降临 · 演出性能记录", report))
                if (Build.VERSION.SDK_INT < 33) Toast.makeText(context, "记录已复制", Toast.LENGTH_SHORT).show()
            }
        } else LacquerButton("知道了", true, close)
    }) {
        Text("本机最近 10 次演出 · 最新在前", fontSize = 16.sp, color = Ochre)
        Spacer(Modifier.height(9.dp))
        SelectionContainer {
            Column {
                for (part in (report ?: "正在读取…").split("\n\n")) {
                    val record = part.startsWith("#")
                    if (record) {
                        Box(Modifier.fillMaxWidth().height(1.dp).background(Ochre.copy(alpha = .32f)))
                        val headline = part.substringBefore('\n')
                        val id = headline.substringBefore(' ').removePrefix("#").toLongOrNull()
                        val title = if (id == null) headline else
                            clock.format(Instant.ofEpochMilli(id)) + " " + headline.substringAfter(' ')
                        Text(title, fontSize = 16.sp, color = Vermilion,
                            fontWeight = FontWeight.Bold, modifier = Modifier.padding(vertical = 9.dp))
                    }
                    Text(if (record) part.substringAfter('\n') else part,
                        fontSize = if (record) 16.sp else 15.sp, lineHeight = 24.sp,
                        color = if (record) Ink else Ochre)
                    Spacer(Modifier.height(13.dp))
                }
            }
        }
    }
}
