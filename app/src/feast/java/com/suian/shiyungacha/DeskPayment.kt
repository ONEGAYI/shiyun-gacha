package com.suian.shiyungacha

import android.app.AlertDialog
import android.content.Context
import android.content.DialogInterface
import android.text.InputType
import android.view.WindowManager
import android.widget.EditText
import android.widget.FrameLayout
import kotlin.math.roundToInt

/** 原墙仍可一键定餐。只有在这里点「就吃这个」才提交改过的实付，取消不改待选。 */
internal fun paymentDialog(context: Context, bill: WallBill, confirm: (Long?) -> Boolean): AlertDialog {
    val builder = AlertDialog.Builder(context, R.style.FeastChoiceDialog)
    val input = EditText(builder.context).apply {
        setSingleLine()
        // 只提示键盘样式，不让数字过滤器把粘贴进来的负号、第二个小数点静默删掉。
        setRawInputType(InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL)
        contentDescription = "整餐实付（元）"
        hint = "可不填"
        setText(fenInput(bill.estimatedFen))
        setSelectAllOnFocus(true)
    }
    val field = FrameLayout(builder.context).apply {
        val inset = (24 * resources.displayMetrics.density).roundToInt()
        setPadding(inset, 0, inset, 0)
        addView(input, FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.WRAP_CONTENT)
    }
    val blank = if (bill.estimatedFen == null) "留空不记实付" else "留空按预计合计记录"
    val dialog = builder.setTitle("整餐实付（元）")
        .setMessage("${bill.estimate}，$blank。")
        .setView(field)
        .setNegativeButton("取消", null)
        .setPositiveButton("就吃这个", null)
        .create()
    dialog.window?.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE)
    dialog.setOnShowListener {
        input.requestFocus()
        dialog.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener {
            val text = input.text.toString()
            val amount = if (text.isBlank()) bill.estimatedFen else parseYuan(text) ?: run {
                input.error = "金额无效，请填非负数，最多两位小数"
                return@setOnClickListener
            }
            if (confirm(amount)) dialog.dismiss()
        }
    }
    return dialog
}
