package com.suian.shiyungacha

/**
 * 屏幕坐标与食签墙一致，宽 360。x、y 是盘底中心的投影，盘面直径为一个模型单位。
 * width 是盘底处每单位投影宽度，lift 是盘底与桌面投影的垂直距离（非比率）。
 * pitch 是相机向下的俯角，其余角度是菜盘姿态；全用度。depth 为相机到盘底的距离（盘径）。
 */
internal data class TrayPose(
    val x: Float, val y: Float, val width: Float,
    val pitch: Float, val yaw: Float, val roll: Float, val tip: Float,
    val depth: Float, val lift: Float, val opacity: Float, val land: Float,
    val lagX: Float = 0f, val lagZ: Float = 0f,
    val sceneWeight: Float = 0f, // 1 为整幅场景光轴，0 为各餐位局部光轴
    val sceneHeight: Float = 800f // 笼内、午餐填满窗口；居中不拉伸的晚餐用实际窗口高
)

/** 排序从远到近。每个实例绑定一份完整模型，食品局部惯性位移以直径为单位。 */
internal data class TrayItem(val key: String, val pose: TrayPose)
