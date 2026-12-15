package com.amirwolf.mangatranslator

import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.net.Uri
import android.text.Editable
import android.text.TextWatcher
import android.webkit.JavascriptInterface
import android.webkit.JsResult
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.ArrayAdapter
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ListView
import android.widget.Toast
import com.chaquo.python.PyObject
import org.json.JSONArray
import org.json.JSONObject

object SourceDirectory {
    private const val LOCAL_ORIGIN = "https://local.mangasources/"

    private fun valid(link: String): Boolean {
        val uri = Uri.parse(link)
        val host = uri.host ?: return false
        return link.length <= 4096 && uri.scheme in listOf("https", "http") &&
            uri.userInfo == null && '.' in host && !host.startsWith("127.") &&
            !host.endsWith(".local") && link.none { it.isWhitespace() }
    }

    @SuppressLint("SetJavaScriptEnabled")
    fun show(
        activity: Activity,
        bridge: PyObject?,
        open: (String) -> Unit,
        fill: (String) -> Unit,
    ) {
        if (bridge == null) {
            offline(activity, open, fill)
            return
        }
        val web = WebView(activity)
        @Volatile var destroyed = false
        val dialog = AlertDialog.Builder(activity).setView(web)
            .setNegativeButton("بستن", null)
            .setNeutralButton("فهرست آفلاین") { _, _ -> offline(activity, open, fill) }
            .show()
        dialog.window?.setLayout(-1, -1)
        dialog.setOnDismissListener {
            destroyed = true
            web.stopLoading()
            web.destroy()
        }
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
        }

