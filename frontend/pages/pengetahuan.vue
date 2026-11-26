<script setup lang="ts">
/**
 * Pengetahuan — Landing Publik
 * ============================================================
 * Halaman publik (tanpa login) yang memperkenalkan 2 modul
 * Pengetahuan LangkahTani:
 *   1. 📰 Artikel           → konten edukasi & tips praktis
 *   2. 📖 Buku Panduan Tanaman → ensiklopedia per tanaman
 *
 * ATURAN AKSES (sesuai permintaan):
 *   - Konten PENUH tetap butuh login. Halaman ini hanya showcase.
 *   - Klik "Masuk untuk Membaca" → /auth?redirect=/pengetahuan
 *   - Setelah login, user diarahkan balik ke sini, lalu:
 *       sudah onboarding  → tombol lanjut ke /dashboard/knowledge
 *       belum onboarding  → tombol lanjut ke /onboarding
 *   - User yang SUDAH login langsung melihat tombol ke dashboard.
 *
 * AMAN untuk pengunjung anon:
 *   - RLS knowledge_articles = butuh authenticated → fetch dari
 *     browser anon mengembalikan kosong (BKN error), sehingga
 *     halaman tampil normal dengan angka "-" untuk anon.
 *   - master_plants read-public → showcase tanaman tetap hidup.
 */
import {
  Newspaper,
  BookOpen,
  Sprout,
  ChevronRight,
  Lock,
  CheckCircle2,
  ArrowRight,
  Search,
  MapPin,
  CloudSun,
  Leaf,
} from '@lucide/vue'
import type { MasterPlant } from '~/types/database.types'

definePageMeta({
  layout: 'default',
})

useHead({
  title: 'Pengetahuan - LangkahTani',
})

useSeoMeta({
  description: 'Pusat Pengetahuan LangkahTani: artikel edukasi pertanian dan Buku Panduan Tanaman — ensiklopedia lengkap 48+ tanaman, gratis untuk semua.',
  ogTitle: 'Pengetahuan - LangkahTani',
  ogDescription: 'Artikel edukasi pertanian & Buku Panduan Tanaman. Masuk untuk membaca semua konten.',
  ogType: 'website',
})

const user = useSupabaseUser()
const client = useSupabaseClient<any>()
const { fetchGuidePlants } = usePlantGuide()

const isAuthenticated = computed(() => !!user.value)

// ---- Data showcase (angka + sampel tanaman) ----
const articleCount = ref<number | null>(null)
const plants = ref<MasterPlant[]>([])
const plantCount = computed(() => plants.value.length)
const loading = ref(true)

onMounted(async () => {
  try {
    // Artikel: RLS hanya untuk authenticated — anon dapat [] (bukan error)
    const { count } = await client
      .from('knowledge_articles')
      .select('id', { count: 'exact', head: true })
      .eq('status', 'published')
    articleCount.value = count ?? 0
  } catch {
    articleCount.value = null
  }

  // master_plants public read → showcase tetap hidup untuk anon
  plants.value = await fetchGuidePlants()
  loading.value = false
})

// Sampel tanaman untuk strip visual (ambil yang punya deskripsi)
const samplePlants = computed(() =>
  plants.value.filter((p) => !!p.description).slice(0, 8),
)

function plantCategoryLabel(p: MasterPlant): string {
  const map: Record<string, string> = {
    sayuran: 'Sayuran',
    buah: 'Buah',
    rempah: 'Rempah',
    bunga: 'Bunga',
    jamur: 'Jamur',
  }
  return map[p.category] || p.category
}
</script>

