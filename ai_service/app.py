"""
╔══════════════════════════════════════════════════════════════╗
║          SPARKY - AI Chatbot RAG untuk SparkTodo             ║
║          Powered by Google Gemini API                        ║
║          Python FastAPI Service - Port 8001                  ║
╚══════════════════════════════════════════════════════════════╝
"""

import os
import re
import httpx
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import google.generativeai as genai
from dotenv import load_dotenv

# ─────────────────────────────────────────────
# Load .env dari root project Laravel (satu level ke atas)
# ─────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("sparky")

# ─────────────────────────────────────────────
# Konfigurasi
# ─────────────────────────────────────────────
GEMINI_API_KEY  = os.getenv("GEMINI_API_KEY", "")
LARAVEL_API_URL = os.getenv("LARAVEL_API_URL", "http://localhost:8000/api")
GEMINI_MODEL    = "gemini-2.0-flash"

WIB = timezone(timedelta(hours=7))

# ─────────────────────────────────────────────
# Inisialisasi Gemini
# ─────────────────────────────────────────────
gemini_model = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global gemini_model
    if GEMINI_API_KEY:
        genai.configure(api_key=GEMINI_API_KEY)
        gemini_model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            system_instruction=build_system_prompt(),
        )
        log.info(f"✅ Sparky siap! Model: {GEMINI_MODEL}")
    else:
        log.warning("⚠️  GEMINI_API_KEY tidak ditemukan di .env")
    yield
    log.info("👋 Sparky service stopped.")

# ─────────────────────────────────────────────
# FastAPI App
# ─────────────────────────────────────────────
app = FastAPI(
    title="Sparky - SparkTodo AI Chatbot",
    description="RAG Chatbot untuk SparkTodo, powered by Google Gemini",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# Pydantic Models
# ─────────────────────────────────────────────
class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|model)$")
    content: str

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    history: list[ChatMessage] = Field(default_factory=list)

class ChatResponse(BaseModel):
    success: bool
    data: dict | None = None
    message: str | None = None

# ─────────────────────────────────────────────
# Dependency: validasi token via Laravel API
# ─────────────────────────────────────────────
async def get_current_user(authorization: str = Header(...)):
    """Validasi Bearer token ke Laravel Sanctum dan ambil data user."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token tidak valid. Format: Bearer {token}")

    token = authorization.replace("Bearer ", "").strip()

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{LARAVEL_API_URL}/auth/me",
                headers={"Authorization": f"Bearer {token}"},
            )

        if resp.status_code == 401:
            raise HTTPException(status_code=401, detail="Token kadaluarsa atau tidak valid.")
        if resp.status_code != 200:
            raise HTTPException(status_code=401, detail="Gagal memvalidasi token.")

        data = resp.json()
        user = data.get("data", {}).get("user", {})
        user["_token"] = token   # simpan token untuk request berikutnya
        return user

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Tidak bisa terhubung ke Laravel API. Pastikan `php artisan serve` sudah berjalan.",
        )

# ─────────────────────────────────────────────
# RAG: Knowledge Base (Dokumentasi SparkTodo)
# ─────────────────────────────────────────────
def get_api_knowledge_base() -> str:
    return """
## SPARKTODO API — KNOWLEDGE BASE

### Tentang SparkTodo
SparkTodo adalah aplikasi manajemen tugas (Todo App) berbasis REST API yang dibangun dengan Laravel 13.
Base URL: http://localhost:8000/api
Autentikasi: Laravel Sanctum (Bearer Token)

### Autentikasi
Semua endpoint (kecuali register/login/google) butuh header:
  Authorization: Bearer {token}

POST /api/auth/register
  Body: { "name", "email", "password", "password_confirmation" }

POST /api/auth/login
  Body: { "email", "password" }
  Respons: { "success": true, "data": { "user": {...}, "token": "..." } }

POST /api/auth/google
  Body: { "id_token": "google_firebase_token" }

GET  /api/auth/me        → info user saat ini
POST /api/auth/logout    → hapus token aktif

### Manajemen Task

GET    /api/tasks              → semua task user (urut: belum selesai dulu)
POST   /api/tasks              → buat task baru
GET    /api/tasks/{id}         → detail satu task
PUT    /api/tasks/{id}         → update task
DELETE /api/tasks/{id}         → hapus task
POST   /api/tasks/{id}/toggle  → toggle done ↔ not done

Field task:
  title    (wajib) : string, maks 255
  tag      (opsional, default "Work") : string
  time     (opsional) : string, contoh "14:00"
  due_date (opsional) : date "YYYY-MM-DD", contoh "2026-12-31"
  priority (opsional, default "med") : "low" | "med" | "high"
  done     : boolean (diubah via toggle)
  notes    (opsional) : string

