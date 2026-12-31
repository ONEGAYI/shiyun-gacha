package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.net.URL
import java.security.cert.Certificate
import javax.net.ssl.HttpsURLConnection

class MarketHttpTest {
    @Test fun onlyTheFamilyFlavorGetsNetworkAccess() {
        val permission = "android.permission.INTERNET"
        assertTrue(File("src/probe/AndroidManifest.xml").readText().contains(permission))
        for (source in listOf("main", "animatic", "feast")) {
            assertFalse(File("src/$source/AndroidManifest.xml").readText().contains(permission))
        }
    }

    @Test fun canonicalAddressAcceptsRepositoriesAndHttpsIndexesNotCredentialsOrLocalPaths() {
        assertEquals("https://github.com/home/menu/releases/latest/download/shiyun-index.json",
            marketEndpoint(" https://github.com/Home/menu.git "))
        assertEquals(marketEndpoint("https://github.com/Home/menu.git/"),
            marketEndpoint("https://GITHUB.com:443/home/Menu/releases/latest/download/shiyun-index.json"))
        assertEquals("https://menu.test/Kitchen/shiyun-index.json", marketEndpoint("https://MENU.test:443/Kitchen/"))
        assertEquals("https://menu.test/kitchen/shiyun-index.json", marketEndpoint("https://menu.test/kitchen/"))
        assertEquals("https://menu.test/kitchen/shiyun-index.json", marketEndpoint("https://menu.test/kitchen"))
        assertEquals("https://menu.test/index.json", marketEndpoint("https://menu.test/index.json"))
        for (bad in listOf("http://menu.test/feed.json", "file:///cache/index.json", "https://github.com/account",
                "https://github.com/home/repo/tree/main", "https://localhost/feed.json", "https://127.0.0.1/feed.json",
                "https://192.168.11.1/feed.json", "https://[::1]/feed.json", "https://public.test@localhost/feed.json",
                "https://menu.test:9000/feed.json", "https://menu.test/../feed.json", "https://menu.test/a%2Fb/feed.json",
                "https://menu.test/a\\feed.json", "https://menu.test/feed.json?token=1", "https://menu.test/feed.json#id")) {
            assertThrows(bad, PackError::class.java) { marketEndpoint(bad) }
        }
    }

    private class Reply(url: URL, val status: Int, val location: String?, val data: String) : HttpsURLConnection(url) {
        var disconnected = false
        override fun getResponseCode() = status
        override fun getHeaderField(name: String?) = if (name == "Location") location else null
        override fun getContentLengthLong() = data.length.toLong()
        override fun getInputStream() = data.byteInputStream()
        override fun disconnect() { disconnected = true }
        override fun usingProxy() = false
        override fun connect() = Unit
        override fun getCipherSuite() = "TLS"
        override fun getLocalCertificates(): Array<Certificate>? = null
        override fun getServerCertificates(): Array<Certificate> = emptyArray()
    }

    @Test fun aRedirectToAnotherGithubRepositoryCannotChangeTheSubscriptionSilently() {
        val address = marketEndpoint("https://github.com/home/menu")
        for (target in listOf("other/menu", "home/elsewhere")) {
            val opened = mutableListOf<Reply>()
            val http = MarketHttp { uri ->
                val redirect = "/$target/releases/latest/download/shiyun-index.json"
                Reply(uri.toURL(), if (opened.isEmpty()) 301 else 200, redirect, "ok").also(opened::add)
            }
            assertThrows(PackError::class.java) { http.open(address, 100).close() }
            assertEquals(1, opened.size)
            assertTrue(opened.single().disconnected)
        }
    }

    @Test fun httpsChecksEveryHopAndReleasesConnectionsOnFailureAndSuccess() {
        val entry = "https://github.com/Home/menu/releases/latest/download/shiyun-index.json"
        val release = "/Home/menu/releases/download/v1/shiyun-index.json"
        val cdn = "https://release-assets.githubusercontent.com/releases/abc?temporary=1%2B2"
        val opened = mutableListOf<Reply>()
        val http = MarketHttp { uri ->
            val location = when (uri.path) {
                URL(entry).path -> release
                release -> cdn
                else -> null
            }
            Reply(uri.toURL(), if (location == null) 200 else 302, location, "ok").also(opened::add)
        }
        assertEquals("ok", http.open(entry, 2).use { it.readBytes().decodeToString() })
        assertEquals(listOf(entry, "https://github.com$release", cdn), opened.map { it.url.toString() })
        assertTrue(opened.all { !it.instanceFollowRedirects && it.connectTimeout > 0 && it.readTimeout > 0 && it.disconnected })
        for (bad in listOf("file:///bad", "http://github.com/unsafe", "//localhost/foo",
                "https://github.com.evil.test/dish", "https://user@github.com/foo", "/../foo", entry)) {
            val replies = mutableListOf<Reply>()
            val loop = MarketHttp { uri -> Reply(uri.toURL(), 302, bad, "").also(replies::add) }
            assertThrows(PackError::class.java) { loop.open(entry, 100) }
            assertTrue(replies.size in 1..6 && replies.all { it.disconnected })
        }
        val tooBig = Reply(URL(entry), 200, null, "data")
        assertThrows(PackError::class.java) { MarketHttp { tooBig }.open(entry, 3) }
        assertTrue(tooBig.disconnected)
    }
}
