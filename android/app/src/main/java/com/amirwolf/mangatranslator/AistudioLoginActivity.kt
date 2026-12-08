package com.amirwolf.mangatranslator

import android.annotation.SuppressLint
import android.accounts.Account
import android.accounts.AccountManager
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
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
 * کاربر یک‌بار در این WebView واردِ aistudio.google.com میشود؛ بعد از هرِ
 * ورودِ تازه، سشن شناسایی و «گرفتنِ همهٔ جیمیلها» خودکار اجرا میشود و
 * نتیجه ذخیره شده به اپ برمیگردد. دکمهٔ «گرفتن همهٔ جیمیلها» تک‌تکِ
 * authuser=0..9 را باز میکند، ایمیلِ هر حساب را از کلیدِ "oPEP7c" داخلِ
 * HTML میخواند و کوکیهایِ کاملِ لاگین را از CookieManager برمیدارد.
 * «از گوشی» جیمیلهایِ ثبت‌شدهٔ اندروید را لیست میکند (نیازمند اجازهٔ
 * مخاطبین) و برایِ ورودِ بدونِ رمز تلاش میکند؛ اگر گوشی سشنِ SID/LSID
 * ندهد، فقط ایمیل پیش‌پر میشود تا رمز را همین‌جا وارد کنی.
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
    private var sawLoginPage = false
    private var autoScan = false
    private var autoCaptureBusy = false
    private var deviceFlowActive = false
    private val knownSapisids = HashSet<String>()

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
            text = ("برایِ حسابِ جدید «➕ ورود جیمیل جدید» را بزن؛ بعد از ورود، "
                    + "خودکار ثبت و به اپ برمیگردی. برایِ ثبتِ همهٔ جیمیلهایِ "
                    + "لاگین‌شده «🔄 گرفتن همهٔ جیمیلها» را بزن.")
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
                val u = url ?: return
                if (u.contains("accounts.google.com")) sawLoginPage = true
                maybeAutoCapture(u)
            }
        }
        root.addView(web, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        try {
            val saved = loadAccounts(this)
            for (i in 0 until saved.length()) {
                val ck = saved.optJSONObject(i)?.optString("cookie") ?: ""
                Regex("SAPISID=([^;]+)").find(ck)?.let {
                    knownSapisids.add(it.groupValues[1])
                }
            }
        } catch (_: Exception) {
        }

        val bottom = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(CARD)
            setPadding(dp(10), dp(8), dp(10), dp(10))
        }
        val row1 = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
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
        row1.addView(grabBtn, LinearLayout.LayoutParams(
            0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        val devBtn = Button(this).apply {
            text = "📱 از گوشی"
            setTextColor(Color.parseColor("#aebadb")); textSize = 13.5f
            background = rounded(Color.parseColor("#16161c"), 14, 1,
                Color.parseColor("#3a4a6a"))
            setPadding(dp(12), dp(11), dp(12), dp(11))
            stateListAnimator = null
        }
        devBtn.setOnClickListener { pickDeviceAccount() }
        row1.addView(devBtn, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT,
            ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            marginStart = dp(6)
        })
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
        row1.addView(doneBtn, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.WRAP_CONTENT,
            ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            marginStart = dp(8)
        })
        bottom.addView(row1, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT))
        val row2 = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(6), 0, 0)
        }
        val newAccBtn = Button(this).apply {
            text = "➕ ورود جیمیل جدید"
            setTextColor(Color.parseColor("#aebadb")); textSize = 13.5f
            background = rounded(Color.parseColor("#16161c"), 14, 1,
                Color.parseColor("#3a4a6a"))
            setPadding(dp(12), dp(11), dp(12), dp(11))
            stateListAnimator = null
        }
        newAccBtn.setOnClickListener {
            sawLoginPage = false
            val cont = java.net.URLEncoder.encode(AI_URL, "UTF-8")
            try {
                web.loadUrl("https://accounts.google.com/AccountChooser" +
                    "?continue=$cont&hl=en")
            } catch (_: Exception) {
                web.loadUrl("https://accounts.google.com/ServiceLogin" +
                    "?continue=$cont")
            }
        }
        row2.addView(newAccBtn, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT))
        bottom.addView(row2, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT))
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

    private fun autoReturnToApp(delayMs: Long = 1100) {
        ui.postDelayed({
            try {
                setResult(RESULT_OK)
                finish()
            } catch (_: Exception) {
            }
        }, delayMs)
    }

    private fun currentSapisid(): String? {
        return try {
            val ck = CookieManager.getInstance().getCookie(AI_URL)
                ?: CookieManager.getInstance()
                    .getCookie("https://google.com") ?: ""
            Regex("SAPISID=([^;]+)").find(ck)?.groupValues?.get(1)
        } catch (_: Exception) {
            null
        }
    }

    private fun maybeAutoCapture(url: String?) {
        val u = url ?: return
        if (!u.contains("aistudio.google.com")) return
        if (scanning || autoCaptureBusy || deviceFlowActive) return
        val sid = currentSapisid() ?: return
        if (sid.isBlank() || knownSapisids.contains(sid)) return
        autoCaptureBusy = true
        if (!sawLoginPage) {
            // فقط بازشدنِ صفحه با سشنِ قبلی — ثبتِ ساکت و بدونِ برگشت
            knownSapisids.add(sid)
            autoCaptureBusy = false
            return
        }
        // کاربر همین الان واردِ حسابِ تازه شده — اسکنِ خودکار و برگشت
        knownSapisids.add(sid)
        setStatus("⏳ ورودِ تازه شناسایی شد — ثبتِ خودکارِ جیمیلها…")
        autoScan = true
        autoCaptureBusy = false
        ui.postDelayed({
            try {
                startScan()
            } catch (_: Exception) {
                autoScan = false
            }
        }, 900)
    }

    /* --------------------- device google accounts -------------------- */

    private fun deviceAccounts(): List<Account> {
        val out = mutableListOf<Account>()
        val seen = mutableSetOf<String>()
        try {
            val am = AccountManager.get(this)
            try {
                for (a in am.getAccountsByType("com.google")) {
                    if (a.name.contains('@')
                            && seen.add(a.name.lowercase())) out.add(a)
                }
            } catch (_: Exception) {
            }
            for (a in am.getAccounts()) {
                val t = a.type?.lowercase() ?: ""
                val nm = a.name ?: ""
                val isGmail = nm.endsWith("@gmail.com") ||
                        nm.endsWith("@googlemail.com")
                val isGoogleType = t == "com.google" ||
                        t == "com.google.work" || t == "cn.google" ||
                        t.endsWith(".google")
                if (nm.contains('@') && (isGoogleType || isGmail)
                        && seen.add(nm.lowercase())) {
                    out.add(a)
                }
            }
        } catch (_: Exception) {
        }
        return out
    }

    private fun hasAccountsPermission(): Boolean =
        checkSelfPermission(android.Manifest.permission.GET_ACCOUNTS) ==
                PackageManager.PERMISSION_GRANTED

    private fun pickDeviceAccount() {
        if (!hasAccountsPermission()) {
            requestPermissions(
                arrayOf(android.Manifest.permission.GET_ACCOUNTS), 7012)
            return
        }
        val accounts = deviceAccounts()
        if (accounts.isEmpty()) {
            setStatus("هیچ جیمیلِ گوگلی رویِ گوشی پیدا نشد — دستی وارد شو.", true)
            return
        }
        val items = accounts.map { "✉ ${it.name}" }.toMutableList()
        items.add("🌐 همهٔ جیمیلهای گوشی (تک‌تک امتحان کن)")
        android.app.AlertDialog.Builder(this)
            .setTitle("جیمیلهای گوشی")
            .setItems(items.toTypedArray()) { _, w ->
                if (w == items.size - 1) {
                    tryDeviceLoginAll(accounts)
                } else {
                    tryDeviceLogin(accounts[w])
                }
            }
            .setNegativeButton("بی‌خیال", null)
            .show()
    }

    private fun tokenFor(account: Account, type: String): String? {
        return try {
            val am = AccountManager.get(this)
            val fut = am.getAuthToken(account, type, Bundle(), null,
                null, null)
            val res = fut.result
            if (res?.containsKey(AccountManager.KEY_INTENT) == true) null
            else res?.getString(AccountManager.KEY_AUTHTOKEN)
        } catch (_: Exception) {
            null
        }
    }

    private fun transplantAndCapture(email: String, sid: String?,
                                    lsid: String?, hsid: String?,
                                    done: (Boolean) -> Unit) {
        try {
            val cm = CookieManager.getInstance()
            for (name in listOf("SID", "LSID", "HSID", "SAPISID",
                               "__Secure-1PSID", "__Secure-3PSID",
                               "SSID", "APISID")) {
                cm.setCookie("https://google.com", "$name=; Max-Age=0")
                cm.setCookie("https://accounts.google.com",
                             "$name=; Max-Age=0")
            }
            fun put(name: String?, value: String?) {
                if (name.isNullOrBlank() || value.isNullOrBlank()) return
                cm.setCookie("https://google.com",
                    "$name=$value; Domain=.google.com; Path=/; Secure")
                cm.setCookie("https://accounts.google.com",
                    "$name=$value; Domain=.google.com; Path=/; Secure")
            }
            put("SID", sid)
            put("LSID", lsid)
            put("HSID", hsid)
            cm.flush()
        } catch (_: Exception) {
        }
        setStatus("⏳ ورودِ خودکار با $email … (چند ثانیه)")
        try {
            web.loadUrl("https://accounts.google.com/")
        } catch (e: Exception) {
            done(false)
            return
        }
        var tries = 0
        val check = object : Runnable {
            override fun run() {
                try {
                    val ck = CookieManager.getInstance()
                        .getCookie("https://google.com") ?: ""
                    val aiCk = CookieManager.getInstance()
                        .getCookie(AI_URL) ?: ""
                    if (ck.contains("SAPISID")
                        && (ck.contains("__Secure-1PSID")
                                || aiCk.contains("__Secure-1PSID"))) {
                        captureAccountFromCookies(email, done)
                        return
                    }
                } catch (_: Exception) {
                }
                tries += 1
                if (tries >= 7) {
                    done(false)
                    return
                }
                ui.postDelayed(this, 1500)
            }
        }
        ui.postDelayed(check, 2500)
    }

    private fun captureAccountFromCookies(email: String,
                                          done: (Boolean) -> Unit) {
        try {
            val cookies = CookieManager.getInstance()
                .getCookie(AI_URL)
                ?: CookieManager.getInstance()
                    .getCookie("https://google.com") ?: ""
            if (!cookies.contains("SAPISID")) {
                done(false)
                return
            }
            Regex("SAPISID=([^;]+)").find(cookies)?.let {
                knownSapisids.add(it.groupValues[1])
            }
            val account = JSONObject().apply {
                put("email", email)
                put("authuser", 0)
                put("cookie", cookies)
            }
            saveAccount(account)
            setStatus("✔ ورودِ خودکار با $email موفق شد!")
            Toast.makeText(this, "جیمیل $email از گوشی ثبت شد",
                Toast.LENGTH_SHORT).show()
            if (!deviceFlowActive) autoReturnToApp()
            done(true)
        } catch (e: Exception) {
            done(false)
        }
    }

    private fun saveAccount(account: JSONObject) {
        try {
            val prefs = getSharedPreferences(PREFS, MODE_PRIVATE)
            val old = loadAccounts(this)
            val out = JSONArray()
            for (i in 0 until old.length()) {
                val o = old.optJSONObject(i) ?: continue
                if (o.optString("email")
                        .equals(account.optString("email"), true)) continue
                out.put(o)
            }
            out.put(account)
            prefs.edit().putString(KEY_ACCOUNTS, out.toString()).apply()
            if (prefs.getString(KEY_ACTIVE, "")?.isBlank() != false) {
                prefs.edit().putString(
                    KEY_ACTIVE, account.optString("email")).apply()
            }
        } catch (_: Exception) {
        }
    }

    private fun tryDeviceLogin(account: Account) {
        setStatus("در حال گرفتنِ سشنِ ${account.name} از گوشی …")
        Thread {
            val sid = tokenFor(account, "SID")
            val lsid = tokenFor(account, "LSID")
            val hsid = tokenFor(account, "HSID")
            ui.post {
                if (sid.isNullOrBlank() && lsid.isNullOrBlank()) {
                    setStatus("گوشی سشنِ کاملِ ${account.name} را به اپهای " +
                            "دیگر نمیدهد — رمز را همین‌جا یک‌بار وارد کن؛ " +
                            "دفعهٔ بعد خودکار میماند.", true)
                    try {
                        web.loadUrl(
                            "https://accounts.google.com/ServiceLogin" +
                                "?Email=" + java.net.URLEncoder.encode(
                                account.name, "UTF-8") +
                                "&continue=" + java.net.URLEncoder.encode(
                                AI_URL, "UTF-8"))
                    } catch (_: Exception) {
                        web.loadUrl(AI_URL)
                    }
                } else {
                    transplantAndCapture(account.name, sid, lsid, hsid) { ok ->
                        if (!ok) {
                            setStatus("ورودِ خودکار با ${account.name} " +
                                    "نشد — رمز را همین‌جا وارد کن.", true)
                            try {
                                web.loadUrl(
                                    "https://accounts.google.com/ServiceLogin" +
                                        "?Email=" + java.net.URLEncoder.encode(
                                        account.name, "UTF-8") +
                                        "&continue=" + java.net.URLEncoder.encode(
                                        AI_URL, "UTF-8"))
                            } catch (_: Exception) {
                                web.loadUrl(AI_URL)
                            }
                        }
                    }
                }
            }
        }.start()
    }

    private fun tryDeviceLoginAll(accounts: List<Account>) {
        deviceFlowActive = true
        val results = mutableListOf<Boolean>()
        fun next(idx: Int) {
            if (idx >= accounts.size) {
                deviceFlowActive = false
                val ok = results.count { it }
                setStatus(if (ok > 0)
                    "✔ $ok از ${accounts.size} جیمیلِ گوشی خودکار ثبت شد"
                else
                    "هیچ جیمیلِ گوشی خودکار نشد — رمز را دستی وارد کن.",
                    ok == 0)
                if (ok > 0) autoReturnToApp(1400)
                return
            }
            tryDeviceLogin(accounts[idx])
            ui.postDelayed({
                val ck = try {
                    CookieManager.getInstance().getCookie(AI_URL) ?: ""
                } catch (_: Exception) { "" }
                results.add(ck.contains("SAPISID"))
                if (ck.contains("SAPISID")) {
                    CookieManager.getInstance().setCookie(
                        AI_URL, "SAPISID=; Max-Age=0")
                }
                next(idx + 1)
            }, 16000)
        }
        next(0)
    }

    override fun onRequestPermissionsResult(
        requestCode: Int, permissions: Array<out String>,
        grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions,
            grantResults)
        if (requestCode == 7012) {
            if (grantResults.firstOrNull() ==
                PackageManager.PERMISSION_GRANTED) {
                pickDeviceAccount()
            } else {
                setStatus("اجازهٔ خواندنِ جیمیلها داده نشد.", true)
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
            autoScan = false
            setStatus("هیچ جیمیلی پیدا نشد — اول واردِ aistudio.google.com شو", true)
            return
        }
        try {
            val prefs = getSharedPreferences(PREFS, MODE_PRIVATE)
            val arr = JSONArray()
            for (a in found) {
                Regex("SAPISID=([^;]+)")
                    .find(a.optString("cookie"))
                    ?.let { knownSapisids.add(it.groupValues[1]) }
                arr.put(a)
            }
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
            if (autoScan) {
                autoScan = false
                autoReturnToApp(1400)
            }
        } catch (e: Exception) {
            autoScan = false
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
