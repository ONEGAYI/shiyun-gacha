package com.suian.shiyungacha

import android.content.Context
import android.graphics.*
import kotlin.math.*
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** 一只盘子只取一个姿态；食物、食器和接触影共用同一外接框。 */
internal class FeastArt(private val context:Context){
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
    private val plates=mutableMapOf<String,Pair<Bitmap,Bitmap>>()
    private val turns=mutableMapOf<String,List<Bitmap>>()
    private val bounds=context.assets.open("feast/plates/bounds.csv").bufferedReader().useLines{seq->
        seq.drop(1).associate { line ->
            val s=line.split(',')
            s[0] to s.drop(1).map(String::toFloat)
        }
    }
    private val date=SimpleDateFormat("M 月 d 日  HH:mm",Locale.CHINA)
    private var h=800f
    private var now=0L
    private val t get()=desk.seconds
    private fun image(path:String):Bitmap=context.assets.open("feast/$path.png").use {
        checkNotNull(BitmapFactory.decodeStream(it)) { path }
    }
    private fun mark(key:String)=labels.getOrPut(key){image("ink/$key")}
    fun prime(keys:List<String>,animate:Boolean=false) {
        if(animate) turns.keys.retainAll(keys.toSet())
        keys.forEach { k->
            mark(k)
            plates.getOrPut(k){image("plates/$k") to image("plates/low/$k")}
            if(animate) turns.getOrPut(k) {
                val opt=BitmapFactory.Options().apply { inSampleSize=2 }
                (1..5).map { i ->
                    context.assets.open("feast/plates/tilt$i/$k.png").use {
                        checkNotNull(BitmapFactory.decodeStream(it,null,opt))
                    }
                }
            }
        }
    }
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
    private fun ribbon(x:Float,y:Float,w:Float,ht:Float,name:String,primary:Boolean=true){
        val a=if(primary)0xffc84326.toInt() else 0xff24494a.toInt()
        val b=if(primary)0xff962110.toInt() else 0xff123335.toInt()
        rect(x,y+3f,w,ht,ht/2,0x440f0902)
        color(Color.WHITE)
        p.shader=LinearGradient(0f,y-ht/2,0f,y+ht/2,a,b,Shader.TileMode.CLAMP)
        c.drawRoundRect(x-w/2,y-ht/2,x+w/2,y+ht/2,ht/2,ht/2,p)
        rect(x,y,w-1,ht-1,ht/2,gold,1f)
        rect(x,y,w-8,ht-8,ht/2,alpha(gold,.57f),.6f)
        brush(name,x,y,min(w*.63f,136f),cream,ht*.5f)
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
        desk.action(title,41f,y,78f,46f){desk.back()}
    }

    private fun platter(key:String,x:Float,y:Float,w:Float,angle:Float,tilt:Float,lift:Float,a:Float,land:Float,steam:Boolean) {
        if(a<=.001f)return
        val pair=plates.getValue(key)
        val b=bounds.getValue(key)
        val low=pair.second
        val normal=pair.first
        val surf=(b[7]+(b[3]-b[7])*tilt-256f)/640f
        val foot=y+w*surf
        val sep=lift*w*.105f
        val shade= a*(1-.64f*lift)
        glow(x-w*.02f,foot-w*.032f+sep,w*.46f,w*(.105f+lift*.075f),alpha(0xe008100e.toInt(),shade))
        if(key=="soy_cruller"){
            glow(x-w*.23f,foot+sep-w*.03f,w*.21f,w*.066f,alpha(0xa0181108.toInt(),shade))
        }
        glow(x,foot-w*.054f+sep,w*.32f,w*.058f,alpha(0xb214100d.toInt(),shade*(1-lift)))
        if(land>0f && land<1f) fx.landing(c,x,foot-4,w,land)
        c.save()
        c.translate(x,y)
        c.rotate(angle)
        // 按器皿的外缘连续改变投影，只在相邻两度之间过渡。两端保留高清图。
        val phase=6f*tilt
        val slot=phase.toInt().coerceIn(0,6)
        val f=phase-slot
        fun layer(index:Int,opacity:Float) {
            if(opacity<=0f)return
            val bmp=when(index){
                0->low
                6->normal
                else->turns.getValue(key)[index-1]
            }
            val u=index/6f
            val height=(b[7]-b[5])*(1-tilt)+(b[3]-b[1])*tilt
            val projected=(b[7]-b[5])*(1-u)+(b[3]-b[1])*u
            val h2=w*.4f*height/projected
            r.set(-w*.5f,-h2,w*.5f,h2)
            color(alpha(Color.WHITE,opacity))
            c.drawBitmap(bmp,null,r,p)
        }
        layer(slot,a*(1-ease((f-.83f)/.17f)))
        if(f>0 && slot<6)layer(slot+1,a*f)
        c.restore()
        if(steam && key!="yogurt")fx.steam(c,x,y-w*.07f,w,t+x*.03f,a*(.76f+.12f*sin(x)))
    }

