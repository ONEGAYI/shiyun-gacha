package com.suian.shiyungacha

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.time.LocalTime

/** 只存菜单、导航与未提交的编辑。已上桌的快照与食记由开席服务在同一事务中保存。 */
internal object MenuCodec {
    private fun JSONObject.strings(field: String): Set<String> {
        val items = optJSONArray(field) ?: return emptySet()
        return (0 until items.length()).mapTo(linkedSetOf()) { items.getString(it) }
    }

    private fun JSONObject.text(field: String): String? =
        if (isNull(field)) null else getString(field)

    private fun <T> JSONObject.rows(field: String, parse: (JSONObject) -> T): List<T> {
        val array = getJSONArray(field)
        return List(array.length()) { parse(array.getJSONObject(it)) }
    }

    private fun JSONObject.integerMap(field: String): Map<String, Int> {
        val obj = getJSONObject(field)
        val keys = obj.keys().asSequence().toSet()
        return ordered(keys).associateWith { obj.getInt(it) }
    }

    private fun JSONObject.ordered(keys: Set<String>): Set<String> {
        val order = optJSONArray("order") ?: return keys
        val ids = strings("order")
        require(order.length() == ids.size && ids == keys) { "排序与条目不一致" }
        return ids
    }

    private fun facet(f: DishFacet) = JSONObject().apply {
        put("id", f.id)
        put("name", f.name)
        put("tags", JSONObject(f.tags))
        if (f.tags.size > 1) put("order", JSONArray(f.tags.keys))
        put("single", f.single)
        put("enabled", f.enabled)
        put("draw", f.draw)
    }

    private fun facet(o: JSONObject): DishFacet {
        val values = o.getJSONObject("tags").fields()
        val tags = o.ordered(values.keys).associateWith(values::getValue)
        return DishFacet(o.getString("id"), o.getString("name"), tags,
            o.getBoolean("single"), o.getBoolean("enabled"), o.getBoolean("draw"))
    }

    private fun adoption(a: DishAdoption) = JSONObject().apply {
        put("source", a.source)
        put("baseline", JSONObject().apply { a.baseline.forEach { (key, values) -> put(key, JSONArray(values)) } })
        put("personal", JSONArray(a.personal))
    }

    private fun adoption(o: JSONObject): DishAdoption {
        val fields = o.getJSONObject("baseline")
        return DishAdoption(o.text("source"), fields.keys().asSequence().associateWith { fields.strings(it) },
            o.strings("personal"))
    }

    private fun JSONObject.fields(): Map<String, String> =
        keys().asSequence().associateWith { getString(it) }

    private fun variant(v: DishVariant) = JSONObject().apply {
        put("id", v.id)
        put("tagIds", JSONArray(v.tagIds))
        put("priceFen", v.priceFen)
        v.appearance?.let { a ->
            put("appearance", JSONObject().put("foodId", a.foodId).put("photo", a.photo)
                .put("reference", a.reference?.json()))
        }
    }

    private fun variant(o: JSONObject) = DishVariant(
        o.getString("id"), o.strings("tagIds"), o.money("priceFen"),
        if (o.isNull("appearance")) null else o.getJSONObject("appearance").let { a ->
            VariantAppearance(a.text("foodId"), a.text("photo"), a.optJSONObject("reference")?.let(MenuReference::read))
        }
    )

    fun dish(d: MenuDish, legacyZip: Boolean = false) = JSONObject().apply {
        put("id", d.id)
        put("name", d.name)
        put("model", d.model)
        if (!legacyZip) {
            put("foodId", d.foodId)
            put("priceFen", d.priceFen)
            put("defaultVariantId", d.defaultVariantId)
            if (d.variants.isNotEmpty()) put("variants", JSONArray(d.variants.map(::variant)))
            put("packName", d.packName)
            d.packCategories?.let { put("packCategories", JSONArray(it)) }
            if (d.tagIds.isNotEmpty()) put("tagIds", JSONArray(d.tagIds))
            d.adoption?.let { put("adoption", adoption(it)) }
        }
        put("categories", JSONArray(d.groups))
        put("flavors", JSONArray(d.flavors))
        put("methods", JSONArray(d.methods))
        put("ingredients", JSONArray(d.ingredients))
        put("photo", d.photo)
        if (!legacyZip) put("reference", d.reference?.json())
    }

