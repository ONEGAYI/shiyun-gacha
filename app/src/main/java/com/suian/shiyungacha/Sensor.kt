package com.suian.shiyungacha

/** 把演员局部锚点经表演矩阵投到 V12 的 720×1600 传感器。光圈不另走一条屏幕轨迹。 */
internal object Sensor {
    fun project(pose: FloatArray, index:Int, x:Float, y:Float, z:Float, out:FloatArray) {
        val o=13+index*16
        fun component(i:Int) = pose[o+i]*x + pose[o+4+i]*y + pose[o+8+i]*z + pose[o+12+i] - pose[i]
        val dx=component(0)
        val dy=component(1)
        val dz=component(2)
        fun dot(i:Int) = dx*pose[i]+dy*pose[i+1]+dz*pose[i+2]
        val depth=-dot(9)
        val k=pose[12]/maxOf(.025f,depth)
        out[0]=360f+k*dot(3)
        out[1]=800f-k*dot(6)
        out[2]=depth
    }
}
