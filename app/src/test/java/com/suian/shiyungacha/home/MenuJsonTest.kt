package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class MenuJsonTest {
    private fun read(text: String) = ArchiveJson(text.encodeToByteArray(), 128, 512).read()

    @Test fun booleanSettingsAndNestedRulesFitWithoutAcceptingLooseJsonOrArbitraryDepth() {
        val value = read("""{"menu":{
            "facets":[{"single":true,"enabled":false}],
            "plans":[{"parts":{"row":{"all":["tea"]}}}],
            "dishes":[{"adoption":{"baseline":{"name":["豆浆"]}}}]
        }}""")
        val menu = value.getJSONObject("menu")
        val facet = menu.getJSONArray("facets").getJSONObject(0)
        assertEquals(true, facet.get("single"))
        assertEquals(false, facet.get("enabled"))
        assertEquals("tea", menu.getJSONArray("plans").getJSONObject(0)
            .getJSONObject("parts").getJSONObject("row").getJSONArray("all").get(0))
        assertEquals("豆浆", menu.getJSONArray("dishes").getJSONObject(0)
            .getJSONObject("adoption").getJSONObject("baseline").getJSONArray("name").get(0))
        for (invalid in listOf("TRUE", "False", "falsey", "true,", "null", "0.1", "[[[[[[[1]]]]]]]")) {
            assertThrows(invalid, IllegalArgumentException::class.java) { read("""{"value":$invalid}""") }
        }
    }
}
