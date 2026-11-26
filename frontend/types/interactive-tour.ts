/**
 * Tipe untuk Tur Panduan Interaktif dashboard (T27).
 * Dipisah dari database.types agar tipe tur tidak bercampur dengan tipe
 * database umum. Dipakai oleh useInteractiveTour & InteractiveTour.vue.
 */

/** ID langkah tur = nilai atribut data-tour pada elemen target. */
export type TourStepId =
  | 'profile'
  | 'weather'
  | 'growth'
  | 'nav-kebun'
  | 'nav-tugas'
  | 'nav-pengetahuan'
  | 'nav-chat'

export interface TourStep {
  id: TourStepId
  /** Judul singkat langkah (bahasa sederhana). */
  title: string
  /** Penjelasan fungsi elemen (bahasa sederhana, 1-2 kalimat). */
  body: string
  /**
   * Selector target berdasar PRIORITAS (urut). Target dipilih dari daftar
   * ini: elemen pertama yang terlihat di viewport yang dipakai — sehingga
   * desktop menyorot sidebar & mobile menyorot bottom-nav/aksi cepat
   * tanpa duplikasi definisi langkah.
   */
  selectors: string[]
}

/** Baris tabel interactive_tour_progress (migrasi 048). */
export interface InteractiveTourRow {
  user_id: string
  last_step: number
  started_at: string | null
  completed_at: string | null
  skipped_at: string | null
  created_at: string
  updated_at: string
}

/**
 * Definisi 7 langkah tur — urutan MENGIKUTI dashboard LangkahTani nyata:
 * header profil -> widget cuaca & insight -> progres kebun -> menu
 * Kebun, Tugas, Pengetahuan, Chat AI.
 */
export const TOUR_STEPS: TourStep[] = [
  {
    id: 'profile',
    title: 'Profil & Pengaturan Akun',
    body: 'Klik foto profilmu di pojok kanan atas untuk membuka menu akun: ubah profil, atur pengaturan, atau keluar dari LangkahTani.',
    selectors: ['[data-tour="profile"]'],
  },
  {
    id: 'weather',
    title: 'Cuaca & Insight Kebun',
    body: 'Di sini ada perkiraan cuaca terkini beserta saran hari ini untuk kebunmu — jadi kamu tahu kapan sebaiknya menyiram atau menyiapkan tanaman sebelum hujan.',
    selectors: ['[data-tour="weather"]'],
  },
  {
    id: 'growth',
    title: 'Progres Kebun',
    body: 'Kartu ini menampilkan perkembangan tanamanmu: sudah hari keberapa, fase pertumbuhan, dan apa yang perlu dikerjakan hari ini.',
    selectors: ['[data-tour="growth"]'],
  },
  {
    id: 'nav-kebun',
    title: 'Menu Kebun Saya',
    body: 'Buka menu ini untuk melihat semua tanamanmu, memeriksa detailnya, dan mengelola kebun — termasuk menambah tanaman baru.',
    selectors: [
      'aside [data-tour="nav-kebun"]',
      'nav[data-tour-nav] [data-tour="nav-kebun"]',
    ],
  },
  {
    id: 'nav-tugas',
    title: 'Menu Tugas',
    body: 'Menu Tugas berisi jadwal perawatan harianmu, seperti menyiram, memberi pupuk, dan merawat tanaman sesuai waktunya.',
    selectors: [
      'aside [data-tour="nav-tugas"]',
      'nav[data-tour-nav] [data-tour="nav-tugas"]',
    ],
  },
  {
    id: 'nav-pengetahuan',
    title: 'Menu Pengetahuan',
    body: 'Butuh panduan budidaya? Menu ini berisi artikel dan tips bertani yang bisa kamu baca kapan saja.',
    selectors: [
      'aside [data-tour="nav-pengetahuan"]',
      '[data-tour="nav-pengetahuan"]',
    ],
  },
  {
    id: 'nav-chat',
    title: 'Menu Chat AI',
    body: 'Ada pertanian yang ingin ditanyakan? Chat AI siap membantu, termasuk menganalisis foto tanamanmu.',
    selectors: [
      'aside [data-tour="nav-chat"]',
      '[data-tour="nav-chat"]',
    ],
  },
]

export const TOUR_TOTAL = TOUR_STEPS.length

/** Pesan penutup setelah tur selesai (teks persis sesuai spesifikasi). */
export const TOUR_FINISH_TITLE =
  'Semua siap! Yuk, mulai perjalanan berkebunmu bersama LangkahTani.'
