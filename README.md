# Royal Z-Log — v0.1.0 (public experimental pilot)

A lightweight, offline, independent Z-height journal for ordinary Klipper/Moonraker 3D printers. Inspired by Royal3DP-Klipper-PLR; this project **does not resume, rewrite, upload or execute G-code**.

## نصب و راه‌اندازی فارسی

### امکانات
- Raspberry Pi، BTT Pi و سایر بردهای لینوکسی دارای Python 3.8+ و systemd: مدل برد از Device Tree خوانده می‌شود و مسیرهای واقعی config و gcodes از API خود Moonraker کشف می‌شوند. نام کاربر و مسیر نصب ثابت نیست.
- مستقل از Cura، OrcaSlicer، PrusaSlicer و دیگر اسلایسرها؛ افزونه Klipper یا ماکروی LOG_Z لازم نیست.
- ثبت زمان، نام فایل، مختصات Z در دستگاه مختصات G-code، Z فرمان‌داده‌شده در دستگاه مختصات ماشین، Z درون‌یابی‌شده توسط Klipper، مصرف فیلامنت و شناسه اجرای محلی. فقط هنگام وضعیت printing؛ توقف/اتمام عدد را با ارتفاع پارک جایگزین نمی‌کند.
- آخرین مقدار در `latest.json` با نوشتن اتمیک و fsync؛ تاریخچه در `z.log` با گردش تقریبی ۴ MiB و یک نسخه قبلی؛ خلاصه هر اجرا در `job-*.json` باقی می‌ماند. SD و قطع ناگهانی برق همچنان می‌توانند آخرین نمونه را از بین ببرند.
- فقط GET محلی؛ هیچ ارتباط ابری، تغییر پورت، بازکردن دسترسی یا تغییر تنظیمات Klipper/Mainsail/Moonraker نیست. سرویس مستقل systemd با اولویت پایین.
- برای کاهش فشار، نمونه‌برداری پیش‌فرض یک‌ثانیه‌ای؛ فقط تغییر Z/پیشنهاد، شروع اجرا و هر ۳۰ ثانیه ثبت می‌شود. در صورت قطع ارتباط، تا ۳۰ ثانیه عقب‌نشینی و اتصال مجدد خودکار.
- موقعیت فرمان‌داده‌شده و درون‌یابی‌شده، **اندازه‌گیری فیزیکی واقعی نیستند**. پیشنهاد ارتفاع فقط وقتی تغییر Z پایدار و حرکت همزمان با اکستروژن مشاهده شود ثبت می‌شود. نمونه‌برداری می‌تواند حرکت کوتاه یا بخشی از یک لایه را از دست بدهد؛ Z-hop و توقف در وسط لایه لزوماً آخرین لایه کامل نیست. کولیس و تأیید اپراتور لازم است.

### نصب مستقیم با یک دستور در PuTTY

با همان کاربر عادی Klipper و فقط وقتی چاپگر بیکار است، ابتدا مطمئن شوید برد به اینترنت و GitHub دسترسی دارد و Git نصب است. سپس این فرمان را کپی کنید:

```bash
cd "$HOME" && git clone --depth 1 https://github.com/Mohammadmdhn/royal-zlog.git royal-zlog && cd royal-zlog && bash install.sh --check && bash install.sh
```

این فرمان نسخه پروژه را دانلود می‌کند؛ فایل‌ها در Home کاربر قرار می‌گیرند و نصب‌کننده مدل برد و مسیر Moonraker را تشخیص می‌دهد، پیش‌بررسی انجام می‌دهد، سرویس مستقل را نصب و فعال می‌کند و صحت آن را می‌سنجد. به دانلود مخزن Klipper یا Moonraker، نصب Python package یا تغییر تنظیمات چاپگر نیازی نیست؛ وابستگی‌های سیستم موجود بررسی می‌شوند. اگر Git نصب نیست، ابتدا در دستگاه بیکار آن را از مدیر بسته توزیع (برای Debian/Ubuntu: `sudo apt install git`) تهیه کنید. اگر پوشه از قبل وجود دارد، فرمان clone متوقف می‌شود؛ بدون بررسی پوشه قبلی را حذف نکنید.

بررسی نهایی:

```bash
systemctl is-active royal-zlog.service
```

حذف کامل سرویس Z-Log (فقط هنگامی که دستگاه بیکار است، بدون پاک کردن لاگ‌ها):

```bash
cd "$HOME/royal-zlog" && bash uninstall.sh
```

این نسخه آزمایشی است؛ نصب اولیه روی Raspberry Pi و BTT Pi واقعی تأیید شده است. مخزن عمومی است و برای clone با HTTPS به توکن GitHub نیاز نیست؛ روش آفلاین ZIP/SFTP در بخش بعد آمده است.

