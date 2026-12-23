# TITAN ENCODER - GitHub Actions

انکودر انیمه که از ورکر کلادفلر دستور می‌گیرد و خروجی را با اکانت تلگرام خودت آپلود می‌کند.

## ساختار

```
.github/workflows/encode.yml   ورک‌فلو (هر کیفیت یک جاب)
scripts/encode.py              دانلود، هاردساب، انکود، آپلود
```

## سکرت‌ها (Settings > Secrets and variables > Actions)

| نام | مقدار |
|---|---|
| BOT_TOKEN | توکن ربات از BotFather |
| TELEGRAM_API_ID | از my.telegram.org |
| TELEGRAM_API_HASH | از my.telegram.org |
| TELEGRAM_SESSION | رشته‌ی StringSession |
| WORKER_URL | آدرس ورکر با https و بدون اسلش آخر |
| WORKER_SECRET | همان مقدار WORKER_SECRET در ورکر |

## نکته‌ها

- ریپو باید Public باشد. رانر رایگان ریپوی خصوصی ماهی ۲۰۰۰ دقیقه است و کافی نیست.
- هر کیفیت یک جاب جدا می‌گیرد، پس سه کیفیت موازی اجرا می‌شوند.
- آپلود بالای ۲ گیگ با Bot API ممکن نیست، برای همین آپلود با Telethon و اکانت خودت انجام می‌شود.
- فونت‌های داخل mkv موقتاً استخراج می‌شوند و در پایان پاک می‌شوند.
