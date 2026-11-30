package com.btlrecords.automationstudio

import android.app.Activity
import android.app.AlertDialog
import android.app.DownloadManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.util.Base64
import android.view.ViewGroup
import android.webkit.HttpAuthHandler
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import java.io.File

class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var progress: ProgressBar
    private var filePathCallback: ValueCallback<Array<Uri>>? = null
    private var operatorUsername: String? = null
    private var operatorPassword: String? = null
    private val filePickerRequest = 4102
    private val appUrl = "https://btl-python-automation-studio.onrender.com/"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(0xFF101014.toInt())
        }
        val header = TextView(this).apply {
            text = "BTL  •  AUTOMATION STUDIO"
            textSize = 16f
            setTextColor(0xFFFFD700.toInt())
            setPadding(20, 18, 20, 18)
        }
        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal)
        web = WebView(this)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.loadsImagesAutomatically = true
        web.settings.allowFileAccess = false
        web.settings.allowContentAccess = true
        web.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                view: WebView?,
                callback: ValueCallback<Array<Uri>>?,
                params: FileChooserParams?
            ): Boolean {
                filePathCallback?.onReceiveValue(null)
                filePathCallback = callback
                val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "*/*"
                    putExtra(Intent.EXTRA_MIME_TYPES, arrayOf(
                        "text/csv",
                        "application/vnd.ms-excel",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    ))
                }
                return try {
                    startActivityForResult(Intent.createChooser(intent, "Choose CSV or Excel file"), filePickerRequest)
                    true
                } catch (error: Exception) {
                    filePathCallback?.onReceiveValue(null)
                    filePathCallback = null
                    Toast.makeText(this@MainActivity, "Unable to open file picker", Toast.LENGTH_LONG).show()
                    false
                }
            }
        }
        web.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            startAuthenticatedDownload(url, userAgent, contentDisposition, mimeType)
        }
        web.webViewClient = object : WebViewClient() {
            override fun onPageStarted(view: WebView?, url: String?, favicon: android.graphics.Bitmap?) {
                progress.visibility = ProgressBar.VISIBLE
            }
            override fun onPageFinished(view: WebView?, url: String?) {
                progress.visibility = ProgressBar.GONE
            }
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val uri = request?.url ?: return true
                return uri.scheme != "https" || uri.host != "btl-python-automation-studio.onrender.com"
            }
            override fun onReceivedHttpAuthRequest(view: WebView?, handler: HttpAuthHandler?, host: String?, realm: String?) {
                if (host != "btl-python-automation-studio.onrender.com") {
                    handler?.cancel()
                    return
                }
                showLogin(handler)
            }
        }
        root.addView(header)
        root.addView(progress, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 6))
        root.addView(web, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        setContentView(root)
        if (savedInstanceState != null) web.restoreState(savedInstanceState) else web.loadUrl(appUrl)
    }

    private fun startAuthenticatedDownload(
        url: String,
        userAgent: String?,
        contentDisposition: String?,
        mimeType: String?
    ) {
        try {
            val uri = Uri.parse(url)
            if (uri.scheme != "https" || uri.host != "btl-python-automation-studio.onrender.com") {
                Toast.makeText(this, "Blocked download from an untrusted host", Toast.LENGTH_LONG).show()
                return
            }

            val username = operatorUsername
            val password = operatorPassword
            if (username.isNullOrEmpty() || password.isNullOrEmpty()) {
                Toast.makeText(this, "Please sign in again before downloading", Toast.LENGTH_LONG).show()
                return
            }

            val guessedName = URLUtil.guessFileName(url, contentDisposition, mimeType)
            val baseName = File(guessedName).name
            val dot = baseName.lastIndexOf('.')
            val uniqueName = if (dot > 0) {
                baseName.substring(0, dot) + "-" + System.currentTimeMillis() + baseName.substring(dot)
            } else {
                baseName + "-" + System.currentTimeMillis()
            }

            val request = DownloadManager.Request(uri).apply {
                val credentials = "$username:$password"
                val auth = Base64.encodeToString(credentials.toByteArray(Charsets.UTF_8), Base64.NO_WRAP)
                addRequestHeader("Authorization", "Basic $auth")
                if (!userAgent.isNullOrBlank()) addRequestHeader("User-Agent", userAgent)
                addRequestHeader("Cache-Control", "no-cache")
                setTitle(uniqueName)
                setDescription("BTL Automation Studio export")
                setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                setMimeType(mimeType ?: "application/octet-stream")
                setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, uniqueName)
            }
            val manager = getSystemService(DOWNLOAD_SERVICE) as DownloadManager
            manager.enqueue(request)
            Toast.makeText(this, "Download started. Check Notifications or Downloads.", Toast.LENGTH_LONG).show()
        } catch (error: Exception) {
            Toast.makeText(this, "Unable to start download: ${error.message ?: "unknown error"}", Toast.LENGTH_LONG).show()
        }
    }

    @Deprecated("Deprecated in Android API; retained for broad device compatibility")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == filePickerRequest) {
            val result = if (resultCode == RESULT_OK) {
                data?.data?.let { arrayOf(it) }
            } else null
            filePathCallback?.onReceiveValue(result)
            filePathCallback = null
        }
    }

    private fun showLogin(handler: HttpAuthHandler?) {
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(24, 8, 24, 0)
        }
        val user = EditText(this).apply { hint = "Operator username"; setSingleLine(true) }
        val pass = EditText(this).apply {
            hint = "Operator password"
            inputType = 129
            setSingleLine(true)
        }
        layout.addView(user)
        layout.addView(pass)
        AlertDialog.Builder(this)
            .setTitle("BTL Studio sign in")
            .setMessage("Enter your operator credentials")
            .setView(layout)
            .setPositiveButton("Sign in") { _, _ ->
                if (user.text.isNullOrBlank() || pass.text.isNullOrBlank()) {
                    Toast.makeText(this, "Enter both fields", Toast.LENGTH_SHORT).show()
                    handler?.cancel()
                } else {
                    operatorUsername = user.text.toString()
                    operatorPassword = pass.text.toString()
                    handler?.proceed(operatorUsername, operatorPassword)
                }
            }
            .setNegativeButton("Cancel") { _, _ -> handler?.cancel() }
            .setOnCancelListener { handler?.cancel() }
            .show()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        web.saveState(outState)
        super.onSaveInstanceState(outState)
    }

    override fun onBackPressed() {
        if (::web.isInitialized && web.canGoBack()) web.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        operatorPassword = null
        operatorUsername = null
        filePathCallback?.onReceiveValue(null)
        filePathCallback = null
        if (::web.isInitialized) web.destroy()
        super.onDestroy()
    }
}