### راهنمای نصب آفلاین با PuTTY روی Raspberry Pi یا BTT Pi

**پیش از شروع:** چاپ جاری باید کامل شده باشد. این نسخه آزمایشی است؛ ابتدا فقط روی یک دستگاه بیکار نصب کنید و پس از بررسی روی بقیه نصب کنید. رمز SSH یا توکن GitHub را در چت یا فرمان‌ها ننویسید.

1. روی رایانه وارد [مخزن عمومی](https://github.com/Mohammadmdhn/royal-zlog) شوید؛ در دکمه **Code → Download ZIP** فایل را دانلود و Extract کنید.
2. با WinSCP (پروتکل SFTP، پورت ۲۲، IP برد و نام کاربری معمول همان پرینتر) به دستگاه وصل شوید؛ پوشه استخراج‌شده را به Home کاربر منتقل کنید و در صورت لزوم نام آن را به `royal-zlog` تغییر دهید. به این ترتیب برد برای نصب به اینترنت یا توکن GitHub نیاز ندارد. نصب با کاربر root انجام نشود.
3. در PuTTY، Host Name را IP همان برد و Port را 22، Connection type را SSH بگذارید. وارد شوید و فرمان‌های زیر را یکی‌یکی اجرا کنید.

```bash
cd ~/royal-zlog
bash install.sh --check
```

فقط اگر `Preflight passed; no changes made.` را دیدید و دستگاه بیکار است:

```bash
bash install.sh
systemctl is-active royal-zlog.service
```

خروجی مورد انتظار نصب `Installed & verified` و سپس `active` است. مسیر لاگ را نصب‌کننده در انتها چاپ می‌کند. ابتدا روی دستگاه آزمایشی بیکار بررسی کنید و در یک چاپ آزمایشی عادی از تغییر یافتن لاگ اطمینان حاصل کنید. اگر خطا دیدید، نصب را روی دیگر دستگاه‌ها تکرار نکنید؛ ابتدا خروجی doctor و journalctl را بررسی کنید.

اگر از قبل دسترسی SSH مجاز به مخزن GitHub در برد پیکربندی شده است، به جای انتقال ZIP می‌توانید کد را مستقیماً دریافت کنید (روش SSH به کلید GitHub نیاز دارد؛ برای نصب عمومی روش HTTPS بالا ساده‌تر است):

```bash
cd ~
git clone git@github.com:Mohammadmdhn/royal-zlog.git
cd royal-zlog
bash install.sh --check
```

توکن را در فرمان clone یا تاریخچه shell ذخیره نکنید. مسیر ZIP/SFTP برای نصب آفلاین توصیه می‌شود.

### نصب (فقط دستگاه بیکار)
نسخه را از GitHub در رایانه دانلود یا ZIP آن را به برد منتقل و Extract کنید؛ به اینترنت روی برد نیازی نیست. با همان کاربر عادی Klipper وارد SSH شوید. از داخل پوشه پروژه:
```bash
bash install.sh --check
bash install.sh
```
پیش‌بررسی، Python، systemd، دسترسی sudo و مسیرهای Moonraker را بررسی می‌کند. اگر دستگاه در حال چاپ، Paused، نامعلوم یا Klipper آماده نیست، نصب متوقف می‌شود. در صورت خطای ارتباط، آدرس و سرویس را بررسی کنید؛ برای نمونه نصب چندپرینتری با پورت غیرمعمول:
```bash
ROYAL_ZLOG_URL=http://127.0.0.1:7126 bash install.sh --check
ROYAL_ZLOG_URL=http://127.0.0.1:7126 bash install.sh
```
پورت پیش‌فرض 7125 است؛ در نصب چندنمونه‌ای فعلاً فقط یک سرویس برای هر برد پشتیبانی می‌شود. کلید API را در URL قرار ندهید؛ اگر مجوز محلی موجود نیست، بدون تضعیف امنیت از نصب صرف‌نظر کنید. سرویس فقط با کاربر شما اجرا می‌شود و برای نصب به sudo نیاز دارد. قبل از نصب روی همه دستگاه‌ها، با پرینتر آزمایشی بیکار اعتبارسنجی کنید.

### گزارش صحت و عیب‌یابی
```bash
python3 zlog.py doctor
systemctl status royal-zlog.service --no-pager
journalctl -u royal-zlog.service -n 50 --no-pager
```
نصب‌کننده پس از راه‌اندازی، پاسخ تازه `health.json` و حالت Active سرویس را بررسی می‌کند؛ اگر تأیید نشود، فقط سرویس جدید را حذف و فایل‌های لاگ را حفظ می‌کند. خطاهای شبکه موقت خودکار با backoff رفع می‌شوند. خطای مجوز، نبود API یا نصب چندنمونه‌ایِ مبهم گزارش می‌شوند و تنظیمات دستگاه خودکار تغییر نمی‌کنند. پوشه داده: مسیر واقعی config گزارش‌شده توسط Moonraker + `royal-zlog`. مثلا ~/printer_data/config/royal-zlog. برای مشاهده از Mainsail (بخش Machine/Config) فایل را بخوانید؛ اگر رابط آن را نشان نمی‌دهد در SSH از مسیر چاپ‌شده استفاده کنید.

### حذف
```bash
bash uninstall.sh
```
فقط سرویس و فایل اجرای Royal Z-Log حذف می‌شوند؛ لاگ‌های قبلی و تمام تنظیمات پرینتر محفوظ‌اند.

### رابط بررسی محلی کامپیوتر
Python 3 با tkinter لازم است؛ در Windows معمولاً همراه نصب رسمی Python است، روی Linux بسته توزیع tkinter لازم است. از پوشه پروژه:
```bash
python review.py
```
- انتخاب فایل اصلی روی کامپیوتر، یا دریافت فایل با **GET** از Moonraker و ذخیره در نام جدید.
- خواندن latest.json از طریق دستگاه در LAN، یا بازکردن فایل لاگ دانلود‌شده/آرشیوی؛ نام فایل و زمان به کاربر نشان داده می‌شود.
- عدد Z پیشنهادی قابل ویرایش است؛ هنگام گیرکردن فیلامنت، اتمام ظاهری یا نبود لاگ، مستقیماً مقدار کولیس وارد کنید.
- تأیید کاربر یک فایل گزارش JSON با نام، SHA256، اندازه فایل و ارتفاع انتخابی ایجاد می‌کند. گزارش **دستور پرینت، فایل قابل پرینت یا تأیید ایمنی نیست**؛ فایل ورودی تغییر نمی‌کند.
- فایل/لاگ و آدرس به سرویس بیرونی ارسال نمی‌شود. رابط روی کامپیوتر کارگاه است نه سایت عمومی. اتصال آتی داشبورد رویال جداگانه بررسی می‌شود.

### وضعیت
تا ۲۴ دسامبر ۲۰۲۶، ۱۸ آزمون واحد موفق و نصب روی دو دستگاه Raspberry Pi و یک دستگاه BTT Pi با پاسخ سالم health.json تأیید شده است. در یک چاپ آزمایشی مکعب روی Raspberry Pi، تغییر ارتفاع با گام ۰٫۲۴ میلی‌متر، حفظ مقدار هنگام Pause بدون Z-hop، جداسازی سابقه دو چاپ و ماندگاری لاگ و بالا آمدن خودکار سرویس پس از قطع برق تأیید شد. ارتفاع فرمان‌داده‌شده ۳٫۸۴ و آخرین ارتفاع همراه با اکستروژن مشاهده‌شده ۳٫۶۰ میلی‌متر بود؛ هیچ‌کدام تضمین لایه کامل نیست. تست Z-hop واقعی، چاپ عملی BTT Pi و اندازه‌گیری جامع بار سیستم هنوز باقی است. قطع عمدی برق برای تکرار آزمون توصیه نمی‌شود. برنامه روی هیچ دستگاه در حال چاپ نصب نشد.

## English summary

Install as the existing unprivileged user on an IDLE printer, from the extracted source directory. `bash install.sh --check` performs discovery and preflight; `bash install.sh` installs one independent service. `ROYAL_ZLOG_URL` overrides the default loopback port if needed. No firmware/config updates, remote shell, or printer commands. `python3 zlog.py doctor` prints diagnostics. `python review.py` opens a local GUI for selecting/downloading the original file and confirming or overriding the checkpoint height. No recovery G-code generation exists in this release. Uninstall preserves data.

Klipper coordinates are reported estimates, not position-sensor measurements; Z-hop, buffering, offsets, failed extrusion and layer boundaries require human review. Keep a backup and test on idle hardware.

## References
- [Existing Royal3DP-Klipper-PLR](https://github.com/Mohammadmdhn/Royal3DP-Klipper-PLR)
- [Klipper status objects](https://www.klipper3d.org/Status_Reference.html)
- [Moonraker printer objects](https://moonraker.readthedocs.io/en/latest/external_api/printer/)
- [Moonraker file management](https://moonraker.readthedocs.io/en/latest/external_api/file_manager/)

## Tests
```sh
python3 -m unittest discover -s tests -v
bash -n install.sh uninstall.sh
```