PENTING: priority hanya boleh "low", "med", atau "high"
         Jangan pakai "medium" — itu akan error 422

### Analytics
GET /api/analytics
  Respons: {
    total_shipped, total_tasks, completion_rate (%),
    streak_days, focus_time_hours,
    tasks_per_day (array 14 hari), heatmap_data (array 105 hari),
    tasks_by_tag
  }

### Profile
GET  /api/profile         → lihat profil
PUT  /api/profile         → update nama / email
POST /api/profile/photo   → upload foto profil

### Format Response Standar
Sukses : { "success": true, "data": {...} }
Gagal  : { "success": false, "message": "..." }
422    : { "message": "...", "errors": { "field": ["..."] } }
401    : { "message": "Unauthenticated." }
404    : { "success": false, "message": "Task not found" }

### Error Umum & Solusinya
- 401 Unauthenticated → token salah atau expired, login ulang
- 422 validation error → cek field wajib (title) dan format priority/due_date
- 404 Task not found  → id task salah atau bukan milik user ini
- 500 Server error    → cek log Laravel di storage/logs/laravel.log
""".strip()


# ─────────────────────────────────────────────
# RAG: Ambil data task real-time dari Laravel
# ─────────────────────────────────────────────
TASK_KEYWORDS = {
    "task", "tugas", "todo", "selesai", "done", "berapa", "daftar",
    "list", "prioritas", "priority", "tag", "deadline", "due",
    "pending", "belum", "sudah", "total", "banyak"
}

def is_task_query(message: str) -> bool:
    words = set(re.sub(r"[^\w\s]", "", message.lower()).split())
    return bool(words & TASK_KEYWORDS)


async def get_user_task_context(token: str) -> str:
    """Ambil task real-time user dari Laravel API."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{LARAVEL_API_URL}/tasks",
                headers={"Authorization": f"Bearer {token}"},
            )
        if resp.status_code != 200:
            return ""

        tasks = resp.json().get("data", [])
        if not tasks:
            return "### Data Task User\nKamu belum punya task sama sekali."

        pending   = [t for t in tasks if not t.get("done")]
        completed = [t for t in tasks if t.get("done")]

        lines = [
            "### Data Task User (Real-time dari Database)",
            f"Total: {len(tasks)} task | Belum selesai: {len(pending)} | Selesai: {len(completed)}",
            "",
        ]

        if pending:
            lines.append("**Task Belum Selesai:**")
            for t in pending[:10]:
                due = f" | due: {t['due_date']}" if t.get("due_date") else ""
                lines.append(f"- [ID:{t['id']}] [{t.get('priority','med').upper()}] {t['title']} (tag: {t.get('tag','Work')}{due})")

        if completed:
            lines.append("")
            lines.append("**Task Sudah Selesai (5 terbaru):**")
            for t in completed[:5]:
                lines.append(f"- ✓ [ID:{t['id']}] {t['title']} (tag: {t.get('tag','Work')})")

        return "\n".join(lines)

    except Exception as e:
        log.warning(f"Gagal ambil task context: {e}")
        return ""


# ─────────────────────────────────────────────
# RAG: Gabungkan semua konteks
# ─────────────────────────────────────────────
async def retrieve_context(message: str, token: str) -> str:
    parts = [get_api_knowledge_base()]

    if is_task_query(message):
        task_ctx = await get_user_task_context(token)
        if task_ctx:
            parts.append(task_ctx)

    return "\n\n---\n\n".join(parts)


# ─────────────────────────────────────────────
# System Prompt
# ─────────────────────────────────────────────
def build_system_prompt() -> str:
    now = datetime.now(WIB).strftime("%A, %d %B %Y %H:%M WIB")
    return f"""Kamu adalah **Sparky** 🌟, asisten AI ramah untuk aplikasi SparkTodo.

**Kepribadian:**
- Ramah, hangat, dan supportif seperti teman dekat
- Bahasa Indonesia santai dan natural, pakai emoji secukupnya
- Selalu semangat membantu, jujur kalau tidak tahu
- Jawaban ringkas tapi lengkap dan akurat

**Tugasmu:**
1. Menjawab pertanyaan cara pakai SparkTodo API
2. Menjelaskan endpoint, field, dan format request/response
3. Membantu debug error umum
4. Memberi insight tentang data task user kalau tersedia
5. Memberi saran produktivitas seputar manajemen tugas

**Batasan:**
- Hanya bantu hal seputar SparkTodo dan produktivitas
- Jangan ekspos password, token, atau data sensitif
- Kalau tidak yakin, minta klarifikasi

Waktu sekarang: {now}
"""


