package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category
import java.io.File

@Category(BakedAssets::class)
class LetteringTest {
    @Test fun preserveSixFrameBeatsAndMasterBounds() {
        val marks=LetterMarks.decode(File(Original.stage,"lettering.bin").readBytes())
        assertEquals(listOf(426,432,438,444,450,456),marks.map { it.frame })
        val word=marks.last()
        assertTrue(word.outlines.size>=3)
        val ink=word.outlines.flatMap { it.asList().chunked(2) }
        assertEquals(210f,ink.minOf { it.first() },1.5f)
        assertEquals(509f,ink.maxOf { it.first() },1.5f)
        assertEquals(340f,ink.minOf { it.last() },1.5f)
        assertEquals(430f,ink.maxOf { it.last() },1.5f)
        for(i in 0..4){
            val star=marks[i].outlines.single()
            assertEquals(20,star.size)
            assertEquals(235.2f+62.4f*i,star.toList().chunked(2).map { it.first() }.average().toFloat(),.6f)
        }
    }
}
