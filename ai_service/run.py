"""
╔══════════════════════════════════════════════════════════════╗
║         SPARKY - Run Script                                  ║
║                                                              ║
║  Jalankan: python run.py                                     ║
║                                                              ║
║  Script ini akan:                                            ║
║  1. Cek Python version & dependencies                        ║
║  2. Install package yang belum ada                           ║
║  3. Buat / update file .env                                  ║
║  4. Jalankan Sparky di http://localhost:8001                 ║
╚══════════════════════════════════════════════════════════════╝
"""

import sys
import os
import subprocess

# ─────────────────────────────────────────────
# Cek Python version
# ─────────────────────────────────────────────
if sys.version_info < (3, 10):
    print("❌ Python 3.10+ diperlukan. Versi kamu:", sys.version)
    sys.exit(1)

print("=" * 60)
print("  🌟 SPARKY - SparkTodo AI Chatbot (Gemini RAG)")
print("=" * 60)

# ─────────────────────────────────────────────
# Path
# ─────────────────────────────────────────────
SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)          # root Laravel
AI_DIR       = SCRIPT_DIR                           # ai_service/
ENV_FILE     = os.path.join(PROJECT_ROOT, ".env")


# ─────────────────────────────────────────────
# Install dependencies
# ─────────────────────────────────────────────
req_file = os.path.join(AI_DIR, "requirements.txt")
print("\n📦 Mengecek & menginstall dependencies...")
result = subprocess.run(
    [sys.executable, "-m", "pip", "install", "-r", req_file, "-q"],
    capture_output=True, text=True
)
if result.returncode != 0:
    print("❌ Gagal install dependencies:")
    print(result.stderr)
    sys.exit(1)
print("✅ Dependencies OK")


# ─────────────────────────────────────────────
# Cek / setup .env
# ─────────────────────────────────────────────
def read_env(path: str) -> dict:
    env = {}
    if not os.path.exists(path):
        return env
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    return env


def write_env_key(path: str, key: str, value: str):
    """Tambahkan atau update key di file .env."""
    if os.path.exists(path):
        with open(path, "r") as f:
            content = f.read()

        import re
        pattern = rf"^{re.escape(key)}\s*=.*$"
        new_line = f"{key}={value}"

        if re.search(pattern, content, flags=re.MULTILINE):
            content = re.sub(pattern, new_line, content, flags=re.MULTILINE)
        else:
            # Tambahkan di akhir dengan section comment kalau baru
            if "GEMINI_API_KEY" not in content:
                content += "\n\n# ── AI Chatbot (Sparky) ──────────────────────────\n"
            content += f"\n{new_line}"

        with open(path, "w") as f:
            f.write(content)
    else:
        # Buat file .env baru kalau belum ada
        with open(path, "w") as f:
            f.write(f"# ── AI Chatbot (Sparky) ──────────────────────────\n")
            f.write(f"{key}={value}\n")
            f.write(f"LARAVEL_API_URL=http://localhost:8000/api\n")


env_data = read_env(ENV_FILE)
gemini_key = env_data.get("GEMINI_API_KEY", "").strip()

print()
if not gemini_key:
    print("⚠️  GEMINI_API_KEY belum diisi di .env")
    print("   Dapatkan API key di: https://aistudio.google.com/app/apikey")
    print()
    user_input = input("   Masukkan GEMINI_API_KEY kamu (tekan Enter untuk skip): ").strip()
    if user_input:
        write_env_key(ENV_FILE, "GEMINI_API_KEY", user_input)
        print(f"   ✅ API key disimpan ke {ENV_FILE}")
        gemini_key = user_input
    else:
        print("   ⚠️  Lanjut tanpa API key — chatbot tidak akan berfungsi.")
else:
    masked = gemini_key[:8] + "..." + gemini_key[-4:]
    print(f"✅ GEMINI_API_KEY ditemukan: {masked}")

# Pastikan LARAVEL_API_URL ada
if "LARAVEL_API_URL" not in env_data:
    write_env_key(ENV_FILE, "LARAVEL_API_URL", "http://localhost:8000/api")

# Pastikan GEMINI_API_KEY ada di env (untuk process child)
if gemini_key:
    os.environ["GEMINI_API_KEY"] = gemini_key
os.environ["LARAVEL_API_URL"] = env_data.get("LARAVEL_API_URL", "http://localhost:8000/api")


# ─────────────────────────────────────────────
# Jalankan Uvicorn
# ─────────────────────────────────────────────
print()
print("=" * 60)
print("  🚀 Menjalankan Sparky...")
print("=" * 60)
print()
print("  📍 Sparky API   : http://localhost:8001")
print("  📖 Swagger Docs : http://localhost:8001/docs")
print("  🔗 Laravel API  : http://localhost:8000/api")
print()
print("  ✋ Tekan CTRL+C untuk stop")
print()

if __name__ == "__main__":
    try:
        import uvicorn
        uvicorn.run(
            "app:app",
            host="0.0.0.0",
            port=8001,
            reload=True,
            app_dir=AI_DIR,
            log_level="info",
        )
    except KeyboardInterrupt:
        print("\n\n👋 Sparky dihentikan. Sampai jumpa!")
