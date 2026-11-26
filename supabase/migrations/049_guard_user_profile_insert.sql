-- ============================================================
-- LangkahTani - Migration 049: guard role pada INSERT user_profiles
-- ============================================================
-- TUJUAN (temuan confirmed→needs_validation dari audit run-1:
--         supabase/migrations/009_create_user_profiles.sql:insert_policy_role_unguarded)
--
--   Policy `user_profiles_insert_own` (009:40-42) hanya mengecek
--   `auth.uid() = user_id`. Kolom `role` TIDAK ikut dibatasi, dan CHECK
--   constraint (029:57-61) mengizinkan 'admin' maupun 'super_admin'.
--   Guard kolom di 029 (`trg_guard_user_profile_columns`) hanya
--   BEFORE UPDATE — sehingga jalur INSERT tidak terlindungi sama sekali.
--   Akun yang belum punya baris profil bisa meng-INSERT sendiri
--   { user_id: <own>, role: 'super_admin' } lewat Supabase client.
--
-- CATATAN PENTING SOAL RISIKO:
--   Jalur INSERT yang WAJIB tetap jalan adalah auto-create profil saat
--   signup: trigger `on_auth_user_created` (009:78-81) memanggil
--   `handle_new_user_profile()` yang INSERT TANPA mengisi kolom role,
--   jadi role memakai DEFAULT 'user'. Karena trigger di bawah hanya
--   menolak bila role <> 'user', jalur signup tetap aman.
--   Jalur lain (backend CMS service_role, SQL Editor, super_admin)
--   juga tetap boleh — sama seperti perilaku trigger 029.
--
-- CARA PASANG:
--   1. Uji dulu di project Supabase STAGING (bukan project produksi).
--   2. Pastikan signup normal masih berhasil (signup adalah jalur INSERT
--      yang wajib tetap bisa jalan).
--   3. Baru kemudian: dashboard > SQL Editor > paste seluruh file ini.
--   4. Verifikasi dengan query di bagian [VERIFIKASI] paling bawah.
--
-- ROLLBACK:
--   DROP TRIGGER IF EXISTS trg_guard_user_profile_insert ON user_profiles;
--   DROP FUNCTION IF EXISTS public.guard_user_profile_insert();
--   -- dan kembalikan policy:
--   DROP POLICY IF EXISTS "user_profiles_insert_own" ON user_profiles;
--   CREATE POLICY "user_profiles_insert_own" ON user_profiles FOR INSERT
--     WITH CHECK (auth.uid() = user_id);
-- ============================================================

-- ============================================================
-- LAPIS 1 (utama): trigger BEFORE INSERT
--   Dijalankan untuk SEMUA jalur INSERT (Supabase client, backend
--   service_role, SQL Editor, trigger auth). Berbeda dari guard 029
--   yang hanya BEFORE UPDATE.
-- ============================================================
CREATE OR REPLACE FUNCTION public.guard_user_profile_insert()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  -- Jalur resmi tetap boleh menentukan role:
  --   - service_role            : backend CMS (service key)
  --   - session_user postgres / supabase_admin : akses DB langsung
  --   - super_admin             : via API
  IF auth.role() = 'service_role'
     OR session_user IN ('postgres', 'supabase_admin')
     OR public.is_super_admin() THEN
    RETURN NEW;
  END IF;

  -- Pengguna biasa membuat profilnya sendiri: role TIDAK boleh dipilih.
  -- INSERT dengan role <> 'user' ditolak (42501 = insufficient_privilege).
  IF NEW.role IS DISTINCT FROM 'user' THEN
    RAISE EXCEPTION
      'Tidak diizinkan menentukan role saat membuat profil sendiri'
      USING ERRCODE = '42501';
  END IF;

  -- Paksa nilai aman walau kolom tidak diisi sama sekali.
  NEW.role := 'user';
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_guard_user_profile_insert ON user_profiles;
CREATE TRIGGER trg_guard_user_profile_insert
  BEFORE INSERT ON user_profiles
  FOR EACH ROW
  EXECUTE FUNCTION public.guard_user_profile_insert();

-- ============================================================
-- LAPIS 2 (pertahanan tambahan): perketat policy INSERT
--   Defence in depth: RLS menolak row dengan role <> 'user' sebelum trigger
--   ikut bicara. service_role / SQL Editor tidak terkena (bypass RLS),
--   signup tetap jalan karena role = DEFAULT 'user'.
-- ============================================================
DROP POLICY IF EXISTS "user_profiles_insert_own" ON user_profiles;

CREATE POLICY "user_profiles_insert_own"
  ON user_profiles FOR INSERT
  WITH CHECK (auth.uid() = user_id AND role = 'user');

-- ============================================================
-- [VERIFIKASI] — jalankan setelah migrasi (SQL Editor)
-- ============================================================
-- A. Trigger harus ada untuk INSERT:
--   SELECT tgname, pg_get_triggerdef(oid)
--   FROM pg_trigger
--   WHERE tgrelid = 'public.user_profiles'::regclass AND NOT tgisinternal;
--   -- diharapkan: update_user_profiles_updated_at, trg_guard_user_profile_columns,
--   --             trg_guard_user_profile_insert   <-- yang baru
--
-- B. Policy INSERT harus punya syarat role:
--   SELECT policyname, cmd, roles::text, with_check
--   FROM pg_policies
--   WHERE schemaname = 'public' AND tablename = 'user_profiles'
--   ORDER BY cmd;
--   -- diharapkan baris INSERT: with_check berisi 'role'::text = 'user'::text
--
-- C. Tidak boleh ada akun tanpa profil (kalau 0 baris, jalur exploit
--    memang tidak mungkin terjadi di project Anda):
--   SELECT count(*) AS profil_kosong
--   FROM auth.users u
--   LEFT JOIN public.user_profiles p ON p.user_id = u.id
--   WHERE p.id IS NULL;
--
-- D. Uji negatif (opsional, akun uji coba):
--   POST {SUPABASE_URL}/rest/v1/user_profiles
--   headers: apikey=<anon key>, Authorization: Bearer <jwt akun uji>,
--            Content-Type: application/json, Prefer: return=representation
--   body:    {"user_id":"<uuid akun uji>","role":"super_admin"}
--   -- diharapkan DITOLAK (42501 / new row violates row-level security policy)
--
-- E. Uji positif: signup akun baru harus tetap berhasil dan
--    user_profiles-nya berisi role = 'user'.
--
-- ============================================================
-- Catat ke tracker (026) — idempotent
-- ============================================================
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '049',
    'guard_user_profile_insert',
    'anti privilege escalation pada jalur INSERT: trigger BEFORE INSERT menolak role selain ''user'' untuk non-service_role, dan policy user_profiles_insert_own diperketat dengan syarat role=''user''; jalur signup (on_auth_user_created) tetap aman karena memakai DEFAULT ''user'''
  )
ON CONFLICT (version) DO NOTHING;