    private fun caption(key:String,x:Float,y:Float,i:Int,a:Float,enabled:Boolean){
        if(a<.002f)return
        val sy=y+7*(1-a)
        val label=state.byId.getValue(key).title
        val tw=min(148f,label.length*20f)
        brush(key,x,sy+1,tw,alpha(0x81061718.toInt(),a),20f)
        brush(key,x,sy,tw,alpha(cream,a),20f)
        val yy=sy+29
        val col=alpha(0xffffd497.toInt(),a)
        rect(x,yy,79f,25f,13f,alpha(0x4a061b20,a))
        rect(x,yy,79f,25f,13f,alpha(gold,.65f*a),.7f)
        arc(x-22,yy,5f,-68f,287f,col,1.1f)
        line(x-26,yy-4,x-27,yy,col,1.1f)
        line(x-26,yy-4,x-22,yy-4,col,1.1f)
        txt("换一道",x+6,yy,12f,col,true)
        if(enabled && yy>120f && yy<h-105f)
            desk.action("换一道 "+label,x,yy,99f,42f){desk.swap(i)}
    }

    private fun wall(opening:Boolean,ms:Float){
        val a=if(opening)ease((ms-785)/1020f) else 1f
        val title=if(opening)ease((ms-1010)/690f) else 1f
        val list=state.wall
        val n=list.size
        if(n<1)return
        scrollShade(a)
        val single=n==1
        val trio=n==3
        val rows=if(trio)2 else (n+1)/2
        val available=h-245f
        val row=if(rows==1)available.coerceAtMost(342f) else (available/rows).coerceIn(193f,if(n==4)240f else 265f)
        val top=128f+max(0f,available-row*rows)*.45f
        val limit=max(0f,row*rows-available)
        desk.limit=limit
        // 多屏墙随出笼顺序上移，当前行始终看得见；落定后可上下拖动。
        if(opening && limit>0) {
            val beat=1050f-75f*(n-3).coerceIn(0,6)
            val lastHit=1760f+beat*(n-1)
            desk.scroll=limit*ease((ms-1680f)/max(1f,lastHit-1800f))
        }
        val transition=if(opening)ease((ms-(FeastMotion.span(n)-395))/395f) else 1f
        val visibleTop=if(opening)0f else 123f
        c.save()
        c.clipRect(0f,visibleTop,360f,if(opening)h else h-108f)
        for(i in list.indices){
            val ri=if(trio) (i+1)/2 else i/2
            val solo=if(trio) i==0 else n%2==1 && i==n-1
            val x=if(solo) 180f else if((if(trio)i-1 else i)%2==0)93f else 267f
            val ty=top+row*ri-desk.scroll+row*.43f-(if(single) 12f else 19f)
            val w=when {
                single ->253f
                trio && solo ->min(220f,(row-65f)*1.3f)
                else ->min(174f,(row-62f)*1.27f)
            }
            val labelY=ty+w*.345f+9f
            if(!opening && (ty>h+90f||labelY<10))continue
            val col=alpha(gold,a*.24f)
            val ring=if(single)138f else if(solo&&trio)99f else 76f
            if(a>0) {
                arc(x,ty,ring,-153f,126f,col,.62f)
                diamond(x,ty-ring,3f,alpha(gold,a*.6f))
                for(side in listOf(-1f,1f))diamond(x+side*.891f*ring,ty-ring*.455f,2.3f,col)
            }
            val key=list[i]
            val sy=if(i==0)h*.573f else h*.867f
            val sw=if(i==0)284f else min(249f,h*.306f)
            val pose=FeastMotion.pose(ms,i,n,180f,sy,sw,x,ty,w)
            if(pose.alpha<=0f)continue
            if(i==desk.swapIndex){
                val u=((now-desk.swapAt)/620f).coerceIn(0f,1f)
                val out=ease(u/.4f)
                val inc=ease((u-.27f)/.73f)
                val wave=sin(PI.toFloat()*inc)
                platter(desk.oldPlate,x-w*.13f*out,ty-25*out,w*(1-.29f*out),-9*out,1f,out,1-out,1f,false)
                if(inc>0)platter(key,x+(1-inc)*w*.12f,ty+(1-inc)*16f-17*wave,
                    w*(.69f+.31f*inc+.13f*wave),6f*(1-inc),inc,wave,ease(inc*3),ease((inc-.53f)/.47f),true)
                caption(if(u<.4f)desk.oldPlate else key,x,labelY,i,if(u<.4f)1-out else inc,false)
            } else {
                platter(key,pose.x,pose.y,pose.width,pose.angle,pose.tilt,pose.lift,pose.alpha,pose.land,true)
                caption(key,x,labelY,i,pose.land,!opening)
            }
        }
        c.restore()
        if(title>0){
            shade(0f,124f,alpha(0xff0a222b.toInt(),title*.72f),0x000a222b)
            fx.seal(c,180f,52f,126f,title)
            brush("wall",180f,91f+(1-title)*9,128f,alpha(cream,title),30f)
            if(!opening) {
                back("放弃")
                txt("共 ${state.size} 份",313f,53f,13f,gold,true)
            }
        }
        if(transition>0){
            val dy=(1-transition)*105f
            c.save()
            c.translate(0f,dy)
            shade(h-130,h,0x000b292a,0xff071c1d.toInt())
            line(22f,h-106,338f,h-106,0x54eac587,.65f)
            val by=h-62
            ribbon(94f,by,145f,51f,"again",false)
            ribbon(257f,by,158f,51f,"accept")
            if(!opening) {
                desk.action("整餐重抽",94f,by,146f,53f){desk.open(true)}
                desk.action("就吃这个",257f,by,160f,53f){desk.confirm()}
            }
            c.restore()
        }
        if(limit>0f&&!opening) {
            val ly=h-245f
            val len=ly*ly/(ly+limit)
            rect(355f,125f+len*.5f+desk.scroll*(ly-len)/limit,2f,len,2f,alpha(gold,.68f))
        }
    }
    private fun opening(frame:Float,ms:Float){
        if(ms>=0f) wall(true,ms)
        if(ms<FeastMotion.span(state.size)-390){
            rect(317f,48f,60f,28f,14f,0x66202425)
            rect(317f,48f,59f,27f,14f,0x88fff1d0.toInt(),.65f)
            txt("跳过 ›",317f,47.5f,12.5f,cream)
            desk.action("跳过动画",317f,48f,70f,46f){desk.skip()}
        }
        if(frame<26f || desk.quick && ms<150f) {
            val mist=if(desk.quick) 1-ease((ms+200)/350f) else 1-ease(frame/26f)
            shade(0f,h,alpha(0xffc7d2ce.toInt(),mist),alpha(0xffffdfb5.toInt(),mist))
        }
    }

