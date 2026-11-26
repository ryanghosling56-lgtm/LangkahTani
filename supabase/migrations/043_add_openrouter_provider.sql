-- ============================================================
-- LangkahTani - Migration 043: Provider OPENROUTER (AI Gateway)
-- ============================================================
-- ADDITIVE / BACKWARD-COMPATIBLE:
--   * Hanya 1 baris provider baru — TANPA kolom baru, TANPA tabel baru,
--     TANPA menghapus/mengubah data existing (039-042 tetap utuh).
--   * TIDAK menambah model apa pun (§6/§7: model dikelola Admin via
--     Model Registry — provider aktif ≠ semua model otomatis aktif).
--   * TIDAK menyimpan API key apa pun (§5: credential OpenRouter HANYA
--     lewat Admin > Chat AI > Credentials, terenkripsi Fernet — bukan .env).
--
-- Urutan prioritas mengikuti pola existing: gemini=10, groq=20 ->
-- openrouter=30 (kecil = lebih dulu). Admin bebas menurunkan angka ini
-- untuk mempromosikan OpenRouter di urutan fallback Smart Router.
-- ============================================================

INSERT INTO ai_providers (slug, name, api_key_env, is_active, priority)
VALUES ('openrouter', 'OpenRouter', '', true, 30)
ON CONFLICT (slug) DO NOTHING;
