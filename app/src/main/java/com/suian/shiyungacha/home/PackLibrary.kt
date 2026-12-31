package com.suian.shiyungacha

import java.io.File

private val foodPath = Regex("assets/([^/]+)/food/([^/]+)/.+")
internal fun foodIdAt(path: String): String? = foodPath.matchEntire(path)?.let {
    it.groupValues[1] + ":food/" + it.groupValues[2]
}
internal fun foodDirectory(id: String) = "assets/" + id.replace(":food/", "/food/") + "/"

internal data class PackRequirement(val id: String, val minimum: String, val current: String?, val enabled: Boolean) {
    val met = enabled && current != null && PackSchema.meets(current, minimum)
}

internal data class PackTrace(
    val path: String, val winner: ResourcePack?, val replaces: List<ResourcePack>,
    val waiting: String?,
)

/** 读不出的当前副本不参加解析；其可用的上一版也要等用户确认后才能取回。 */
internal data class PackDamage(val failures: List<String>, val recoverable: List<ResourcePack>)

/** null 表示仅安装。丢弃排序或移除草稿不涉及任何文件操作。 */
internal data class PackOrder(
    val enabled: List<String>, val disabled: List<String>, val removeDamaged: Boolean = false,
) {
    fun remove(id: String) = copy(enabled = enabled - id, disabled = disabled - id)

    fun place(id: String, position: Int?): PackOrder {
        val rest = remove(id)
        return if (position == null) rest.copy(disabled = listOf(id) + rest.disabled)
        else rest.copy(enabled = rest.enabled.toMutableList().apply { add(position, id) })
    }
}

