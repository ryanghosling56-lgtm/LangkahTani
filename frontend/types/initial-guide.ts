/**
 * Tipe untuk Panduan Awal Interaktif (T26).
 * Dipisah dari database.types agar tipe panduan tidak bercampur dengan tipe
 * database umum. Dipakai oleh useInitialGuide & komponen UI yang berkaitan.
 */

export type WinbackState = 'pending' | 'dismissed' | 'completed' | 'resumed'

/** Status penyelesaian per langkah (kunci string '1'..'4' agar JSONB stabil). */
export interface StepStatus {
  /** Langkah 1 — Periksa Profil */
  '1'?: boolean
  /** Langkah 2 — Tambah Tanaman Pertama */
  '2'?: boolean
  /** Langkah 3 — Kenali Tugas Perawatan */
  '3'?: boolean
  /** Langkah 4 — Jelajahi Pengetahuan */
  '4'?: boolean
}

export interface GuideOnboardingStepsRow {
  user_id: string
  started_at: string | null
  dismissed_at: string | null
  completed_at: string | null
  winback_state: WinbackState
  step_status: StepStatus
  last_seen_at: string | null
  first_dashboard_visit: string | null
  created_at: string
  updated_at: string
}

/** Ringkasan langkah yang ditampilkan ke UI. */
export interface GuideStepUI {
  step: '1' | '2' | '3' | '4'
  label: string
  actionLabel: string
  route: string
  description: string
  done: boolean
  /** Penjelasan singkat di badge (kalau tidak jalan). */
  why?: string
}

export interface InitialGuideState {
  /** Baris status panduan dari DB (null bila user belum pernah start). */
  row: GuideOnboardingStepsRow | null
  /** Panduan sedang aktif (setelah "Mulai Panduan"/"Buka Kembali Panduan" diklik). */
  active: boolean
  /** Sambutan awal boleh muncul di sesi ini (hanya sekali pasca-onboarding). */
  shouldShowWelcome: boolean
  /** Langkah yang dihitung dari data aktual (cache). */
  computed: StepStatus
  /** Langkah dalam bentuk UI siap pakai. */
  steps: GuideStepUI[]
  /** Timestamp komputasi terakhir (ms). */
  lastComputedAt: number
  /** Sedang mengambil/memperbarui status dari server. */
  loading: boolean
  /** Pesan error terakhir (bila ada). */
  error: string | null
}

export const ALL_STEPS: Record<
  '1' | '2' | '3' | '4',
  { title: string; actionLabel: string; route: string; description: string }
> = {
  '1': {
    title: 'Periksa Profil',
    actionLabel: 'Periksa Profil',
    route: '/dashboard/settings',
    description:
      'Pastikan nama, nomor telepon jika digunakan, dan lokasi kebun sudah sesuai.',
  },
  '2': {
    title: 'Tambah Tanaman Pertama',
    actionLabel: 'Tambah Tanaman',
    route: '/dashboard/tambah',
    description:
      'Pilih tanaman yang ingin dibudidayakan agar LangkahTani bisa membantu pengelolaan kebunmu.',
  },
  '3': {
    title: 'Kenali Tugas Perawatan',
    actionLabel: 'Lihat Tugas',
    route: '/dashboard/tugas',
    description:
      'Pelajari tugas yang membantu mengingatkanmu mengenai penyiraman, pemupukan, dan perawatan tanaman sesuai fitur yang tersedia.',
  },
  '4': {
    title: 'Jelajahi Pengetahuan',
    actionLabel: 'Buka Pengetahuan',
    route: '/dashboard/knowledge',
    description:
      'Temukan panduan budidaya, cara merawat tanaman, dan informasi pertanian yang tersedia di LangkahTani.',
  },
}
