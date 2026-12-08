package com.amirwolf.mangatranslator

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import org.json.JSONArray
import org.json.JSONObject

/**
 * ورود به AI Studio داخلِ خودِ اپ + کشفِ خودکارِ همهٔ جیمیلها.
 *
 * کاربر یک‌بار در این WebView واردِ aistudio.google.com میشود؛ دکمهٔ
 * «گرفتن همهٔ جیمیلها» تک‌تکِ authuser=0..9 را باز میکند، ایمیلِ
 * هر حساب را از کلیدِ "oPEP7c" داخلِ HTML میخواند (برای authuserِ
 * ناموجود همان حسابِ پیش‌فرض برمیگردد — پس با تکراریشدن میایستیم)
 * و کوکیهایِ کاملِ لاگین را از CookieManager برمیدارد. نتیجه در
 * SharedPreferences میماند و ترجمه با آن اجرا میشود — بدونِ افزونه.
 */
class AistudioLoginActivity : Activity() {

    companion object {
        const val PREFS = "manga_settings"
        const val KEY_ACCOUNTS = "manga_aistudio_accounts"
        const val KEY_ACTIVE = "manga_aistudio_active"
        const val MAX_AUTHUSER = 9
        const val AI_URL = "https://aistudio.google.com"

        fun loadAccounts(act: Activity): JSONArray {
            val out = JSONArray()
            try {
                val raw = act.getSharedPreferences(PREFS, MODE_PRIVATE)
                    .getString(KEY_ACCOUNTS, null)
                if (!raw.isNullOrBlank()) {
                    val arr = JSONArray(raw)
                    for (i in 0 until arr.length()) {
                        val o = arr.optJSONObject(i) ?: continue
                        if (o.optString("cookie").contains("SAPISID")) out.put(o)
                    }
                }
            } catch (_: Exception) {
            }
            return out
        }

        fun activeCookieJson(act: Activity): String {
            try {
                val arr = loadAccounts(act)
                val active = act.getSharedPreferences(PREFS, MODE_PRIVATE)
                    .getString(KEY_ACTIVE, "")?.trim() ?: ""
                if (arr.length() < 1) return ""
                if (active == "__auto__" && arr.length() > 1) {
                    val accounts = JSONArray()
                    for (i in 0 until arr.length()) {
                        val a = arr.optJSONObject(i) ?: continue
                        accounts.put(JSONObject().apply {
                            put("label", a.optString("email").ifBlank { "حساب ${i + 1}" })
                            put("authuser", a.optInt("authuser", 0))
                            put("cookie", a.optString("cookie"))
                        })
                    }
                    return JSONObject().put("auto", true)
                        .put("accounts", accounts).toString()
                }
                var chosen: JSONObject? = null
                for (i in 0 until arr.length()) {
                    val o = arr.optJSONObject(i) ?: continue
                    if (active.isNotEmpty() && o.optString("email") == active) {
                        chosen = o; break
                    }
                }
                chosen = chosen ?: arr.optJSONObject(0)
                chosen ?: return ""
                return JSONObject().apply {
                    put("authuser", chosen.optInt("authuser", 0))
                    put("cookie", chosen.optString("cookie"))
                    put("label", chosen.optString("email"))
                }.toString()
            } catch (_: Exception) {
                return ""
            }
        }
    }

    private val ui = Handler(Looper.getMainLooper())
    private lateinit var web: WebView
    private lateinit var statusTv: TextView
    private var scanning = false
    private var scanIndex = 0
    private var scanStop = false

    private fun dp(v: Int): Int =
        (v * resources.displayMetrics.density + 0.5f).toInt()

    private fun rounded(color: Int, radius: Int, stroke: Int, strokeColor: Int = 0): GradientDrawable {
        val g = GradientDrawable()
        g.setColor(color)
        g.cornerRadius = dp(radius).toFloat()
        if (stroke > 0) g.setStroke(dp(stroke), strokeColor)
        return g
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val BG = Color.parseColor("#060607")
        val CARD = Color.parseColor("#0d0d10")
        val TXT = Color.parseColor("#e8e6e1")
        val MUT = Color.parseColor("#97948c")
        val ACC = Color.parseColor("#ff4a3d")

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(BG)
        }

