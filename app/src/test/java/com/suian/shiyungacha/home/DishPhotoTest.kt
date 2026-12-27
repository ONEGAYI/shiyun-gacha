package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test
import java.io.File

class DishPhotoTest {
    @Test fun onlyPrivateSinglePhotoNamesResolveAndPanoramasAndPortraitsDecodeBounded() {
        val root = File("private")
        val name = "9b9ae224-54e4-460e-8153-22c46372ae14.jpg"
        assertEquals(File(root, name), DishPhoto.resolve(root, name))
        for (unsafe in listOf(null, "", "../$name", "/$name", "content://$name", "D:\\$name", "a.jpg")) {
            assertNull(DishPhoto.resolve(root, unsafe))
        }
        assertEquals(640 to 320, DishPhoto.size(8000, 4000))
        assertEquals(320 to 640, DishPhoto.size(4000, 8000))
        assertEquals(5 to 3, DishPhoto.size(5, 3))
        assertEquals(1 to 640, DishPhoto.size(1, 8000))
    }
}
