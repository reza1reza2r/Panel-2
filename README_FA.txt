Reza Panel - Python edition
===========================

این بسته یک نسخه Python/Flask از وب‌پنل و لایه ورود است که رابط اصلی HTML را نگه می‌دارد.

نصب روی سرور لینوکس / هاست Python:
1) فایل ZIP را استخراج کنید.
2) در پوشه پروژه اجرا کنید:
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
3) متغیرهای محیطی را تنظیم کنید (حداقل PORT و FLASK_SECRET را توصیه می‌کنیم):
   export PORT=12063
   export PANEL_PATH=reza
   export FLASK_SECRET='یک-کلید-تصادفی-طولانی'
   export DATA_DIR="$PWD/data"
   export PUBLIC_HOST='دامنه-یا-IP-سرور'
   # اختیاری: برای اولین ساخت رمز، کلید راه‌اندازی
   export SETUP_KEY='یک-کلید-راه‌اندازی'
4) اجرا:
   gunicorn --workers 1 --threads 8 --bind 0.0.0.0:${PORT:-12063} app:app

در اولین ورود به /reza/login، رمز پنل را بسازید. نشست ورود پس از ۵ دقیقه منقضی می‌شود.

مهم - محدوده قابلیت‌ها:
- رابط اصلی Reza Panel، فایل‌های گرافیکی، فونت‌ها و صفحه ورود در این نسخه قرار دارند.
- Flask، ورود، نشست ۵ دقیقه‌ای، مسیر health، مسیرهای پایه اشتراک و خروجی‌های placeholder در این بسته پیاده شده‌اند.
- هسته‌های Xray و sing-box، TCP/TLS multiplexer، ساخت/اجرای واقعی inboundهای VPN، شمارش ترافیک واقعی، Clash/Sing-box/WireGuard export کامل و مدیریت پروتکل‌ها هنوز به Python منتقل نشده‌اند. بنابراین این بسته را جایگزین کامل سرویس VPN نسخه Node.js تلقی نکنید؛ بخش نمایش پنل اجرا می‌شود اما تا زمان انتقال engineها، سرویس اتصال VPN فعال نخواهد بود.

داده‌ها در پوشه data ذخیره می‌شوند. این پوشه باید writable باشد و روی هاست‌های موقت به Volume متصل شود.
