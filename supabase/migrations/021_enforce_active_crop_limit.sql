-- ============================================================
-- 021: Batas tanaman aktif per user (database-level enforcement)
-- ============================================================
-- Maksimal 5 tanaman aktif (planned / growing / paused).
-- Status 'harvested' TIDAK dihitung - sudah jadi history user,
-- boleh sebanyak apapun.
--
-- Frontend sudah memvalidasi (useCropLimit), trigger ini melindungi
-- dari request langsung ke Supabase / race condition dua tab.

CREATE OR REPLACE FUNCTION enforce_active_crop_limit()
RETURNS TRIGGER AS $$
DECLARE
  active_count INTEGER;
  max_active CONSTANT INTEGER := 5; -- samakan dengan MAX_ACTIVE_CROPS di useCropLimit.ts
BEGIN
  -- Hanya batasi tanaman yang benar-benar "aktif".
  -- Insert berstatus harvested (history import) tidak perlu dibatasi.
  IF NEW.status NOT IN ('planned', 'growing', 'paused') THEN
    RETURN NEW;
  END IF;

  SELECT COUNT(*)
    INTO active_count
    FROM user_crops
   WHERE user_id = NEW.user_id
     AND status IN ('planned', 'growing', 'paused');

  IF active_count >= max_active THEN
    RAISE EXCEPTION 'Kebun Anda penuh. Maksimal % tanaman aktif. Panen tanaman yang ada terlebih dahulu untuk menambah yang baru.', max_active
      USING ERRCODE = 'P0001';
  END IF;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_enforce_active_crop_limit ON user_crops;

CREATE TRIGGER trg_enforce_active_crop_limit
  BEFORE INSERT ON user_crops
  FOR EACH ROW
  EXECUTE FUNCTION enforce_active_crop_limit();
