package com.suian.shiyungacha

import java.io.FilterInputStream
import java.io.InputStream
import java.net.InetAddress
import java.net.URI
import javax.net.ssl.HttpsURLConnection

private val dnsLabel = Regex("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
private val pathPart = Regex("[A-Za-z0-9._~-]+")

/** 只接受没有凭据、片段和路径转义的 HTTPS 域名。临时下载令牌只在重定向时放行。 */
internal fun marketUri(address: String, redirect: Boolean = false): URI =
    marketRead("请用公开的 HTTPS 地址，不能带账号、参数或特殊路径") {
        require(address.length in 1..(if (redirect) 8192 else 2048))
        val uri = URI(address)
        require(uri.scheme.equals("https", ignoreCase = true) && uri.port in listOf(-1, 443))
        val host = requireNotNull(uri.host).lowercase()
        val labels = host.split('.')
        require(host.length <= 253 && labels.size >= 2 && labels.all(dnsLabel::matches))
        require(labels.last().first() in 'a'..'z' && labels.last() !in setOf("localhost", "local", "internal"))
        require(uri.rawUserInfo == null && uri.rawFragment == null && (redirect || uri.rawQuery == null))
        require(uri.rawAuthority.equals(host + if (uri.port == 443) ":443" else "", ignoreCase = true))
        val path = uri.rawPath
        require("//" !in path && (path.isEmpty() || path == "/" || path.trim('/').split('/').all {
            pathPart.matches(it) && it != "." && it != ".."
        }))
        uri
    }

private val repository = Regex("/([a-zA-Z0-9][a-zA-Z0-9-]{0,38})/([a-zA-Z0-9._-]{1,104})/?")

internal fun marketEndpoint(address: String): String = marketRead("请填写 GitHub 仓库或 HTTPS 目录地址") {
    val uri = marketUri(address.trim())
    val host = uri.host.lowercase()
    val path = uri.rawPath
    val suffix = "/releases/latest/download/$MARKET_INDEX"
    if (host == "github.com" && (!path.endsWith(".json") || path.endsWith(suffix))) {
        val (owner, repo) = requireNotNull(repository.matchEntire(path.removeSuffix(suffix))).destructured
        val name = repo.lowercase().removeSuffix(".git")
        require(name.length in 1..100 && name != "." && name != "..")
        "https://github.com/${owner.lowercase()}/$name$suffix"
    } else {
        val index = if (path.endsWith(".json")) path else path.trimEnd('/') + "/$MARKET_INDEX"
        "https://$host$index"
    }
}

private fun connectPublic(uri: URI): HttpsURLConnection {
    for (ip in InetAddress.getAllByName(uri.host)) {
        val uniqueLocal = ip.address.size == 16 && (ip.address[0].toInt() and 0xfe) == 0xfc
        if (ip.isLoopbackAddress || ip.isSiteLocalAddress || ip.isLinkLocalAddress ||
            ip.isAnyLocalAddress || ip.isMulticastAddress || uniqueLocal) throw PackError("请用公开的 HTTPS 域名")
    }
    // 系统证书链和主机名校验保持默认，不接受自签证书或降级到 HTTP。
    return uri.toURL().openConnection() as HttpsURLConnection
}

private fun URI.redirect(location: String): URI {
    val target = URI(location)
    require(target.rawPath.split('/').none { it == "." || it == ".." })
    val next = marketUri(resolve(target).toString(), redirect = true)
    val githubAsset = host.equals("github.com", true) && next.host.lowercase() in setOf(
        "release-assets.githubusercontent.com", "objects.githubusercontent.com", "github-releases.githubusercontent.com",
    )
    if (!host.equals(next.host, true) && !githubAsset) throw PackError("下载地址跳转到了其他网站，请核对来源")
    // GitHub 的 latest 可以跳到同仓的版本附件或下载节点，不能静默转交给另一仓库。
    if (host.equals("github.com", true) && !githubAsset) {
        fun URI.project() = rawPath.trimStart('/').split('/', limit = 3).take(2).map { it.lowercase() }
        if (project() != next.project()) throw PackError("仓库地址已更改，请核对新地址并在来源页重新添加")
    }
    return next
}

internal fun interface MarketFetch {
    fun open(address: String, limit: Long): InputStream
}

internal class MarketHttp(
    private val connect: (URI) -> HttpsURLConnection = ::connectPublic,
) : MarketFetch {
    override fun open(address: String, limit: Long): InputStream = marketRead("无法连接餐品来源，请检查网络或导入离线 ZIP") {
        var uri = marketUri(address)
        repeat(6) {
            val connection = connect(uri)
            var reading = false
            try {
                connection.instanceFollowRedirects = false
                connection.useCaches = false
                connection.connectTimeout = 8_000
                connection.readTimeout = 15_000
                connection.setRequestProperty("Accept-Encoding", "identity")
                when (val code = connection.responseCode) {
                    301, 302, 303, 307, 308 -> uri = uri.redirect(connection.getHeaderField("Location"))
                    200 -> {
                        if (connection.contentLengthLong > limit) throw PackError("餐品文件超出允许大小，请检查来源")
                        val stream = object : FilterInputStream(connection.inputStream) {
                            override fun close() {
                                try { super.close() } finally { connection.disconnect() }
                            }
                        }
                        reading = true
                        return stream
                    }
                    else -> throw PackError("餐品来源暂时不可用（HTTP $code），可改用镜像或离线 ZIP")
                }
            } finally {
                if (!reading) connection.disconnect()
            }
        }
        throw PackError("下载地址跳转过多，请换用其他镜像")
    }
}
