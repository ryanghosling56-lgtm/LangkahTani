<script setup lang="ts">
import {
  Sprout,
  Leaf,
  Camera,
  CalendarDays,
  MapPin,
  ArrowRight,
  CheckCircle,
  Sun,
  CloudRain,
  Thermometer,
  ChevronRight,
  Smartphone,
  Brain,
  BarChart3,
  BookOpen,
  MessageSquare,
  LayoutDashboard,
  ClipboardList,
  Sparkles,
  ShieldCheck,
  Info,
  User,
  Star,
} from '@lucide/vue'

const siteUrl = useRuntimeConfig().public.siteUrl as string

interface Testimonial {
  id: string
  display_name: string
  rating: number
  comment: string
  created_at: string | null
}

// Testimonials data - fetched from public endpoint
const testimonials = ref<Testimonial[]>([])

const loadTestimonials = async () => {
  const config = useRuntimeConfig()
  const backendUrl = config.public?.backendUrl || 'http://localhost:8000'

  try {
    // $fetch sudah mengembalikan body JSON, bukan objek Response.
    const res = await $fetch<{ success: boolean; data: Testimonial[] }>(
      `${backendUrl}/api/v1/feedback/published`,
      { method: 'GET' },
    )

    if (res?.success && Array.isArray(res.data)) {
      testimonials.value = res.data.map(fb => ({
        id: fb.id,
        display_name: fb.display_name || 'Anonim',
        rating: fb.rating,
        comment: fb.comment || 'Tidak ada komentar',
        created_at: fb.created_at,
      }))
    }
  } catch (e) {
    console.warn('[LangkahTani] Gagal memuat testimoni:', e)
    testimonials.value = []
  }
}

onMounted(loadTestimonials)

/** Format tanggal ulasan ke format Indonesia (mis. "3 Nov 2026"). */
function formatReviewDate(value: string | null): string {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' })
}

useSeoMeta({
  title: 'LangkahTani - Platform Pendamping Bertani Berbasis AI',
  description:
    'LangkahTani membantu petani pemula dan urban farmer merawat tanaman: pengelolaan kebun, tugas perawatan, Pengetahuan bertani, Chat AI, dan cuaca lokasi kebun.',
  ogTitle: 'LangkahTani - Platform Pendamping Bertani Berbasis AI',
  ogDescription:
    'Panduan langkah demi langkah, tugas perawatan, Pengetahuan, Chat AI, dan cuaca kebun — untuk petani pemula dan urban farmer.',
  ogUrl: siteUrl + '/',
})

useHead({
  link: [{ rel: 'canonical', href: siteUrl + '/' }],
})
</script>

