package com.suian.shiyungacha

import android.content.Context
import android.graphics.*
import android.text.TextPaint
import android.text.TextUtils
import kotlin.math.*

/** 窗光和桌面在三维层之下，食器与热气共享同一个盘底锚点。 */
internal class FeastArt(private val context:Context, private val library:PackLibrary?){
    private lateinit var c:Canvas
    private lateinit var desk:FeastDesk
    private val state get()=desk.state
    private val p=Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val path=Path()
    private val r=RectF()
    private val fx=FeastInk()
    private val cream=0xffffefcb.toInt()
    private val gold=0xffefc584.toInt()
    private val ink=0xff412d21.toInt()
    private val cinnabar=0xffaf301e.toInt()
    private val silk=0xfff7e7ca.toInt()
    private val jade=0xff113238.toInt()
    private val red=0xff922615.toInt()
    private val heavy=Typeface.create("sans-serif-medium",Typeface.NORMAL)
    private val labels=mutableMapOf<String,Bitmap>()
    private val detailPaint=TextPaint(Paint.ANTI_ALIAS_FLAG).apply { textSize=13f }
    private val lacquer=context.assets.open("feast/lacquer.jpg").use {
        checkNotNull(BitmapFactory.decodeStream(it))
    }
    private var items=emptyList<TrayItem>()
    private var film:FilmFrame?=null
    private var clipTop=0f
    private var clipBottom=0f
    private var h=800f
    private var now=0L
    private val t get()=desk.seconds
    private fun image(path:String):Bitmap=context.assets.open("feast/$path.png").use {
        checkNotNull(BitmapFactory.decodeStream(it)) { path }
    }
    private fun mark(key:String)=labels.getOrPut(key) {
        val face=DishCard.face(key)
        val foodId=face?.foodId
        if(library!=null && foodId!=null) {
            try {
                library.lettering(foodId, face.title)?.let { data ->
                    PackImage.decode(data, 512)?.let { return@getOrPut it }
                }
            } catch (_: java.io.IOException) {
                // 已装文件临时不可读时仍显示原菜名。
            }
        }
        val name=face?.title
        if(name==null) image("ink/$key") else {
            // 签面跟食器走三维管线；这里仅为格下题名生成一次透明字模。
            val font=TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
                typeface=Typeface.create(Typeface.SERIF,Typeface.BOLD)
                color=Color.WHITE
                textSize=64f
            }
            val shown=TextUtils.ellipsize(name,font,64f*10,TextUtils.TruncateAt.END).toString()
            val width=ceil(font.measureText(shown)).toInt()+8
            val height=ceil(font.descent()-font.ascent()).toInt()+4
            Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888).also {
                Canvas(it).drawText(shown,4f,2f-font.ascent(),font)
            }
        }
    }
    fun prime(keys:List<String>) { keys.forEach { mark(it) } }
    private fun ease(v:Float):Float{val s=v.coerceIn(0f,1f);return s*s*(3-2*s)}
    private fun alpha(col:Int,a:Float)=Color.argb((Color.alpha(col)*a.coerceIn(0f,1f)).roundToInt(),
        Color.red(col),Color.green(col),Color.blue(col))
    private fun color(col:Int,stroke:Float=0f) {
        p.shader=null
        p.colorFilter=null
        p.color=col
        p.strokeWidth=stroke
        p.style=if(stroke>0f) Paint.Style.STROKE else Paint.Style.FILL
        p.strokeCap=Paint.Cap.ROUND
    }
    private fun line(x:Float,y:Float,X:Float,Y:Float,col:Int,w:Float=1f){
        color(col,w)
        c.drawLine(x,y,X,Y,p)
    }
    private fun rect(x:Float,y:Float,w:Float,ht:Float,rad:Float,col:Int,stroke:Float=0f){
        color(col,stroke)
        c.drawRoundRect(x-w/2,y-ht/2,x+w/2,y+ht/2,rad,rad,p)
    }
    private fun txt(s:String,x:Float,y:Float,size:Float,col:Int,bold:Boolean=false,align:Paint.Align=Paint.Align.CENTER) {
        color(col)
        p.typeface=if(bold) heavy else Typeface.DEFAULT
        p.textSize=size
        p.textAlign=align
        c.drawText(s,x,y-(p.ascent()+p.descent())*.5f,p)
    }
    private fun brush(s:String,x:Float,y:Float,w:Float,col:Int,maxH:Float=70f) {
        val b=mark(s)
        val width=min(w,maxH*b.width/b.height)
        val ht=width*b.height/b.width
        color(Color.WHITE)
        p.alpha=Color.alpha(col)
        p.colorFilter=PorterDuffColorFilter(col or -0x1000000,PorterDuff.Mode.SRC_IN)
        r.set(x-width/2,y-ht/2,x+width/2,y+ht/2)
        c.drawBitmap(b,null,r,p)
        p.colorFilter=null
    }
    private fun shade(top:Float,end:Float,a:Int,b:Int) {
        color(Color.WHITE)
        p.shader=LinearGradient(0f,top,0f,end,a,b,Shader.TileMode.CLAMP)
        c.drawRect(0f,top,360f,end,p)
        p.shader=null
    }
    private fun glow(x:Float,y:Float,rx:Float,ry:Float,col:Int) {
        c.save()
        c.translate(x,y)
        c.scale(rx,ry)
        color(Color.WHITE)
        p.shader=RadialGradient(0f,0f,1f,col,alpha(col,0f),Shader.TileMode.CLAMP)
        c.drawCircle(0f,0f,1f,p)
        c.restore()
        p.shader=null
    }
    private fun diamond(x:Float,y:Float,w:Float,col:Int){
        c.save()
        c.rotate(45f,x,y)
        rect(x,y,w,w,0f,col)
        c.restore()
    }
    private fun ribbon(x:Float,y:Float,w:Float,ht:Float,name:String,primary:Boolean=true,lettering:Boolean=true){
        val a=if(primary)0xffc84326.toInt() else 0xff24494a.toInt()
        val b=if(primary)0xff962110.toInt() else 0xff123335.toInt()
        rect(x,y+3f,w,ht,ht/2,0x440f0902)
        color(Color.WHITE)
        p.shader=LinearGradient(0f,y-ht/2,0f,y+ht/2,a,b,Shader.TileMode.CLAMP)
        c.drawRoundRect(x-w/2,y-ht/2,x+w/2,y+ht/2,ht/2,ht/2,p)
        rect(x,y,w-1,ht-1,ht/2,gold,1f)
        rect(x,y,w-8,ht-8,ht/2,alpha(gold,.57f),.6f)
        if(lettering) brush(name,x,y,min(w*.63f,136f),cream,ht*.5f)
        else txt(name,x,y,18f,cream,true)
        for(d in listOf(1f,-1f)){
            diamond(x+d*(w/2-ht*.48f),y,4f,gold)
            if(w>200f) line(x+d*(w/2-ht*.62f),y,x+d*83f,y,alpha(gold,.6f),.6f)
        }
    }
    private fun cartouche(x:Float,y:Float,label:String,col:Int=cream){
        rect(x,y,22f,31f,4f,cinnabar)
        rect(x,y,18f,27f,3f,alpha(gold,.78f),.7f)
        txt(label.substring(0,1),x,y-6f,10.7f,col,true)
        txt(label.substring(1),x,y+6f,10.7f,col,true)
    }
    private fun dots(k:Float) {
        if(k<=0f)return
        for(i in 0..26){
            val x=(i*151.7f+19f+4f*sin(t*1.3f+i))%360f
            val y=h-((i*79f+t*(7+i%4*3))%(h+8))
            color(alpha(0xffffdf95.toInt(),k*(.3f+.26f*sin(t*2f+i))))
            c.drawCircle(x,y,.5f+(i%5)*.19f,p)
        }
    }
    private fun arc(x:Float,y:Float,rad:Float,from:Float,span:Float,col:Int,stroke:Float=1f) {
        r.set(x-rad,y-rad,x+rad,y+rad)
        color(col,stroke)
        c.drawArc(r,from,span,false,p)
    }
    private fun trim(y:Float,w:Float,col:Int){
        for(side in listOf(-1,1)){
            line(180f+side*w,y,180f+side*148f,y,col,.6f)
            diamond(180f+side*w,y,3f,col)
            diamond(180f+side*154f,y,2.5f,col)
        }
    }
    private fun topTag(x:Float,y:Float,name:String,act:()->Unit){
        rect(x,y,76f,32f,16f,0x88203131.toInt())
        rect(x,y,75f,31f,16f,alpha(cream,.62f),.7f)
        txt(name,x+9,y,12.5f,cream,true)
        val l=x-20
        for(i in -1..1)line(l-5,y+i*4,l+5,y+i*4,cream,1.2f)
        desk.action(name,x,y,80f,42f,act)
    }
    private fun home(){
        val base=h-295f
        shade(0f,base*.72f,0xb4142633.toInt(),0x00172c41)
        shade(base-125f,base+6,0x00233b39,0x8e2d201a.toInt())
        glow(75f,113f,142f,125f,0x56342215)
        val y=73f
        brush("home",107f,y+2,168f,0x990b1a1a.toInt(),41f)
        brush("home",107f,y,168f,cream,41f)
        cartouche(209f,y,"早膳")
        txt("一 日 之 计   ·   始 于 晨 味",28f,y+37,11f,cream,false,Paint.Align.LEFT)
        topTag(302f,62f,"食单"){desk.panel(Page.MENU)}
        dots(.80f)
        val label=if(desk.sceneFault)"场景加载失败" else if(desk.ready)"今天吃什么" else "准备开席"
        if(desk.noteAt>0L && now-desk.noteAt<2200L){
            val opacity=1-ease((now-desk.noteAt-1800)/400f)
            rect(180f,base-55,180f,40f,20f,alpha(jade,opacity*.92f))
            txt("已收进食记",180f,base-55,15f,alpha(cream,opacity),true)
        }
        // 暖纸与细金包边沿桌面的弧线收住。
        path.reset()
        path.moveTo(-1f,base+2)
        path.quadTo(180f,base-42f,361f,base+2)
        path.lineTo(361f,h+2)
        path.lineTo(-1f,h+2)
        path.close()
        c.save()
        c.translate(0f,-3f)
        color(gold)
        c.drawPath(path,p)
        c.translate(0f,3f)
        color(silk)
        p.shader=LinearGradient(0f,base,0f,h,0xfffff1d7.toInt(),0xffeed4ab.toInt(),Shader.TileMode.CLAMP)
        c.drawPath(path,p)
        c.clipPath(path)
        for(i in 0..8) {
            arc(-14f,h-3,66f+i*6f,-116f,210f,0x16a06832,.7f)
            arc(377f,h-3,84f+i*6f,134f,170f,0x15a06832,.7f)
        }
        c.restore()
        brush("mix",69f,base+18,94f,ink,23f)
        txt("看食记",303f,base+18,13f,red,true)
        line(332f,base+14,336f,base+18,red)
        line(336f,base+18,332f,base+22,red)
        desk.action("食记",305f,base+18,84f,38f){desk.panel(Page.BOOK)}
        val tabs=base+62
        rect(180f,tabs,318f,43f,21.5f,0x1c80451c)
        for((i,name) in state.presets.withIndex()){
            val x=75f+105f*i
            val on=i==state.selected
            if(on){
                rect(x,tabs+1f,103f,38f,19f,0x40805030)
                rect(x,tabs,103f,38f,19f,jade)
                diamond(x-31f,tabs,4f,gold)
            }
            txt(name,if(on)x+4 else x,tabs,15.5f,if(on)cream else ink,true)
            desk.action(name,x,tabs,103f,42f){desk.preset(i)}
        }
        val counter=base+148
        val bounce=1-ease((now-desk.justPicked)/260f)
        state.groups.forEachIndexed { i,g->
            val x=71f+i*109f
            if(i<2)line(x+54.5f,counter-40,x+54.5f,counter+15,0x45a27747,.7f)
            txt(g.label,x,counter-37,13f,0xff795033.toInt(),true)
            val n=state.counts[i]
            txt(n.toString(),x,counter-bounce*2,if(n>9)18f else 23f,if(n>0) ink else 0xffa38c74.toInt(),true)
            for(k in listOf(-1,1)){
                val bx=x+k*33
                val col=if(k==-1 && n==0)0x40946742 else red
                rect(bx,counter,24f,24f,12f,col,1.1f)
                line(bx-5f,counter,bx+5f,counter,col,1.5f)
                if(k==1)line(bx,counter-5,bx,counter+5,col,1.5f)
                if(k==1 || n>0)desk.action((if(k==1)"增加" else "减少")+g.label,bx,counter,39f,44f){desk.adjust(i,k)}
            }
        }
        val by=h-69
        if(desk.ready && state.size>0) {
            ribbon(180f,by,314f,57f,"open")
            desk.action("今天吃什么",180f,by,316f,57f){desk.open(false)}
        } else {
            rect(180f,by,314f,55f,27f,0xff8d806d.toInt())
            txt(if(state.size==0)"请先选份数" else label,180f,by,18f,cream)
        }
        val word=if(state.changed)"本次调整" else state.presets[state.selected]+"搭配"
        txt("$word   ·   共 ${state.size} 份",180f,h-22,12.3f,0xff785033.toInt())
    }
    private fun scrollShade(opacity:Float) {
        if(opacity<=0f)return
        shade(0f,h,alpha(0xff102f36.toInt(),opacity*.84f),alpha(0xff09262a.toInt(),opacity*.96f))
        glow(182f,h*.46f,285f,h*.55f,alpha(0xff476b62.toInt(),opacity*.63f))
        for(i in 0..7) {
            arc(-32f,h-20,126f+i*7f,-100f,160f,alpha(gold,.105f*opacity),.65f)
            arc(404f,130f,106f+i*6f,124f,140f,alpha(gold,.11f*opacity),.65f)
        }
        dots(opacity)
    }
    private fun back(title:String,y:Float=52f){
        line(30f,y-6,24f,y,cream,1.6f)
        line(24f,y,30f,y+6,cream,1.6f)
        txt(title,51f,y,12f,cream)
        desk.action(title,41f,y,78f,54f){if(!desk.back())desk.host.finish()}
    }

    private fun tabletop(a:Float){
        if(a<=0f)return
        // 端盘的手收远，桌面上的窗光也略收进画框。漆面纹理只走一层。
        val reach=1f-a
        val dx=43f*reach
        val dy=h*.116f*reach
        color(alpha(Color.WHITE,a))
        r.set(-dx,-dy,360f+dx,h+dy)
        c.drawBitmap(lacquer,null,r,p)
        glow(310f,126f,228f,h*.48f,alpha(0x23ffd087,a))
        dots(a*.46f)
    }

    private fun inlay(seat:PlaceSettings.Seat,a:Float){
        if(a<=0f)return
        val (x,y,w)=seat
        // 下缘留给菜名。浅浅的嵌铜弧固定在桌上，不跟盘子滑行。
        val rx=.539f*w
        val ry=.348f*w
        val center=y+.018f*w
        r.set(x-rx,center-ry,x+rx,center+ry)
        color(alpha(0x33142420,a))
        c.drawOval(r,p)
        color(alpha(0x8a07191a.toInt(),a),1.4f)
        c.drawOval(r,p)
        r.offset(0f,-.72f)
        color(alpha(gold,.36f*a),.74f)
        c.drawArc(r,112f,313f,false,p)
        color(alpha(gold,.67f*a),.95f)
        c.drawArc(r,305f,36f,false,p)
        c.drawArc(r,140f,16f,false,p)
        r.inset(w*.018f,w*.012f)
        color(alpha(gold,.19f*a),.56f)
        c.drawArc(r,127f,286f,false,p)
    }

    private fun steam(canvas:Canvas) {
        if(items.isEmpty() || desk.page==Page.MENU)return
        val air=when(val frame=film) {
            is GustFrame -> if(frame.index<238)return else 1f
            is FoldFrame -> smooth(202f,218f,frame.index.toFloat())
            null -> 1f
        }
        canvas.save()
        canvas.clipRect(0f,clipTop,360f,clipBottom)
        for((key,pose) in items){
            if(key=="yogurt")continue
            val w=pose.width
            val drift=if(pose.lift>0f) .34f else .72f
            fx.steam(canvas,pose.x,pose.y-w*.19f,w,t+pose.x*.004f,pose.opacity*drift*air)
        }
        canvas.restore()
    }

    // 金额不截掉末位。只在超长数字时收窄字宽，规格等长标签仍可点盘子看全。
    private fun amount(s:String,x:Float,y:Float,size:Float,w:Float,col:Int,
                       align:Paint.Align=Paint.Align.CENTER) {
        p.typeface=Typeface.DEFAULT
        p.textSize=size
        val width=p.measureText(s)
        if(width>w){
            c.save()
            c.scale(w/width,1f,x,y)
        }
        txt(s,x,y,size,col,align=align)
        if(width>w)c.restore()
    }

    private fun particulars(row:WallLine,x:Float,y:Float,a:Float) {
        val variant=row.seat.variantLabel
        val room=154f-detailPaint.measureText(row.price)-8f
        val name=if(variant==null || room<14f) "" else
            TextUtils.ellipsize(variant,detailPaint,room,TextUtils.TruncateAt.END).toString()
        val value=if(name.isEmpty())row.price else "$name  ${row.price}"
        amount(value,x,y,13f,154f,alpha(gold,a))
    }

    private fun caption(place:Serving.Place,enabled:Boolean){
        val (i,seat,item,incoming)=place
        if(item==null)return
        val key=item.key
        val a=item.pose.land
        if(a<.002f)return
        val x=seat.x
        val sy=seat.caption+7*(1-a)
        val label=state.byId.getValue(key).title
        val tw=min(148f,label.length*20f)
        brush(key,x,sy+1,tw,alpha(0x81061718.toInt(),a),20f)
        brush(key,x,sy,tw,alpha(cream,a),20f)
        // 换出时还要显示原格的规格，即使两盘使用的是同一张图。
        val row=if(i==desk.swapIndex && !incoming)desk.oldLine else state.lines.getOrNull(i)
        val yy=sy+if(row==null)29f else 36f
        // 规格字行属于详情。把换菜热区的额外高度留在按钮下方，触及桌边时再向内收。
        val center=swapCenter(if(row==null)yy else yy+14f,clipTop,clipBottom,27f)
        val confirmed=desk.mode==WallMode.CONFIRMED
        var description="第${i+1}份，$label"
        if(row!=null) {
            particulars(row,x,sy+16f,a)
            description+="，${row.detail}"
            if(enabled || confirmed){
                val top=max(clipTop,seat.foot-seat.width*.5f)
                val bottom=when {
                    confirmed -> min(clipBottom,yy+10f)
                    yy>clipBottom -> clipBottom
                    else -> center-27f
                }
                val name=if(confirmed)state.receiptDescription(i) else description
                if(bottom-top>=54f)desk.action("查看详情，$name",x,(top+bottom)/2,152f,bottom-top){desk.details(i)}
            }
        }
        if(confirmed){
            val category=TextUtils.ellipsize(state.groups[state.groupAt(i)].label,detailPaint,148f,TextUtils.TruncateAt.END)
            txt(category.toString(),x,yy,13f,cream)
            return
        }
        val possible=row?.canSwap ?: state.canSwap(i)
        val variant=row?.canChangeVariant==true
        val sx=if(variant)x-38f else x
        val width=if(variant)70f else 79f
        val height=if(row==null)25f else 21f
        val intensity=if(possible)a else a*.38f
        val col=alpha(0xffffd497.toInt(),intensity)
        rect(sx,yy,width,height,13f,alpha(0x4a061b20,a))
        rect(sx,yy,width,height,13f,alpha(gold,.65f*intensity),.7f)
        arc(sx-22,yy,5f,-68f,287f,col,1.1f)
        line(sx-26,yy-4,sx-27,yy,col,1.1f)
        line(sx-26,yy-4,sx-22,yy-4,col,1.1f)
        txt("换一道",sx+6,yy,12f,col,true)
        if(variant){
            rect(x+38f,yy,width,height,13f,alpha(gold,a))
            txt("换规格",x+38f,yy,12f,alpha(jade,a),true)
        }
        if(enabled && yy in clipTop..clipBottom){
            val hit=if(variant)74f else 119f
            if(possible)desk.action("换一道，$description",sx,center,hit,54f){desk.swap(i)}
            else desk.action("$description，暂无替换",sx,center,hit,54f)
            if(variant)desk.action("换规格，$description",x+38f,center,hit,54f){desk.changeVariant(i)}
        }
    }

    private fun heading(title:Float,opening:Boolean,transition:Float){
        shade(0f,124f,alpha(0xff0a222b.toInt(),title*.72f),0x000a222b)
        val count="共 ${state.wall.size} 份"
        val bill=desk.bill
        if(bill==null){
            fx.seal(c,180f,52f,126f,title)
            brush("wall",180f,91f+(1-title)*9,128f,alpha(cream,title),30f)
            if(!opening){
                back("放弃")
                txt(count,302f,53f,13f,gold,true)
            }
            return
        }
        fx.seal(c,180f,18f,104f,title)
        brush("wall",180f,46f+(1-title)*9,104f,alpha(cream,title),24f)
        val confirmed=desk.mode==WallMode.CONFIRMED
        if(!opening){
            back("返回",31f)
            if(desk.canRestore){
                rect(301f,31f,97f,32f,16f,0x66122e2e)
                rect(301f,31f,96f,31f,16f,alpha(gold,.68f),.8f)
                txt("恢复上一桌",301f,31f,13f,cream,true)
                desk.action("恢复上一桌",301f,31f,102f,54f){desk.restore()}
            }else if(confirmed){
                rect(302f,31f,66f,31f,6f,cinnabar)
                rect(302f,31f,60f,25f,4f,gold,.8f)
                txt("已 定",302f,31f,15f,cream,true)
            }else txt(count,302f,31f,13f,gold,true)
        }
        if(transition<=0f)return
        val secondary=listOfNotNull(count.takeIf { confirmed || desk.canRestore },bill.balance).joinToString("   ·   ")
        val w=if(confirmed)166f else 220f
        rect(180f,86f,332f,46f,10f,alpha(0x68061819,transition))
        amount(bill.estimate,25f,if(secondary.isEmpty())86f else 76f,16f,w,alpha(cream,transition),Paint.Align.LEFT)
        if(secondary.isNotEmpty())amount(secondary,25f,97f,13f,w,alpha(gold,transition),Paint.Align.LEFT)
        if(confirmed){
            amount(bill.actual,335f,86f,16f,138f,gold,Paint.Align.RIGHT)
        }else{
            val action=if(bill.estimatedFen==null)"填实付" else "改实付"
            rect(297f,86f,80f,31f,16f,alpha(gold,transition*.85f),.8f)
            txt(action,297f,86f,14f,alpha(gold,transition),true)
            if(desk.mode==WallMode.PENDING)desk.action(action,297f,86f,94f,54f){desk.editPayment()}
        }
        if(!opening){
            val summary=listOfNotNull(count,bill.estimate,bill.balance,bill.actual.takeIf { confirmed }).joinToString("，")
            desk.action(summary,if(confirmed)180f else 131f,86f,if(confirmed)330f else 228f,54f)
        }
    }

    private fun wall(opening:Boolean,ms:Float){
        val stage=desk.activeStage
        val a=if(opening && (desk.lens!=null || stage!=null))ease((ms-690f)/980f) else 1f
        val title=if(opening)ease((ms-1080f)/660f) else 1f
        val n=state.wall.size
        if(n==0)return
        tabletop(a)
        val shot=Serving(desk.lens,state.wall,h,if(opening)ms else null,desk.scroll,
            desk.swapIndex,desk.oldPlate,(now-desk.swapAt).toFloat(),
            noon=stage?.noon?.lens, film=film)
        val limit=shot.layout.limit
        desk.limit=limit
        desk.scroll=shot.scroll
        items=shot.items
        val interactive=desk.mode==WallMode.PENDING
        val transition=if(opening)ease((ms-(TableService.span(n)-395))/395f) else 1f
        clipTop=shot.layout.head*title
        clipBottom=h-shot.layout.tail*transition
        c.save()
        c.clipRect(0f,clipTop,360f,clipBottom)
        if(stage?.noon!=null && ms in 110f..920f){
            val key=state.wall.first()
            val opacity=ease((ms-110f)/480f)*(1f-ease((ms-620f)/300f))
            brush(key,180f,NoonTitle(h).nameY,min(205f,state.byId.getValue(key).title.length*32f),alpha(cream,opacity),30f)
        }
        // 先见漆面，再见嵌铜。笼屉还在近景时不让餐位悬在雾里。
        val etched=ease((a-.68f)/.32f)
        for(place in shot.places){
            val (_,seat,item,incoming)=place
            inlay(seat,etched)
            if(item==null)continue
            val pose=item.pose
            if(incoming && pose.land>0f && pose.land<1f){
                desk.landed(place)
                fx.landing(c,pose.x,pose.y,pose.width,pose.land)
            }
            caption(place,interactive)
        }
        c.restore()
        if(title>0)heading(title,opening,transition)
        if(transition>0){
            val dy=(1-transition)*105f
            c.save()
            c.translate(0f,dy)
            shade(h-130,h,0x000b292a,0xff071c1d.toInt())
            line(22f,h-106,338f,h-106,0x54eac587,.65f)
            val by=h-62
            if(desk.mode==WallMode.CONFIRMED){
                ribbon(94f,by,145f,51f,"撤销",false,lettering=false)
                ribbon(257f,by,158f,51f,"看食记",lettering=false)
                desk.action("撤销定餐",94f,by,146f,54f){desk.undoConfirm()}
                desk.action("看食记",257f,by,160f,54f){desk.panel(Page.BOOK)}
            } else {
                ribbon(94f,by,145f,51f,"again",false)
                ribbon(257f,by,158f,51f,"accept")
                if(interactive) {
                    desk.action("整餐重抽",94f,by,146f,54f){desk.open(true)}
                    desk.action("就吃这个",257f,by,160f,54f){desk.confirm()}
                }
            }
            c.restore()
        }
        if(limit>0f&&!opening) {
            val ly=h-245f
            val len=ly*ly/(ly+limit)
            rect(355f,125f+len*.5f+desk.scroll*(ly-len)/limit,2f,len,2f,alpha(gold,.68f))
        }
    }
    private fun skip(){
        rect(313f,48f,68f,32f,16f,0x88202425.toInt())
        rect(313f,48f,67f,31f,16f,0x88fff1d0.toInt(),.65f)
        txt("跳过 ›",313f,47.5f,14f,cream)
        desk.action("跳过动画",313f,48f,84f,54f){desk.skip()}
    }
    private fun opening(frame:Float,ms:Float){
        val stage=desk.activeStage
        film=stage?.draw(c,h,ms)
        if(ms>=0f || stage?.noon!=null || film?.visible==true) wall(true,ms)
        if(desk.lens!=null && (frame<26f || desk.quick && ms<150f)) {
            val mist=if(desk.quick) 1-ease((ms+200)/350f) else 1-ease(frame/26f)
            shade(0f,h,alpha(0xffc7d2ce.toInt(),mist),alpha(0xffffdfb5.toInt(),mist))
        }
        if(ms<TableService.span(state.size)-390)skip()
    }

    private fun menu(){
        scrollShade(1f)
        back("返回")
        brush("menu",180f,62f,136f,cream,33f)
        txt("${state.items.size} 味",316f,54f,13f,gold,true)
        trim(98f,28f,alpha(gold,.52f))
        diamond(180f,98f,6f,gold)
        val a=ease((now-desk.enterAt)/340f)
        c.save()
        c.clipRect(0f,110f,360f,h-20)
        c.translate(0f,16*(1-a)-desk.scroll)
        clipTop=110f
        clipBottom=h-20
        val menu=ArrayList<TrayItem>()
        for((i,d) in state.items.withIndex()){
            val x=61f+119f*(i%3)
            val y=171f+i/3*129f
            if(y-desk.scroll < 28f||y-desk.scroll>h+100f)continue
            val base=y+8f+16f*(1-a)-desk.scroll
            menu.add(TrayItem(d.key,TrayPose(x,base,97f,41f,0f,0f,0f,3.6f,0f,1f,1f)))
            brush(d.key,x,y+54,min(112f,d.title.length*16f),cream,17f)
        }
        items=menu
        desk.limit=max(0f,161f+129f*((state.items.size+2)/3)-h)
        c.restore()
    }
    fun paint(canvas:Canvas,view:FeastDesk,clock:Long,frame:Float,ms:Float) {
        c=canvas
        desk=view
        h=desk.heightDp
        now=clock
        items=emptyList()
        film=null
        clipTop=0f
        clipBottom=h
        when(desk.page) {
            Page.ERROR -> {
                tabletop(1f)
                txt("场景加载失败",180f,h*.46f,18f,cream,true)
                back("返回")
                return
            }
            Page.HOME ->home()
            Page.WAIT -> {
                tabletop(1f)
                fx.seal(c,180f,h*.46f,128f,1f)
                txt("准备开席",180f,h*.46f+54f,17f,cream,true)
                skip()
            }
            Page.MENU ->menu()
            Page.BOOK ->return
            Page.OPEN ->opening(frame,ms)
            Page.WALL ->wall(false,TableService.span(state.wall.size))
        }
        // 食器直出到独立的透明片面；空帧也要提交，收盘后不残留上一次画面。
        desk.trays.submit(items,h,clipTop,clipBottom,film)
        steam(canvas)
        val elapsed=(clock-desk.tap.at)/350f
        if(elapsed in 0f..1f){
            val x=desk.tap.x
            val y=desk.tap.y
            val k=(1-elapsed)*(1-elapsed)
            glow(x,y,26f,26f,alpha(0xffffd69a.toInt(),k*.92f))
            arc(x,y,7+25*ease(elapsed),0f,360f,alpha(0xfff6ce8d.toInt(),k),1.7f)
        }
    }
}
