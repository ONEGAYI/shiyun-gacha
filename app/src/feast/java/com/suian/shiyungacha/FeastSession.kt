package com.suian.shiyungacha

import kotlin.random.Random

/** 仅用于独立审片包。建议在开席时一次决定；入格和跳过只消费结果。 */
internal data class Food(val key:String, val title:String)
internal data class FoodGroup(val label:String, val dishes:List<String>)

internal class FeastSession(private val random:Random = Random.Default) {
    companion object {
        /** 仅审片包私有缓存可指定一次随机源；仍由正式抽取与换菜路径配齐整餐。 */
        fun forScreening(marker:java.io.File):FeastSession {
            if (!marker.isFile) return FeastSession()
            val seed=marker.readText().trim().toIntOrNull()
            check(marker.delete())
            return if(seed==null) FeastSession() else FeastSession(Random(seed))
        }
    }
    val items=listOf(
        Food("shaomai","糯米烧卖"),
        Food("huajuan","葱香花卷"),
        Food("har_gow","水晶虾饺"),
        Food("lava_bun","奶黄流沙包"),
        Food("soy_cruller","豆浆油条"),
        Food("scallion_pie","葱油饼"),
        Food("jianbing","煎饼果子"),
        Food("roujiamo","肉夹馍"),
        Food("hot_noodles","热干面"),
        Food("wontons","鲜肉小馄饨"),
        Food("congee","皮蛋瘦肉粥"),
        Food("hulatang","胡辣汤"),
        Food("rice_roll","粢饭团"),
        Food("sandwich","鸡蛋三明治"),
        Food("corn_yam","玉米红薯"),
        Food("yogurt","鲜果燕麦酸奶杯"),
        Food("buns","鲜肉包"),
        Food("custard","水蒸蛋"),
        Food("tea_egg","茶叶蛋"),
        Food("soy_milk","豆浆")
    )
    val byId=items.associateBy { it.key }
    val groups=listOf(
        FoodGroup("主食",listOf("congee","hulatang","buns","shaomai","huajuan","scallion_pie","jianbing",
            "roujiamo","hot_noodles","wontons","rice_roll","sandwich","soy_cruller")),
        FoodGroup("点心",listOf("tea_egg","custard","har_gow","lava_bun","corn_yam","shaomai","huajuan")),
        FoodGroup("饮品",listOf("soy_milk","yogurt","soy_cruller"))
    )
    val presets=listOf("赶车","日常","周末")
    private val plans=listOf(listOf(1,0,0),listOf(1,1,1),listOf(2,1,1))
    var selected=1
        private set
    val counts=plans[1].toMutableList()
    val size get()=counts.sum()
    val changed get()=counts!=plans[selected]
    var wall:List<String> = emptyList()
        private set
    private val pools get()=buildList {
        for ((i,count) in counts.withIndex()) repeat(count){ add(groups[i].dishes) }
    }
    fun groupAt(index:Int):Int {
        var n=index
        for(i in counts.indices) { n-=counts[i]; if(n<0)return i }
        error("没有这一格")
    }
    fun select(n:Int) {
        selected=n
        counts.indices.forEach { counts[it]=plans[n][it] }
    }
    fun adjust(i:Int,delta:Int) {
        counts[i]=(counts[i]+delta).coerceAtLeast(0)
    }
    fun open(allow:Boolean):Boolean {
        if(size==0) return false
        val options=pools
        wall=FeastDraw.deal(options,allow,random) ?: return false
        return true
    }
    fun swap(index:Int,allow:Boolean):Boolean {
        val fresh=FeastDraw.swap(pools,wall,index,allow,random) ?: return false
        wall=wall.toMutableList().also { it[index]=fresh }
        return true
    }
    fun discard(){wall=emptyList()}
    fun accept()=wall.also { discard() }
    fun pack()=listOf(selected.toString(),counts.joinToString(","),wall.joinToString(",")).joinToString(":")
    fun restore(encoded:String?) {
        if (encoded.isNullOrEmpty()) return
        val pieces=encoded.split(':')
        if (pieces.size!=3) return
        val sel=pieces[0].toIntOrNull()?.takeIf{it in presets.indices} ?: return
        val n=pieces[1].split(',').map{ it.toIntOrNull()?.takeIf { v -> v>=0 } ?: return }
        if (n.size!=groups.size) return
        val dishes=pieces[2].split(',').filter { it.isNotEmpty() }
        if(dishes.isNotEmpty() && dishes.size!=n.sum()) return
        selected=sel
        counts.indices.forEach { counts[it]=n[it] }
        wall=dishes.takeIf { d-> d.indices.all { d[it] in groups[groupAt(it)].dishes } } ?: emptyList()
    }
}
