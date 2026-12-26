package com.suian.shiyungacha

import org.json.JSONObject

/** 每个摊位只声明自己的模型、环境、摆位与灯光；同一配方可连续使用任意次。 */
internal class Storefront(private val obj: JSONObject) {
    val hero = obj.getString("hero")
    val sides = obj.getString("sides")
    val horizon = obj.getString("horizon")
    val scale = obj.getDouble("scale").toFloat()
    val offset = obj.getDouble("offset").toFloat()
    val yaw = obj.getDouble("yaw").toFloat()
    val baseRadius = obj.getDouble("baseRadius").toFloat()
    val steamDepth = obj.getDouble("steamDepth").toFloat()
    val plume = vector("plume")
    val pigment = vector("pigment")
    val keyLight = vector("light")
    val accent = vector("accent")
    val sideShadow = vector("sideShadow")

    private fun vector(key: String): FloatArray {
        val triple = obj.getJSONArray(key)
        return FloatArray(3) { triple.getDouble(it).toFloat() }
    }

    companion object {
        fun read(text: String): Map<String,Storefront> {
            val root = JSONObject(text)
            return root.keys().asSequence().associateWith { Storefront(root.getJSONObject(it)) }
        }
    }
}