    private fun listPage(book:Boolean){
        scrollShade(1f)
        back("返回")
        brush(if(book)"book" else "menu",180f,62f,if(book)67f else 136f,cream,33f)
        val count=if(book)desk.journal.size else state.items.size
        txt(if(book)"$count 餐" else "$count 味",316f,54f,13f,gold,true)
        trim(98f,28f,alpha(gold,.52f))
        diamond(180f,98f,6f,gold)
        val a=ease((now-desk.enterAt)/340f)
        c.save()
        c.clipRect(0f,110f,360f,h-20)
        c.translate(0f,16*(1-a)-desk.scroll)
        if(book){
            var y=130f
            if(count==0) txt("定下第一餐，就记在这里",180f,h*.46f,16f,cream)
            desk.journal.forEach{(stamp,names)->
                txt(date.format(Date(stamp)),25f,y+12,12f,gold,true,Paint.Align.LEFT)
                y+=40f
                val lines=names.split("、")
                for((i,name) in lines.withIndex()){
                    txt(name,25f,y+10,15f,cream,false,Paint.Align.LEFT)
                    y+=26f
                }
                line(25f,y+8,335f,y+8,alpha(gold,.33f),.7f)
                y+=26f
            }
            desk.limit=max(0f,y+25-h)
        }else {
            for((i,d) in state.items.withIndex()){
                val x=61f+119f*(i%3)
                val y=171f+i/3*129f
                if(y-desk.scroll < 28f||y-desk.scroll>h+100f)continue
                platter(d.key,x,y,113f,0f,1f,0f,1f,1f,false)
                brush(d.key,x,y+54,min(112f,d.title.length*16f),cream,17f)
            }
            desk.limit=max(0f,161f+129f*((count+2)/3)-h)
        }
        c.restore()
    }
    fun paint(canvas:Canvas,view:FeastDesk,clock:Long,frame:Float,ms:Float) {
        c=canvas
        desk=view
        h=desk.heightDp
        now=clock
        when(desk.page) {
            Page.HOME ->home()
            Page.MENU ->listPage(false)
            Page.BOOK ->listPage(true)
            Page.OPEN ->opening(frame,ms)
            Page.WALL ->wall(false,FeastMotion.span(state.wall.size))
        }
        val elapsed=(clock-desk.tapTime)/350f
        if(elapsed in 0f..1f){
            val x=desk.tapX
            val y=desk.tapY
            val k=(1-elapsed)*(1-elapsed)
            glow(x,y,26f,26f,alpha(0xffffd69a.toInt(),k*.92f))
            arc(x,y,7+25*ease(elapsed),0f,360f,alpha(0xfff6ce8d.toInt(),k),1.7f)
        }
    }
}
