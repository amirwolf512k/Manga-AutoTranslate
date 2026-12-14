package com.amirwolf.mangatranslator

import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.text.Editable
import android.text.TextWatcher
import android.widget.*
import org.json.JSONArray

import android.webkit.*
import android.net.Uri

object SourceDirectory {
    private const val HOST = "amirwolf512-manga-autotranslate.hf.space"

    private fun valid(link: String): Boolean {
        val uri = Uri.parse(link)
        val host = uri.host ?: return false
        return link.length <= 4096 && uri.scheme in listOf("https","http") &&
            uri.userInfo == null && '.' in host && !host.startsWith("127.") &&
            !host.endsWith(".local") && link.none { it.isWhitespace() }
    }

    @android.annotation.SuppressLint("SetJavaScriptEnabled")
    fun show(activity: Activity, open: (String) -> Unit, fill: (String) -> Unit) {
        val web = WebView(activity)
        val dialog = AlertDialog.Builder(activity).setView(web)
            .setNegativeButton("بستن",null)
            .setNeutralButton("فهرست آفلاین") { _, _ -> offline(activity,open,fill) }
            .show()
        dialog.window?.setLayout(-1,-1)
        dialog.setOnDismissListener { web.stopLoading(); web.destroy() }
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
        }
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val uri = request.url
                if (uri.scheme == "https" && uri.host == HOST && uri.port == -1) return false
                if (request.isForMainFrame && request.hasGesture() && valid(uri.toString())) {
                    dialog.dismiss()
                    open(uri.toString())
                }
                return true
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onJsAlert(view: WebView?, url: String?, message: String?, result: JsResult): Boolean {
                if (url?.startsWith("https://$HOST/") != true || message == null ||
                    !(message.startsWith("MTLINKS ") || message.startsWith("MTSITE "))) return false
                result.confirm()
                val links = message.substringAfter(' ').lines()
                if (links.size in 1..100 && links.all(::valid)) {
                    if (message.startsWith("MTSITE ")) {
                        dialog.dismiss()
                        open(links.first())
                    } else {
                        AlertDialog.Builder(activity).setTitle("ادامهٔ ترجمه")
                            .setMessage("برای استفاده از فایل‌های روی سرور، ترجمه را در همین پنجره ادامه دهید. ترجمهٔ محلی تصاویر را با اینترنت گوشی می‌گیرد.")
                            .setPositiveButton("ادامه روی سرور", null)
                            .setNegativeButton("ورودی محلی") { _, _ ->
                                dialog.dismiss()
                                fill(links.joinToString("\n"))
                            }.show()
                    }
                }
                return true
            }
        }
        web.loadUrl("https://$HOST/#sources-native")
    }

    private fun offline(activity: Activity, open: (String) -> Unit, fill: (String) -> Unit) {
        val records = activity.assets.open("sources.json").bufferedReader().use { JSONArray(it.readText()) }
        val names = mutableListOf<String>()
        val links = mutableMapOf<String,String>()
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
            addView(results, LinearLayout.LayoutParams(-1,0,1f))
        }
        val dialog = AlertDialog.Builder(activity).setTitle("منابع و سایت‌ها")
            .setView(box).setNegativeButton("بستن",null).show()
        dialog.window?.setLayout(-1,(activity.resources.displayMetrics.heightPixels * .86).toInt())
        results.setOnItemClickListener { _, _, index, _ ->
            val url = links[rows.getItem(index)] ?: return@setOnItemClickListener
            AlertDialog.Builder(activity).setTitle(url)
                .setItems(arrayOf("باز کردن در مرورگر داخلی","کپی لینک","قرار دادن در ورودی")) { _, action ->
                    when (action) {
                        0 -> { dialog.dismiss(); open(url) }
                        1 -> {
                            val cb = activity.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            cb.setPrimaryClip(ClipData.newPlainText("URL",url))
                            Toast.makeText(activity,"لینک کپی شد",Toast.LENGTH_SHORT).show()
                        }
                        2 -> { dialog.dismiss(); fill(url) }
                    }
                }.show()
        }
    }
}
