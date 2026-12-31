package com.suian.shiyungacha

import kotlin.random.Random

internal data class FoodGroup(val label:String, val dishes:List<String>)

/** 开席时一次决定；入格和跳过只消费结果。 */
internal class FeastSession(
    menu: FeastMenu,
    private val random: Random = Random.Default,
) {
    companion object {
        /** 仅审片包私有缓存可指定一次随机源；仍由正式抽取与换菜路径配齐整餐。 */
        fun forScreening(marker: java.io.File): FeastSession {
            if (!marker.isFile) return FeastSession(FamilyMeals.screening)
            val seed = marker.readText().trim().toIntOrNull()
            check(marker.delete())
            return FeastSession(FamilyMeals.screening, if (seed == null) Random.Default else Random(seed))
        }
    }
    private var current = menu
    val items get() = current.foods
    var byId = items.associateBy { it.key }
        private set
    val groups get() = current.groups
    val presets get() = current.presets
    private val plans get() = current.plans
    var selected = menu.defaultPlan
        private set
    val counts = plans[selected].toMutableList()
    fun plan() = MealPlan(groups.map { it.label }, presets, plans, selected, counts.toList(), wall.isNotEmpty())
    fun configure(index: Int, portions: List<Int>) {
        require(index in plans.indices && portions.size == groups.size && portions.all { it >= 0 })
        selected = index
        counts.indices.forEach { counts[it] = portions[it] }
    }
    // 同一单品的几份可以共用签面，但规格、单价和可换条件都按格读取。
    var lines: List<WallLine> = emptyList()
        private set
    fun canSwap(index: Int) = index in wall.indices && (lines.getOrNull(index)?.canSwap
        ?: groups[groupAt(index)].dishes.any { it != wall[index] })
    fun canChangeVariant(index: Int) = lines.getOrNull(index)?.canChangeVariant == true

    /** 家庭墙只展示已持久化的整餐。保留前一帧索引供换出中的盘子绘制菜名。 */
    fun present(
        seats: List<OrderSeat>,
        canChangeVariant: (Int) -> Boolean = { false },
        canSwap: (Int) -> Boolean,
    ) {
        val foods = seats.map { seat ->
            Food(DishCard.key(seat), seat.name)
        }
        byId = (items + foods).associateBy { it.key }
        wall = foods.map { it.key }
        val groups = seats.mapIndexed { i, seat -> FoodGroup(seat.category, listOf(wall[i])) }
        counts.clear()
        counts.addAll(List(seats.size) { 1 })
        current = FeastMenu(foods.distinctBy { it.key }, groups, listOf("本餐"), listOf(counts.toList()), 0)
        lines = seats.mapIndexed { index, seat ->
            WallLine(seat, canSwap.invoke(index), canChangeVariant.invoke(index))
        }
    }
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
    fun restore(encoded:String?):Boolean {
        if (items.isEmpty() || encoded.isNullOrEmpty()) return false
        val pieces=encoded.split(':')
        if (pieces.size!=3) return false
        val sel=pieces[0].toIntOrNull()?.takeIf{it in presets.indices} ?: return false
        val n=pieces[1].split(',').map{ it.toIntOrNull()?.takeIf { v -> v>=0 } ?: return false }
        if (n.size!=groups.size) return false
        val dishes=pieces[2].split(',').filter { it.isNotEmpty() }
        if(dishes.isNotEmpty() && dishes.size.toLong()!=n.sumOf { it.toLong() }) return false
        configure(sel, n)
        wall=dishes.takeIf { d-> d.indices.all { d[it] in groups[groupAt(it)].dishes } } ?: emptyList()
        return wall == dishes
    }
}
