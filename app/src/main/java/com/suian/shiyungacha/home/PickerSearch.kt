package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun PickerSearch(
    query: String, change: (String) -> Unit, done: () -> Unit, modifier: Modifier,
    placeholder: String? = null,
) {
    var focused by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(12.dp)
    Row(modifier.background(if (focused) Pantry.paper else Pantry.soft, shape)
        .border(1.dp, if (focused) Pantry.jade else Pantry.edge, shape),
        verticalAlignment = Alignment.CenterVertically) {
        BasicTextField(query, change, singleLine = true,
            modifier = Modifier.weight(1f).heightIn(min = 48.dp)
                .onFocusChanged { focused = it.isFocused }
                .semantics { contentDescription = placeholder ?: "搜索菜品" }.padding(start = 10.dp),
            textStyle = TextStyle(color = Pantry.ink, fontSize = 16.sp),
            cursorBrush = SolidColor(Pantry.seal),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { done() }),
            decorationBox = { input ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (query.isEmpty() || focused) {
                        Canvas(Modifier.size(18.dp)) {
                            val u = size.width / 20f
                            drawCircle(Pantry.jade, 6 * u, Offset(8 * u, 8 * u), style = Stroke(2 * u))
                            drawLine(Pantry.jade, Offset(13 * u, 13 * u), Offset(18 * u, 18 * u),
                                2 * u, StrokeCap.Round)
                        }
                        Spacer(Modifier.width(6.dp))
                    }
                    Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                        if (query.isEmpty()) BoxWithConstraints {
                            val hint = placeholder ?: when {
                                maxWidth >= 155.dp * LocalDensity.current.fontScale -> "搜菜名、标签或餐品 ID"
                                maxWidth >= 96.dp * LocalDensity.current.fontScale -> "搜菜名或标签"
                                else -> "搜索"
                            }
                            Text(hint, maxLines = 1, overflow = TextOverflow.Ellipsis,
                                color = Pantry.hint, fontSize = 15.sp)
                        }
                        input()
                    }
                }
            })
        if (query.isNotEmpty()) {
            Box(Modifier.size(48.dp).clickable(role = Role.Button) { change("") }
                .semantics { contentDescription = "清除搜索" }, contentAlignment = Alignment.Center) {
                Mark(Symbol.Close, Pantry.jade, 20.dp)
            }
        }
    }
}
