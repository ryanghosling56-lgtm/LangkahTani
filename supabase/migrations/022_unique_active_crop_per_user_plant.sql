-- 022: Cegah tanaman dobel - satu user maksimal SATU tanaman aktif per jenis.
-- Status aktif = planned / growing / paused. 'harvested' tidak dihitung
-- (history user), jadi tanaman yang sudah panen boleh ditanam lagi.
-- Dipakai bersama trigger limit 5 tanaman aktif (021_enforce_active_crop_limit.sql).

CREATE UNIQUE INDEX IF NOT EXISTS uniq_active_crop_per_user_plant
  ON public.user_crops (user_id, plant_id)
  WHERE status IN ('planned', 'growing', 'paused');

-- Pesan error yang ramah saat index menolak insert dobel
COMMENT ON INDEX uniq_active_crop_per_user_plant IS
  'Satu user hanya boleh punya satu tanaman aktif per jenis (planned/growing/paused). Panen dulu sebelum menanam yang sama lagi.';
