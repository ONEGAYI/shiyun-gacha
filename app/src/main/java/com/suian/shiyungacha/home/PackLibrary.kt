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
    val waiting: String?, val coversBuiltIn: Boolean,
)

/** 编辑器只移动包 ID；null 表示仅安装。丢弃草稿不涉及任何文件操作。 */
internal data class PackOrder(val enabled: List<String>, val disabled: List<String>) {
    fun remove(id: String) = PackOrder(enabled - id, disabled - id)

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
) {
    val order = PackOrder(packs.map { it.manifest.id }, disabled.map { it.manifest.id })
    val installed = (packs + disabled).associateBy { it.manifest.id }
    init {
        if (installed.size != packs.size + disabled.size) throw PackError("安装列表含有重复的包 ID，请检查资源包")
    }

    fun arranged(order: PackOrder): PackLibrary = PackLibrary(
        order.enabled.map(installed::getValue), order.disabled.map(installed::getValue),
        previous.filterKeys { it in order.enabled || it in order.disabled }
    )

    fun inserting(pack: ResourcePack, position: Int?): PackLibrary {
        val id = pack.manifest.id
        val old = installed[id]
        if (old != null) {
            fun replace(list: List<ResourcePack>) = list.map { if (it.manifest.id == id) pack else it }
            return PackLibrary(replace(packs), replace(disabled), previous + (id to old.file))
        }
        return if (position == null) PackLibrary(packs, listOf(pack) + disabled, previous)
        else PackLibrary(packs.toMutableList().apply { add(position, pack) }, disabled, previous)
    }

    private val files = buildMap<String, MutableList<ResourcePack>> {
        for (pack in packs) for (path in pack.paths) {
            if (path.startsWith("assets/")) getOrPut(path) { mutableListOf() }.add(pack)
        }
    }
    private val pathsByFood = files.keys.groupBy(::foodIdAt)
    val foods = buildMap {
        for (pack in packs) for ((id, food) in pack.foods) {
            if (id !in this) put(id, food)
        }
    }

    fun candidates(path: String): List<ResourcePack> = files[path].orEmpty()

    fun defines(id: String) = id in foods || id in builtIn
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
            val model = provider(directory + "model.tray") ?: return "缺少可匹配的 model.tray"
            return requires(model.manifest)
        }
        return null
    }

    fun provider(path: String) = candidates(path).firstOrNull { waitingFor(it, path) == null }
    fun bytes(path: String): ByteArray? = provider(path)?.bytes(path)
    fun preview(foodId: String) = bytes(foodDirectory(foodId) + "preview.webp")
    fun lettering(foodId: String) = bytes(foodDirectory(foodId) + "lettering.png")

    fun origins(foodId: String): Map<String, ResourcePack> {
        return buildMap {
            for (path in pathsByFood[foodId].orEmpty()) provider(path)?.let { put(path, it) }
        }
    }

    fun pickerSource(dish: MenuDish, sameName: Boolean): String? {
        val id = dish.foodId ?: return null
        val manifest = source(id)?.manifest
        val source = when {
            manifest != null -> manifest.name
            !defines(id) -> "缺少餐品"
            sameName || id in pathsByFood -> "预置菜品"
            else -> return null
        }
        return if (sameName) "$source · $id" else source
    }

    fun trace(pack: ResourcePack, path: String): PackTrace {
        val winner = provider(path)
        val replaced = if (winner !== pack) emptyList()
            else candidates(path).filter { it !== pack && waitingFor(it, path) == null }
        return PackTrace(path, winner, replaced, waitingFor(pack, path),
            winner === pack && path.endsWith("/food.json") && foodIdAt(path) in builtIn)
    }

    companion object {
        // 在官方目录也迁到包之前，允许给现有模型键只补一份素材，不另注册菜。
        private val builtIn = LegacyFoods.menuZipV1.mapNotNull { LegacyFoods.foodId(it.key) }.toSet()
    }
}
