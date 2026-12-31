package com.suian.shiyungacha

import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject

internal data class MealSnapshot(
    val pending: Map<String, TableOrder> = emptyMap(),
    val meals: Map<Long, MealRecord> = emptyMap(),
    val migrated: Boolean = false,
)

/** 同目录写完、同步后才原子替换。半写入的 .new 从来不是读源。 */
internal class MealStore(private val file: File) {
    fun load(): MealSnapshot {
        if (!file.exists()) return MealSnapshot()
        try {
            val root = JSONObject(file.readText())
            require(root.getInt("version") == 1)
            val orders = root.getJSONArray("pending").rows { it.order() }
            val meals = root.getJSONArray("meals").rows { row ->
                val order = row.optJSONObject("order")?.order()
                val original = order?.let { MealRecord(it) }
                    ?: MealRecord(null, row.getString("pool"), row.getJSONArray("legacy").dishes())
                val record = original.copy(
                    correction = row.optJSONArray("correction")?.dishes(),
                    draft = row.optJSONArray("draft")?.dishes(),
                    removed = row.getBoolean("removed"),
                    actualFen = row.money("actualFen"),
                    draftActual = row.optional("draftActual"),
                )
                record.correction?.let { require(it.size == record.original.size) }
                record.draft?.let { require(it.size == record.original.size) }
                row.getLong("stamp") to record
            }
            val snapshot = MealSnapshot(orders.associateBy { it.menuId }, meals.toMap(), root.getBoolean("migrated"))
            require(snapshot.pending.size == orders.size && snapshot.meals.size == meals.size)
            return snapshot
        } catch (e: JSONException) {
            throw IOException("食记格式错误", e)
        } catch (e: IllegalArgumentException) {
            throw IOException("食记内容无效", e)
        }
    }

    fun save(snapshot: MealSnapshot) {
        val root = JSONObject().put("version", 1).put("migrated", snapshot.migrated)
            .put("pending", snapshot.pending.values.json { it.json() })
            .put("meals", snapshot.meals.entries.json { (stamp, record) ->
                val row = JSONObject().put("stamp", stamp).put("removed", record.removed)
                    .put("actualFen", record.actualFen)
                if (record.order != null) row.put("order", record.order.json())
                else row.put("pool", record.pool).put("legacy", record.original.json())
                record.correction?.let { row.put("correction", it.json()) }
                record.draft?.let { row.put("draft", it.json()).put("draftActual", record.draftActual) }
                row
            })
        val next = File(file.parentFile, file.name + ".new")
        next.outputStream().use { out ->
            out.write(root.toString().toByteArray())
            out.fd.sync()
        }
        Files.move(next.toPath(), file.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
    }

    private fun TableOrder.json() = JSONObject()
        .put("menu", menuId).put("pool", pool).put("meal", meal.name).put("token", token)
        .put("preset", plan.name).put("plan", MenuCodec.plan(plan))
        .put("seats", seats.json { s ->
            JSONObject().put("group", s.groupId).put("category", s.category)
                .put("dish", s.dishId).put("name", s.name).put("model", s.model).put("photo", s.photo)
                .put("foodId", s.foodId).put("variantId", s.variantId)
                .put("variantLabel", s.variantLabel).put("priceFen", s.priceFen).apply {
                    if (s.sharedTags.isNotEmpty()) put("sharedTags", JSONArray(s.sharedTags))
                }
        })

    private fun JSONObject.order(): TableOrder {
        val menu = getString("menu")
        val pool = getString("pool")
        val meal = Meal.valueOf(getString("meal"))
        val token = getString("token")
        val seats = getJSONArray("seats").rows { seat ->
            val model = seat.optional("model")
            val shared = seat.optJSONArray("sharedTags")
            OrderSeat(seat.optional("group"), seat.getString("category"), seat.getString("dish"),
                seat.getString("name"), model, seat.optional("photo"),
                seat.optional("foodId") ?: LegacyFoods.foodId(model),
                if (shared == null) emptySet() else (0 until shared.length()).mapTo(linkedSetOf(), shared::getString),
                seat.optional("variantId"), seat.optional("variantLabel"), seat.money("priceFen"))
        }
        return if (has("plan")) TableOrder(menu, pool, meal, MenuCodec.plan(getJSONObject("plan")), seats, token)
        else TableOrder(menu, pool, meal, getString("preset"), seats, token)
    }

    private fun JSONObject.optional(key: String) = if (isNull(key)) null else getString(key)

    private fun List<JournalDish>.json() = json {
        JSONObject().put("category", it.category).put("name", it.name).put("quantity", it.quantity)
    }

    private fun JSONArray.dishes() = rows {
        JournalDish(it.optional("category"), it.getString("name"), it.getInt("quantity"))
    }

    private fun <T> Iterable<T>.json(block: (T) -> JSONObject) =
        JSONArray().also { array -> for (item in this) array.put(block(item)) }

    private fun <T> JSONArray.rows(block: (JSONObject) -> T) = List(length()) { block(getJSONObject(it)) }
}
