<div align="center">

# 📖 مترجم خودکار مانگا / مانهوا

[English README](README.en.md) · [فهرست کامل زبان‌ها](README.en.md#supported-languages)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/amirwolf5122/Manga-AutoTranslate/blob/main/Manga_Translator_Colab.ipynb)
[![Open In marimo](https://marimo.io/shield.svg)](https://molab.marimo.io/github/amirwolf5122/Manga-AutoTranslate/blob/main/Manga-AutoTranslate.py/server)
[![Hugging Face](https://img.shields.io/badge/Hugging%20Face-Space-FFD21E?logo=huggingface&logoColor=black)](https://amirwolf512-manga-autotranslate.hf.space/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![APK](https://img.shields.io/badge/APK-%D8%AF%D8%A7%D9%86%D9%84%D9%88%D8%AF-3DDC84?logo=android&logoColor=white)](https://github.com/amirwolf5122/Manga-AutoTranslate/releases/tag/app)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

![app](examples/app.webp)

**ورودی** (پوشه / عکس / ZIP / PDF / URL) · **تشخیص حباب** RT-DETR · **OCR** Paddle/Rapid · **ترجمهٔ کل فصل در یک درخواست** · **پاکسازی دو-عکسی** · **رندر فارسی** · **خروجی:** PDF / ZIP / HTML / PSD

</div>

---

## 🌐 Languages | زبان‌ها

[جدول کامل زبان‌ها](README.en.md#supported-languages) شامل ۲۵۴ گزینهٔ خروجی و ۱۶۳ گزینهٔ زبان صفحهٔ اصلی است. برای تشخیص متن عکس می‌توانید انگلیسی، چینی، ژاپنی یا کره‌ای را انتخاب کنید.

از نسخهٔ ۱.۱۴.۶۴۰ اگر زبان خروجی با یکی از زبان‌های انتخاب‌شدهٔ OCR یکسان باشد، برنامه پیش از شروع ترجمه هشدار می‌دهد. مثلاً برای تصویر انگلیسی نمی‌شود خروجی انگلیسی بریتانیایی گرفت. برای تصویر چینی هم هر دو گزینهٔ چینی ساده و سنتی مسدود می‌شوند. اگر فقط پاک‌سازی می‌خواهید، نیازی به تغییر زبان نیست.

Choose **Interface language** at the top to change the home screen. **Translation language** sets the language of the chapter and pencil corrections. Search by native or English name, or enter another language or dialect. **OCR** refers to the language in the original images. Translation quality depends on your model. The target sets text direction automatically. Missing fonts are fetched and cached as needed.

از بالای صفحه، **زبان رابط** و **زبان خروجی** را جدا انتخاب کنید. در کادر خروجی می‌توانید نام زبان یا گویش دلخواه را هم بنویسید. زبان OCR را مطابق متن تصاویر اصلی تنظیم کنید. جهت متن ترجمه و ویرایش با مداد از زبان خروجی تعیین می‌شود. با انتخاب زبان خروجی، گزینهٔ **ترتیب خواندن حباب‌ها** هم روی `rtl` یا `ltr` تنظیم می‌شود. در صورت نیاز می‌توانید بعد از انتخاب زبان آن را دستی تغییر دهید. تغییر زبان منو روی ترتیب خواندن اثر ندارد. زبان رابط در آپلود، منابع، نمایشگر و منوی نکو هم اعمال می‌شود. بخشی از برچسب‌ها ترجمهٔ ماشینی دارند و بعضی پیام‌ها ممکن است انگلیسی یا فارسی بمانند.

اگر فونت انتخابی و فونت‌های دستگاه حروف لازم را نداشته باشند، برنامه فونت معمولی مناسب را از خانوادهٔ [Noto](https://github.com/notofonts/noto-fonts) یا [Noto CJK](https://github.com/notofonts/noto-cjk) می‌گیرد و بعد از بررسی SHA-256 برای دفعات بعد نگه می‌دارد. دریافت اول اینترنت لازم دارد. برای تغییر مسیر ذخیره از `MANGA_FONT_CACHE` و برای غیرفعال کردن دانلود فونت جایگزین از `MANGA_FONT_OFFLINE=1` استفاده کنید. بارگذاری فونت شخصی هم امکان‌پذیر است.

```sh
python manga.py -i chapter.zip -o chapter.pdf --ocr-lang en --target-lang ja
```

## 🖼️ نمونه خروجی

<table>
<tr><th>قبل</th><th>دیباگ</th><th>پاکسازی</th><th>بعد</th></tr>
<tr align="center">
<td><img src="examples/before.jpg" width="190" alt="صفحهٔ اصلی قبل از ترجمه"/></td>
<td><img src="examples/debug.jpg" width="190" alt="خروجی دیباگ با مربع رنگی"/></td>
<td><img src="examples/clear.jpg" width="190" alt="حباب پاک‌شده بدون آسیب به هنر"/></td>
<td><img src="examples/after.jpg" width="190" alt="صفحهٔ ترجمه‌شده به فارسی"/></td>
</tr>
</table>

---

## ✨ امکانات

<table>
<tr>
<td width="50%" valign="top">

**🌐 ترجمه**

- **یک درخواست برای کل فصل** + استریم با پیش‌نمایشِ زندهٔ «X/Y دیالوگ»
- **بریف داستان** (`--brief`) — AI یک‌بار کل فصل را می‌خواند و خلاصهٔ داستان + لحن شخصیت‌ها را می‌سازد تا لحن‌ها ثابت بمانند
- **واژه‌نامهٔ اسامی** (`--glossary`) — معادل‌های قفل‌شدهٔ `English=فارسی`؛ اسم‌های جدید خودکار یادشان می‌ماند و فصل بعد خودش خوانده می‌شود
- **ضدسانسور** (`--safety-settings`) — فیلترهای گوگل BLOCK_NONE؛ خشونت و فحش با شدتِ اصلی، بدون `[CENSORED]`
- **تفکر عمیق** (پیش‌فرض روشن) — Gemini: `thinkingLevel=high` · OpenAI-سازگارها: `reasoning_effort=high`
- سبک پرامپت: `professional` / `lite` + قابل‌ویرایش کامل (`--instruction`)
- لنگرِ سبک + ضدِ فیک · Temperature / Top-P قابل تنظیم

</td>
<td width="50%" valign="top">

**🔑 مدیریت API**

- **چرخش خودکار چند کلید و چند مدل** — لیست با کاما = زنجیرهٔ فال‌بک
- **ضدلیمیت Gemini** — پیسینگِ نرخ + تشخیص سهمیهٔ روزانه + دکمهٔ ↻ برای مدل‌های **رایگانِ** زنده
- **هر سرویسی** — Gemini + custom در همهٔ رابط‌ها؛ در CLI: OpenAI، DeepSeek، Groq، xAI، Together، OpenRouter، Ollama
- **تشخیص خودکار ۴ فرمت API** از روی لینک — OpenAI Chat / Responses / Anthropic / Google

</td>
</tr>
<tr>
<td valign="top">

**🧹 پاکسازی (دو-عکسی)**

- خروجی هرگز مستقیم اینپینت نمی‌شود: نسخهٔ اول خوب پاک می‌شود → نواحی متن **خط‌به‌خط** به نسخهٔ دوم (خروجی) منتقل می‌شوند → هنر و دیوارِ حباب **بیت‌به‌بیت همان عکس اصلی** می‌ماند
- پلکانِ خودکار: پرکردنِ صاف → LaMa (پچ‌به‌پچ) → OpenCV — یکسان روی GPU / CPU / گوشی
- ماسکِ فقط-حروف · دور دومِ جارو (لاتین + CJK) · گیتِ شاهدِ متن (جای بی‌متن هرگز اینپینت نمی‌شود)

</td>
<td valign="top">

**✍️ رندر فارسی**

- فونتِ جداگانه برای هر لحن (فریاد / زمزمه / فکر / system / …)؛ اندازه از ارتفاعِ واقعی خطوطِ OCR
- متنِ چرخیده و تیترهای **خمیده (قوسی)** با قوسِ واقعی
- پنجرهٔ سیستم (Status / Quest) خط‌به‌خط با فونتِ مخصوص

</td>
</tr>
<tr>
<td colspan="2" valign="top">

**🧰 سایر**

- **کشِ مرحله‌ای** — هر چیزی عوض شود فقط همان بخش دوباره اجرا می‌شود؛ «ادامهٔ هوشمند» با عوض‌شدنِ مدل / پرامپت / بریف / واژه‌نامه
- زبان OCR: انگلیسی / کره‌ای / ژاپنی / چینی (هر ترکیب)
- ورودیِ چندفصل: `*` همه · `,` چند لینک · `1 > 14.jpg` بازه از اول · `1 < 14.jpg` از آخر
- نشانکِ «استخراج عکس» برای سایت‌های کپچادار — لینکِ همهٔ عکس‌های فصل خودکار می‌نشیند (اندروید: دکمهٔ 🌐)
- دیباگ (مربعِ رنگی + خروجی) · خوانندهٔ زنده با مقایسهٔ قبل/بعد
- همهٔ متن‌های رابط در یک فایل: `manga_sections/05_ui_texts.py`

</td>
</tr>
</table>
## بازبینی و اصلاح فصل

در نمایش زنده **مداد ← بازبینی** را بزنید. فهرست را می‌توانید با متن اصلی یا فارسی جست‌وجو کنید. فیلتر «نیاز به بررسی» حباب‌های شناسایی‌شده با ترجمهٔ خالی، حروف زبان مبدأ، فونت ریز، خطای نمایش یا نشانه‌های باقی‌ماندن متن را نشان می‌دهد. این تشخیص محلی است و ممکن است عنوان یا نام خاصی را هم علامت بزند.

- روی نتیجه بزنید تا حباب روی صفحه انتخاب شود. برای متن جاافتاده خودتان کادر بکشید. «قبل» و «بعد» را برای مقایسه بزنید.
- با **متن** ترجمه را دستی وارد کنید یا با **✓** دوباره ترجمه بگیرید. ویرایش دستی درخواست ترجمه ندارد و به خوانده‌شدن متن اصلی توسط OCR نیاز دارد.
- از **بازبینی ← برگشت / تکرار** برای تغییرات همین نشست استفاده کنید. سقف تاریخچه ۱۰ تغییر و مجموعاً ۲۴ مگابایت است.
- پس از پایان کار، **ذخیرهٔ خروجی** را تأیید کنید و فایل را دوباره دانلود کنید. این گزینه برای PDF، ZIP و HTML با فهرست کامل صفحات همین اجرا فعال است. فایل قبلی روی گوشی یا کامپیوتر خودکار عوض نمی‌شود.

فصل‌های قدیمی فاقد فهرست حباب‌ها ممکن است به پردازش مجدد نیاز داشته باشند.

## ⚡ اجرا

| روش | لینک / دستور |
|---|---|
| 🤗 **Hugging Face** (پیشنهادی) | [amirwolf512-manga-autotranslate.hf.space](https://amirwolf512-manga-autotranslate.hf.space/) |
| 📓 **Google Colab** (پیشنهادی) | [باز کردن نوت‌بوک](https://colab.research.google.com/github/amirwolf5122/Manga-AutoTranslate/blob/main/Manga_Translator_Colab.ipynb) ← `!bash manga.sh` |
| 🌐 **Molab Marimo** (پیشنهادی) | [باز کردن](https://molab.marimo.io/github/amirwolf5122/Manga-AutoTranslate/blob/main/Manga-AutoTranslate.py/server) ← `bash manga.sh` |
| 🤖 **اندروید — کامل** | [دانلود APK](https://github.com/amirwolf5122/Manga-AutoTranslate/releases/tag/app) (arm64 ~۸۸MB / armv7a ~۷۱MB / universal ~۱۳۷MB) — راهنما: [`android/README.md`](android/README.md) |
| ☁️ **مانگا کلود — سبک** | [Android ~۰٫۱MB · Windows x64/x86 · Linux x64/arm64/armhf](https://github.com/amirwolf5122/Manga-AutoTranslate/releases/tag/clouds) |
| 🛠 **Codespaces / Actions** | `bash manga.sh` — لینکِ عمومیِ خودکار |
| 💻 **لوکال** | پایین ⬇️ |

```bash
git clone https://github.com/amirwolf5122/Manga-AutoTranslate.git
cd Manga-AutoTranslate
Manga.bat        # ویندوز — منو: App / Web / CLI
bash manga.sh    # لینوکس / مک

# یا مستقیم:
python manga_app.py --web      # رابط وب
python manga_app.py            # پنجرهٔ دسکتاپ
python manga_app.py --cli      # CLI تعاملی
```

> محیط‌های پشتیبانی‌شده: ویندوز / لینوکس / مک (پنجرهٔ نیتیو) · Colab / Molab / Codespaces / Actions (وب + لینک عمومی) · اندروید

### 📱 کدام نسخهٔ اندروید؟

| 🌐 **مرورگر** | ☁️ **کلود** | 🏋️ **کامل** | |
|:---:|:---:|:---:|---|
| بدون نصب | ~۰٫۱ MB | ~۸۸ MB | **حجم** |
| روی سرور | روی سرور | داخل گوشی | **پردازش** |
| لازم | لازم | اختیاری | **اینترنت** |
| سریع‌ترین امتحان | گوشیِ کم‌جا | استفادهٔ همیشگی | **مناسبِ** |

<details>
<summary><b>⚙️ پارامترهای CLI — مرجع کامل</b></summary>

| پارامتر | توضیح | پیش‌فرض |
|---|---|---|
| `-i` / `-o` | ورودی / خروجی (`.pdf` `.zip` `.html` `.psd`) | اجباری |
| `--font` | فونت مناسب زبان خروجی | اختیاری |
| `--api-key` | کلید API (چندتایی با کاما = چرخش) | یا env `GEMINI_API_KEY` |
| `--model` | لیست مدل‌ها با کاما = فال‌بک خودکار | لیست رایگان Gemini |
| `--provider` | gemini / custom (+ سایر در CLI) | gemini |
| `--api-base` | دامنهٔ سرویس custom | — |
| `--ocr-lang` | en / ko / ja / zh (چندتایی) | en |
| `--target-lang` | کد یا نام زبان خروجی | fa |
| `--brief` | بریف داستان قبل از ترجمه | خاموش |
| `--glossary` | فایل واژه‌نامه `English=فارسی` | — |
| `--safety-settings` | ضدسانسور (BLOCK_NONE) | خاموش |
| `--deep-thinking` / `--no-deep-thinking` | تفکر عمیق | روشن |
| `--max-tokens` | سقف توکن خروجی: auto/8192/16384/32768/65536/custom | auto |
| `--temperature` / `--top-p` | خلاقیت مدل | 0.7 / 0.9 |
| `--prompt-mode` | professional / lite | professional |
| `--instruction` | فایل دستور مترجم (جایگزین کامل پرامپت) | — |
| `--clean-method` | lama-manga / lama-big / opencv | lama-manga |
| `--clean-only` | فقط پاکسازی (بدون ترجمه و کلید) | — |
| `--fake-translate` | تست بدون API (متن الکی) | — |
| `--clean-sfx` | پاکسازی SFX و متن استایل‌دار بیرون حباب | خاموش |
| `--active-tones` | فقط لحن‌های مشخص فعال بمانند | — |
| `--gpu` / `--cpu` | انتخاب سخت‌افزار | خودکار |
| `--debug` | مربع رنگی + خروجی دیباگ | — |
| `--workers` / `--batch-workers` | ورکر موازی OCR / پاکسازی | 3 / 3 |
| `--max-retries` | حداکثر تلاش (پیمایش زنجیرهٔ مدل‌ها) | 8 |
| `--api-timeout` | تایم‌اوت درخواست (ثانیه) | 30 |
| `--no-resume` / `--translate-retranslate` | شروع دوباره / ترجمهٔ از نو | ادامه |

فونت‌های لحن: `--font-normal` · `--font-shout` · `--font-whisper` · `--font-thought` · `--font-system` · `--font-letter` · `--font-narrator` · `--font-free` و…

</details>

> **🔑 لیمیت رایگان Gemini:** هر مدل رایگان سهمیهٔ روزانه دارد (به‌ازای هر کلید). برنامه خودش مدیریت می‌کند — فاصلهٔ امن بین درخواست‌ها؛ روی 429 اول کلید بعدی، بعد مدل بعدی؛ خطای سهمیهٔ روزانه فوراً تشخیص داده می‌شود؛ چند کلید + لیست چند-مدلی = چند برابر سهمیه.

---

## ⚠️ محدودیت‌ها

- تایتل‌های خیلی بزرگِ درهم‌با-نقاشی ممکن است کامل پاک نشوند؛ SFXهای هنری ترجمه نمی‌شوند (پاکسازی با `--clean-sfx`)
- روی CPU اینپینت LaMa کند است (نوارهای بلند باندبه‌باند)
- واترمارک‌های نصفه‌کاره گاهی به‌اشتباه دیالوگ تشخیص داده می‌شوند
- کیفیت ترجمه به مدل و OCR بستگی دارد؛ مدل‌های JSON-ناسازگار با `--max-retries` بیشتر امتحان شوند

---

## ☕ حمایت مالی

<div align="center">

ヾ(•ω•`)o

| 💎 **TON** | `UQBScvayaxagwTfRBhlLNaqw-sZuadlnBjSvn8OJz7XZJJzT` |
|:---:|:---|
| 🪙 **TRX** | `TMmLTaCjaW1L2xWZmpR2EBeNyCawCzEkwa` |

</div>

---

<div align="center">

**MIT** — آزاد برای استفادهٔ شخصی و غیرتجاری · حقوقِ مانگا/مانهوا متعلق به ناشر و خالقِ اثر است؛ این ابزار فقط برای مطالعهٔ شخصی است.

**توسعه‌دهنده:** [amirwolf5122](https://github.com/amirwolf5122) · **تلگرام:** [@Amir_wolf512](https://t.me/Amir_wolf512)

</div>
