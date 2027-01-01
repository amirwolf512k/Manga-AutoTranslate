# آموزش‌های ویدیویی

[صفحهٔ اصلی](README.md) · [English](TUTORIALS.en.md) · [1.14.665](https://github.com/amirwolf512k/Manga-AutoTranslate/releases/tag/tutorials-1.14.665)

برای ترجمهٔ اولین فصل با گوشی، ویدیوی اول را ببین. اگر می‌خواهی پردازش روی سرور انجام شود، از ویدیوی کلود شروع کن. آموزش سوم برای ساخت برنامه از روی سورس است.

| آموزش | زمان | صدا |
|---|---|---|
| [ترجمهٔ اولین فصل در اندروید](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/01-first-chapter-fa.mp4) | 0:54 | گویندگی مصنوعی فارسی |
| [راه‌اندازی مانگا کلود با گیت‌هاب](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/02-cloud-fa.mp4) | 1:03 | راهنمای متنی روی تصویر |
| [ساخت نسخهٔ آزمایشی اندروید روی لینوکس](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/03-build-fa.mp4) | 0:54 | گویندگی مصنوعی فارسی |

تصاویر رابط کاربری برای آموزش بازسازی شده‌اند. جای دکمه‌ها ممکن است در دستگاه یا نسخهٔ شما متفاوت باشد.

[دانلود فارسی و انگلیسی در یک فایل ZIP، حدود ۶۹ مگابایت](https://github.com/amirwolf512k/Manga-AutoTranslate/archive/refs/tags/tutorials-1.14.665.zip)

## قبل از شروع

- **[اندروید کامل](https://github.com/amirwolf512k/Manga-AutoTranslate/releases/tag/app)** — اگر نوع پردازنده را نمی‌دانی، `MangaTranslator-universal.apk` را بگیر. زبان تشخیص متن باید با نوشتهٔ داخل حباب‌ها یکی باشد. برای نمونهٔ ویدیوی اول، ورودی انگلیسی و خروجی فارسی است.
- **[مانگا کلود](https://github.com/amirwolf512k/Manga-AutoTranslate/releases/tag/clouds)** — کدی را که خودت در برنامه درخواست کردی فقط در [صفحهٔ رسمی گیت‌هاب](https://github.com/login/device) وارد کن. لینک وب عمومی است. کلید یا فایل خصوصی وارد نکن. بعد از کار «پایان نشست» را بزن و وضعیت اجرا را در بخش Actions بررسی کن.
- **[دستورهای ساخت لینوکس](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/Commands.txt)** — این دستورات برای ساخت فایل آزمایشی اندروید هستند. در `local.properties` مسیر واقعی SDK خودت را بنویس. این فایل نصب برای انتشار عمومی آماده نشده است.

## ۴۰ کلیپ تنظیمات

[دانلود بستهٔ فارسی، حدود ۱۳ مگابایت](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/Manga-Settings-fa.zip) · هر کلیپ ۹ ثانیه، با توضیح متنی و بدون صدا

فایل ZIP را کامل استخراج کن. برای جست‌وجو، `index.html` را در مرورگر باز کن و پوشهٔ `clips` را کنار آن نگه دار. اگر مرورگر گوشی پخش محلی را محدود کرد، فایل‌های MP4 داخل همان پوشه را مستقیم باز کن.

اعداد داخل کلیپ‌ها نمونه‌اند. بعضی تنظیمات فقط در وب یا برای مدل‌های خاص دیده می‌شوند.

### زبان و ورودی

| شماره | کلیپ | کاربرد |
|---|---|---|
| 01 | [زبان رابط](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-01-interface-fa.mp4) | برای منوی فارسی این گزینه را عوض کن. زبان ترجمه را جدا انتخاب می‌کنی. |
| 02 | [زبان خروجی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-02-target-fa.mp4) | زبان ترجمه را اینجا انتخاب کن. برای صفحهٔ انگلیسی، مقصد فارسی یعنی متن حباب‌ها فارسی می‌شود. |
| 03 | [انتخاب فایل](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-03-upload-fa.mp4) | عکس‌های یک فصل را با هم انتخاب کن. برای فصل‌های جدا، هر کدام را در یک فایل زیپ بگذار. |
| 04 | [ورودی لینک](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-04-links-fa.mp4) | برای چند فصل، لینک مستقیم هر فصل را در یک خط جدا وارد کن. صفحهٔ اصلی سایت کافی نیست. |
| 05 | [منابع](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-05-sources-fa.mp4) | اثر را در منابع باز کن و نشانک بزن. برای ترجمه، فصل را انتخاب و به ورودی اضافه کن. |
| 06 | [زبان تشخیص متن](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-06-ocr-fa.mp4) | زبان نوشتهٔ روی عکس را انتخاب کن. اگر مانهوای کره‌ای ترجمهٔ انگلیسی دارد، انگلیسی را بزن. |

### سرویس و مدل

| شماره | کلیپ | کاربرد |
|---|---|---|
| 07 | [سرویس ترجمه](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-07-provider-fa.mp4) | برای انتخاب خودکار از بین سرویس‌های آماده، حالت خودکار را بگذار. برای کنترل بیشتر یک سرویس مشخص کن. |
| 08 | [حالت جمینای](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-08-gemini-mode-fa.mp4) | حالت رایگان به اینترنت نیاز دارد و ممکن است چند درخواست بفرستد. حالت کلید به کلید معتبر نیاز دارد. |
| 09 | [آدرس سفارشی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-09-endpoint-fa.mp4) | در حالت سفارشی، نشانی واقعی سرویس‌دهنده را وارد کن. قبل از وارد کردن کلید، دامنه را بررسی کن. |
| 10 | [کلید سرویس](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-10-keys-fa.mp4) | در حالت کلید، کلید همان سرویس را در محیط مورد اعتماد وارد کن. آن را در عکس یا لینک عمومی منتشر نکن. |
| 11 | [تست اتصال](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-11-key-test-fa.mp4) | در صورت دسترسی به دکمهٔ تست، کلید و مدل را بررسی کن. تست ممکن است از سهمیهٔ سرویس کم کند. |
| 12 | [انتخاب مدل](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-12-model-fa.mp4) | از فهرست سرویس مدلی را انتخاب کن که حسابت به آن دسترسی دارد. نام دلخواه به مدل دسترسی نمی‌دهد. |
| 13 | [خلاقیت مدل](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-13-temperature-fa.mp4) | در مدل‌های سازگار، عدد کمتر معمولاً پاسخ یکنواخت‌تری می‌دهد. تغییر را روی یک صفحه امتحان کن. |
| 14 | [تنوع واژگان](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-14-top-p-fa.mp4) | در مدل‌های سازگار، افزایش این عدد انتخاب‌های بیشتری می‌دهد. برای مقایسه، دما را ثابت نگه دار. |

### خروجی و فونت

| شماره | کلیپ | کاربرد |
|---|---|---|
| 15 | [قالب خروجی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-15-format-fa.mp4) | برای خواندن پیوسته پی‌دی‌اف را بگیر. برای دسترسی جدا به عکس‌ها، زیپ را انتخاب کن. |
| 16 | [کیفیت تصویر](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-16-quality-fa.mp4) | کیفیت بالاتر معمولاً جزئیات بیشتری نگه می‌دارد ولی فایل بزرگ‌تر می‌شود. از حدود ۹۰ شروع کن. |
| 17 | [فونت اصلی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-17-font-fa.mp4) | فونتی بگذار که حروف زبان مقصد را پوشش بدهد. اگر مربع دیدی، فونت را عوض کن یا به حالت خودکار برگرد. |
| 18 | [فونت لحن‌ها](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-18-tone-fa.mp4) | برای لحن فریاد یک فونت ضخیم انتخاب کن و گزینهٔ همان لحن را روشن کن. باقی متن از فونت عادی استفاده می‌کند. |

### پردازش و درخواست‌ها

| شماره | کلیپ | کاربرد |
|---|---|---|
| 19 | [پردازش هم‌زمان متن](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-19-workers-fa.mp4) | برای یک تصویر، چند ناحیه می‌توانند هم‌زمان خوانده شوند. اگر حافظه کم است، تعداد کارگرها را کمتر کن. |
| 20 | [حباب در هر درخواست](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-20-bubbles-fa.mp4) | در ترجمهٔ بسته‌ای تعداد حباب‌ها را تعیین می‌کند. در حالت تک‌درخواست، فصل به این اندازه تقسیم نمی‌شود. |
| 21 | [بسته‌های موازی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-21-parallel-fa.mp4) | این عدد برای حالت بسته‌ای است. در حالت تک‌درخواست، بالا بردنش ترجمهٔ فصل را موازی نمی‌کند. |
| 22 | [مهلت پاسخ](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-22-timeout-fa.mp4) | اگر پاسخ دیر می‌رسد، مهلت را بیشتر کن. برنامه ممکن است برای فصل بلند زمان بیشتری در نظر بگیرد. |
| 23 | [حداکثر تلاش](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-23-retries-fa.mp4) | تعداد تلاش را در مسیرهای دارای تکرار محدود می‌کند. در حالت تک‌درخواست، اجرای دوباره را تضمین نمی‌کند. |
| 24 | [فاصلهٔ درخواست‌ها](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-24-delay-fa.mp4) | اگر سرویس محدودیت سرعت دارد، در حالت چنددرخواستی کمی مکث بگذار. این گزینه سهمیه را زیاد نمی‌کند. |

### خواندن، پاکسازی و عیب‌یابی

| شماره | کلیپ | کاربرد |
|---|---|---|
| 25 | [ترتیب خواندن](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-25-order-fa.mp4) | بعد از انتخاب زبان مقصد، ترتیب را بررسی کن. برای صفحه‌ای که از راست خوانده می‌شود، راست‌به‌چپ را انتخاب کن. |
| 26 | [روش پاکسازی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-26-cleanup-fa.mp4) | برای حباب ساده، اوپن‌سی‌وی سریع است. برای پس‌زمینهٔ طرح‌دار، لاما را روی یک صفحه امتحان کن. |
| 27 | [تشخیص دومرحله‌ای](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-27-two-pass-fa.mp4) | اول محدودهٔ متن پیدا می‌شود و بعد نوشتهٔ داخل آن دوباره خوانده می‌شود. دقت ممکن است بهتر و اجرا کندتر شود. |
| 28 | [تفکر عمیق](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-28-thinking-fa.mp4) | از مدل‌های سازگار پردازش بیشتری می‌خواهد. ممکن است پاسخ کندتر یا پرهزینه‌تر شود. |
| 29 | [تنظیمات ایمنی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-29-safety-fa.mp4) | در برخی مدل‌های گوگل، روشن کردن این گزینه فیلترهای درخواستی را کاهش می‌دهد. برای حفظ تنظیمات عادی، خاموش بگذار. |
| 30 | [حالت تست](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-30-test-fa.mp4) | برای بررسی تشخیص و چیدمان، متن نمونه جای‌گذاری می‌شود. برای ترجمهٔ واقعی حالت تست را خاموش کن. |
| 31 | [فقط پاکسازی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-31-erase-fa.mp4) | نوشته‌های تشخیص‌داده‌شده پاک می‌شوند و ترجمه‌ای جای آن‌ها نمی‌آید. برای حروف‌چینی دستی مناسب است. |
| 32 | [حالت دیباگ](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-32-debug-fa.mp4) | برای پیدا کردن متن جاافتاده، کادرهای تشخیص را در خروجی دیباگ ببین. فایل عادی را جدا بردار. |
| 33 | [دستگاه پردازش](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-33-device-fa.mp4) | در دستگاه‌های سازگار، انتخاب پردازنده روی استخراج و پاکسازی اثر دارد. اگر گزینه را نمی‌بینی، ممکن است در دسترس نباشد. |

### توکن، واژه‌نامه و پرامپت

| شماره | کلیپ | کاربرد |
|---|---|---|
| 34 | [سقف توکن خروجی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-34-tokens-fa.mp4) | اگر پاسخ فصل بلند ناقص است، محدودیت مدل را بررسی کن. عدد بالاتر از سقف مدل، خروجی بلندتر را تضمین نمی‌کند. |
| 35 | [سقف دلخواه](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-35-custom-tokens-fa.mp4) | برای عددی که در فهرست نیست، دلخواه را انتخاب کن. حداقل مجاز کادر ۱۰۲۴ است. سقف واقعی به سرویس بستگی دارد. |
| 36 | [واژه‌نامه](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-36-glossary-fa.mp4) | نام اصلی و معادل ثابت را با علامت مساوی جدا کن. برای هر اسم یک خط تازه بنویس تا ترجمه یکدست بماند. |
| 37 | [حافظهٔ داستان](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-37-memory-fa.mp4) | برای فصل‌های شماره‌دار یک اثر، تا ده گفت‌وگو از فصل قبل به ترجمهٔ بعدی کمک می‌کند. نام‌گذاری فصل‌ها را ثابت نگه دار. |
| 38 | [سبک پرامپت](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-38-style-fa.mp4) | برای مدل‌های سبک از دستور کوتاه‌تر استفاده کن. برای راهنمایی مفصل، سبک حرفه‌ای را امتحان کن. |
| 39 | [پرامپت مترجم](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-39-prompt-fa.mp4) | برای تغییر لحن، یک دستور روشن اضافه کن و ساختار لازم پاسخ را نگه دار. کادر خالی از متن خودکار استفاده می‌کند. |
| 40 | [پشتیبان و بازیابی](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-40-backup-fa.mp4) | پیش از تغییرات، فایل پشتیبان بگیر. برای بازیابی فقط فایل مورد اعتماد را باز کن و نسخهٔ پشتیبان را خصوصی نگه دار. |
