package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TrayGLCameraTest {
    private val p = TrayPose(180f, 500f, 150f, 30f, 0f, 0f, 0f, 2f, 0f, 1f, 0f)
    private val camera = TrayGLCamera()

    // 把送入 GLSL 的列主序矩阵用于齐次坐标，检查最终 360 宽屏幕坐标与深度。
    private fun screen(x: Float, y: Float, z: Float, height: Float = 800f): FloatArray {
        val e = camera.eye
        val c = camera.clip
        fun eye(i: Int) = e[i] * x + e[i + 3] * y + e[i + 6] * z
        fun clip(i: Int) = c[i] * eye(0) + c[i + 4] * eye(1) + c[i + 8] * eye(2) + c[i + 12]
        return floatArrayOf((1f + clip(0) / clip(3)) * 180f, (1f - clip(1) / clip(3)) * height / 2,
            clip(2) / clip(3))
    }

    @Test fun cameraKeepsTheAnchorAndSeparatesNearFromFar() {
        camera.set(p, 800f)
        val near = screen(.2f, 0f, .4f)
        val far = screen(.2f, 0f, -.4f)
        assertEquals(255f, screen(.5f, 0f, 0f)[0], .001f)
        assertEquals(216.285f, near[0], .01f)
        assertEquals(536.285f, near[1], .01f)
        assertTrue(far[0] in 180f..210f && far[1] in 470f..500f)
        assertTrue(near[2] < far[2] && near[2] > -1f && far[2] < 1f)
        assertTrue(screen(0f, .1f, 0f)[1] < 500f)

        camera.set(p.copy(x = 93f, y = 262f, depth = 1.65f, yaw = 38f, tip = 9f, roll = -6f), 640f)
        val foot = screen(0f, 0f, 0f, 640f)
        assertEquals(93f, foot[0], .001f)
        assertEquals(262f, foot[1], .001f)
    }

    @Test fun positiveAnglesTurnTheFrontRightAndDownAndRaiseTheRightRim() {
        camera.set(p.copy(yaw = 90f), 800f)
        assertEquals(255f, screen(0f, 0f, .5f)[0], .001f)
        camera.set(p.copy(tip = 15f), 800f)
        assertTrue(screen(0f, 0f, .4f)[1] > 545f)
        assertEquals(.5f, camera.plane[5], .001f) // 桌面不跟着盘子前倾
        camera.set(p.copy(roll = 12f), 800f)
        assertTrue(screen(.5f, 0f, 0f)[1] < 490f)
    }
}
