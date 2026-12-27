package com.suian.shiyungacha

import android.graphics.Color
import android.widget.FrameLayout
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.core.graphics.Insets
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat

/** 只有独立审片沿用原来的沉浸取景；家庭版首装隐藏导航栏会弹出系统全屏教学。 */
internal fun deskFullscreenFlags(integrated: Boolean): Int? = if (integrated) null else 5894

@Suppress("DEPRECATION")
internal fun ComponentActivity.prepareDeskWindow(integrated: Boolean) {
    val flags = deskFullscreenFlags(integrated)
    if (flags != null) {
        window.decorView.systemUiVisibility = flags
    } else {
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(Color.TRANSPARENT)
        )
    }
}

internal fun deskPadding(bars: Insets, cutout: Insets, gestures: Insets): Insets =
    Insets.max(Insets.max(bars, cutout), gestures)

/** 背景、餐盘、画布和原生热区共享内容框。只扣已留白的边，食记仍能收到键盘的剩余高度。 */
internal fun FrameLayout.fitFamilyDesk() {
    setBackgroundColor(0xff103735.toInt())
    ViewCompat.setOnApplyWindowInsetsListener(this) { view, insets ->
        val safe = deskPadding(
            insets.getInsets(WindowInsetsCompat.Type.systemBars()),
            insets.getInsets(WindowInsetsCompat.Type.displayCutout()),
            insets.getInsets(WindowInsetsCompat.Type.mandatorySystemGestures())
        )
        view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
        insets.inset(safe.left, safe.top, safe.right, safe.bottom)
    }
}
