package com.romrobotics.rhythmokie.client

import android.os.Handler
import android.os.Looper
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.atomic.AtomicInteger

class StreamClient(private val listener: Listener) {
    interface Listener {
        fun onState(state: PlaybackState)
        fun onStatus(status: StreamStatus, message: String)
    }

    enum class StreamStatus {
        CONNECTING,
        CONNECTED,
        RECONNECTING,
        ERROR,
        DISCONNECTED,
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private val session = AtomicInteger(0)
    @Volatile
    private var active = false
    @Volatile
    private var currentConnection: HttpURLConnection? = null
    private var worker: Thread? = null

    fun connect(endpoint: StreamEndpoint) {
        stopInternal()
        val id = session.incrementAndGet()
        active = true
        postStatus(StreamStatus.CONNECTING, "Connecting to ${endpoint.host}:${endpoint.port}…")
        worker = Thread({ runLoop(endpoint, id) }, "rhythmokie-stream").apply {
            isDaemon = true
            start()
        }
    }

    fun disconnect() {
        val wasBusy = active || worker != null
        stopInternal()
        if (wasBusy) {
            postStatus(StreamStatus.DISCONNECTED, "Disconnected from Rhythmokie.")
        }
    }

    private fun stopInternal() {
        active = false
        session.incrementAndGet()
        currentConnection?.disconnect()
        currentConnection = null
        worker?.interrupt()
        worker = null
    }

    private fun isCurrent(id: Int): Boolean = active && session.get() == id

    private fun runLoop(endpoint: StreamEndpoint, id: Int) {
        var attempt = 0
        while (isCurrent(id)) {
            try {
                validateManifest(endpoint, id)
                if (!isCurrent(id)) break
                streamEvents("${endpoint.baseUrl}/events", id)
                if (!isCurrent(id)) break
                postStatus(StreamStatus.RECONNECTING, "Stream ended; reconnecting…")
            } catch (error: Exception) {
                if (!isCurrent(id)) break
                val message = error.message?.takeIf { it.isNotBlank() } ?: "Connection failed."
                postStatus(
                    if (attempt == 0) StreamStatus.ERROR else StreamStatus.RECONNECTING,
                    message,
                )
            }
            if (!isCurrent(id)) break
            val delay = minOf(5000L, 1000L * (1L shl minOf(attempt, 4)))
            try {
                Thread.sleep(delay)
            } catch (_: InterruptedException) {
                break
            }
            attempt++
        }
    }

    private fun validateManifest(endpoint: StreamEndpoint, id: Int) {
        val connection = openConnection(
            "${endpoint.baseUrl}/connect?protocol=${StreamEndpoint.SUPPORTED_PROTOCOL}",
            id,
            readTimeoutMillis = 3500,
        )
        try {
            if (!isCurrent(id)) return
            val code = connection.responseCode
            if (code != HttpURLConnection.HTTP_OK) {
                throw IOException("Server returned HTTP $code.")
            }
            val body = connection.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val manifest = JSONObject(body)
            val protocol = manifest.optString("protocol", "")
            if (protocol.isNotBlank() && protocol != StreamEndpoint.SUPPORTED_PROTOCOL) {
                throw IOException("Unsupported stream protocol: $protocol")
            }
        } finally {
            if (currentConnection === connection) {
                currentConnection = null
            }
            connection.disconnect()
        }
    }

    private fun streamEvents(url: String, id: Int) {
        val connection = openConnection(url, id, readTimeoutMillis = 0)
        try {
            if (!isCurrent(id)) return
            val code = connection.responseCode
            if (code != HttpURLConnection.HTTP_OK) {
                throw IOException("Event stream returned HTTP $code.")
            }
            postStatus(StreamStatus.CONNECTED, "Connected to Rhythmokie.")
            connection.inputStream.bufferedReader(Charsets.UTF_8).use { reader ->
                var eventName = ""
                val data = StringBuilder()
                while (isCurrent(id)) {
                    val line = reader.readLine() ?: break
                    when {
                        line.isEmpty() -> {
                            if ((eventName.isEmpty() || eventName == "state") && data.isNotEmpty()) {
                                try {
                                    val state = PlaybackStateParser.parse(data.toString())
                                    postState(id, state)
                                } catch (error: Exception) {
                                    postStatus(
                                        StreamStatus.ERROR,
                                        "Invalid stream state: ${error.message ?: "parse error"}",
                                    )
                                }
                            }
                            eventName = ""
                            data.setLength(0)
                        }

                        line.startsWith(":") -> Unit
                        line.startsWith("event:") -> eventName = line.substring(6).trim()
                        line.startsWith("data:") -> {
                            if (data.isNotEmpty()) data.append('\n')
                            data.append(line.substring(5).trimStart())
                        }
                    }
                }
            }
        } finally {
            if (currentConnection === connection) {
                currentConnection = null
            }
            connection.disconnect()
        }
    }

    private fun openConnection(
        url: String,
        id: Int,
        readTimeoutMillis: Int,
    ): HttpURLConnection {
        val connection = URL(url).openConnection() as HttpURLConnection
        connection.connectTimeout = 4000
        connection.readTimeout = readTimeoutMillis
        connection.instanceFollowRedirects = true
        connection.setRequestProperty("Accept", "text/event-stream, application/json")
        connection.setRequestProperty("Cache-Control", "no-cache")
        connection.setRequestProperty("User-Agent", "RhythmokieAndroidClient/1.0")
        currentConnection = connection
        if (!isCurrent(id)) {
            connection.disconnect()
        }
        return connection
    }

    private fun postState(id: Int, state: PlaybackState) {
        if (!isCurrent(id)) return
        mainHandler.post {
            if (isCurrent(id)) listener.onState(state)
        }
    }

    private fun postStatus(status: StreamClient.StreamStatus, message: String) {
        mainHandler.post { listener.onStatus(status, message) }
    }
}