    fun dish(o: JSONObject): MenuDish {
        val model = o.text("model")
        return MenuDish(
            o.getString("id"), o.getString("name"), model, o.strings("categories"),
            o.strings("flavors"), o.strings("methods"), o.strings("ingredients"), o.text("photo"),
            o.text("foodId") ?: LegacyFoods.foodId(model),
            o.text("packName"), if (o.has("packCategories")) o.strings("packCategories") else null,
            reference = o.optJSONObject("reference")?.let(MenuReference::read),
            tagIds = o.strings("tagIds"), adoption = o.optJSONObject("adoption")?.let(::adoption),
            priceFen = o.money("priceFen"), defaultVariantId = o.text("defaultVariantId"),
            variants = if (o.has("variants")) o.rows("variants", ::variant) else emptyList()
        )
    }

    private fun rule(r: TagRule) = JSONObject()
        .put("all", JSONArray(r.all)).put("any", JSONArray(r.any)).put("none", JSONArray(r.none))

    private fun rule(o: JSONObject) = TagRule(o.strings("all"), o.strings("any"), o.strings("none"))

    fun plan(value: Combination) = JSONObject().apply {
        put("name", value.name)
        put("counts", JSONObject(value.counts))
        if (value.counts.size > 1) put("order", JSONArray(value.counts.keys))
        if (value.whole != TagRule()) put("whole", rule(value.whole))
        if (value.parts.isNotEmpty()) put("parts", JSONObject().apply {
            value.parts.forEach { (key, condition) -> put(key, rule(condition)) }
        })
        put("sameFacet", value.sameFacet)
        put("budgetFen", value.budgetFen)
    }

    fun plan(value: JSONObject): Combination {
        val parts = value.optJSONObject("parts")
        return Combination(value.getString("name"), value.integerMap("counts"),
            value.optJSONObject("whole")?.let(::rule) ?: TagRule(),
            parts?.keys()?.asSequence()?.associateWith { rule(parts.getJSONObject(it)) }.orEmpty(),
            value.text("sameFacet"), value.money("budgetFen"))
    }

    fun menu(value: MealMenu, legacyZip: Boolean = false) = JSONObject().apply {
        put("id", value.id)
        put("meal", value.meal.name)
        put("name", value.name)
        put("categories", JSONArray(value.categories.map { category ->
            JSONObject().put("id", category.id).put("name", category.name)
        }))
        put("dishes", JSONArray(value.dishes.map { dish(it, legacyZip) }))
        put("plans", JSONArray(value.presets.map {
            plan(it).apply { if (legacyZip) remove("order") }
        }))
        if (!legacyZip && value.facets.isNotEmpty()) put("facets", JSONArray(value.facets.map(::facet)))
        put("selected", value.selected)
    }

    fun menu(value: JSONObject) = MealMenu(
        value.getString("id"), Meal.valueOf(value.getString("meal")), value.getString("name"),
        value.rows("categories") { MenuCategory(it.getString("id"), it.getString("name")) },
        value.rows("dishes") { dish(it) }, value.rows("plans") { plan(it) }, value.text("selected"),
        if (value.has("facets")) value.rows("facets", ::facet) else emptyList()
    )

    fun rules(value: TableRules) = JSONObject().apply {
        put("repeat", value.repeat.name)
        put("recent", value.recent)
        put("days", value.days)
        put("reduction", value.reduction)
        put("music", value.music)
        put("effects", value.effects)
    }

    fun rules(value: JSONObject) = TableRules(
        RepeatRule.valueOf(value.optString("repeat", RepeatRule.ASK.name)),
        value.optBoolean("recent", false), value.optInt("days", 3),
        value.optInt("reduction", 50), value.optBoolean("music", true), value.optBoolean("effects", true)
    )

    // 菜单 ZIP 只传已用定义，不把「本机删掉了哪些组」当作接收方设置。
    private fun savedMenu(value: MealMenu) = menu(value).apply {
        if (value.explicitFacets) put("explicitFacets", true)
    }

    private fun savedMenu(value: JSONObject) =
        menu(value).copy(explicitFacets = value.optBoolean("explicitFacets")).uniqueDishNames()

