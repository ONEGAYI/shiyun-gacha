package com.suian.shiyungacha

/** 所有画层共用同一份餐位快照。openingMs 为空即停在桌上：恢复、跳过和正常落定完全相同。 */
internal class Serving(
    lens: BasketLens?, wall: List<String>, height: Float, openingMs: Float?, userScroll: Float,
    swap: Int = -1, old: String = "", exchangeMs: Float = 0f, noon: NoonLens? = null,
    gust: GustFrame? = null
) {
    data class Place(
        val index: Int,
        val seat: PlaceSettings.Seat,
        val item: TrayItem?,
        val incoming: Boolean
    )

    val layout=PlaceSettings(wall.size,height)
    val scroll=if(openingMs==null) userScroll.coerceIn(0f,layout.limit) else follow(openingMs,wall.size)
    val places: List<Place>
    val items: List<TrayItem>

    init {
        val n=wall.size
        val t=openingMs ?: TableService.span(n)
        val visible=ArrayList<Place>()
        val trays=ArrayList<TrayItem>()
        var changing: TrayItem?=null
        for(i in wall.indices) {
            val seat=layout.seat(i,scroll)
            val (x,y,w)=seat
            if(seat.caption+60f<0 || y-w>height) continue
            val outgoing=if(i==swap) TableService.exchange(exchangeMs,true,x,y,w,height) else null
            val leaving=outgoing!=null && outgoing.opacity>0f
            val pose=when {
                leaving -> checkNotNull(outgoing)
                i==swap -> TableService.exchange(exchangeMs,false,x,y,w,height)
                i==0 && openingMs!=null && gust!=null -> gust.carry(t,height,seat,n)
                else -> {
                    val hand=TableService.serve(t,i,n,x,y,w,height)
                    when {
                        i!=0 || openingMs==null -> hand
                        noon!=null -> noon.carry(t,height,hand)
                        lens!=null -> lens.carry(t,height,hand)
                        else -> hand
                    }
                }
            }
            val item=if(pose!=null && pose.opacity>0f) TrayItem(if(leaving) old else wall[i],pose) else null
            visible.add(Place(i,seat,item,!leaving && (i==swap || openingMs!=null)))
            if(item!=null) {
                if(i==swap) changing=item else trays.add(item)
            }
        }
        // 正在撤换的盘在邻盘前方经过；无论何时都不叠画同格的新旧两份。
        changing?.let { trays.add(it) }
        places=visible
        items=trays
    }

    private fun follow(ms: Float,n: Int):Float {
        if(layout.limit<=0f)return 0f
        var previous=0f
        for(i in 1 until n) {
            val hit=TableService.hit(i,n)
            val dest=layout.follow(i)
            if(hit>ms){
                val period=hit-TableService.hit(i-1,n)
                val u=((ms-hit+.91f*period)/(.69f*period)).coerceIn(0f,1f)
                return previous+(dest-previous)*(u*u*(3-2*u))
            }
            previous=dest
        }
        return previous
    }
}

/** 仅给刚触桌的那一次采样配声。跳过、回到前台和静态重绘不补敲。 */
internal class Touchdowns {
    private var latest=-1
    fun strike(place: Serving.Place):Boolean {
        val land=place.item?.pose?.land ?: return false
        if(!place.incoming || place.index<=latest || land<=0f)return false
        latest=place.index
        return land<.42f
    }
}