<template>
  <div class="min-h-screen bg-surface">
    <!-- Notifikasi lengkapi onboarding (hanya user login yang belum selesai).
         Muncul di atas hero: halaman ini tetap terbuka untuk semua orang,
         jadi pengingat tidak boleh menghalangi pembacaan. -->
    <div class="container-eco pt-5">
      <OnboardingNudge />
    </div>

    <!-- ============================================ -->
    <!-- HERO -->
    <!-- ============================================ -->
    <section class="relative overflow-hidden bg-gradient-to-b from-mint to-surface section-eco">
      <div class="container-eco pt-12 pb-10">
        <div class="max-w-2xl mx-auto text-center">
          <div class="inline-flex items-center gap-2 px-3 py-1.5 bg-forest-600/10 rounded-full mb-5">
            <Leaf :size="14" class="text-forest-600" />
            <span class="text-xs font-semibold text-forest-600 uppercase tracking-wider">Pusat Pengetahuan</span>
          </div>

          <h1 class="text-charcoal leading-tight mb-4">
            Belajar Bertani dari
            <span class="text-forest-600">Langkah yang Benar</span>
          </h1>

          <p class="text-lg text-slate leading-relaxed mb-8 text-balance">
            Dua modul pengetahuan untuk petani pemula dan urban farmer:
            artikel edukasi praktis dan ensiklopedia panduan per tanaman.
          </p>

          <!-- CTA utama — gate login -->
          <div class="flex flex-col sm:flex-row items-center justify-center gap-3">
            <!-- Belum login → ke auth dengan redirect balik ke sini -->
            <NuxtLink
              v-if="!isAuthenticated"
              to="/auth?redirect=/pengetahuan"
              class="inline-flex items-center justify-center gap-2 px-7 py-3.5 text-base font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md"
            >
              <Lock :size="18" />
              Masuk untuk Membaca
            </NuxtLink>

            <!-- Sudah login + sudah onboarding → ke hub Pengetahuan -->
            <NuxtLink
              v-else
              to="/dashboard/knowledge"
              class="inline-flex items-center justify-center gap-2 px-7 py-3.5 text-base font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md"
            >
              Buka Pengetahuan
              <ArrowRight :size="18" />
            </NuxtLink>

            <NuxtLink
              to="/"
              class="inline-flex items-center justify-center gap-2 px-7 py-3.5 text-base font-semibold text-forest-600 bg-white border-2 border-forest-600 rounded-xl hover:bg-forest-50 active:bg-forest-100 transition-all duration-200"
            >
              Kembali ke Beranda
            </NuxtLink>
          </div>

          <p v-if="!isAuthenticated" class="mt-4 text-xs text-slate flex items-center justify-center gap-1.5">
            <Lock :size="12" />
            Konten penuh tersedia setelah masuk — gratis, seperti fitur LangkahTani lainnya.
          </p>
        </div>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- 2 MODUL -->
    <!-- ============================================ -->
    <section class="container-eco py-12">
      <div class="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-4xl mx-auto">

        <!-- Modul 1: Artikel -->
        <div class="group bg-white rounded-2xl border border-forest-100 shadow-sm p-7 flex flex-col hover:shadow-md transition-shadow duration-200">
          <div class="w-14 h-14 rounded-2xl bg-forest-50 border border-forest-100 flex items-center justify-center mb-5">
            <Newspaper :size="28" class="text-forest-600" />
          </div>

          <p class="text-[11px] font-bold uppercase tracking-wider text-forest-600 mb-1">Modul 1</p>
          <h2 class="text-xl font-display font-bold text-charcoal mb-2">Artikel</h2>
          <p class="text-sm text-slate leading-relaxed flex-1">
            Konten edukasi & informasi praktis pertanian: tips perawatan, penyiraman,
            pemupukan, media tanam, dan pengendalian hama/penyakit — termasuk tips
            berdasarkan fase pertumbuhan.
          </p>

          <div class="flex items-center gap-4 mt-5 pt-5 border-t border-gray-50">
            <span class="flex items-center gap-1.5 text-xs text-slate">
              <Newspaper :size="13" class="text-forest-600" />
              <span class="font-bold text-charcoal">{{ loading ? '…' : articleCount ?? '–' }}</span> artikel terbit
            </span>
          </div>

          <NuxtLink
            :to="isAuthenticated ? '/dashboard/knowledge/artikel' : '/auth?redirect=/pengetahuan'"
            class="mt-5 inline-flex items-center justify-center gap-2 w-full px-5 py-3 text-sm font-semibold text-forest-600 bg-forest-50 border border-forest-100 rounded-xl hover:bg-forest-100 active:bg-forest-100 transition-colors duration-200"
          >
            <template v-if="isAuthenticated">Baca Artikel</template>
            <template v-else>
              <Lock :size="14" />
              Masuk untuk Membaca
            </template>
            <ChevronRight :size="16" />
          </NuxtLink>
        </div>

        <!-- Modul 2: Buku Panduan -->
        <div class="group bg-white rounded-2xl border border-amber-100 shadow-sm p-7 flex flex-col hover:shadow-md transition-shadow duration-200">
          <div class="w-14 h-14 rounded-2xl bg-amber-50 border border-amber-100 flex items-center justify-center mb-5">
            <BookOpen :size="28" class="text-amber-600" />
          </div>

          <p class="text-[11px] font-bold uppercase tracking-wider text-amber-600 mb-1">Modul 2</p>
          <h2 class="text-xl font-display font-bold text-charcoal mb-2">Buku Panduan Tanaman</h2>
          <p class="text-sm text-slate leading-relaxed flex-1">
            Ensiklopedia lengkap per tanaman: informasi tanaman, panduan penanaman
            langkah demi langkah, perawatan, hingga fase pertumbuhan — sinkron dengan
            roadmap tugas di aplikasi.
          </p>

          <div class="flex items-center gap-4 mt-5 pt-5 border-t border-gray-50">
            <span class="flex items-center gap-1.5 text-xs text-slate">
              <Sprout :size="13" class="text-amber-600" />
              <span class="font-bold text-charcoal">{{ loading ? '…' : plantCount }}</span> tanaman
            </span>
          </div>

          <NuxtLink
            :to="isAuthenticated ? '/dashboard/knowledge/panduan' : '/auth?redirect=/pengetahuan'"
            class="mt-5 inline-flex items-center justify-center gap-2 w-full px-5 py-3 text-sm font-semibold text-amber-700 bg-amber-50 border border-amber-100 rounded-xl hover:bg-amber-100 transition-colors duration-200"
          >
            <template v-if="isAuthenticated">Jelajahi Panduan</template>
            <template v-else>
              <Lock :size="14" />
              Masuk untuk Membaca
            </template>
            <ChevronRight :size="16" />
          </NuxtLink>
        </div>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- STRIP TANAMAN (showcase publik) -->
    <!-- ============================================ -->
    <section v-if="samplePlants.length" class="container-eco pb-12">
      <div class="max-w-4xl mx-auto">
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <div class="flex items-center justify-between mb-4">
            <h3 class="text-sm font-bold text-charcoal flex items-center gap-2">
              <Sprout :size="16" class="text-forest-600" />
              Tanaman di Buku Panduan
            </h3>
            <NuxtLink
              :to="isAuthenticated ? '/dashboard/knowledge/panduan' : '/auth?redirect=/pengetahuan'"
              class="text-xs font-semibold text-forest-600 hover:text-forest-500"
            >
              Lihat semua {{ plantCount }} →
            </NuxtLink>
          </div>

          <div class="flex flex-wrap gap-2">
            <span
              v-for="p in samplePlants"
              :key="p.id"
              class="inline-flex items-center gap-1.5 px-3 py-1.5 bg-mint/60 rounded-full text-xs font-medium text-forest-700"
            >
              {{ p.name }}
              <span class="text-[10px] text-forest-600/60">{{ plantCategoryLabel(p) }}</span>
            </span>
          </div>
        </div>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- CARA KERJA SINGKAT -->
    <!-- ============================================ -->
    <section class="container-eco pb-16">
      <div class="max-w-4xl mx-auto grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div class="bg-white rounded-2xl border border-gray-100 p-5">
          <div class="w-10 h-10 rounded-xl bg-forest-50 flex items-center justify-center mb-3">
            <Search :size="20" class="text-forest-600" />
          </div>
          <h4 class="text-sm font-bold text-charcoal mb-1">Cari & Filter</h4>
          <p class="text-xs text-slate leading-relaxed">
            Temukan artikel per kategori atau tanaman spesifik lewat pencarian.
          </p>
        </div>

        <div class="bg-white rounded-2xl border border-gray-100 p-5">
          <div class="w-10 h-10 rounded-xl bg-blue-50 flex items-center justify-center mb-3">
            <MapPin :size="20" class="text-blue-600" />
          </div>
          <h4 class="text-sm font-bold text-charcoal mb-1">Sesuai Lokasi</h4>
          <p class="text-xs text-slate leading-relaxed">
            Panduan memperhitungkan dataran rendah, sedang, dan tinggi.
          </p>
        </div>

        <div class="bg-white rounded-2xl border border-gray-100 p-5">
          <div class="w-10 h-10 rounded-xl bg-amber-50 flex items-center justify-center mb-3">
            <CloudSun :size="20" class="text-amber-600" />
          </div>
          <h4 class="text-sm font-bold text-charcoal mb-1">Terhubung Tugas</h4>
          <p class="text-xs text-slate leading-relaxed">
            Artikel terkait otomatis muncul di tugas harian & hasil scan kesehatan.
          </p>
        </div>
      </div>

      <!-- Banner gate untuk anon -->
      <div
        v-if="!isAuthenticated"
        class="max-w-4xl mx-auto mt-8 bg-gradient-to-br from-forest-600 via-forest-500 to-emerald-500 rounded-2xl p-6 text-white text-center"
      >
        <h3 class="text-lg font-display font-bold mb-1">Siap membaca semua pengetahuan?</h3>
        <p class="text-sm text-white/90 mb-4">
          Daftar atau masuk untuk mengakses Artikel & Buku Panduan secara penuh.
        </p>
        <NuxtLink
          to="/auth?redirect=/pengetahuan"
          class="inline-flex items-center justify-center gap-2 px-6 py-3 text-sm font-semibold text-forest-600 bg-white rounded-xl hover:bg-mint transition-colors duration-200"
        >
          <CheckCircle2 :size="16" />
          Masuk / Daftar Gratis
        </NuxtLink>
      </div>
    </section>
  </div>
</template>
