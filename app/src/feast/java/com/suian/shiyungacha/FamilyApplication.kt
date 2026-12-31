package com.suian.shiyungacha

import android.app.Application
import android.content.Context
import android.content.Intent
import java.io.File

/** 家庭包专用。进程中断后不重播开场，首页按菜单 ID 恢复持久化的原桌。 */
internal class FamilyApplication : Application(), DiningRoom, MarketHost {
    val quality = MealQuality()
    val ledger by lazy { MealLedger(File(filesDir, "dining.json")) }
    var table: DiningTable? = null
        private set
    private var adjustment: Adjustment? = null

    override fun openRecords() { ledger }

    override val packs by lazy {
        PackStore.marketFamily(File(noBackupFilesDir, "packs"), openAsset = assets::open)
    }

    override val marketFeed: MarketFeed by lazy {
        MarketRepository(File(noBackupFilesDir, "market"), assets::open)
    }

    override fun migrate(old: MenuBook, menus: List<MealMenu>, legacyCount: Int): List<MealMenu> =
        ledger.migrate(old, menus, legacyCount, getSharedPreferences("feast19", MODE_PRIVATE).all)

    override fun shortage(menu: MealMenu, plan: Combination, rules: TableRules, allowRepeat: Boolean) =
        Recipe(menu, plan, rules).shortage(allowRepeat)

    override fun pending(menuId: String) = ledger.pending(menuId)
    override fun discard(menuId: String) = ledger.discard(menuId)
    override fun undoDiscard(menuId: String) = ledger.undoDiscard(menuId)

    override fun serve(
        context: Context, menu: MealMenu, plan: Combination, rules: TableRules,
        quality: Quality, allowRepeat: Boolean,
    ): Boolean {
        val ready = DiningTable.serve(ledger, menu, plan, rules, quality, allowRepeat,
            packs.published ?: PackLibrary()) { adjustment = it }
            ?: return false
        enter(context, ready)
        return true
    }

    override fun resume(context: Context, menu: MealMenu, rules: TableRules, quality: Quality): Boolean {
        val ready = DiningTable.resume(ledger, menu, rules, quality, packs.published ?: PackLibrary()) {
            adjustment = it
        } ?: return false
        enter(context, ready)
        return true
    }

    override fun journal(context: Context) = enter(context, null)

    override fun takeAdjustment() = adjustment.also { adjustment = null }

    private fun enter(context: Context, ready: DiningTable?) {
        table = ready
        adjustment = null
        context.startActivity(Intent(context, FeastActivity::class.java)
            .putExtra(JOURNAL, ready == null)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP))
    }

    companion object {
        const val JOURNAL = "open.journal"
    }
}