        val jsBridge = object {
            @JavascriptInterface
            fun callLibrary(payloadJson: String, callbackId: String) {
                Thread {
                    val raw = try {
                        bridge.callAttr("library_call", payloadJson).toString()
                    } catch (e: Throwable) {
                        JSONObject()
                            .put("ok", false)
                            .put("error", "خطا در موتور محلی گوشی: ${e.message ?: "نامشخص"}")
                            .toString()
                    }
                    if (destroyed) return@Thread
                    val qId = JSONObject.quote(callbackId)
                    val qRaw = JSONObject.quote(raw)
                    activity.runOnUiThread {
                        if (!destroyed) {
                            try {
                                web.evaluateJavascript(
                                    "window.__mtNativeResolve && window.__mtNativeResolve($qId, $qRaw);",
                                    null,
                                )
                            } catch (_: Exception) {}
                        }
                    }
                }.start()
            }

            @JavascriptInterface
            fun openSite(url: String) {
                if (!valid(url)) return
                activity.runOnUiThread {
                    if (!destroyed) {
                        dialog.dismiss()
                        open(url)
                    }
                }
            }

            @JavascriptInterface
            fun finishLinks(linksRaw: String) {
                val links = linksRaw.lines().map { it.trim() }.filter { it.isNotEmpty() }
                if (links.isEmpty() || !links.all(::valid)) return
                activity.runOnUiThread {
                    if (!destroyed) {
                        dialog.dismiss()
                        fill(links.joinToString("\n"))
                    }
                }
            }

            @JavascriptInterface
            fun closeDialog() {
                activity.runOnUiThread {
                    if (!destroyed) dialog.dismiss()
                }
            }

            @JavascriptInterface
            fun exportBackup(jsonText: String) {
                activity.runOnUiThread {
                    try {
                        val cb = activity.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        cb.setPrimaryClip(ClipData.newPlainText("MangaBackup", jsonText))
                    } catch (_: Exception) {}
                    try {
                        val dir = android.os.Environment.getExternalStoragePublicDirectory(
                            android.os.Environment.DIRECTORY_DOWNLOADS
                        )
                        dir.mkdirs()
                        val file = java.io.File(dir, "MangaTranslator-backup-${System.currentTimeMillis()}.json")
                        file.writeText(jsonText, Charsets.UTF_8)
                        Toast.makeText(activity, "بکاپ در Downloads ذخیره و کپی شد:\n${file.name}", Toast.LENGTH_LONG).show()
                    } catch (_: Exception) {
                        Toast.makeText(activity, "بکاپ در کلیپ‌بورد کپی شد", Toast.LENGTH_SHORT).show()
                    }
                }
            }

            @JavascriptInterface
            fun requestImportBackup() {
                activity.runOnUiThread {
                    if (destroyed) return@runOnUiThread
                    val input = EditText(activity).apply {
                        hint = "متن JSON بکاپ را اینجا Paste کنید"
                        minLines = 4
                        maxLines = 10
                    }
                    try {
                        val cb = activity.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        val clip = cb.primaryClip?.getItemAt(0)?.text?.toString()?.trim() ?: ""
                        if (clip.startsWith("{") && clip.contains("localStorage")) {
                            input.setText(clip)
                        }
                    } catch (_: Exception) {}
                    AlertDialog.Builder(activity)
                        .setTitle("بازیابی بکاپ")
                        .setView(input)
                        .setPositiveButton("بازیابی") { _, _ ->
                            val raw = input.text.toString().trim()
                            if (raw.isNotEmpty() && !destroyed) {
                                val q = JSONObject.quote(raw)
                                web.evaluateJavascript("window.__mtApplyBackup && window.__mtApplyBackup($q);", null)
                            }
                        }
                        .setNegativeButton("انصراف", null)
                        .show()
                }
            }
        }
        web.addJavascriptInterface(jsBridge, "MtAndroid")

        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val uri = request.url
                if (uri.scheme == "https" && uri.host == "local.mangasources") return false
                if (request.isForMainFrame && request.hasGesture() && valid(uri.toString())) {
                    dialog.dismiss()
                    open(uri.toString())
                }
                return true
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onJsAlert(view: WebView?, url: String?, message: String?, result: JsResult): Boolean {
                if (message == null) return false
                if (message.startsWith("MTSITE ")) {
                    result.confirm()
                    val u = message.substringAfter(' ').trim()
                    if (valid(u)) {
                        dialog.dismiss()
                        open(u)
                    }
                    return true
                }
                if (message.startsWith("MTLINKS ")) {
                    result.confirm()
                    val links = message.substringAfter(' ').lines().map { it.trim() }.filter { it.isNotEmpty() }
                    if (links.size in 1..100 && links.all(::valid)) {
                        dialog.dismiss()
                        fill(links.joinToString("\n"))
                    }
                    return true
                }
                return false
            }
        }

        val html = try {
            activity.assets.open("sources.html").bufferedReader().use { it.readText() }
        } catch (_: Exception) {
            ""
        }
        if (html.isNotEmpty()) {
            web.loadDataWithBaseURL(LOCAL_ORIGIN, html, "text/html", "UTF-8", null)
        } else {
            dialog.dismiss()
            offline(activity, open, fill)
        }
    }

    private fun offline(activity: Activity, open: (String) -> Unit, fill: (String) -> Unit) {
        val records = activity.assets.open("sources.json").bufferedReader().use { JSONArray(it.readText()) }
        val names = mutableListOf<String>()
        val links = mutableMapOf<String, String>()
        for (i in 0 until records.length()) {
            val r = records.getJSONArray(i)
            val url = r.getString(1)
            if (!valid(url)) continue
            val text = r.getString(0) + "  ·  " + r.getString(2) + "\n" + url
            names.add(text)
            links[text] = url
        }
        val search = EditText(activity).apply {
            hint = "جست‌وجوی نام، زبان یا دامنه"
            setSingleLine()
        }
        val results = ListView(activity)
        val rows = ArrayAdapter<String>(activity, android.R.layout.simple_list_item_1, names.toMutableList())
        results.adapter = rows
        search.addTextChangedListener(object : TextWatcher {
            override fun afterTextChanged(s: Editable?) {
                val query = s.toString().trim()
                rows.setNotifyOnChange(false)
                rows.clear()
                rows.addAll(names.filter { it.contains(query, ignoreCase = true) })
                rows.notifyDataSetChanged()
            }
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
        })
        val box = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            addView(search)
            addView(results, LinearLayout.LayoutParams(-1, 0, 1f))
        }
        val dialog = AlertDialog.Builder(activity).setTitle("منابع و سایت‌ها")
            .setView(box).setNegativeButton("بستن", null).show()
        dialog.window?.setLayout(-1, (activity.resources.displayMetrics.heightPixels * .86).toInt())
        results.setOnItemClickListener { _, _, index, _ ->
            val url = links[rows.getItem(index)] ?: return@setOnItemClickListener
            AlertDialog.Builder(activity).setTitle(url)
                .setItems(arrayOf("باز کردن در مرورگر داخلی", "کپی لینک", "قرار دادن در ورودی")) { _, action ->
                    when (action) {
                        0 -> { dialog.dismiss(); open(url) }
                        1 -> {
                            val cb = activity.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            cb.setPrimaryClip(ClipData.newPlainText("URL", url))
                            Toast.makeText(activity, "لینک کپی شد", Toast.LENGTH_SHORT).show()
                        }
                        2 -> { dialog.dismiss(); fill(url) }
                    }
                }.show()
        }
    }
}
