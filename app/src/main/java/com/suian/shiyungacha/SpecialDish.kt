package com.suian.shiyungacha

import com.google.android.filament.MaterialInstance
import com.google.android.filament.Scene

/** 仅在相应分镜构造。网格一次上传，重播与拖帧只改矩阵和光照参数。 */
internal class SpecialDish(gpu:Gpu,scene:Scene,cut:Int) {
    private class Piece(val node:Node,val paint:MaterialInstance) {
        private val model=FloatArray(16).apply { this[0]=1f;this[10]=1f;this[15]=1f }

        fun place(x:Float,y:Float,z:Float,height:Float=1f) {
            model[5]=height
            model[12]=x
            model[13]=y
            model[14]=z
            node.move(model)
        }
    }

    private val steamingBowl=cut==3
    private val pose=DishPose()
    private val pieces=ArrayList<Piece>(4)
    private val shadow:Piece?

    init {
        fun piece(mesh:DishMesh,part:Float):Piece {
            val paint=gpu.instance("special")
            paint.setParameter("part",part)
            paint.setParameter("grain",gpu.grain,gpu.tiled)
            val shape=gpu.shape(mesh.xyz,mesh.indices,mesh.uv)
            // 碗和肉末先写深度。前排蒸汽再覆盖碗口，后排仍由深度挡在碗后。
            val order=if (steamingBowl) 3 else if (part==0f) 5 else 6
            return Piece(gpu.node(scene,shape,paint,order,false),paint)
                .also { pieces.add(it) }
        }
        require(cut==2 || cut==3)
        if(cut==2) {
            for(i in DishMesh.buns.indices) piece(DishMesh.bun(i),1f)
            shadow=piece(DishMesh.shadow(),0f)
            // 略抬离青花釉面，以免共面闪烁。
            shadow.place(0f,.8946f,0f)
        } else {
            piece(DishMesh.bowl(),2f).place(0f,0f,0f)
            piece(DishMesh.egg(),3f).place(0f,0f,0f)
            piece(DishMesh.mince(),4f).place(0f,1.105f,0f)
            shadow=null
        }
    }

    @Suppress("UNUSED_PARAMETER")
    fun at(n:Float,seconds:Float,p:FloatArray) {
        // 撞镜时整碗已经摆好。笼盖离开时由真实的前景蒸汽揭开，不能在空屉上硬切。
        val visible=if(steamingBowl) n>=288f else {
            pose.at(n)
            pose.served
        }
        for(i in pieces.indices) {
            val part=pieces[i]
            part.node.show(visible)
            if(visible) part.paint.setParameter("shot",p[0],p[1],p[2],n)
        }
        if(visible && shadow!=null) {
            val lift=pose.lift
            shadow.paint.setParameter("lift",lift[0],lift[1],lift[2])
            for(i in DishMesh.buns.indices) {
                val center=DishMesh.buns[i]
                pieces[i].place(center.x,.894f+lift[i],center.z,pose.squash[i])
            }
        }
    }
}
