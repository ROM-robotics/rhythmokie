package com.romrobotics.rhythmokie.client

import android.net.Uri
import java.util.Locale

data class StreamEndpoint(
    val baseUrl: String,
    val scheme: String,
    val host: String,
    val port: Int,
) {
    companion object {
        const val SUPPORTED_PROTOCOL = "http-sse"

        fun parse(raw: String): StreamEndpoint {
            val value = raw.trim()
            if (value.isEmpty()) {
                throw IllegalArgumentException("Scan or enter a Rhythmokie stream URL.")
            }
            val uri = try {
                Uri.parse(value)
            } catch (error: Exception) {
                throw IllegalArgumentException("That QR code is not a valid URL.")
            }
            val scheme = uri.scheme?.lowercase(Locale.US).orEmpty()
            if (scheme != "http" && scheme != "https") {
                throw IllegalArgumentException(
                    "Unsupported URL. Use the http:// Windows/Linux stream URL from Rhythmokie."
                )
            }
            val host = uri.host?.takeIf { it.isNotBlank() }
                ?: throw IllegalArgumentException("The stream URL has no IP address or host.")
            val protocol = uri.getQueryParameter("protocol")
            if (!protocol.isNullOrBlank() && protocol != SUPPORTED_PROTOCOL) {
                throw IllegalArgumentException("Unsupported stream protocol: $protocol")
            }
            val port = when {
                uri.port > 0 -> uri.port
                scheme == "https" -> 443
                else -> 80
            }
            val formattedHost = if (host.contains(":")) "[$host]" else host
            return StreamEndpoint(
                baseUrl = "$scheme://$formattedHost:$port",
                scheme = scheme,
                host = host,
                port = port,
            )
        }
    }
}
