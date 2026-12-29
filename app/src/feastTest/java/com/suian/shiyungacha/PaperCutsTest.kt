package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder
import org.junit.Assert.*
import org.junit.Test

class PaperCutsTest {
    // 以实测 F0、F221 的月箔四角验证定点数单位和乱序取样，独立于美术制版工具。
    private val data = ByteBuffer.allocate(300*21).order(ByteOrder.LITTLE_ENDIAN).apply {
        val start = shortArrayOf(5380,2047, 8014,3350, 6682,5949, 4034,4626)
        val seat = shortArrayOf(5364,12870, 7014,13367, 6220,14516, 4442,13909)
        for (i in 0..299) {
            putShort(1)
            put(0)
            put(255.toByte())
            put(4)
            for (v in if (i >= 218) seat else start) putShort(v)
        }
    }.array()

    @Test fun skipAndReplayUseOnlyTheRequestedCrescent() {
        val cuts = PaperCuts(data)
        for (f in listOf(0,221,0,299)) {
            cuts.seek(f)
            assertTrue(cuts.next())
            assertEquals(0, cuts.style)
            assertEquals(255, cuts.light)
            assertEquals(4, cuts.count)
            assertEquals(if (f == 0) 63.96875f else 402.1875f, cuts.xy[1], 0f)
            assertFalse(cuts.next())
        }
    }

    @Test fun rejectsTruncatedOrUnrecognizedGoldBeforeOpening() {
        assertThrows(IllegalArgumentException::class.java) { PaperCuts(data.copyOf(data.size-1)) }
        assertThrows(IllegalArgumentException::class.java) { PaperCuts(data + 1.toByte()) }
        assertThrows(IllegalArgumentException::class.java) { PaperCuts(data.copyOf().apply { this[2] = 12 }) }
    }

    @Test fun goldLeafCarriesItsOwnTextureOverTheCrackingWax() {
        val rows = ByteBuffer.allocate(300*21+38).order(ByteOrder.LITTLE_ENDIAN)
        for (i in 0..299) {
            if (i in 164..165) {
                rows.putShort(2)
                rows.put(if (i == 164) 7 else 3)
                rows.put(data,i*21+3,18)
                rows.put(if (i == 164) 10 else 11)
                rows.put(data,i*21+3,18)
            } else rows.put(data,i*21,21)
        }
        val cuts = PaperCuts(rows.array())
        cuts.seek(165)
        assertTrue(cuts.next())
        assertEquals(3, cuts.style)
        assertTrue(cuts.next())
        assertEquals(11, cuts.style)
        cuts.seek(164)
        assertTrue(cuts.next())
        assertEquals(7, cuts.style)
        assertTrue(cuts.next())
        assertEquals(10, cuts.style)
        assertThrows(IllegalArgumentException::class.java) {
            PaperCuts(data.copyOf().apply { this[2] = 10 })
        }
    }
}
