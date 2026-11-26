"""Cek daftar model Gemini yang tersedia untuk API key aktif.

[T25 §5] Script ini SEBELUMNYA memuat API key hardcoded di dalam file.
Key tersebut dihapus dan kini diambil dari environment (GEMINI_API_KEY),
sehingga rahasia tidak pernah tertulis di source code / repo.
"""
import os
import sys

import google.generativeai as genai

# Prioritas: env GEMINI_API_KEY -> backend/.env (dev lokal) -> gagal jelas.
API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
if not API_KEY:
    # Fallback dev: baca backend/.env tanpa menampilkan nilainya.
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend", ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("GEMINI_API_KEY=") and "=" in line:
                    API_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break

if not API_KEY:
    sys.exit(
        "GEMINI_API_KEY tidak ditemukan. Set environment variable "
        "GEMINI_API_KEY atau isi backend/.env."
    )

try:
    genai.configure(api_key=API_KEY)
    print("Memeriksa daftar model Gemini yang tersedia...")

    models = genai.list_models()
    count = 0
    for m in models:
        if "generateContent" in m.supported_generation_methods:
            print(f"\n- Nama Model : {m.name}")
            print(f"  Deskripsi : {m.description}")
            count += 1

    if count == 0:
        print("\nTidak ada model yang mendukung generateContent ditemukan.")
except Exception as e:
    print(f"\nTerjadi kesalahan: {e}")
    print("Pastikan API key Anda valid dan koneksi internet lancar.")
