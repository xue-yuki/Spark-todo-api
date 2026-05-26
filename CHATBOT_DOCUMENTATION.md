# 🤖 Sparky Chatbot — AI Assistant SparkTodo
**Powered by Google Gemini | Python FastAPI + Laravel Proxy**

---

## Arsitektur

```
Client (Android/Postman)
        │  Bearer Token
        ▼
┌─────────────────────┐
│   Laravel :8000     │  ← validasi Sanctum auth
│   /api/ai/*  (proxy)│
└────────┬────────────┘
         │  Forward request + token
         ▼
┌─────────────────────┐
│  Python Sparky :8001│  ← RAG + Gemini API
│  ai_service/app.py  │
└────────┬────────────┘
         │  validate token + fetch tasks (ke Laravel)
         ▼
   Google Gemini API
```

---

## Setup & Cara Jalankan

### Prasyarat
- PHP 8.4+ dan Composer
- Python 3.10+

### Langkah 1 — Isi .env di root project

```
GEMINI_API_KEY=AIzaSy...
SPARKY_SERVICE_URL=http://localhost:8001
LARAVEL_API_URL=http://localhost:8000/api
```

Dapatkan API key di: https://aistudio.google.com/app/apikey

### Langkah 2 — Jalankan Laravel (Terminal 1)

```bash
php artisan serve
```

### Langkah 3 — Jalankan Sparky (Terminal 2)

```bash
cd ai_service
python run.py
```

Script run.py otomatis install dependencies dan jalankan service di port 8001.

---

## Endpoint API

### POST /api/ai/chat  (Protected)

Request:
```json
{
  "message": "Berapa task saya yang belum selesai?",
  "history": []
}
```

History untuk multi-turn (role: "user" atau "model"):
```json
"history": [
  { "role": "user",  "content": "Halo!" },
  { "role": "model", "content": "Halo! Ada yang bisa aku bantu? 😊" }
]
```

Response (200):
```json
{
  "success": true,
  "data": {
    "reply": "Kamu punya 5 task yang belum selesai nih! ...",
    "role": "model",
    "timestamp": "2026-05-13T10:30:00+07:00"
  }
}
```

### GET /api/ai/suggestions  (Protected)
Daftar pertanyaan yang disarankan.

### GET /api/ai/health  (Public)
Cek status Sparky, tidak butuh token.

---

## Swagger Docs
Saat Python service jalan: http://localhost:8001/docs

---

## Troubleshooting

| Error | Solusi |
|-------|--------|
| 503 Sparky offline | Jalankan: cd ai_service && python run.py |
| 503 not_configured | Isi GEMINI_API_KEY di .env |
| 401 Unauthenticated | Login ulang, token expired |
| 422 role salah | Gunakan "model" bukan "assistant" di history |

---

## Struktur File

```
SparkTodo-Api-Laravel/
├── .env                           ← tambah GEMINI_API_KEY
├── app/Http/Controllers/
│   └── ChatbotController.php      ← proxy ke Python
├── routes/api.php                 ← route /api/ai/*
├── config/services.php            ← SPARKY_SERVICE_URL
└── ai_service/
    ├── app.py                     ← Sparky FastAPI (RAG + Gemini)
    ├── requirements.txt           ← Python dependencies
    └── run.py                     ← jalankan dengan: python run.py
```
