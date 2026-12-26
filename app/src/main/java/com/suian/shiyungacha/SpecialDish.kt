package com.suian.shiyungacha

import com.google.android.filament.MaterialInstance
import com.google.android.filament.Scene

/** 不单独排戏。食物由共同的青花碟承托，组件的坐标均相对碟心。 */
internal class SpecialDish(gpu:Gpu,scene:Scene,dish:DishReveal) {
    private class Piece(val node:Node,val paint:MaterialInstance,
                        val dx:Float,val dy:Float,val dz:Float,scale:Float,val onPlate:Boolean) {
        private val model=FloatArray(16).apply { this[0]=scale;this[5]=scale;this[10]=scale;this[15]=1f }

        fun place(pose:DishPose) {
            model[12]=pose.x+dx
            model[13]=pose.floor+dy+(if(onPlate) 0f else pose.lift)
            model[14]=pose.z+dz
            node.move(model)
            paint.setParameter("origin",pose.x,pose.lift,pose.z)
        }
    }

    private val pose=DishPose()
    private val pieces=ArrayList<Piece>(4)
    val lift get()=pose.lift
    // 0：已有独立包底阴影；2：在共享瓷碟上画碗底影。
    val plateShadow=if (dish==DishReveal.BUNS) 0f else 2f

    init {
        fun piece(mesh:DishMesh,part:Float,x:Float=0f,y:Float=0f,z:Float=0f,scale:Float=1f) {
            val paint=gpu.instance("special")
            paint.setParameter("part",part)
            paint.setParameter("grain",gpu.grain,gpu.tiled)
            val shape=gpu.shape(mesh.xyz,mesh.indices,mesh.uv)
            val shadow=part==0f
            val node=gpu.node(scene,shape,paint,if(shadow) 3 else 4,false)
            pieces.add(Piece(node,paint,x,y,z,scale,shadow))
        }
        when (dish) {
            DishReveal.TEA_EGG -> error("茶叶蛋由原场景模型绘制")
            DishReveal.BUNS -> {
                for((i,center) in DishMesh.buns.withIndex()) {
                    piece(DishMesh.bun(i),1f,x=center.x,z=center.z)
                }
                piece(DishMesh.shadow(),0f,y=.0006f)
            }
            DishReveal.CUSTARD -> {
                // 碗足在原网格 y=.860，肉末以蛋面 y=1.105 为零。保留右后碟沿供筷尖接触。
                val scale=.78f
                piece(DishMesh.bowl(),2f,y=-.86f*scale,scale=scale)
                piece(DishMesh.egg(),3f,y=-.86f*scale,scale=scale)
                piece(DishMesh.mince(),4f,y=(1.105f-.86f)*scale,scale=scale)
            }
        }
    }

    fun at(n:Float,p:FloatArray) {
        pose.at(n,p)
        for(i in pieces.indices) {
            val part=pieces[i]
            part.node.show(pose.served)
            if(pose.served) {
                part.place(pose)
                part.paint.setParameter("shot",p[0],p[1],p[2],n)
            }
        }
    }
}