    fun encode(lobby: FamilyLobby) = JSONObject().apply {
        put("scene", lobby.meal.name)
        put("quality", lobby.quality.name)
        put("rules", rules(lobby.rules))
        put("choices", JSONObject(lobby.choices.mapKeys { it.key.name }))
        put("archive", JSONArray(lobby.archive))
        put("tagLibrary", JSONArray(lobby.tagLibrary.map(::facet)))
        put("seenDefinitions", JSONArray(lobby.seenDefinitions))
        put("menus", JSONArray(lobby.menus.map { savedMenu(it) }))
        put("drafts", JSONArray(lobby.drafts.values.map { draft ->
            JSONObject().apply {
                put("menu", savedMenu(draft.menu))
                put("plan", plan(draft.plan))
                put("allow", draft.allowRepeat)
                put("writing", draft.writing)
                put("editing", draft.editingId)
                put("fields", JSONObject(draft.fields))
            }
        }))
        put("tuning", JSONArray(lobby.tuning.map { (key, edit) ->
            plan(Combination(edit.name, edit.counts, edit.whole, edit.parts, edit.sameFacet, edit.budgetFen)).apply {
                put("key", key)
                put("single", edit.single)
                put("allow", edit.allowRepeat)
                put("preset", edit.preset)
            }
        }))
    }.toString()

    fun decode(raw: String): FamilyLobby {
        val value = JSONObject(raw)
        return FamilyLobby(
            menus = value.rows("menus") { savedMenu(it) },
            meal = Meal.valueOf(value.getString("scene")),
            choices = value.getJSONObject("choices").fields().mapKeys { Meal.valueOf(it.key) },
            drafts = value.rows("drafts") { obj ->
                EditBasket(savedMenu(obj.getJSONObject("menu")), plan(obj.getJSONObject("plan")),
                    obj.getBoolean("allow"), obj.getString("writing"), obj.text("editing"),
                    obj.getJSONObject("fields").fields()).restorePresets()
            }.associateBy { it.menu.id },
            tuning = value.rows("tuning") { obj ->
                val intent = plan(obj)
                obj.getString("key") to PortionEdit(obj.getBoolean("single"), intent.counts,
                    obj.getBoolean("allow"), intent.name, obj.text("preset"), intent.whole, intent.parts, intent.sameFacet, intent.budgetFen)
            }.toMap(),
            archive = value.strings("archive"),
            tagLibrary = if (value.has("tagLibrary")) value.rows("tagLibrary", ::facet) else emptyList(),
            seenDefinitions = value.strings("seenDefinitions"),
            quality = Quality.valueOf(value.getString("quality")),
            rules = rules(value.getJSONObject("rules"))
        )
    }
}

private const val HOME = "family.menu.3"

/** 早期家庭包可以只留下食记而从未手动保存菜单，两者迁移互不作为前置条件。 */
internal fun migratedLobby(
    source: String?, hour: Int, catalog: List<Food>, unknown: Set<Int>?, legacy: Int?,
    migrate: (MenuBook, List<MealMenu>, Int) -> List<MealMenu>,
): FamilyLobby {
    val book = MenuBook.decode(source)
    val initial = if (source == null) FamilyLobby(meal = currentMeal(hour))
        else FamilyLobby.upgrade(book, catalog, unknown)
    return initial.copy(menus = migrate(book, initial.menus, legacy ?: book.pools.size))
}

internal class HomeStore(context: Context, private val dining: DiningRoom?) {
    private val prefs = context.getSharedPreferences("kitchen", Context.MODE_PRIVATE)

    fun open(): FamilyLobby {
        // 即使新菜单已存在，也必须在展示任何入口之前读取待选与食记。
        dining?.openRecords()
        prefs.getString(HOME, null)?.let { return MenuCodec.decode(it) }
        // 首次空装只预览场景。升级不覆盖旧数据；若待选快照迁移失败则保留整个旧库供重试。
        val source = prefs.getString("menu.v1", null)
        val unknown = prefs.getStringSet("family.unreviewed", null)?.mapNotNull { it.toIntOrNull() }?.toSet()
        val legacy = if (prefs.contains("family.legacyCount")) prefs.getInt("family.legacyCount", 0) else null
        val next = migratedLobby(source, LocalTime.now().hour, LegacyFoods.menuV1, unknown, legacy) {
            book, menus, total -> dining?.migrate(book, menus, total) ?: menus
        }
        if (!write(next, true)) throw IOException("菜单升级尚未写入")
        return next
    }

    /** 保存菜单必须在切换页面前落盘；滑动、改草稿和输入文字交由系统排队写。 */
    fun write(next: FamilyLobby, durable: Boolean): Boolean {
        val change = prefs.edit().putString(HOME, MenuCodec.encode(next))
        if (!durable) {
            change.apply()
            return true
        }
        val previous = prefs.getString(HOME, null)
        if (change.commit()) return true
        // SharedPreferences 即使落盘失败也会先更新进程内映射，回退到原视图。
        prefs.edit().putString(HOME, previous).apply()
        return false
    }
}
