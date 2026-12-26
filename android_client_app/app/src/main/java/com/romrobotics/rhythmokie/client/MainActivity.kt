package com.romrobotics.rhythmokie.client

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Typeface
import android.os.Bundle
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import java.util.Locale

class MainActivity : AppCompatActivity(), StreamClient.Listener {
    private lateinit var connectionBadge: TextView
    private lateinit var connectScroll: ScrollView
    private lateinit var connectPanel: LinearLayout
    private lateinit var scanButton: Button
    private lateinit var manualUrlInput: EditText
    private lateinit var connectButton: Button
    private lateinit var connectStatus: TextView
    private lateinit var playerPanel: LinearLayout
    private lateinit var songTitle: TextView
    private lateinit var songMeta: TextView
    private lateinit var disconnectButton: Button
    private lateinit var playbackStatus: TextView
    private lateinit var currentChord: TextView
    private lateinit var currentLine: TextView
    private lateinit var mixInfo: TextView
    private lateinit var lyricsScroll: ScrollView
    private lateinit var lyricsContainer: LinearLayout

    private val streamClient = StreamClient(this)
    private val lineRows = ArrayList<LinearLayout>()
    private var playerVisible = false
    private var lastState: PlaybackState? = null
    private var lyricsSignature = ""
    private var activeLineIndex: Int? = null

    private val scanLauncher = registerForActivityResult(ScanContract()) { result ->
        val contents = result.contents
        if (contents.isNullOrBlank()) {
            connectStatus.text = "QR scan cancelled."
        } else {
            connectTo(contents)
        }
    }

