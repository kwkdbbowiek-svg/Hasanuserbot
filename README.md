# Multi-Platform Premium Scraper & Subscription Bot

Aiogram 3.x, SQLAlchemy (async), APScheduler va Railway.app bilan ishlaydigan
professional Telegram bot.

## Imkoniyatlar

- **Multi-platform monitoring** — Web/RSS, Telegram kanallar, YouTube, Instagram, Facebook
- **Faqat pullik tizim** — tekin rejim yo'q, /start paket sotib olishga yo'naltiradi
- **Dinamik tariflar** — admin bot ichidan tarif qo'shadi/o'zgartiradi/o'chiradi
- **To'lovlarni tasdiqlash** — foydalanuvchi chek yuboradi, admin tasdiqlaydi
- **Smart Broadcast** — har turdagi xabarni (rasm, video, matn) barcha userlarga yuborish
- **Bot ON/OFF** — admin bir tugma bilan botni yoqadi/o'chiradi
- **To'lov karta sozlash** — admin karta raqamini bot ichidan o'zgartiradi
- **Muddati tugagan obunalar** — scheduler avtomatik deaktivatsiya qiladi

## Loyiha strukturasi

```
portalbot/
├── main.py                      # Bot ishga tushirish nuqtasi
├── config.py                    # Pydantic Settings (.env yuklanadi)
├── Dockerfile                   # Railway uchun container
├── requirements.txt             # Pinned paketlar
├── .env.example                 # Namuna .env
├── database/
│   ├── models.py                # SQLAlchemy ORM modellari
│   ├── engine.py                # AsyncEngine + AsyncSessionFactory
│   └── crud.py                  # Barcha DB operatsiyalari
├── handlers/
│   ├── user.py                  # Foydalanuvchi (IsUser filtrli)
│   ├── admin_main.py            # Admin panel, statistika, bot toggle
│   ├── admin_tariff.py          # Tarif CRUD (FSM)
│   ├── admin_payment.py         # To'lovlarni tasdiqlash/rad etish
│   └── admin_broadcast.py       # Smart broadcast
├── keyboards/
│   ├── user_kb.py               # Foydalanuvchi inline tugmalari
│   └── admin_kb.py              # Admin inline tugmalari
├── middlewares/
│   └── bot_status.py            # Bot OFF bo'lsa userlarga xabar
├── services/
│   ├── scheduler.py             # APScheduler — har 60s monitoring
│   └── parsers/
│       ├── base.py              # HTTP yordamchi, User-Agent rotator
│       ├── dispatcher.py        # Platform → to'g'ri parser yo'naltirish
│       ├── web_parser.py        # RSS/HTML parser
│       ├── telegram_parser.py   # t.me/s/ scraper
│       ├── youtube_parser.py    # YouTube RSS feed
│       └── social_parser.py     # Instagram/Facebook (stub)
├── filters/
│   └── roles.py                 # IsAdmin / IsUser filterlari
├── states/
│   └── forms.py                 # FSM holatlari
└── utils/
    └── logger.py                # RotatingFileHandler logger
```

## Buyruqlar

| Buyruq   | Kim uchun | Tavsif                    |
|----------|-----------|---------------------------|
| `/start` | User      | Botni boshlash / menyu    |
| `/admin` | Admin     | Admin panel               |

---

## Railway.app ga Deploy qilish

### 1. GitHub ga yuklash

```bash
git init
git add .
git commit -m "initial commit"
git remote add origin https://github.com/USERNAME/REPO.git
git push -u origin main
```

### 2. Railway da sozlash

1. [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**
2. Reponi tanlang — Railway `Dockerfile` ni avtomatik aniqlaydi

### 3. PostgreSQL qo'shish

Dashboard → **+ New** → **Database** → **Add PostgreSQL**

PostgreSQL qo'shilgach `DATABASE_URL` o'zgaruvchisi avtomatik paydo bo'ladi.

### 4. Environment Variables

Dashboard → **Variables** bo'limiga quyidagilarni qo'shing:

| O'zgaruvchi              | Misol qiymati                           |
|--------------------------|-----------------------------------------|
| `BOT_TOKEN`              | `1234567890:ABCdef...`                  |
| `ADMIN_ID`               | `123456789`                             |
| `DATABASE_URL`           | PostgreSQL qo'shilganda avtomatik       |
| `CHECK_INTERVAL_SECONDS` | `60` (ixtiyoriy, default 60)            |
| `MAX_CONCURRENT_REQUESTS`| `50` (ixtiyoriy, default 50)            |
| `ADMIN_CARD`             | `8600 1234 5678 9012` (ixtiyoriy)       |

### 5. Deploy

Variables kiritilgach Railway avtomatik build va deploy qiladi.
**Logs** bo'limida `✅ DB jadvallari tayyor` va `📡 Polling boshlandi` ko'rinsa — bot ishga tushgan.
