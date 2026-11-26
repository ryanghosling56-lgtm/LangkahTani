-- ============================================================
-- LangkahTani - Migration 029: Role super_admin + fix RLS user_profiles
-- ============================================================
-- TUJUAN:
--   1. Role baru 'super_admin' di user_profiles:
--      - satu-satunya role yang boleh MENAMBAH pengguna baru via Admin CMS
--      - tetap punya semua akses admin biasa
--   2. Menutup celah keamanan RLS: policy `user_profiles_update_own`
--      mengizinkan user mengubah SEMUA kolom profilnya sendiri — termasuk
--      `role` (privilege escalation: user biasa bisa jadikan dirinya admin
--      lewat Supabase client). Diperbaiki dengan trigger kolom-guard.
--
-- HIERARKI ROLE:
--   super_admin > admin > user
--   - super_admin : semua akses admin + tambah pengguna baru
--   - admin       : akses penuh Admin CMS, TIDAK bisa tambah pengguna,
--                   TIDAK bisa memodifikasi akun super_admin
--   - user        : akses aplikasi biasa

-- =====================
-- 1. is_admin() mencakup admin ATAU super_admin
--    (semua RLS/fitur existing tetap berlaku untuk super_admin)
-- =====================
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
STABLE
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.user_profiles
    WHERE user_id = auth.uid() AND role IN ('admin', 'super_admin')
  );
$$;

-- Fungsi khusus cek super_admin (untuk trigger guard & audit)
CREATE OR REPLACE FUNCTION public.is_super_admin()
RETURNS BOOLEAN
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
STABLE
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.user_profiles
    WHERE user_id = auth.uid() AND role = 'super_admin'
  );
$$;

GRANT EXECUTE ON FUNCTION public.is_admin() TO authenticated, anon, service_role;
GRANT EXECUTE ON FUNCTION public.is_super_admin() TO authenticated, anon, service_role;

-- =====================
-- 2. Constraint role yang valid (data existing aman: 'user'/'admin')
-- =====================
ALTER TABLE user_profiles
  DROP CONSTRAINT IF EXISTS user_profiles_role_check;
ALTER TABLE user_profiles
  ADD CONSTRAINT user_profiles_role_check
  CHECK (role IN ('user', 'admin', 'super_admin'));

-- =====================
-- 3. FIX RLS privilege escalation
--    Policy update_own lama tidak punya guard kolom. Trigger guard di
--    bawah memblokir perubahan role/user_id/email oleh pemilik baris;
--    service role (backend CMS) & super_admin tetap bisa.
-- =====================
DROP POLICY IF EXISTS "user_profiles_update_own" ON user_profiles;

CREATE POLICY "user_profiles_update_own"
  ON user_profiles FOR UPDATE
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- Trigger guard kolom sensitif (berlaku untuk SEMUA update, termasuk service
-- role hanya jika lewat is_super_admin() — service role bypass RLS tapi
-- TIDAK bypass trigger, jadi diizinkan eksplisit di sini).
CREATE OR REPLACE FUNCTION public.guard_user_profile_columns()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  IF NEW.role IS DISTINCT FROM OLD.role
     OR NEW.user_id IS DISTINCT FROM OLD.user_id
     OR NEW.email IS DISTINCT FROM OLD.email THEN
    -- Izinkan hanya:
    --   - service_role : backend CMS via PostgREST (service key)
    --   - session_user postgres/supabase_admin : akses DB langsung (SQL Editor)
    --   - super_admin  : via API
    -- User biasa (authenticated) DIBLOKIR — mencegah privilege escalation.
    IF auth.role() = 'service_role'
       OR session_user IN ('postgres', 'supabase_admin')
       OR public.is_super_admin() THEN
      RETURN NEW;
    END IF;
    RAISE EXCEPTION 'Tidak diizinkan mengubah role/user_id/email profil';
  END IF;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_guard_user_profile_columns ON user_profiles;
CREATE TRIGGER trg_guard_user_profile_columns
  BEFORE UPDATE ON user_profiles
  FOR EACH ROW
  EXECUTE FUNCTION public.guard_user_profile_columns();

-- =====================
-- 4. Verifikasi (jalankan manual setelah migrasi):
-- =====================
-- Role yang ada:
--   SELECT role, count(*) FROM user_profiles GROUP BY role;
-- Fungsi baru:
--   SELECT public.is_admin(), public.is_super_admin();

-- =====================
-- 5. Catat diri ke tracker (026) — idempotent
-- =====================
-- PROMOTE SUPER ADMIN PERTAMA (jalankan manual setelah ini, dari SQL Editor):
--   UPDATE user_profiles SET role = 'super_admin'
--   WHERE email = '<email-admin-anda>';

INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '029',
    'super_admin_role',
    'role super_admin + is_admin mencakup super_admin + guard kolom role/user_id/email (anti privilege escalation); guard mengizinkan service_role, session_user postgres/supabase_admin, dan super_admin'
  )
ON CONFLICT (version) DO NOTHING;
