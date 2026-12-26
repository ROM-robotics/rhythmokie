package com.romrobotics.rhythmokie.client

import android.content.pm.ActivityInfo
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import com.journeyapps.barcodescanner.CaptureActivity
import com.journeyapps.barcodescanner.DecoratedBarcodeView

/**
 * Portrait-only QR scanner with a compact square camera preview instead of a
 * full-screen viewfinder.
 */
class PortraitCaptureActivity : CaptureActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        super.onCreate(savedInstanceState)
    }

    override fun initializeContent(): DecoratedBarcodeView {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setBackgroundColor(Color.parseColor("#111827"))
            setPadding(dp(20), dp(28), dp(20), dp(20))
        }

        val title = TextView(this).apply {
            text = "Rhythmokie QR Scan"
            textSize = 22f
            setTextColor(Color.WHITE)
            setTypeface(typeface, Typeface.BOLD)
            gravity = Gravity.CENTER
        }
        root.addView(title)

        val hint = TextView(this).apply {
            text = "WiFi Stream tab က QR ကို scan လုပ်ပါ"
            textSize = 15f
            setTextColor(Color.parseColor("#D7DCE5"))
            gravity = Gravity.CENTER
            setPadding(0, dp(8), 0, 0)
        }
        root.addView(hint)

        val metrics = resources.displayMetrics
        val previewSize = minOf(
            metrics.widthPixels - dp(48),
            (metrics.heightPixels * 0.48f).toInt(),
            dp(360),
        ).coerceAtLeast(dp(200))

        val previewContainer = FrameLayout(this).apply {
            layoutParams = LinearLayout.LayoutParams(previewSize, previewSize).apply {
                topMargin = dp(22)
            }
            background = GradientDrawable().apply {
                setShape(GradientDrawable.RECTANGLE)
                setCornerRadius(dp(18).toFloat())
                setColor(Color.BLACK)
                setStroke(dp(2), Color.parseColor("#FC532B"))
            }
            clipToOutline = true
            setPadding(dp(3), dp(3), dp(3), dp(3))
        }

        val scanner = DecoratedBarcodeView(this).apply {
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT,
            )
            contentDescription = "Rhythmokie WiFi Stream QR scanner preview"
        }
        previewContainer.addView(scanner)
        root.addView(previewContainer)

        val bottomHint = TextView(this).apply {
            text = "ဖုန်းကို ထောင်ပြီး (Portrait) QR ကို ချိန်ပါ"
            textSize = 14f
            setTextColor(Color.parseColor("#D7DCE5"))
            gravity = Gravity.CENTER
            setPadding(0, dp(18), 0, 0)
        }
        root.addView(bottomHint)

        setContentView(root)
        return scanner
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()
}
