package com.lukeneedham.common.webview

import android.content.Context
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView

/** The screen over a [WebViewHost] when the page failed to load: a message and a retry button. It swallows touches meant for the page below. */
internal class WebViewErrorView(
    context: Context,
    title: String,
    retryLabel: String,
    onRetry: () -> Unit,
    background: Int,
    textColor: Int,
    buttonColor: Int,
    buttonTextColor: Int,
) : LinearLayout(context) {

    init {
        orientation = VERTICAL
        gravity = Gravity.CENTER
        setBackgroundColor(background)
        isClickable = true
        layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        val density = resources.displayMetrics.density
        fun dp(value: Int) = (value * density).toInt()

        addView(TextView(context).apply {
            text = title
            textSize = 18f
            setTextColor(textColor)
            gravity = Gravity.CENTER
        })
        addView(
            TextView(context).apply {
                text = retryLabel
                textSize = 16f
                setTextColor(buttonTextColor)
                gravity = Gravity.CENTER
                minHeight = dp(48)
                setPadding(dp(24), dp(12), dp(24), dp(12))
                this.background = GradientDrawable().apply {
                    cornerRadius = dp(12).toFloat()
                    setColor(buttonColor)
                }
                isClickable = true
                setOnClickListener { onRetry() }
            },
            LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT).apply { topMargin = dp(16) },
        )
    }
}