    private val cameraPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) {
                launchScanner()
            } else {
                connectStatus.text = "Camera permission is required to scan the QR code. " +
                    "You can still enter the URL manually."
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        bindViews()
        scanButton.setOnClickListener { requestScanner() }
        connectButton.setOnClickListener {
            val value = manualUrlInput.text?.toString().orEmpty()
            connectTo(value)
        }
        disconnectButton.setOnClickListener { disconnectFromStream() }
        val saved = getSharedPreferences("rhythmokie_client", MODE_PRIVATE)
            .getString("last_url", "")
            .orEmpty()
        if (saved.isNotBlank()) {
            manualUrlInput.setText(saved)
        }
    }

    override fun onDestroy() {
        streamClient.disconnect()
        super.onDestroy()
    }

    private fun bindViews() {
        connectionBadge = findViewById(R.id.connectionBadge)
        connectScroll = findViewById(R.id.connectScroll)
        connectPanel = findViewById(R.id.connectPanel)
        scanButton = findViewById(R.id.scanButton)
        manualUrlInput = findViewById(R.id.manualUrlInput)
        connectButton = findViewById(R.id.connectButton)
        connectStatus = findViewById(R.id.connectStatus)
        playerPanel = findViewById(R.id.playerPanel)
        songTitle = findViewById(R.id.songTitle)
        songMeta = findViewById(R.id.songMeta)
        disconnectButton = findViewById(R.id.disconnectButton)
        playbackStatus = findViewById(R.id.playbackStatus)
        currentChord = findViewById(R.id.currentChord)
        currentLine = findViewById(R.id.currentLine)
        mixInfo = findViewById(R.id.mixInfo)
        lyricsScroll = findViewById(R.id.lyricsScroll)
        lyricsContainer = findViewById(R.id.lyricsContainer)
    }

    private fun requestScanner() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) ==
            PackageManager.PERMISSION_GRANTED
        ) {
            launchScanner()
        } else {
            cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    private fun launchScanner() {
        val options = ScanOptions()
            .setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            .setPrompt("Rhythmokie QR ကို ချိန်ပါ")
            .setBeepEnabled(false)
            .setOrientationLocked(false)
            .setCaptureActivity(PortraitCaptureActivity::class.java)
        scanLauncher.launch(options)
    }

    private fun connectTo(raw: String) {
        val endpoint = try {
            StreamEndpoint.parse(raw)
        } catch (error: IllegalArgumentException) {
            val message = error.message ?: "Invalid connection URL."
            connectStatus.text = message
            setBadge("ERR", R.drawable.bg_badge_error, R.color.red)
            return
        }
        if (endpoint.host == "0.0.0.0") {
            connectStatus.text = "0.0.0.0 is not a phone-reachable address. Scan the QR code again."
            setBadge("ERR", R.drawable.bg_badge_error, R.color.red)
            return
        }
        manualUrlInput.setText(raw.trim())
        manualUrlInput.clearFocus()
        hideKeyboard()
        getSharedPreferences("rhythmokie_client", MODE_PRIVATE)
            .edit()
            .putString("last_url", raw.trim())
            .apply()
        connectStatus.text = "Connecting to ${endpoint.baseUrl}…"
        streamClient.connect(endpoint)
    }

    private fun disconnectFromStream() {
        streamClient.disconnect()
        clearPlayer()
        playerVisible = false
        playerPanel.visibility = View.GONE
        connectScroll.visibility = View.VISIBLE
        connectStatus.text = "Disconnected. Scan the QR code to connect again."
        setBadge("OFF", R.drawable.bg_badge_off, R.color.badge_off_text)
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    override fun onStatus(status: StreamClient.StreamStatus, message: String) {
        when (status) {
            StreamClient.StreamStatus.CONNECTING -> {
                setBadge("…", R.drawable.bg_badge_wait, R.color.amber)
                if (!playerVisible) connectStatus.text = message
            }

            StreamClient.StreamStatus.CONNECTED -> {
                setBadge("ON", R.drawable.bg_badge_on, R.color.green)
                if (!playerVisible) connectStatus.text = message
            }

            StreamClient.StreamStatus.RECONNECTING -> {
                setBadge("RETRY", R.drawable.bg_badge_wait, R.color.amber)
                if (!playerVisible) {
                    connectStatus.text = "$message Retrying while Rhythmokie stays available."
                }
            }

            StreamClient.StreamStatus.ERROR -> {
                setBadge("ERR", R.drawable.bg_badge_error, R.color.red)
                if (!playerVisible) connectStatus.text = message
            }

            StreamClient.StreamStatus.DISCONNECTED -> {
                setBadge("OFF", R.drawable.bg_badge_off, R.color.badge_off_text)
                if (!playerVisible) connectStatus.text = message
            }
        }
    }

    override fun onState(state: PlaybackState) {
        lastState = state
        if (!playerVisible) {
            playerVisible = true
            connectScroll.visibility = View.GONE
            playerPanel.visibility = View.VISIBLE
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }
        updatePlayer(state)
    }

    private fun updatePlayer(state: PlaybackState) {
        songTitle.text = state.title.ifBlank { "Untitled song" }
        val meta = ArrayList<String>()
        if (state.key.isNotBlank()) meta.add("Key ${state.key}")
        state.bpm?.let { meta.add("BPM ${formatBpm(it)}") }
        val model = state.mix.model.ifBlank { state.separationMode }
        if (model.isNotBlank()) meta.add(model)
        songMeta.text = meta.joinToString(" · ")

        playbackStatus.text = buildString {
            append(if (state.playing) "Playing" else "Paused")
            append("  ·  ")
            append(formatTime(state.positionSeconds))
            append(" / ")
            append(formatTime(state.durationSeconds))
        }
        currentChord.text = state.current.chord.ifBlank { "—" }
        currentLine.text = state.current.line.ifBlank {
            if (state.lyricsLines.isEmpty()) "No lyric line at this time" else ""
        }
        val mix = ArrayList<String>()
        if (model.isNotBlank()) mix.add(model)
        if (state.mix.device.isNotBlank()) mix.add(state.mix.device.uppercase(Locale.US))
        mix.add("Vocal ${if (state.mix.vocalOn) "On" else "Off"}")
        mix.add("Rhythm ${if (state.mix.rhythmOn) "On" else "Off"}")
        mixInfo.text = mix.joinToString(" · ")

        val signature = lyricsSignature(state)
        if (signature != lyricsSignature) {
            lyricsSignature = signature
            rebuildLyrics(state)
            activeLineIndex = null
        }
        val wantedLine = state.current.lineIndex
        if (wantedLine != activeLineIndex) {
            activeLineIndex = wantedLine
            updateLineHighlight(wantedLine)
        }
    }

    private fun rebuildLyrics(state: PlaybackState) {
        lyricsContainer.removeAllViews()
        lineRows.clear()
        if (state.lyricsLines.isEmpty()) {
            val placeholder = TextView(this).apply {
                text = state.lyricsText.ifBlank {
                    "No lyrics are attached to this song. Follow the current chord above."
                }
                textSize = 16f
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.muted))
                setLineSpacing(0f, 1.2f)
                setPadding(dp(4), dp(8), dp(4), dp(8))
            }
            lyricsContainer.addView(placeholder)
            return
        }
        val eventsByLine = state.lyricsEvents.groupBy { it.line }
        state.lyricsLines.forEachIndexed { index, line ->
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(dp(12), dp(10), dp(12), dp(10))
                layoutParams = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT,
                ).apply {
                    bottomMargin = dp(6)
                }
                setBackgroundResource(R.drawable.bg_lyric_line)
            }
            val events = eventsByLine[index].orEmpty().sortedBy { it.offset }
            if (events.isNotEmpty()) {
                val chordView = TextView(this).apply {
                    text = events.joinToString("   ") { it.label }
                    textSize = 14f
                    setTypeface(typeface, Typeface.BOLD)
                    setTextColor(ContextCompat.getColor(this@MainActivity, R.color.accent))
                    letterSpacing = 0.03f
                }
                row.addView(chordView)
            }
            val lyricView = TextView(this).apply {
                text = line.text.ifBlank { "…" }
                textSize = 17f
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.foreground))
                setLineSpacing(0f, 1.18f)
                if (events.isNotEmpty()) {
                    setPadding(0, dp(2), 0, 0)
                }
            }
            row.addView(lyricView)
            lyricsContainer.addView(row)
            lineRows.add(row)
        }
    }

    private fun updateLineHighlight(activeIndex: Int?) {
        lineRows.forEachIndexed { index, row ->
            row.setBackgroundResource(
                if (activeIndex != null && index == activeIndex) {
                    R.drawable.bg_lyric_active
                } else {
                    R.drawable.bg_lyric_line
                }
            )
        }
        if (activeIndex != null && activeIndex in lineRows.indices) {
            lyricsScroll.post {
                val row = lineRows.getOrNull(activeIndex) ?: return@post
                lyricsScroll.smoothScrollTo(0, maxOf(0, row.top - dp(10)))
            }
        }
    }

    private fun clearPlayer() {
        lastState = null
        lyricsSignature = ""
        activeLineIndex = null
        lineRows.clear()
        lyricsContainer.removeAllViews()
        songTitle.text = "Waiting for song…"
        songMeta.text = ""
        playbackStatus.text = "Connected · waiting for playback state"
        currentChord.text = "—"
        currentLine.text = ""
        mixInfo.text = ""
    }

    private fun lyricsSignature(state: PlaybackState): String {
        val builder = StringBuilder()
        builder.append(state.title).append('|').append(state.songId).append('|')
        builder.append(state.lyricsStatus).append('|')
        state.lyricsLines.forEach { line ->
            builder.append(line.start).append(':').append(line.end)
                .append(':').append(line.text).append(';')
        }
        builder.append('|')
        state.lyricsEvents.forEach { event ->
            builder.append(event.line).append(',').append(event.offset)
                .append(',').append(event.label).append(',')
                .append(event.start).append(',').append(event.end).append(';')
        }
        if (state.lyricsLines.isEmpty()) {
            builder.append('|').append(state.lyricsText)
        }
        return builder.toString()
    }

    private fun setBadge(label: String, backgroundRes: Int, textColorRes: Int) {
        connectionBadge.text = label
        connectionBadge.setBackgroundResource(backgroundRes)
        connectionBadge.setTextColor(ContextCompat.getColor(this, textColorRes))
    }

    private fun formatTime(seconds: Double): String {
        val total = maxOf(0, seconds.toInt())
        return String.format(Locale.US, "%02d:%02d", total / 60, total % 60)
    }

    private fun formatBpm(bpm: Double): String =
        if (kotlin.math.abs(bpm - bpm.toInt()) < 0.05) {
            bpm.toInt().toString()
        } else {
            String.format(Locale.US, "%.1f", bpm)
        }

    private fun hideKeyboard() {
        val manager = getSystemService(Context.INPUT_METHOD_SERVICE) as? InputMethodManager
        manager?.hideSoftInputFromWindow(manualUrlInput.windowToken, 0)
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()
}
