package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener

// Android 的 JSONObject 会覆盖重复键、宽松转换数值，且在得到对象之前就会递归。
// v1 只用对象、数组、字符串和非负整数。在进入本地编解码器前限制深度和节点数。
internal class ArchiveJson(bytes: ByteArray, private val maxFields: Int, private val maxItems: Int) {
    private val text = bytes.decodeToString(throwOnInvalidSequence = true)
    private var pos = 0
    private var nodes = 0

    private fun space() {
        while (pos < text.length && text[pos] in " \t\r\n") pos++
    }

    private fun take(c: Char): Boolean {
        space()
        if (text.getOrNull(pos) != c) return false
        pos++
        return true
    }

    private fun string(): String {
        require(take('"'))
        val start = pos
        var escaped = false
        while (true) {
            val c = text[pos++]
            require(c >= ' ')
            if (c == '"') {
                if (!escaped) return text.substring(start, pos - 1)
                return JSONTokener(text.substring(start - 1, pos)).nextValue() as String
            }
            if (c == '\\') {
                escaped = true
                val escape = text[pos++]
                require(escape in "\"\\/bfnrtu")
                if (escape == 'u') repeat(4) { require(text[pos++] in "0123456789abcdefABCDEF") }
            }
        }
    }

    private fun value(depth: Int): Any {
        require(depth <= 5 && ++nodes <= 128 * 1024)
        return when {
            take('{') -> JSONObject().apply {
                if (!take('}')) {
                    do {
                        val key = string()
                        require(length() < maxFields && !has(key) && take(':'))
                        put(key, value(depth + 1))
                    } while (take(','))
                    require(take('}'))
                }
            }
            take('[') -> JSONArray().apply {
                if (!take(']')) {
                    do {
                        require(length() < maxItems)
                        put(value(depth + 1))
                    } while (take(','))
                    require(take(']'))
                }
            }
            text[pos] == '"' -> string()
            else -> {
                val start = pos
                while (pos < text.length && text[pos] in '0'..'9') pos++
                require(pos - start in 1..10 && (pos == start + 1 || text[start] != '0'))
                text.substring(start, pos).toInt()
            }
        }
    }

    fun read(): JSONObject {
        val root = value(0) as JSONObject
        space()
        require(pos == text.length)
        return root
    }
}