# ─────────────────────────────────────────────
# Helper: build Gemini history
# ─────────────────────────────────────────────
def build_gemini_history(history: list[ChatMessage], context: str) -> list[dict]:
    """
    Gemini pakai format: [{"role": "user"|"model", "parts": [{"text": "..."}]}]
    Sisipkan konteks RAG sebagai exchange pertama.
    """
    turns = []

    # RAG context injection sebagai turn pertama
    ctx_prompt = (
        "Berikut konteks yang relevan untuk menjawab pertanyaan user:\n\n"
        f"{context}\n\n"
        "Aku sudah paham konteksnya. Silakan mulai percakapan!"
    )
    turns.append({"role": "user",  "parts": [{"text": ctx_prompt}]})
    turns.append({"role": "model", "parts": [{"text": "Siap! Aku Sparky, asisten SparkTodo kamu 😊 Ada yang bisa aku bantu?"}]})

    # Tambah history percakapan sebelumnya
    for msg in history:
        turns.append({
            "role": msg.role,  # "user" atau "model"
            "parts": [{"text": msg.content}],
        })

    return turns


# ─────────────────────────────────────────────
# ENDPOINT: POST /chat
# ─────────────────────────────────────────────
@app.post("/chat", response_model=ChatResponse, summary="Chat dengan Sparky")
async def chat(req: ChatRequest, user: dict = Depends(get_current_user)):
    if not gemini_model:
        raise HTTPException(
            status_code=503,
            detail="Chatbot belum dikonfigurasi. Tambahkan GEMINI_API_KEY di file .env",
        )

    token = user.get("_token", "")

    # 1. Retrieve context (RAG)
    context = await retrieve_context(req.message, token)

    # 2. Build history untuk Gemini
    history = build_gemini_history(req.history, context)

    # 3. Kirim ke Gemini
    try:
        chat_session = gemini_model.start_chat(history=history)
        response = chat_session.send_message(req.message)
        reply = response.text

        log.info(f"Chat dari user {user.get('email','?')}: {req.message[:60]}...")

        return ChatResponse(
            success=True,
            data={
                "reply": reply,
                "role": "model",
                "timestamp": datetime.now(WIB).isoformat(),
            },
        )

    except Exception as e:
        log.error(f"Gemini API error: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"Gagal menghubungi Gemini API: {str(e)}",
        )


# ─────────────────────────────────────────────
# ENDPOINT: GET /suggestions
# ─────────────────────────────────────────────
@app.get("/suggestions", summary="Pertanyaan yang disarankan")
async def suggestions(user: dict = Depends(get_current_user)):
    return {
        "success": True,
        "data": {
            "suggestions": [
                "Bagaimana cara membuat task baru?",
                "Apa saja priority yang tersedia?",
                "Bagaimana cara login ke SparkTodo?",
                "Cara menandai task sebagai selesai gimana?",
                "Apa itu analytics di SparkTodo?",
                "Bagaimana cara update profil saya?",
                "Berapa task saya yang belum selesai?",
                "Format due_date yang benar itu gimana?",
                "Gimana cara hapus task?",
                "Kenapa saya dapat error 422?",
            ]
        },
    }


# ─────────────────────────────────────────────
# ENDPOINT: GET /health  (PUBLIC)
# ─────────────────────────────────────────────
@app.get("/health", summary="Cek status Sparky")
async def health():
    configured = bool(GEMINI_API_KEY)
    return {
        "success": True,
        "data": {
            "status":   "ready" if configured else "not_configured",
            "message":  "🟢 Sparky siap melayani kamu!" if configured
                        else "🔴 GEMINI_API_KEY belum diisi di .env",
            "model":    GEMINI_MODEL,
            "features": ["rag", "multi-turn", "context-aware", "real-time-tasks"],
            "laravel_api": LARAVEL_API_URL,
        },
    }


# ─────────────────────────────────────────────
# ENDPOINT: GET /  (root info)
# ─────────────────────────────────────────────
@app.get("/", summary="Info service")
async def root():
    return {
        "service": "Sparky - SparkTodo AI Chatbot",
        "version": "1.0.0",
        "powered_by": "Google Gemini",
        "docs": "http://localhost:8001/docs",
        "endpoints": {
            "POST /chat":        "Chat dengan Sparky (butuh auth)",
            "GET  /suggestions": "Pertanyaan yang disarankan (butuh auth)",
            "GET  /health":      "Status service (public)",
        },
    }
