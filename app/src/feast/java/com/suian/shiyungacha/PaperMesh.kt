package com.suian.shiyungacha

/** 每张纸都是 UV 矩形。按四角深度内插三维边线，最后才除以深度，尖角处仍保留正确透视。 */
internal class PaperMesh(val columns: Int, val rows: Int) {
    val xy = FloatArray((columns+1)*(rows+1)*2)
    private val across = FloatArray(columns+1) { it.toFloat()/columns }
    private val xTerm = FloatArray(columns+1)
    private val yTerm = FloatArray(columns+1)
    private val depthTerm = FloatArray(columns+1)

    fun leaf(p: PaperSheet, face: Int) {
        var k = 0
        for (j in 0..rows) {
            val v = j.toFloat()/rows
            val a = (1-v)*p.depth(face,0)
            val b = (1-v)*p.depth(face,1)
            val c = v*p.depth(face,2)
            val d = v*p.depth(face,3)
            val x0 = a*p.x(face,0) + d*p.x(face,3)
            val x1 = b*p.x(face,1) + c*p.x(face,2)
            val y0 = a*p.y(face,0) + d*p.y(face,3)
            val y1 = b*p.y(face,1) + c*p.y(face,2)
            for (i in 0..columns) {
                val u = across[i]
                val z = (1-u)*(a+d) + u*(b+c)
                xy[k++] = ((1-u)*x0 + u*x1)/z
                xy[k++] = ((1-u)*y0 + u*y1)/z
            }
        }
    }

    /** 远山、窗格直立，桌面与近岸平放。近平面后方的画外角只延到画外，不能倒映回来。 */
    fun plane(
        p: PaperSheet, x: Float, y: Float, z: Float, width: Float, height: Float, vertical: Boolean
    ) {
        // 同一列的世界 x 相同，同一行的 y、z 相同。只复用乘积，不合并加项，
        // 以保持与灯笼、茶盏的逐点投影完全相同的浮点顺序。
        val m = p.values
        for (i in 0..columns) {
            val u = x+width*i/columns
            xTerm[i] = m[0]*u
            yTerm[i] = m[4]*u
            depthTerm[i] = m[8]*u
        }
        var k = 0
        for (j in 0..rows) {
            val v = height*j/rows
            val b = if (vertical) y else y-v
            val c = if (vertical) z-v else z
            val xb = m[1]*b
            val xc = m[2]*c
            val yb = m[5]*b
            val yc = m[6]*c
            val wb = m[9]*b
            val wc = m[10]*c
            for (i in 0..columns) {
                val w = depthTerm[i] + wb + wc + m[11]
                val pad = maxOf(0f, 8f-w)
                xy[k++] = (xTerm[i] + xb + xc + m[3] + 180f*pad)/(w+pad)
                xy[k++] = (yTerm[i] + yb + yc + m[7] + 320f*pad)/(w+pad)
            }
        }
    }

    companion object {
        fun project(m: FloatArray, x: Float, y: Float, z: Float, out: FloatArray, at: Int): Float {
            val w = m[8]*x + m[9]*y + m[10]*z + m[11]
            val pad = maxOf(0f, 8f-w)
            out[at] = (m[0]*x + m[1]*y + m[2]*z + m[3] + 180f*pad)/(w+pad)
            out[at+1] = (m[4]*x + m[5]*y + m[6]*z + m[7] + 320f*pad)/(w+pad)
            return w
        }
    }
}
