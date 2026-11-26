-- ============================================================
-- LangkahTani - Migration 045: Perbaikan Data Model Registry (Tahap 19)
-- ============================================================
-- AUDIT (Tahap 19 — AI Gateway & Token Optimization):
--   Dua temuan pada DATA registry yang langsung memengaruhi routing:
--
--   (1) DOWNGRADE MODEL GEMINI SENYAP
--       ai_models: gemini-3.6-flash tercatat supports_text = false.
--       get_gemini_model_effective() hanya memilih model aktif yang
--       supports_text = true, sehingga gemini-3.6-flash dilewati dan
--       model efektif menjadi gemini-2.5-flash-lite (model LITE, bukan
--       flash yang dikonfigurasi admin).
--       Dampak: mode "Analisis" + SEMUA request foto (Gemini = satu-satunya
--       vision provider) berjalan di model lebih ringan dari yang
--       dimaksud -> kualitas jawaban turun tanpa disengaja.
--
--   (2) MODEL SAFETY CLASSIFIER TERDAFTAR SEBAGAI MODEL CHAT
--       ai_models: meta-llama/llama-prompt-guard-2-22m aktif dengan
--       supports_text = true pada provider Groq. Ini classifier keamanan,
--       BUKAN model chat. Saat ini belum terpakai (qwen prio-10 menang),
--       tetapi bila model Groq utama dinonaktifkan, ia akan menjadi model
--       teks pilihan -> jawaban tidak relevan + token terbuang.
--
-- CATATAN PENTING:
--   * Migrasi ini HANYA memperbaiki FLAG capability/status pada baris yang
--     SUDAH ada — tidak menambah, menghapus, atau mengganti provider,
--     credential, maupun model apa pun.
--   * REVERSIBLE: admin dapat mengaktifkan kembali lewat
--     Admin > Chat AI > Models kapan saja (status/checkbox).
--   * Di-target memakai nama model + slug provider (bukan UUID) supaya
--     idempotent dan aman di database mana pun.
--   * Tidak menyentuh kolom RLS/policy/credential/API key.
--
-- Cara eksekusi: jalankan isi file ini di Supabase SQL Editor
-- (pola project — backend/scripts/check_migrations.py).
-- ============================================================

-- (1) Gemini: model flash yang mendukung teks -> supports_text = true
UPDATE ai_models m
SET supports_text = true
FROM ai_providers p
WHERE p.id = m.provider_id
  AND p.slug = 'gemini'
  AND m.name = 'gemini-3.6-flash'
  AND m.supports_text IS DISTINCT FROM true;

-- (2) Groq: model safety classifier -> nonaktifkan sebagai kandidat chat
UPDATE ai_models m
SET is_active = false
FROM ai_providers p
WHERE p.id = m.provider_id
  AND p.slug = 'groq'
  AND m.name = 'meta-llama/llama-prompt-guard-2-22m'
  AND m.is_active IS DISTINCT FROM false;

-- Catat ke tracker (idempotent).
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '045',
    '045_model_registry_capability_fix',
    'sql-editor',
    'Fix data Model Registry T19: gemini-3.6-flash supports_text=true (hilang downgrade ke flash-lite); nonaktifkan llama-prompt-guard-2-22m (bukan model chat)'
  )
ON CONFLICT (version) DO NOTHING;