<template>
  <div>
    <!-- Notifikasi lengkapi onboarding (hanya user login yang belum selesai).
         Banner ini juga jadi jalan tercepat dari Beranda ke /onboarding. -->
    <div class="container-eco pt-5">
      <OnboardingNudge />
    </div>

    <!-- ============================================ -->
    <!-- HERO SECTION -->
    <!-- ============================================ -->
    <section class="relative overflow-hidden bg-gradient-to-b from-mint to-surface section-eco">
      <div class="container-eco">
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
          <!-- Left: Copy -->
          <div class="max-w-xl">
            <div class="inline-flex items-center gap-2 px-3 py-1.5 bg-forest-600/10 rounded-full mb-6">
              <Sprout :size="14" class="text-forest-600" />
              <span class="text-xs font-semibold text-forest-600 uppercase tracking-wider">Pendamping Bertani AI</span>
            </div>

            <h1 class="text-charcoal leading-tight mb-6">
              Bertani dengan
              <span class="text-forest-600">Langkah Tepat</span>
              <span class="relative inline-block">
                <span class="absolute left-0 -bottom-1 w-full h-2 bg-mustard-300/70 -z-0 rounded-sm" aria-hidden="true" />
                <span class="relative z-10">Sejak Hari Pertama</span>
              </span>
            </h1>

            <p class="text-lg text-slate leading-relaxed mb-8 text-balance">
              LangkahTani adalah platform pendamping bertani berbasis AI untuk petani pemula
              dan urban farmer. Kelola kebun, ikuti tugas perawatan, pelajari Pengetahuan,
              dan tanya Chat AI — semuanya dalam satu tempat.
            </p>

            <div class="flex flex-col sm:flex-row gap-3">
              <NuxtLink
                to="/auth"
                class="inline-flex items-center justify-center gap-2 px-7 py-3.5 text-base font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md"
              >
                Mulai Sekarang
                <ArrowRight :size="18" />
              </NuxtLink>
              <NuxtLink
                to="/pengetahuan"
                class="inline-flex items-center justify-center gap-2 px-7 py-3.5 text-base font-semibold text-forest-600 bg-white border-2 border-forest-600 rounded-xl hover:bg-forest-50 active:bg-forest-100 transition-all duration-200"
              >
                <BookOpen :size="18" />
                Jelajahi Pengetahuan
              </NuxtLink>
            </div>

            <!-- Trust Badges -->
            <ul class="flex flex-wrap items-center gap-x-6 gap-y-2 mt-10 pt-8 border-t border-gray-200">
              <li class="flex items-center gap-2">
                <CheckCircle :size="16" class="text-forest-500" />
                <span class="text-sm text-slate">Gratis digunakan</span>
              </li>
              <li class="flex items-center gap-2">
                <CheckCircle :size="16" class="text-forest-500" />
                <span class="text-sm text-slate">Tanpa instalasi</span>
              </li>
              <li class="flex items-center gap-2">
                <CheckCircle :size="16" class="text-forest-500" />
                <span class="text-sm text-slate">Masuk email atau Google</span>
              </li>
            </ul>
          </div>

          <!-- Right: Visual Illustration -->
          <div class="relative hidden lg:flex justify-center" aria-hidden="true">
            <div class="relative w-full max-w-md">
              <!-- Floating Cards -->
              <div class="absolute -top-4 -left-4 bg-white rounded-2xl shadow-eco-lg p-4 z-10 animate-float">
                <div class="flex items-center gap-3">
                  <span class="flex items-center justify-center w-10 h-10 bg-mint rounded-xl">
                    <Sun :size="20" class="text-mustard-500" />
                  </span>
                  <div>
                    <p class="text-xs text-slate">Cuaca Hari Ini</p>
                    <p class="text-sm font-semibold text-charcoal">Cerah 28 C</p>
                  </div>
                </div>
              </div>

              <div class="absolute -bottom-4 -right-4 bg-white rounded-2xl shadow-eco-lg p-4 z-10 animate-float-delay">
                <div class="flex items-center gap-3">
                  <span class="flex items-center justify-center w-10 h-10 bg-mint rounded-xl">
                    <CalendarDays :size="20" class="text-forest-500" />
                  </span>
                  <div>
                    <p class="text-xs text-slate">Tugas Hari Ini</p>
                    <p class="text-sm font-semibold text-charcoal">Siram Tanaman</p>
                  </div>
                </div>
              </div>

              <!-- Main Card -->
              <div class="bg-white rounded-3xl shadow-eco-xl p-6 ml-8 mt-8">
                <div class="flex items-center gap-2 mb-4">
                  <span class="w-3 h-3 rounded-full bg-forest-500" />
                  <span class="text-sm font-semibold text-charcoal">Tomat Cherry</span>
                  <span class="ml-auto px-2 py-0.5 bg-mint text-forest-600 text-xs font-medium rounded-full">Hari ke-45</span>
                </div>

                <!-- Progress Bar -->
                <div class="w-full h-2 bg-gray-100 rounded-full mb-4">
                  <div class="w-3/4 h-full bg-gradient-to-r from-forest-600 to-sage rounded-full" />
                </div>

                <div class="grid grid-cols-3 gap-3 mb-4">
                  <div class="text-center p-3 bg-surface rounded-xl">
                    <Thermometer :size="16" class="mx-auto text-slate mb-1" />
                    <p class="text-xs text-slate">Suhu</p>
                    <p class="text-sm font-semibold text-charcoal">26 C</p>
                  </div>
                  <div class="text-center p-3 bg-surface rounded-xl">
                    <CloudRain :size="16" class="mx-auto text-slate mb-1" />
                    <p class="text-xs text-slate">Hujan</p>
                    <p class="text-sm font-semibold text-charcoal">30%</p>
                  </div>
                  <div class="text-center p-3 bg-surface rounded-xl">
                    <Sprout :size="16" class="mx-auto text-slate mb-1" />
                    <p class="text-xs text-slate">Fase</p>
                    <p class="text-sm font-semibold text-charcoal">Generatif</p>
                  </div>
                </div>

                <div class="flex items-center gap-2 p-3 bg-mint rounded-xl">
                  <Camera :size="16" class="text-forest-600 shrink-0" />
                  <p class="text-xs text-forest-600">Pindai tanaman untuk diagnostik AI</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- FEATURES SECTION -->
    <!-- ============================================ -->
    <section id="features" class="bg-white section-eco">
      <div class="container-eco">
        <div class="text-center max-w-2xl mx-auto mb-16">
          <p class="text-xs font-bold uppercase tracking-widest text-mustard-600 mb-3">Fitur Unggulan</p>
          <h2 class="heading-primary mb-4">Yang Tersedia untuk Kamu</h2>
          <p class="text-lg text-slate">
            Fitur yang benar-benar bisa dipakai hari ini — dari mengelola kebun
            sampai bertanya ke AI.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <!-- Feature: Kebun & Tanaman -->
          <article class="p-6 bg-surface rounded-2xl border border-gray-100 hover:shadow-eco-md hover:-translate-y-1 transition-all duration-300">
            <div class="w-12 h-12 bg-mint rounded-xl flex items-center justify-center mb-4">
              <Sprout :size="24" class="text-forest-600" />
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Pengelolaan Kebun &amp; Tanaman</h3>
            <p class="text-sm text-slate leading-relaxed">
              Tambahkan tanaman, pantau progres tumbuh, fase saat ini, dan sisa
              waktu menuju panen — semuanya tercatat rapi di Kebun Saya.
            </p>
          </article>

          <!-- Feature: Roadmap & Tugas -->
          <article class="p-6 bg-surface rounded-2xl border border-gray-100 hover:shadow-eco-md hover:-translate-y-1 transition-all duration-300">
            <div class="w-12 h-12 bg-mint rounded-xl flex items-center justify-center mb-4">
              <CalendarDays :size="24" class="text-forest-600" />
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Tugas Perawatan</h3>
            <p class="text-sm text-slate leading-relaxed">
              Panduan perawatan berbasis fase tumbuh, lengkap dengan tugas
              harian yang menyesuaikan cuaca — penyiraman bahkan otomatis
              dilewati saat hujan diperkirakan turun.
            </p>
          </article>

          <!-- Feature: Pengetahuan -->
          <article class="p-6 bg-surface rounded-2xl border border-gray-100 hover:shadow-eco-md hover:-translate-y-1 transition-all duration-300">
            <div class="w-12 h-12 bg-mint rounded-xl flex items-center justify-center mb-4">
              <BookOpen :size="24" class="text-forest-600" />
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Pengetahuan Bertani</h3>
            <p class="text-sm text-slate leading-relaxed">
              Pelajari bertani dari nol melalui artikel edukasi dan Buku Panduan
              per tanaman — dari persiapan media tanam sampai panen. Cuplikan
              kontennya bisa dibuka tanpa login.
            </p>
          </article>

          <!-- Feature: Chat AI -->
          <article class="p-6 bg-surface rounded-2xl border border-gray-100 hover:shadow-eco-md hover:-translate-y-1 transition-all duration-300">
            <div class="w-12 h-12 bg-mint rounded-xl flex items-center justify-center mb-4">
              <MessageSquare :size="24" class="text-forest-600" />
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Chat AI Pertanian</h3>
            <p class="text-sm text-slate leading-relaxed">
              Tanya apa saja seputar perawatan tanaman kepada asisten AI khusus
              pertanian — dari cara menyiram yang benar hingga mengatasi hama,
              dalam bahasa yang mudah dipahami pemula.
            </p>
          </article>

          <!-- Feature: Diagnostik foto -->
          <article class="p-6 bg-surface rounded-2xl border border-gray-100 hover:shadow-eco-md hover:-translate-y-1 transition-all duration-300">
            <div class="w-12 h-12 bg-mint rounded-xl flex items-center justify-center mb-4">
              <Camera :size="24" class="text-forest-600" />
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Diagnostik Foto Tanaman</h3>
            <p class="text-sm text-slate leading-relaxed">
              Pindai tanaman Anda dan dapatkan analisis kesehatan, deteksi
              penyakit atau hama, beserta langkah penanganan yang bisa
              langsung dikerjakan.
            </p>
          </article>

          <!-- Feature: Cuaca -->
          <article class="p-6 bg-surface rounded-2xl border border-gray-100 hover:shadow-eco-md hover:-translate-y-1 transition-all duration-300">
            <div class="w-12 h-12 bg-mint rounded-xl flex items-center justify-center mb-4">
              <CloudRain :size="24" class="text-forest-600" />
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Cuaca Kebun</h3>
            <p class="text-sm text-slate leading-relaxed">
              Pantau prakiraan cuaca lokasi kebun Anda — suhu, peluang hujan,
              dan jadwal jam hujan hari ini — untuk mengatur penyiraman dan
              perawatan lain tepat waktu.
            </p>
          </article>
        </div>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- HOW IT WORKS SECTION -->
    <!-- ============================================ -->
    <section id="how-it-works" class="bg-surface section-eco">
      <div class="container-eco">
        <div class="text-center max-w-2xl mx-auto mb-16">
          <p class="text-xs font-bold uppercase tracking-widest text-mustard-600 mb-3">Cara Kerja</p>
          <h2 class="heading-primary mb-4">Empat Langkah Memulai</h2>
          <p class="text-lg text-slate">
            Alur penggunaan LangkahTani dari mendaftar hingga memanfaatkan
            seluruh fiturnya.
          </p>
        </div>

        <ol class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
          <!-- Step 1 -->
          <li class="text-center">
            <div class="w-16 h-16 bg-forest-600 rounded-2xl flex items-center justify-center mx-auto mb-6 shadow-eco">
              <span class="text-2xl font-bold text-white">1</span>
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Buat Akun &amp; Onboarding</h3>
            <p class="text-sm text-slate leading-relaxed">
              Daftar dengan email atau Google, lalu atur lokasi kebun dan
              media tanam saat onboarding singkat.
            </p>
          </li>

          <!-- Step 2 -->
          <li class="text-center">
            <div class="w-16 h-16 bg-forest-600 rounded-2xl flex items-center justify-center mx-auto mb-6 shadow-eco">
              <span class="text-2xl font-bold text-white">2</span>
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Tambahkan Tanaman</h3>
            <p class="text-sm text-slate leading-relaxed">
              Pilih tanaman yang ingin dibudidayakan. LangkahTani membuatkan
              roadmap perawatan sesuai fase tumbuhnya.
            </p>
          </li>

          <!-- Step 3 -->
          <li class="text-center">
            <div class="w-16 h-16 bg-forest-600 rounded-2xl flex items-center justify-center mx-auto mb-6 shadow-eco">
              <span class="text-2xl font-bold text-white">3</span>
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Ikuti Tugas Perawatan</h3>
            <p class="text-sm text-slate leading-relaxed">
              Kerjakan tugas harian yang disesuaikan cuaca, tandai selesai,
              dan pantau progres kebun setiap hari.
            </p>
          </li>

          <!-- Step 4 -->
          <li class="text-center">
            <div class="w-16 h-16 bg-forest-600 rounded-2xl flex items-center justify-center mx-auto mb-6 shadow-eco">
              <span class="text-2xl font-bold text-white">4</span>
            </div>
            <h3 class="text-lg font-semibold text-charcoal mb-2">Belajar &amp; Tanya AI</h3>
            <p class="text-sm text-slate leading-relaxed">
              Pelajari topik bertani di Pengetahuan dan konsultasikan
              kondisi tanaman ke Chat AI kapan pun perlu.
            </p>
          </li>
        </ol>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- WHY LANGKAHTANI SECTION -->
    <!-- ============================================ -->
    <section id="about" class="bg-white section-eco">
      <div class="container-eco">
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
          <div>
            <p class="text-xs font-bold uppercase tracking-widest text-mustard-600 mb-3">Mengapa LangkahTani</p>
            <h2 class="heading-primary mb-6">Nilai Pembeda yang Nyata</h2>
            <p class="text-slate leading-relaxed mb-8">
              Dirancang khusus untuk petani pemula dan urban farmer yang ingin
              memulai bertani tanpa ribet — tanpa klaim berlebihan, hanya
              alat bantu yang benar-benar membantu.
            </p>

            <ul class="space-y-4">
              <li class="flex items-start gap-3">
                <span class="flex items-center justify-center w-6 h-6 bg-mint rounded-lg mt-0.5 shrink-0">
                  <ClipboardList :size="14" class="text-forest-600" />
                </span>
                <div>
                  <h3 class="text-sm font-semibold text-charcoal">Panduan Bertahap</h3>
                  <p class="text-sm text-slate">Roadmap perawatan per fase tumbuh dan tugas harian yang jelas — Anda selalu tahu langkah berikutnya.</p>
                </div>
              </li>

              <li class="flex items-start gap-3">
                <span class="flex items-center justify-center w-6 h-6 bg-mint rounded-lg mt-0.5 shrink-0">
                  <LayoutDashboard :size="14" class="text-forest-600" />
                </span>
                <div>
                  <h3 class="text-sm font-semibold text-charcoal">Informasi Terpusat</h3>
                  <p class="text-sm text-slate">Kebun, tugas, cuaca, dan materi belajar berada di satu tempat — tidak perlu loncat antar aplikasi.</p>
                </div>
              </li>

              <li class="flex items-start gap-3">
                <span class="flex items-center justify-center w-6 h-6 bg-mint rounded-lg mt-0.5 shrink-0">
                  <Brain :size="14" class="text-forest-600" />
                </span>
                <div>
                  <h3 class="text-sm font-semibold text-charcoal">Bantuan Berbasis Kondisi Tanaman</h3>
                  <p class="text-sm text-slate">Chat AI dan diagnostik foto menjawab sesuai kondisi tanaman Anda — bukan sekadar informasi umum.</p>
                </div>
              </li>

              <li class="flex items-start gap-3">
                <span class="flex items-center justify-center w-6 h-6 bg-mint rounded-lg mt-0.5 shrink-0">
                  <Smartphone :size="14" class="text-forest-600" />
                </span>
                <div>
                  <h3 class="text-sm font-semibold text-charcoal">Tanpa Instalasi</h3>
                  <p class="text-sm text-slate">Cukup buka di peramban ponsel atau komputer — praktis diakses dari mana saja.</p>
                </div>
              </li>
            </ul>
          </div>

          <!-- Visual -->
          <div class="flex justify-center" aria-hidden="true">
            <div class="grid grid-cols-2 gap-4">
              <div class="bg-mint rounded-2xl p-6 flex flex-col items-center gap-3">
                <Leaf :size="32" class="text-forest-600" />
                <span class="text-sm font-semibold text-forest-600 text-center">Panduan Langkah demi Langkah</span>
              </div>
              <div class="bg-surface rounded-2xl p-6 flex flex-col items-center gap-3 border border-gray-100">
                <Sun :size="32" class="text-mustard-500" />
                <span class="text-sm font-semibold text-charcoal text-center">Cuaca Lokasi Kebun</span>
              </div>
              <div class="bg-surface rounded-2xl p-6 flex flex-col items-center gap-3 border border-gray-100">
                <Camera :size="32" class="text-forest-600" />
                <span class="text-sm font-semibold text-charcoal text-center">Pindai dengan AI</span>
              </div>
              <div class="bg-mint rounded-2xl p-6 flex flex-col items-center gap-3">
                <Sprout :size="32" class="text-forest-600" />
                <span class="text-sm font-semibold text-forest-600 text-center">Pantau Pertumbuhan</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- PRODUCT PREVIEW SECTION -->
    <!-- ============================================ -->
    <section id="preview" class="bg-surface section-eco">
      <div class="container-eco">
        <div class="text-center max-w-2xl mx-auto mb-12">
          <p class="text-xs font-bold uppercase tracking-widest text-mustard-600 mb-3">Preview Produk</p>
          <h2 class="heading-primary mb-4">Intip Tampilan Dashboard</h2>
          <p class="text-lg text-slate">
            Gambaran antarmuka LangkahTani sebelum Anda mendaftar —
            ringkasan kebun, tugas hari ini, cuaca, dan pembaruan dalam satu layar.
          </p>
        </div>

        <!-- Mockup dashboard (bukan tangkapan layar data nyata — ilustrasi antarmuka) -->
        <div class="mx-auto max-w-4xl" role="img" aria-label="Ilustrasi tampilan dashboard LangkahTani: ringkasan kebun, tugas hari ini, cuaca, dan pembaruan">
          <div class="bg-white rounded-3xl shadow-eco-xl border border-gray-100 overflow-hidden">
            <!-- Mock browser bar -->
            <div class="flex items-center gap-2 px-4 py-3 bg-charcoal">
              <span class="w-3 h-3 rounded-full bg-red-400" />
              <span class="w-3 h-3 rounded-full bg-mustard-400" />
              <span class="w-3 h-3 rounded-full bg-green-400" />
              <span class="ml-3 px-3 py-1 bg-white/10 rounded-md text-xs text-gray-300">langkahtani.com/dashboard</span>
            </div>

            <div class="p-5 md:p-7 bg-surface">
              <!-- Greeting -->
              <div class="flex items-center justify-between mb-5">
                <div>
                  <p class="text-xs text-slate">Selamat datang kembali</p>
                  <p class="text-lg font-bold text-charcoal">Halo, Petani! 👋</p>
                </div>
                <span class="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 bg-mint rounded-lg text-xs font-semibold text-forest-600">
                  <Sprout :size="14" />
                  3 tanaman aktif
                </span>
              </div>

              <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                <!-- Kebun -->
                <div class="bg-white rounded-2xl border border-gray-100 p-4">
                  <div class="flex items-center gap-2 mb-3">
                    <span class="w-8 h-8 bg-mint rounded-lg flex items-center justify-center">
                      <Sprout :size="16" class="text-forest-600" />
                    </span>
                    <p class="text-sm font-semibold text-charcoal">Kebun Saya</p>
                  </div>
                  <div class="space-y-3">
                    <div>
                      <div class="flex justify-between text-xs mb-1">
                        <span class="text-slate">Tomat Cherry</span>
                        <span class="text-forest-600 font-semibold">Hari ke-45</span>
                      </div>
                      <div class="h-1.5 bg-gray-100 rounded-full">
                        <div class="w-3/4 h-full bg-forest-600 rounded-full" />
                      </div>
                    </div>
                    <div>
                      <div class="flex justify-between text-xs mb-1">
                        <span class="text-slate">Cabai Rawit</span>
                        <span class="text-forest-600 font-semibold">Hari ke-21</span>
                      </div>
                      <div class="h-1.5 bg-gray-100 rounded-full">
                        <div class="w-1/3 h-full bg-forest-600 rounded-full" />
                      </div>
                    </div>
                    <div>
                      <div class="flex justify-between text-xs mb-1">
                        <span class="text-slate">Selada Hijau</span>
                        <span class="text-forest-600 font-semibold">Hari ke-12</span>
                      </div>
                      <div class="h-1.5 bg-gray-100 rounded-full">
                        <div class="w-1/5 h-full bg-forest-600 rounded-full" />
                      </div>
                    </div>
                  </div>
                </div>

                <!-- Tugas hari ini -->
                <div class="bg-white rounded-2xl border border-gray-100 p-4">
                  <div class="flex items-center gap-2 mb-3">
                    <span class="w-8 h-8 bg-mint rounded-lg flex items-center justify-center">
                      <CalendarDays :size="16" class="text-forest-600" />
                    </span>
                    <p class="text-sm font-semibold text-charcoal">Tugas Hari Ini</p>
                  </div>
                  <ul class="space-y-2 text-xs">
                    <li class="flex items-center gap-2 text-charcoal">
                      <CheckCircle :size="14" class="text-forest-500 shrink-0" />
                      Siram Tomat Cherry
                    </li>
                    <li class="flex items-center gap-2 text-charcoal">
                      <CheckCircle :size="14" class="text-forest-500 shrink-0" />
                      Periksa daun Cabai Rawit
                    </li>
                    <li class="flex items-center gap-2 text-slate">
                      <span class="w-3.5 h-3.5 border border-gray-300 rounded-sm shrink-0" />
                      Pupuk susulan Selada
                    </li>
                    <li class="flex items-center gap-2 text-mustard-600">
                      <CloudRain :size="14" class="shrink-0" />
                      Siram dilewati — hujan diprakirakan
                    </li>
                  </ul>
                </div>

                <!-- Cuaca -->
                <div class="bg-white rounded-2xl border border-gray-100 p-4">
                  <div class="flex items-center gap-2 mb-3">
                    <span class="w-8 h-8 bg-mint rounded-lg flex items-center justify-center">
                      <CloudRain :size="16" class="text-forest-600" />
                    </span>
                    <p class="text-sm font-semibold text-charcoal">Cuaca Kebun</p>
                  </div>
                  <div class="flex items-center gap-3 mb-3">
                    <Sun :size="32" class="text-mustard-500" />
                    <div>
                      <p class="text-xl font-bold text-charcoal">28&deg;C</p>
                      <p class="text-xs text-slate">Cerah berawan</p>
                    </div>
                  </div>
                  <div class="grid grid-cols-2 gap-2 text-center text-xs">
                    <div class="bg-surface rounded-lg py-2">
                      <p class="text-slate">Hujan</p>
                      <p class="font-semibold text-charcoal">30%</p>
                    </div>
                    <div class="bg-surface rounded-lg py-2">
                      <p class="text-slate">Kelembapan</p>
                      <p class="font-semibold text-charcoal">68%</p>
                    </div>
                  </div>
                </div>
              </div>

              <!-- Chat AI strip -->
              <div class="mt-4 flex items-center gap-3 bg-forest-600 rounded-2xl px-4 py-3">
                <span class="w-8 h-8 bg-white/10 rounded-lg flex items-center justify-center shrink-0">
                  <MessageSquare :size="16" class="text-white" />
                </span>
                <p class="text-xs text-white/90">
                  <span class="font-semibold text-white">Chat AI:</span>
                  &ldquo;Daun cabaimu mulai menguning? Kirim fotonya, biar saya bantu analisis.&rdquo;
                </p>
                <Sparkles :size="16" class="text-mustard-300 ml-auto shrink-0 hidden sm:block" />
              </div>
            </div>
          </div>

          <p class="text-center text-xs text-slate mt-4">
            Ilustrasi antarmuka. Nama tanaman dan angka pada gambar hanya contoh.
          </p>
        </div>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- SOCIAL PROOF / TESTIMONIALS SECTION -->
    <!-- ============================================ -->
    <section id="testimoni" class="bg-surface section-eco">
      <div class="container-eco">
        <div class="text-center max-w-2xl mx-auto mb-12">
          <p class="text-xs font-bold uppercase tracking-widest text-mustard-600 mb-3">Apa Kata Pengguna?</p>
          <h2 class="heading-primary mb-6">Ulasan dari Komunitas Bertani</h2>
          <p class="text-lg text-slate text-balance mb-8">
            Baca pengalaman pengguna LangkahTani — dari pengelolaan kebun hingga
            diagnostik AI. Hanya ulasan yang dipublikasi yang ditampilkan di bawah ini.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <template v-if="testimonials.length > 0">
            <div v-for="t in testimonials" :key="t.id" class="bg-white rounded-3xl shadow-eco-xl p-6 hover:shadow-eco-md transition-all">
              <div class="flex items-center gap-3 mb-4">
                <div class="w-10 h-10 bg-forest-50 rounded-xl flex items-center justify-center shrink-0">
                  <User :size="20" class="text-forest-400" />
                </div>
                <div>
                  <p class="text-sm font-medium text-charcoal">{{ t.display_name }}</p>
                  <div class="flex gap-1" :aria-label="`Rating ${t.rating} dari 5`">
                    <Star
                      v-for="s in [1, 2, 3, 4, 5]"
                      :key="s"
                      :size="14"
                      :class="s <= t.rating ? 'text-mustard-400 fill-mustard-400' : 'text-gray-200 fill-gray-200'"
                    />
                  </div>
                </div>
              </div>

              <p class="text-base text-gray-700 leading-relaxed mb-4 line-clamp-3">
                {{ t.comment }}
              </p>

              <div class="flex items-center justify-between">
                <p class="text-xs text-forest-500">{{ formatReviewDate(t.created_at) }}</p>
                <p v-if="t.rating >= 4" class="text-forest-500 font-medium">Sangat disarankan</p>
                <p v-else class="text-gray-400">Mampu membantu</p>
              </div>
            </div>
          </template>

          <template v-else>
            <div class="col-span-full bg-gray-100 rounded-3xl p-8 text-center text-gray-400">
              <Info class="w-12 h-12 mx-auto mb-4 text-forest-300" />
              <h3 class="text-lg font-bold text-gray-600 mb-2">Belum ada ulasan</h3>
              <p class="text-base text-gray-300">
                Belum ada ulasan yang dipublikasi. Admin sedang meninjau feedback
                pengguna, atau belum ada yang mengirimkan rating.
              </p>
            </div>
          </template>
        </div>
      </div>
    </section>

    <!-- ============================================ -->
    <!-- CTA SECTION -->
    <!-- ============================================ -->
    <section id="get-started" class="bg-gradient-to-r from-forest-600 to-forest-500 section-eco">
      <div class="container-eco text-center">
        <div class="max-w-2xl mx-auto">
          <span class="inline-flex items-center gap-2 px-3 py-1.5 bg-white/10 rounded-full mb-6">
            <ShieldCheck :size="14" class="text-mustard-300" />
            <span class="text-xs font-semibold text-white uppercase tracking-wider">Gratis untuk memulai</span>
          </span>
          <h2 class="text-3xl md:text-4xl font-display font-bold text-white mb-4">
            Siap Memulai Perjalanan Bertani?
          </h2>
          <p class="text-lg text-white/80 mb-8 text-balance">
            Mulai dari halaman kecil Anda sendiri — LangkahTani akan membimbing
            Anda langkah demi langkah sampai panen.
          </p>
          <div class="flex flex-col sm:flex-row items-center justify-center gap-3">
            <NuxtLink
              to="/auth"
              class="inline-flex items-center gap-2 px-8 py-4 text-base font-semibold text-forest-600 bg-white rounded-xl hover:bg-mint active:bg-mint-dark transition-all duration-200 shadow-eco-lg hover:shadow-eco-xl"
            >
              Mulai Sekarang
              <ChevronRight :size="18" />
            </NuxtLink>

            <!-- Pengetahuan publik: showcase gratis, konten penuh butuh login -->
            <NuxtLink
              to="/pengetahuan"
              class="inline-flex items-center gap-2 px-8 py-4 text-base font-semibold text-white border-2 border-white/60 rounded-xl hover:bg-white/10 active:bg-white/20 transition-all duration-200"
            >
              <BookOpen :size="18" />
              Jelajahi Pengetahuan
            </NuxtLink>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
@keyframes float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-8px); }
}

@keyframes float-delay {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-6px); }
}

.animate-float {
  animation: float 3s ease-in-out infinite;
}

.animate-float-delay {
  animation: float-delay 3s ease-in-out infinite;
  animation-delay: 1.5s;
}

/* Hormati preferensi reduced-motion: kartu melayang jadi statis */
@media (prefers-reduced-motion: reduce) {
  .animate-float,
  .animate-float-delay {
    animation: none;
  }
}
</style>