        val head = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(CARD)
            setPadding(dp(14), dp(12), dp(14), dp(10))
        }
        head.addView(TextView(this).apply {
            text = "ورود به AI Studio — جیمیلهای گوشی"
            setTextColor(TXT); textSize = 16f
            typeface = Typeface.DEFAULT_BOLD
        })
        statusTv = TextView(this).apply {
            text = ("با جیمیلِ گوشی وارد شو؛ بعد دکمهٔ «🔄 گرفتن همهٔ جیمیلها» را بزن — "
                    + "بدونِ افزونه، خودکار ثبت میشوند.")
            setTextColor(MUT); textSize = 12f
            setPadding(0, dp(4), 0, 0)
        }
        head.addView(statusTv)
        root.addView(head, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT))

        web = WebView(this)
        web.setBackgroundColor(Color.parseColor("#101014"))
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            loadWithOverviewMode = true
            useWideViewPort = true
            cacheMode = WebSettings.LOAD_DEFAULT
            userAgentString = userAgentString.replace(
                "; wv", "").replace("Version/4.0", "Version/4.0 Chrome/131")
            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
        }
        CookieManager.getInstance().apply {
            setAcceptCookie(true)
            setAcceptThirdPartyCookies(web, true)
        }
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(
                view: WebView?, request: WebResourceRequest?): Boolean {
                return false
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
            }
        }
        root.addView(web, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))

        val bottom = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setBackgroundColor(CARD)
            setPadding(dp(10), dp(8), dp(10), dp(10))
        }
        val grabBtn = Button(this).apply {
            text = "🔄 گرفتن همهٔ جیمیلها"
            setTextColor(Color.WHITE); textSize = 13.5f
            typeface = Typeface.DEFAULT_BOLD
            background = rounded(ACC, 14, 0)
            setPadding(dp(12), dp(11), dp(12), dp(11))
            stateListAnimator = null
        }
        grabBtn.setOnClickListener { startScan() }
        bottom.addView(grabBtn, LinearLayout.LayoutParams(
            0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        val doneBtn = Button(this).apply {
            text = "✓ بازگشت"
            setTextColor(TXT); textSize = 13.5f
            background = rounded(Color.parseColor("#16161c"), 14, 1,
                Color.parseColor("#3a3a45"))
            setPadding(dp(14), dp(11), dp(14), dp(11))
            stateListAnimator = null
        }
        doneBtn.setOnClickListener {
            setResult(RESULT_OK)
            finish()
        }
        bottom.addView(doneBtn, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT,
            ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            marginStart = dp(8)
        })
        root.addView(bottom, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT))

        setContentView(root)
        web.loadUrl(AI_URL)
    }

    private fun setStatus(t: String, error: Boolean = false) {
        ui.post {
            try {
                statusTv.text = t
                statusTv.setTextColor(
                    if (error) Color.parseColor("#ff8a80") else
                        Color.parseColor("#97948c"))
            } catch (_: Exception) {
            }
        }
    }

    /* --------------------------- account scan --------------------------- */

    private fun startScan() {
        if (scanning) return
        scanning = true
        scanStop = false
        scanIndex = 0
        val found = mutableListOf<JSONObject>()
        scanNext(found)
    }

    private fun scanNext(found: MutableList<JSONObject>) {
        if (scanStop || scanIndex > MAX_AUTHUSER) {
            finishScan(found)
            return
        }
        val n = scanIndex
        setStatus("در حال چکِ جیمیلِ ${n + 1} … (authuser=$n)")
        try {
            web.loadUrl("$AI_URL/?authuser=$n")
        } catch (e: Exception) {
            finishScan(found)
            return
        }
        // صفحهٔ JS-heavy است — چند لحظه فرصت میدهیم تا سشن و HTML آماده شود
        ui.postDelayed({
            if (scanStop) return@postDelayed
            readEmailFromPage { email ->
                ui.postDelayed({
                    if (scanStop) return@postDelayed
                    probeAccount(n, email, found)
                }, 1800)
            }
        }, 2600)
    }

    private fun readEmailFromPage(cb: (String?) -> Unit) {
        try {
            web.evaluateJavascript(
                "(function(){try{var t=Array.from(document.scripts||[])" +
                    ".map(function(s){return s.textContent||''}).join('\\n');" +
                    "var m=t.match(/\"oPEP7c\":\"([^\"]+)\"/);" +
                    "if(m&&m[1]&&m[1].indexOf('@')>=0)return m[1];" +
                    "m=t.match(/[a-zA-Z0-9._%\\-]+@(gmail|googlemail|google)\\.com/);" +
                    "return m?m[0]:''}catch(e){return ''}})()"
            ) { v ->
                var email: String? = null
                try {
                    val s = v ?: ""
                    if (s.length > 2 && s.startsWith("\"")) {
                        email = s.substring(1, s.length - 1)
                            .replace("\\u0040", "@")
                        if (email == "null" || !email.contains("@")) email = null
                    } else if (s.contains("@")) {
                        email = s.trim('"')
                    }
                } catch (_: Exception) {
                    email = null
                }
                cb(email?.lowercase())
            }
        } catch (e: Exception) {
            cb(null)
        }
    }

    private fun probeAccount(n: Int, email: String?, found: MutableList<JSONObject>) {
        val cookies = try {
            CookieManager.getInstance().getCookie(AI_URL) ?: ""
        } catch (e: Exception) {
            ""
        }
        if (cookies.contains("SAPISID")) {
            if (email != null && found.any {
                    it.optString("email").equals(email, true)
                }) {
                // authuserِ بعدی وجود ندارد — همان حسابِ پیش‌فرض برگشت
                finishScan(found)
                return
            }
            val account = JSONObject().apply {
                put("email", email ?: "")
                put("authuser", n)
                put("cookie", cookies)
            }
            if (email != null || found.none { it.optString("email").isBlank() }) {
                found.add(account)
                setStatus("✔ جیمیلِ ${email ?: "بی‌نام"} ثبت شد — چکِ بعدی…")
            }
            if (email == null && n > 0) {
                // بدونِ ایمیل، حسابِ دوم به بعد قابلِ تفکیک نیست
                finishScan(found)
                return
            }
        } else if (n == 0) {
            setStatus("هنوز لاگین نشده — اول با جیمیل وارد شو", error = true)
            scanning = false
            return
        }
        scanIndex += 1
        ui.postDelayed({ scanNext(found) }, 700)
    }

    private fun finishScan(found: MutableList<JSONObject>) {
        scanning = false
        scanStop = true
        if (found.isEmpty()) {
            setStatus("هیچ جیمیلی پیدا نشد — اول واردِ aistudio.google.com شو", true)
            return
        }
        try {
            val prefs = getSharedPreferences(PREFS, MODE_PRIVATE)
            val arr = JSONArray()
            for (a in found) arr.put(a)
            prefs.edit().putString(KEY_ACCOUNTS, arr.toString()).apply()
            if (prefs.getString(KEY_ACTIVE, "")?.isBlank() != false) {
                prefs.edit().putString(
                    KEY_ACTIVE, found[0].optString("email")).apply()
            }
            val names = found.joinToString("، ") {
                it.optString("email").ifBlank { "بی‌نام" }
            }
            setStatus("✔ ${found.size} جیمیل ثبت شد: $names")
            Toast.makeText(this,
                "${found.size} جیمیل برایِ ترجمه ثبت شد",
                Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            setStatus("ذخیره ناموفق: ${e.message}", true)
        }
    }

    override fun onBackPressed() {
        if (web.canGoBack()) {
            web.goBack()
            return
        }
        setResult(RESULT_OK)
        super.onBackPressed()
    }

    override fun onDestroy() {
        try {
            web.destroy()
        } catch (_: Exception) {
        }
        scanStop = true
        super.onDestroy()
    }
}
