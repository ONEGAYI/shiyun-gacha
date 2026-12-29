package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs

/** firstIndex 和 indexCount 都以索引为单位。只有 mapped 的槽才有自己的 UV。 */
internal data class TraySlot(
    val name: String, val layout: String?, val firstIndex: Int, val indexCount: Int, val mapped: Boolean,
)

/** 包校验和渲染共享一次格式定义。TR01 尾随整张 PNG，TR02 尾随槽表，图片另存。 */
internal class TrayGLMesh(
    val vertices: ByteBuffer, val indices: ByteBuffer, val textureOffset: Int = 0,
    val slots: List<TraySlot> = emptyList(),
) {
    val indexCount = indices.remaining() / 4

    companion object {
        const val STRIDE = 14 * 4
        private val namePattern = Regex(PackSchema.SEG)

        private fun readSlots(input: ByteBuffer, count: Int, total: Int): List<TraySlot> {
            require(count in 1..16) { "材质槽须为 1 至 16 个" }
            val names = mutableSetOf<String>()
            fun length() = input.get().toInt() and 255
            fun label(n: Int) = ByteArray(n).also { input.get(it) }.decodeToString(throwOnInvalidSequence = true)
            var first = 0
            val slots = List(count) {
                require(input.remaining() >= 7) { "材质槽记录不完整" }
                val size = input.int
                val a = length()
                val b = length()
                val uv = length()
                require(size in 3..(total - first) && size % 3 == 0 && a + b <= input.remaining() && uv <= 1) {
                    "材质槽范围或长度错误"
                }
                val name = label(a)
                val layout = if (b == 0) null else label(b)
                require(namePattern.matches(name) && names.add(name)) { "材质槽名无效或重复" }
                require(layout == null || uv == 1 && layout == layout.trim() && layout.isNotEmpty() &&
                    layout.none { it.isISOControl() || it == '\u2028' || it == '\u2029' }) { "材质槽 $name 布局错误" }
                TraySlot(name, layout, first, size, uv == 1).also { first += size }
            }
            require(!input.hasRemaining() && first == total) { "材质槽须覆盖全部面且无多余数据" }
            return slots
        }

        fun read(bytes: ByteArray): TrayGLMesh {
            fun slice(start: Int, size: Int) = ByteBuffer.wrap(bytes, start, size)
                .slice().order(ByteOrder.LITTLE_ENDIAN)
            require(bytes.size >= 16) { "模型文件头不完整" }
            val version = String(bytes, 0, 4, Charsets.US_ASCII)
            require(version == "TR01" || version == "TR02") { "请使用 TR01 或 TR02 模型" }
            val header = slice(0, 16)
            val n = header.getInt(4)
            val m = header.getInt(8)
            val tail = header.getInt(12)
            require(n in 3..65535 && m in 3..225000 && m % 3 == 0) { "最多 65535 点、75000 个三角面" }
            val end = 16 + n * STRIDE + m * 4
            require(end <= bytes.size) { "模型长度错误" }
            val slots = if (version == "TR02") readSlots(slice(end, bytes.size - end), tail, m) else {
                require(tail in 0..4*1024*1024 && end + tail == bytes.size) { "TR01 图集长度错误或超过 4 MiB" }
                emptyList()
            }
            val vertices = slice(16, n * STRIDE)
            val indices = slice(16 + n * STRIDE, m * 4)
            val ids = indices.asIntBuffer()
            for (i in 0 until m) require(ids[i] in 0 until n) { "模型索引越界：$i" }
            return TrayGLMesh(vertices, indices, if (slots.isEmpty()) end else bytes.size, slots)
        }
    }

    /** 仅在安装/重建库时检查外部网格。已验的私有副本上传时只需检查边界和索引。 */
    fun verifyGeometry() {
        val v = FloatArray(vertices.remaining() / 4)
        vertices.asFloatBuffer().get(v)
        val used = BooleanArray(v.size / 14)
        var x0 = 1f; var x1 = -1f
        var z0 = 1f; var z1 = -1f
        var bottom = 1f
        for (i in v.indices step 14) {
            for (k in i until i + 14) require(v[k].isFinite()) { "模型含非有限值" }
            val x = v[i]; val y = v[i + 1]; val z = v[i + 2]
            x0 = minOf(x0, x); x1 = maxOf(x1, x)
            z0 = minOf(z0, z); z1 = maxOf(z1, z)
            bottom = minOf(bottom, y)
            require(y in -.00001f.. .65001f && (y > .00001f || v[i + 11] == 0f)) { "高度越界或底足可移动" }
            val nx = v[i + 3].toDouble(); val ny = v[i + 4].toDouble(); val nz = v[i + 5].toDouble()
            require(nx*nx + ny*ny + nz*nz in .99..1.01) { "模型法线未归一化" }
            for (k in i + 6..i + 11) require(v[k] in 0f..1f) { "模型材质或活动权重越界" }
            val u = v[i + 12]; val t = v[i + 13]
            require(if (u < 0f) u >= -1f && t in -1f..1f else u <= 1f && t in 0f..1f) { "模型 UV 越界" }
        }
        require(abs(bottom) <= .00001f && abs(x0+x1) <= .0001f && abs(z0+z1) <= .0001f &&
            abs(maxOf(x1-x0, z1-z0) - 1f) <= .0001f) { "模型应居中、底足落在 Y=0、直径为 1" }

        val ids = indices.asIntBuffer()
        var slot = slots.firstOrNull()
        var next = 1
        for (i in 0 until indexCount step 3) {
            if (slot != null && i >= slot.firstIndex + slot.indexCount) slot = slots[next++]
            val a = ids[i]; val b = ids[i+1]; val c = ids[i+2]
            used[a] = true; used[b] = true; used[c] = true
            val motion = v[a*14+11]
            val uv = v[a*14+12] >= 0f
            require(motion == v[b*14+11] && motion == v[c*14+11]) { "同一面不能混用活动权重" }
            require((slot == null || uv == slot.mapped) &&
                uv == (v[b*14+12] >= 0f) && uv == (v[c*14+12] >= 0f)) { "材质槽与面 UV 不符" }
            require(hasArea(v, a*14, b*14, c*14)) { "存在零面积三角形" }
        }
        require(used.all { it }) { "请删除未使用的顶点" }
    }

    private fun hasArea(v: FloatArray, a: Int, b: Int, c: Int): Boolean {
        val x = v[b].toDouble() - v[a]; val y = v[b+1].toDouble() - v[a+1]; val z = v[b+2].toDouble() - v[a+2]
        val u = v[c].toDouble() - v[a]; val w = v[c+1].toDouble() - v[a+1]; val t = v[c+2].toDouble() - v[a+2]
        return x*w != y*u || y*t != z*w || z*u != x*t
    }
}
