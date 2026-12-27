package com.suian.shiyungacha

import kotlin.random.Random

/** 开席时一次决定；入格和跳过只消费结果。 */
internal data class Food(val key:String, val title:String)
internal data class FoodGroup(val label:String, val dishes:List<String>)

internal class FeastSession(
    private val random: Random = Random.Default,
    private val menu: FeastMenu = FamilyMeals.breakfast
) {
    companion object {
        /** 仅审片包私有缓存可指定一次随机源；仍由正式抽取与换菜路径配齐整餐。 */
        fun forScreening(marker:java.io.File):FeastSession {
            if (!marker.isFile) return FeastSession()
            val seed=marker.readText().trim().toIntOrNull()
            check(marker.delete())
            return if(seed==null) FeastSession() else FeastSession(Random(seed))
        }
    }
    val items = menu.foods
    val byId = items.associateBy { it.key }
    val groups = menu.groups
    val presets = menu.presets
    private val plans = menu.plans
    var selected = menu.defaultPlan
        private set
    val counts = plans[selected].toMutableList()
    fun plan() = MealPlan(groups.map { it.label }, presets, plans, selected, counts.toList(), wall.isNotEmpty())
    fun configure(index: Int, portions: List<Int>) {
        require(index in plans.indices && portions.size == groups.size && portions.all { it >= 0 })
        selected = index
        counts.indices.forEach { counts[it] = portions[it] }
    }
    fun canSwap(index: Int) = index in wall.indices &&
        groups[groupAt(index)].dishes.any { it != wall[index] }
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
        configure(n, plans[n])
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
        if(dishes.isNotEmpty() && dishes.size.toLong()!=n.sumOf { it.toLong() }) return
        configure(sel, n)
        wall=dishes.takeIf { d-> d.indices.all { d[it] in groups[groupAt(it)].dishes } } ?: emptyList()
    }
}