/** 一次应用发布一个只读视图。按完整文件路径取第一份，包的清单和封面不参与覆盖。 */
internal class PackLibrary(
    val packs: List<ResourcePack> = emptyList(),
    val disabled: List<ResourcePack> = emptyList(),
    // 只留私有副本的引用。回退时才读，不参与当前解析或依赖判断。
    val previous: Map<String, File> = emptyMap(),
    val damage: PackDamage? = null,
    val marketLayer: MarketLayer = MarketLayer(),
) {
    val order = PackOrder(packs.map { it.manifest.id }, disabled.map { it.manifest.id })
    val market: Map<String, MarketInstalled> = marketLayer.installed
    val installed = (packs + disabled).associateBy { it.manifest.id }
    init {
        if (installed.size != packs.size + disabled.size) throw PackError("安装列表含有重复的包 ID，请检查资源包")
    }

    fun arranged(order: PackOrder): PackLibrary {
        val restored = if (order.removeDamaged) damage?.recoverable.orEmpty() else emptyList()
        return PackLibrary(
            order.enabled.map(installed::getValue), order.disabled.map(installed::getValue) + restored,
            previous.filterKeys { it in order.enabled || it in order.disabled },
            damage.takeUnless { order.removeDamaged },
            marketLayer,
        )
    }

    fun inserting(pack: ResourcePack, position: Int?): PackLibrary {
        val id = pack.manifest.id
        val old = installed[id]
        if (old != null) {
            fun replace(list: List<ResourcePack>) = list.map { if (it.manifest.id == id) pack else it }
            return PackLibrary(replace(packs), replace(disabled), previous + (id to old.file), damage, marketLayer)
        }
        return if (position == null) PackLibrary(packs, listOf(pack) + disabled, previous, damage, marketLayer)
        else PackLibrary(packs.toMutableList().apply { add(position, pack) }, disabled, previous, damage, marketLayer)
    }

    fun withMarket(layer: MarketLayer) = PackLibrary(packs, disabled, previous, damage, layer)

    // 本地整包可以按路径显式覆盖市场单菜，但两边的安装和启停完全独立。
    val layers = packs + marketLayer.active
    private val files = buildMap<String, MutableList<ResourcePack>> {
        val shared = marketLayer.labels
        for (pack in layers) for (path in pack.paths) {
            if (!path.startsWith("assets/")) continue
            if (path in shared && installed[pack.manifest.id] !== pack && shared[path] !== pack) continue
            getOrPut(path) { mutableListOf() }.add(pack)
        }
    }
    private val pathsByFood = files.keys.groupBy(::foodIdAt)
    val foods = buildMap {
        for (pack in layers) for ((id, food) in pack.foods) {
            if (id !in this) put(id, food)
        }
    }
    val labels = PackLabels(this)

    fun candidates(path: String): List<ResourcePack> = files[path].orEmpty()

    fun defines(id: String) = id in foods
    fun source(foodId: String?) = foodId?.let { candidates(foodDirectory(it) + "food.json").firstOrNull() }

    fun requirements(pack: ResourcePack) = pack.manifest.dependencies.map { (id, min) ->
        PackRequirement(id, min, installed[id]?.manifest?.version, id in order.enabled)
    }

    // 清单只声明包间最低版本，不声明“同包每道菜都依赖它”。只在文件引用该提供方时挂起。
    fun waitingFor(pack: ResourcePack, path: String): String? {
        val id = foodIdAt(path) ?: return null
        if (!defines(id)) return "缺少餐品 $id"
        if (path.endsWith("/food.json")) return null
        fun requires(from: PackManifest): String? {
            val minimum = pack.manifest.dependencies[from.id] ?: return null
            return if (PackSchema.meets(from.version, minimum)) null
            else "需要 " + from.id + " " + minimum + " 或更高版本"
        }
        source(id)?.manifest?.let { from -> requires(from)?.let { return it } }
        val directory = foodDirectory(id)
        if (path.startsWith(directory + "textures/")) {
            val modelPath = directory + "model.tray"
            val model = provider(modelPath) ?: return "缺少可匹配的 model.tray"
            requires(model.manifest)?.let { return it }
            val name = path.substringAfterLast('/').removeSuffix(".png")
            val slots = model.modelSlots.getValue(modelPath)
            if (slots.isEmpty()) return "旧版 TR01 没有独立的 $name 槽，保留整盘原样"
            val slot = slots.find { it.name == name } ?: return "模型没有 $name 槽"
            if (!slot.mapped) return "$name 槽没有 UV 映射，保留模型原色"
            val actual = pack.manifest.textureLayouts[path]
            if (slot.layout != null && actual != null && actual != slot.layout)
                return "${pack.manifest.id} 的 $name 槽布局不匹配：贴图为 $actual，${model.manifest.id} 模型需要 ${slot.layout}"
        }
        return null
    }

    fun provider(path: String) = candidates(path).firstOrNull { waitingFor(it, path) == null }
    fun bytes(path: String): ByteArray? = provider(path)?.bytes(path)
    fun preview(foodId: String) = bytes(foodDirectory(foodId) + "preview.webp")
    fun lettering(foodId: String, title: String? = foods[foodId]?.name): ByteArray? {
        val path = foodDirectory(foodId) + "lettering.png"
        val from = provider(path) ?: return null
        return if (title != null && matchesLettering(foodId, title, from)) from.bytes(path) else null
    }

    // 一次提交、一次草稿预览各有独立快照。不能在同 ID 的新旧文件之间共用缩略图。
    private val stills = LinkedHashMap<String, TrayPixels>(24, .75f, true)

    @Synchronized
    fun modelPreview(foodId: String, decode: (ByteArray) -> TrayPixels?): TrayPixels? {
        stills[foodId]?.let { return it }
        val tray = tray(foodId) ?: return null
        val image = TrayStill(tray).render(decode)
        if (stills.size == 24) stills.remove(stills.keys.first()) // 24 张约 4.2 MiB
        stills[foodId] = image
        return image
    }

    fun origins(foodId: String): Map<String, ResourcePack> {
        return buildMap {
            for (path in pathsByFood[foodId].orEmpty()) provider(path)?.let { put(path, it) }
        }
    }

    fun pickerSource(dish: MenuDish, sameName: Boolean): String? {
        val id = dish.foodId ?: return null
        val source = source(id)?.manifest?.name ?: "缺少餐品"
        return if (sameName) "$source · $id" else source
    }

    fun trace(pack: ResourcePack, path: String): PackTrace {
        val winner = provider(path)
        val replaced = if (winner !== pack) emptyList()
            else candidates(path).filter { it !== pack && waitingFor(it, path) == null }
        return PackTrace(path, winner, replaced, waitingFor(pack, path))
    }
}
