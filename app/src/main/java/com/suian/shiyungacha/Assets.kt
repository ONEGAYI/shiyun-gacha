package com.suian.shiyungacha

import org.json.JSONObject
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** 移动端保留数值摄影轨道，而非逐帧底片。两个片段共享 F240，均按时间而非显示张数采样。 */
internal class Rail(
    data: ByteArray,
    private val first: Int = 0,
    last: Int = 249,
    val stride: Int = STRIDE,
) {
    companion object {
        const val STRIDE = 40
        const val ACTING = 93
    }
    val count = last - first + 1
    private val poses = FloatArray(count * stride)

    init {
        require(data.size == poses.size * 4)
        ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer().get(poses)
        require(poses.all { it.isFinite() })
    }

    fun sample(frame: Float, out: FloatArray) {
        val k = (frame - first).coerceIn(0f, count - 1f)
        val i = k.toInt()
        val a = i * stride
        val b = minOf(i + 1, count - 1) * stride
        val t = k - i
        for (j in 0 until stride) out[j] = poses[a+j] + (poses[b+j] - poses[a+j]) * t
    }
}

/** 仅用于 tools/art 离线导出器约定的单图集 GLB，不接收外部模型。 */
internal class StageMesh(
    val vertexCount: Int,
    val xyz: ByteBuffer,
    val uv: ByteBuffer,
    val indexCount: Int,
    val indices: ByteBuffer,
    val large: Boolean,
    val texture: ByteArray,
) {
    companion object {
        fun parse(bytes: ByteArray): StageMesh {
            val src = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
            require(src.remaining() >= 28 && src.int == 0x46546c67 && src.int == 2 && src.int == bytes.size)
            val size = src.int
            require(src.int == 0x4e4f534a && size in 1..(bytes.size - 28))
            val manifest = JSONObject(String(bytes,20,size,Charsets.UTF_8))
            src.position(20+size)
            val binSize = src.int
            require(src.int == 0x004e4942 && src.remaining() == binSize)
            val start = src.position()
            val views = manifest.getJSONArray("bufferViews")
            val attrs = manifest.getJSONArray("accessors")
            val primitives = manifest.getJSONArray("meshes").getJSONObject(0).getJSONArray("primitives")
            val mesh = primitives.getJSONObject(0)
            require(primitives.length() == 1 && mesh.optInt("mode",4) == 4)
            val props = mesh.getJSONObject("attributes")
            val position = attrs.getJSONObject(props.getInt("POSITION"))
            val uv = attrs.getJSONObject(props.getInt("TEXCOORD_0"))
            val index = attrs.getJSONObject(mesh.getInt("indices"))
            val count = position.getInt("count")
            val indexCount = index.getInt("count")
            val uint = index.getInt("componentType") == 5125
            require(position.getString("type")=="VEC3" && position.getInt("componentType")==5126)
            require(uv.getString("type")=="VEC2" && uv.getInt("componentType")==5126 && uv.getInt("count")==count)
            require(index.getString("type")=="SCALAR" && (uint || index.getInt("componentType")==5123))
            fun read(attribute: JSONObject, stride: Int): ByteBuffer {
                val view = views.getJSONObject(attribute.getInt("bufferView"))
                val n = attribute.getInt("count")
                val pitch = view.optInt("byteStride",stride)
                val pos = start + view.optInt("byteOffset",0) + attribute.optInt("byteOffset",0)
                val result = ByteBuffer.allocateDirect(n*stride).order(ByteOrder.LITTLE_ENDIAN)
                if (pitch == stride) result.put(bytes, pos, n*stride)
                else for (i in 0 until n) result.put(bytes,pos+pitch*i,stride)
                result.flip()
                return result
            }
            val img = manifest.getJSONArray("images").getJSONObject(0)
            val image = views.getJSONObject(img.getInt("bufferView"))
            val first = start + image.optInt("byteOffset",0)
            val data = bytes.copyOfRange(first, first + image.getInt("byteLength"))
            return StageMesh(count,read(position,12),read(uv,8),indexCount,
                read(index,if(uint) 4 else 2),uint,data)
        }
    }
}
