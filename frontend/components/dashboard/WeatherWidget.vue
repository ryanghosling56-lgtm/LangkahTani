<script setup lang="ts">
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import {
  CloudRain,
  Sun,
  Wind,
  Droplets,
  Thermometer,
  Cloud,
  CloudSun,
  Loader2,
  MapPin,
  Clock,
  CloudLightning,
} from '@lucide/vue'
import type { DailyWeather, WeatherSummary } from '~/types/database.types'
// [T26 cuaca] Pemetaan WMO -> grup/label/"hujan sekarang" dipindah ke util
// murni (frontend/utils/weatherCondition.ts) agar teruji unit-test Node
// dengan fixture tiruan — bukan logika tersembunyi di dalam komponen.
import { wmoGroup, wmoLabel, isRainingNow, type SkyGroup } from '~/utils/weatherCondition'

// Aset background per kondisi cuaca (assets/images, dibundle Vite -> URL
// hashed; sama dengan pola BrandLogo). Berawan memakai bg-berawan sesuai
// spesifikasi, kabut memakai bg-mendungg.
import bgCerah from '~/assets/images/bg-cerahh.jpg'
import bgBerawan from '~/assets/images/bg-berawan.jpg'
import bgMendung from '~/assets/images/bg-mendungg.jpg'
import bgGerimis from '~/assets/images/bg-gerimis.jpg'
import bgHujan from '~/assets/images/bg-hujan-deras.jpg'
// Background khusus malam — dipakai otomatis saat jam malam (lihat
// NIGHT_START_HOUR/NIGHT_END_HOUR di bawah), menggantikan background kondisi.
import bgMalam from '~/assets/images/bg-malam.jpg'

const props = defineProps<{
  weather: WeatherSummary | null
  loading: boolean
}>()

const WMO_ICONS: Record<number, typeof Sun> = {
  0: Sun,
  1: Sun,
  2: CloudSun,
  3: Cloud,
  45: Cloud,
  48: Cloud,
  51: CloudRain,
  53: CloudRain,
  55: CloudRain,
  61: CloudRain,
  63: CloudRain,
  65: CloudRain,
  80: CloudRain,
  81: CloudRain,
  82: CloudRain,
  95: CloudLightning,
  96: CloudLightning,
  99: CloudLightning,
}

const todayWeather = computed<DailyWeather | null>(() => {
  if (!props.weather) return null
  const today = new Date().toISOString().split('T')[0]
  return props.weather.daily.find(d => d.date === today) || null
})

// [T26 cuaca] Kondisi SAAT INI (slot jam berjalan, dari backend/fallback).
// SELALU dipakai untuk label, ikon, background, dan badge hujan —
// BUKAN daily weather_code (kondisi dominan seharian yang membuat latar
// hujan tampil pada pagi cerah hanya karena hujan diperkirakan sore).
const nowWeather = computed(() => props.weather?.current ?? null)

// 3-day forecast (next 3 days after today)
const forecast = computed(() => {
  if (!props.weather) return []
  const today = new Date().toISOString().split('T')[0]
  return props.weather.daily.filter(d => d.date !== today).slice(0, 3)
})

const weatherIcon = computed(() => {
  if (!nowWeather.value) return Sun
  return WMO_ICONS[nowWeather.value.weather_code] || Sun
})

const weatherLabel = computed(() => {
  // Data harian ada tapi kondisi saat ini tidak tersedia -> status jujur,
  // BUKAN menebak dari prakiraan harian.
  if (!nowWeather.value) return 'Kondisi saat ini tidak tersedia'
  return wmoLabel(nowWeather.value.weather_code)
})

// Badge "Hujan" = sedang hujan SEKARANG (kode + mm jam berjalan), bukan
// karena prakiraan harian bernilai tinggi.
const isRainy = computed(() => isRainingNow(nowWeather.value))

// Suhu hero = suhu saat ini; bila data saat ini tak ada, kembali ke suhu
// maksimum harian (angka tetap berguna, label di bawah menjelaskan).
const heroTemp = computed(() =>
  nowWeather.value ? Math.round(nowWeather.value.temperature) : tempMax.value,
)

// Jendela hujan hari ini dari backend (mis. "14:00-17:00") — data per jam
const rainWindows = computed(() => props.weather?.rain_windows_today || [])

// Hari pertama berpotensi hujan di prakiraan (fallback saat hari ini bebas)
const nextRainDay = computed(() => {
  if (!props.weather) return null
  const today = new Date().toISOString().split('T')[0]
  return (
    props.weather.daily
      .filter(d => d.date !== today)
      .find(d => d.precipitation_probability >= 40 || d.precipitation_sum >= 1) || null
  )
})

// Teks status hujan — SELALU ada isinya, tidak ada area kosong:
// 1. Ada jendela per-jam → "Hujan sekitar 14:00-17:00"
// 2. Probabilitas harian tinggi tapi tak ada jam pasti → "belum pasti"
// 3. Hari ini bebas → "Bebas hujan — potensi Sab (0.6mm)" / "Tidak ada hujan"
const rainScheduleText = computed(() => {
  if (rainWindows.value.length > 0) {
    return `Hujan sekitar ${rainWindows.value.map(w => `${w.start}-${w.end}`).join(', ')}`
  }
  const prob = todayWeather.value?.precipitation_probability ?? 0
  if (prob >= 30) return 'Waktu hujan belum pasti hari ini'
  if (nextRainDay.value) {
    const mm = nextRainDay.value.precipitation_sum > 0
      ? ` (${nextRainDay.value.precipitation_sum}mm)`
      : ''
    return `Bebas hujan — potensi ${formatDay(nextRainDay.value.date)}${mm}`
  }
  return 'Tidak ada hujan hari ini'
})

// =====================================================================
// LATAR DINAMIS (Glassmorphism) — gambar background per kondisi cuaca
// dari assets/images/bg-*.jpg (diimport statis di atas).
// [T26 cuaca] PEMETAAN memakai KONDISI SAAT INI (current) — lihat
// frontend/utils/weatherCondition.ts (teruji unit test):
//   cerah / cerah sebagian (WMO 0-1)                    -> bg-cerah
//   berawan (WMO 2-3)                                   -> bg-berawan
//   berkabut (WMO 45/48)                                -> bg-mendung
//   gerimis (WMO 51-55, 80)                             -> bg-gerimis
//   hujan & petir (WMO 61+, 81+, 95+)                   -> bg-hujan
// Bila kondisi saat ini tidak tersedia -> 'berawan' (netral, BUKAN hujan).
// Gradien CSS tetap ada di bawahnya sebagai lapisan dasar yang tampil
// selama gambar memuat / bila gambar gagal.
// =====================================================================

const skyGroup = computed<SkyGroup>(() => {
  // [T26] Satu-satunya sumber: kode cuaca slot jam berjalan.
  if (!nowWeather.value) return 'berawan' // netral saat data tak tersedia
  return wmoGroup(nowWeather.value.weather_code)
})

// =====================================================================
// LATAR MALAM — saat jam malam, semua kondisi cuaca memakai bg-malam.
// Definisi "malam": 18.00 – 04.59 (pagi mulai 05.00). Nilai dicek ulang
// tiap menit lewat updateClock(), jadi pergantian background terjadi
// otomatis tanpa reload. isNight sengaja mulai false lalu di-set saat
// onMounted agar aman SSR/hidrasi (jam server bisa beda zona waktu).
// =====================================================================
const NIGHT_START_HOUR = 18 // 18.00
const NIGHT_END_HOUR = 5    // 05.00 (pagi mulai)

const isNight = ref(false)

function computeIsNight(date: Date): boolean {
  const h = date.getHours()
  return h >= NIGHT_START_HOUR || h < NIGHT_END_HOUR
}

// Kondisi dengan latar gelap -> scrim sedikit lebih pekat agar teks terbaca.
// Malam juga dianggap gelap agar teks tetap terbaca di atas bg-malam.
const isDarkSky = computed(() =>
  isNight.value || ['kabut', 'gerimis', 'hujan', 'petir'].includes(skyGroup.value),
)

// Kondisi -> file aset (kabut/mist gelap memakai bg-mendung, petir bg-hujan)
const BG_BY_GROUP: Record<SkyGroup, string> = {
  cerah: bgCerah,
  berawan: bgBerawan,
  kabut: bgMendung,
  gerimis: bgGerimis,
  hujan: bgHujan,
  petir: bgHujan,
}

// Fallback gradien (CSS murni, bukan kelas Tailwind dinamis — JIT tidak
// menjamin kelas yang hanya muncul sebagai string di script)
const GRAD_BY_GROUP: Record<SkyGroup, string> = {
  cerah: 'grad-cerah',
  berawan: 'grad-cerah',
  kabut: 'grad-mendung',
  gerimis: 'grad-hujan',
  hujan: 'grad-hujan',
  petir: 'grad-petir',
}

// Hujan/gerimis/petir -> efek tetes air jatuh (CSS murni)
const raining = computed(() => ['gerimis', 'hujan', 'petir'].includes(skyGroup.value))
const stormy = computed(() => skyGroup.value === 'petir')

/** Pseudo-random deterministik (tanpa Math.random — aman SSR/hidrasi). */
function prand(i: number, salt: number): number {
  const x = Math.sin((i + 1) * 12.9898 * salt) * 43758.5453
  return x - Math.floor(x)
}

interface DropSpec { left: number; dur: number; delay: number; h: number; opacity: number }

const drops = computed<DropSpec[]>(() =>
  raining.value
    ? Array.from({ length: 26 }, (_, i) => ({
        left: 2 + prand(i, 11) * 96,
        dur: 0.55 + prand(i, 12) * 0.6,
        delay: -prand(i, 13) * 2,
        h: 10 + prand(i, 14) * 14,
        opacity: 0.25 + prand(i, 15) * 0.35,
      }))
    : [],
)

// Gambar background kondisi aktif — langsung dari import statis (selalu ada,
// tidak perlu probing runtime; gradien di bawahnya tetap sebagai dasar).
// Saat malam, background selalu bg-malam (apa pun kondisi cuacanya).
const bgImage = computed(() => (isNight.value ? bgMalam : BG_BY_GROUP[skyGroup.value]))
const gradClass = computed(() =>
  isNight.value ? 'grad-malam' : GRAD_BY_GROUP[skyGroup.value],
)
// Key transisi gradien: ikut berubah saat siang<->malam agar crossfade jalan.
const gradientKey = computed(() => (isNight.value ? 'malam' : skyGroup.value))

// =====================
// Baris tanggal & jam saat ini (ala referensi: "Tuesday, Nov 26, 14:30").
// Diperbarui tiap menit — ringan, satu interval saja.
// =====================
const nowLabel = ref('')
let clockTimer: ReturnType<typeof setInterval> | null = null

function updateClock(): void {
  const now = new Date()
  const days = ['Minggu', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu']
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']
  const hh = String(now.getHours()).padStart(2, '0')
  const mm = String(now.getMinutes()).padStart(2, '0')
  nowLabel.value = `${days[now.getDay()]}, ${now.getDate()} ${months[now.getMonth()]} · ${hh}.${mm}`
  // Perbarui status malam tiap menit -> background berganti tepat saat
  // memasuki jam malam (18.00) atau kembali siang (05.00).
  isNight.value = computeIsNight(now)
}

onMounted(() => {
  updateClock()
  clockTimer = setInterval(updateClock, 60_000)
})
onBeforeUnmount(() => {
  if (clockTimer) clearInterval(clockTimer)
})

function formatTemp(val: number): string {
  return `${Math.round(val)}`
}

// Suhu besar utama = suhu maks hari ini (angka ikonik ala aplikasi cuaca);
// suhu min tampil sebagai pelengkap di bawahnya.
const tempMax = computed(() =>
  todayWeather.value ? Math.round(todayWeather.value.temperature_max) : null,
)

function formatDay(dateStr: string): string {
  const date = new Date(dateStr)
  const days = ['Min', 'Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab']
  return days[date.getDay()]
}

// =====================
// Nama wilayah (reverse geocode Nominatim)
// Backend hanya memberi koordinat — nama wilayah diurus di sini sekali per
// titik (cache modul), bukan tiap poll cuaca, agar tidak membanjiri Nominatim.
// =====================
const locationLabel = ref('')
const geoCache = new Map<string, string>()

async function resolveLocationName(lat: number, lng: number): Promise<void> {
  const key = `${lat.toFixed(3)},${lng.toFixed(3)}`
  if (geoCache.has(key)) {
    locationLabel.value = geoCache.get(key) || ''
    return
  }
  try {
    const res = await fetch(
      `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}&accept-language=id&zoom=12`,
      // Timeout 6s: Nominatim kadang lambat — label wilayah opsional, jangan
      // biarkan request menggantung
      { signal: AbortSignal.timeout(6000) }
    )
    const data = await res.json()
    const addr = data?.address || {}
    // kecamatan/desa, kota/kabupaten — cukup 2 level agar muat di header
    const parts = [
      addr.village || addr.suburb || addr.hamlet || addr.town || addr.city_district,
      addr.city || addr.county,
    ].filter(Boolean)
    const name = parts.length ? [...new Set(parts)].slice(0, 2).join(', ') : ''
    geoCache.set(key, name)
    locationLabel.value = name
  } catch {
    // Label opsional — gagal reverse geocode cukup dikosongkan
  }
}

watch(
  () => props.weather,
  (w) => {
    if (w && Number.isFinite(w.latitude) && Number.isFinite(w.longitude)) {
      void resolveLocationName(w.latitude, w.longitude)
    }
  },
  { immediate: true },
)
</script>

<template>
  <!-- Loading -->
  <div v-if="loading" class="bg-white rounded-2xl shadow-eco p-5 border border-gray-100">
    <div class="flex items-center gap-3">
      <div class="w-10 h-10 bg-gray-100 rounded-xl flex items-center justify-center">
        <Loader2 :size="20" class="text-forest-600 animate-spin" />
      </div>
      <span class="text-sm text-slate font-medium">Memuat data cuaca...</span>
    </div>
  </div>

  <!-- No weather data -->
  <div v-else-if="!todayWeather" class="bg-white rounded-2xl shadow-eco p-5 border border-gray-100">
    <div class="flex items-center gap-3">
      <div class="w-10 h-10 bg-gray-100 rounded-xl flex items-center justify-center">
        <Cloud :size="20" class="text-gray-400" />
      </div>
      <div>
        <p class="text-sm font-semibold text-charcoal">Cuaca tidak tersedia</p>
        <p class="text-xs text-slate">Atur lokasi kebun Anda di profil</p>
      </div>
    </div>
  </div>

  <!-- ============ Glassmorphism Weather Card ============ -->
  <div
    v-else
    class="relative overflow-hidden rounded-2xl shadow-eco-lg text-white ring-1 ring-white/20 p-5 sm:p-6"
  >
    <!-- Layer 1: gradien fallback — CROSSFADE via Vue Transition.
         Catatan teknis: transition CSS antara dua linear-gradient berbeda
         TIDAK diinterpolasi browser (discrete) -> pakai crossfade dua layer
         (dipasang/lepas) agar pergantian kondisi benar-benar halus 0.8s. -->
    <Transition name="sky-fade">
      <div :key="gradientKey" class="absolute inset-0 sky-grad" :class="gradClass" />
    </Transition>

    <!-- Layer 2: gambar background (crossfade 0.8s) -->
    <Transition name="sky-fade">
      <div
        v-if="bgImage"
        :key="bgImage"
        class="absolute inset-0 bg-cover bg-center"
        :style="{ backgroundImage: `url('${bgImage}')` }"
      />
    </Transition>

    <!-- Layer 3: scrim agar teks selalu terbaca di atas gambar -->
    <div
      class="absolute inset-0 sky-scrim"
      :class="isNight ? 'bg-black/35' : isDarkSky ? 'bg-black/25' : 'bg-black/10'"
    />

    <!-- Layer 4: efek tetes hujan (gerimis/hujan/petir) — fade in/out halus -->
    <Transition name="fx-fade">
      <div v-if="raining" class="rain-layer">
      <span
        v-for="(d, i) in drops"
        :key="`dr-${i}`"
        class="drop"
        :style="{
          left: `${d.left}%`,
          height: `${d.h}px`,
          opacity: d.opacity,
          animationDuration: `${d.dur}s`,
          animationDelay: `${d.delay}s`,
        }"
      />
    </div>
    </Transition>

    <!-- Layer 5: kilatan petir sesekali — fade in/out halus -->
    <Transition name="fx-fade">
      <div v-if="stormy" class="flash" />
    </Transition>

    <!-- ===== Konten glass (di atas semua layer) ===== -->

    <!-- Header: lokasi + waktu -->
    <div class="relative z-10 text-center">
      <p class="inline-flex items-center gap-1.5 text-sm font-semibold glass-chip px-3 py-1 rounded-full">
        <MapPin :size="14" class="text-white/85 shrink-0" />
        <span class="truncate max-w-[220px]">{{ locationLabel || 'Lokasi kebun Anda' }}</span>
      </p>
      <p class="text-[11px] text-white/75 mt-1.5 drop-shadow-sm">Cuaca Hari Ini<template v-if="nowLabel"> · {{ nowLabel }}</template></p>
      <span
        v-if="isRainy"
        class="mt-2 inline-flex items-center gap-1 px-2.5 py-0.5 glass-chip rounded-full text-[11px] font-semibold"
      >
        <CloudRain :size="12" />
        Hujan
      </span>
    </div>

    <!-- Hero: ikon besar + suhu besar -->
    <div class="relative z-10 flex flex-col items-center text-center mt-4 mb-4">
      <div class="relative w-20 h-20 rounded-full glass-chip flex items-center justify-center">
        <!-- Ikon crossfade (scale+fade) saat kondisi berganti -->
        <Transition name="icon-fade">
          <component :is="weatherIcon" :key="skyGroup" :size="44" class="text-white drop-shadow" />
        </Transition>
      </div>
      <p class="mt-3 text-5xl sm:text-6xl font-bold leading-none tracking-tight drop-shadow-md">
        {{ heroTemp }}&deg;C
      </p>
      <p class="mt-1.5 text-sm font-semibold drop-shadow-sm">{{ weatherLabel }}</p>
      <p class="text-xs text-white/80 drop-shadow-sm">
        <template v-if="nowWeather">Sekarang · </template>Maks {{ formatTemp(todayWeather.temperature_max) }}&deg; · Min {{ formatTemp(todayWeather.temperature_min) }}&deg; · Probabilitas hujan {{ todayWeather.precipitation_probability }}%
      </p>
      <!-- Status hujan: jendela jam / belum pasti / bebas hujan — tidak pernah kosong -->
      <p
        class="mt-2.5 inline-flex max-w-full items-center gap-1.5 glass-chip px-3 py-1 rounded-full text-[11px] font-semibold"
        title="Prakiraan waktu hujan hari ini"
      >
        <Clock :size="11" class="shrink-0" />
        <span class="truncate">{{ rainScheduleText }}</span>
      </p>
    </div>

    <!-- Stats: satu pill glass horizontal dengan pemisah -->
    <div class="relative z-10 grid grid-cols-3 divide-x divide-white/15 rounded-2xl glass-chip">
      <div class="flex items-center justify-center gap-2 py-2.5 px-2">
        <Thermometer :size="16" class="text-white/80 shrink-0" />
        <div class="text-left min-w-0">
          <p class="text-[9px] uppercase tracking-wide text-white/65 font-medium leading-none">Suhu</p>
          <p class="text-xs font-bold mt-0.5 whitespace-nowrap">{{ formatTemp(todayWeather.temperature_min) }}–{{ formatTemp(todayWeather.temperature_max) }}&deg;C</p>
        </div>
      </div>
      <div class="flex items-center justify-center gap-2 py-2.5 px-2">
        <Droplets :size="16" class="text-white/80 shrink-0" />
        <div class="text-left min-w-0">
          <p class="text-[9px] uppercase tracking-wide text-white/65 font-medium leading-none">Hujan</p>
          <p class="text-xs font-bold mt-0.5 whitespace-nowrap">{{ todayWeather.precipitation_sum }} mm</p>
        </div>
      </div>
      <div class="flex items-center justify-center gap-2 py-2.5 px-2">
        <Wind :size="16" class="text-white/80 shrink-0" />
        <div class="text-left min-w-0">
          <p class="text-[9px] uppercase tracking-wide text-white/65 font-medium leading-none">Angin</p>
          <p class="text-xs font-bold mt-0.5 whitespace-nowrap">{{ Math.round(todayWeather.wind_speed_max) }} km/j</p>
        </div>
      </div>
    </div>

    <!-- Prakiraan 3 Hari -->
    <div v-if="forecast.length > 0" class="relative z-10 mt-4">
      <p class="text-[10px] text-white/70 uppercase tracking-wide font-medium mb-2 drop-shadow-sm">Prakiraan 3 Hari</p>
      <div class="grid grid-cols-3 gap-2">
        <div
          v-for="day in forecast"
          :key="day.date"
          class="glass-chip rounded-xl py-2.5 px-2 text-center transition-colors hover:bg-white/20"
        >
          <p class="text-[11px] font-semibold">{{ formatDay(day.date) }}</p>
          <component :is="WMO_ICONS[day.weather_code] || Sun" :size="20" class="mx-auto my-1 text-white/90" />
          <p class="text-[11px] font-bold whitespace-nowrap">
            {{ Math.round(day.temperature_min) }}–{{ Math.round(day.temperature_max) }}&deg;
          </p>
          <p
            class="text-[9px] font-medium mt-0.5"
            :class="day.precipitation_sum > 0 ? 'text-sky-100' : 'text-transparent'"
          >
            {{ day.precipitation_sum > 0 ? `${day.precipitation_sum}mm` : '·' }}
          </p>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ===================== GLASSMORPHISM + LANGIT DINAMIS ===================== */

/* Chip/pil glass: semi-transparan + blur di atas background */
.glass-chip {
  background: rgba(255, 255, 255, 0.14);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.18);
}

/* --- Gradien fallback per kondisi (CSS murni — bukan kelas Tailwind
       dinamis; kelas dari string script tidak dijamin ter-generate JIT).
       Warna sesuai spesifikasi + varian petir yang lebih gelap.
       PERGANTIAN kondisi = crossfade dua layer via Vue Transition
       (0.8s ease) — bukan transition background, karena interpolasi
       antar linear-gradient berbeda tidak didukung browser. --- */
.sky-grad {
  /* Transisi tetap ada untuk kasus gradien yang kebetulan sama strukturnya */
  transition: background 0.8s ease;
}
.grad-cerah {
  background: linear-gradient(180deg, #4fa8ff 0%, #a1c4fd 100%);
}
.grad-mendung {
  /* kabut/mist gelap */
  background: linear-gradient(180deg, #606c88 0%, #3f4c6b 100%);
}
.grad-hujan {
  background: linear-gradient(180deg, #2b3a4a 0%, #4a69bd 100%);
}
.grad-petir {
  background: linear-gradient(180deg, #1e2836 0%, #3f4c6b 100%);
}
/* Malam: biru gelap pekat — fallback bila bg-malam.jpg belum termuat */
.grad-malam {
  background: linear-gradient(180deg, #0a1526 0%, #14273f 55%, #1f3a5c 100%);
}

/* Crossfade gambar & gradien background (0.8s ease) — dipakai dua Transition:
   layer gambar dan layer gradien fallback. */
.sky-fade-enter-active,
.sky-fade-leave-active {
  transition: opacity 0.8s ease;
}
.sky-fade-enter-from,
.sky-fade-leave-to {
  opacity: 0;
}
.sky-fade-leave-active {
  position: absolute;
  inset: 0;
}

/* Fade in/out efek hujan & petir agar tidak muncul-hilang sekonyong */
.fx-fade-enter-active,
.fx-fade-leave-active {
  transition: opacity 0.8s ease;
}
.fx-fade-enter-from,
.fx-fade-leave-to {
  opacity: 0;
}

/* Ikon cuaca: crossfade + sedikit scale — terasa "bermorphosis" */
.icon-fade-enter-active,
.icon-fade-leave-active {
  transition: opacity 0.8s ease, transform 0.8s ease;
}
.icon-fade-enter-from {
  opacity: 0;
  transform: scale(0.7) rotate(-8deg);
}
.icon-fade-leave-to {
  opacity: 0;
  transform: scale(1.25) rotate(8deg);
}
.icon-fade-leave-active {
  position: absolute;
}

/* Scrim: sinkron 0.8s agar transisi scrim tak terasa terpisah dari latar */
.sky-scrim {
  transition: background-color 0.8s ease;
}

/* --- Hujan: tetesan tipis jatuh, sedikit miring --- */
.rain-layer {
  position: absolute;
  inset: 0;
  overflow: hidden;
  transform: rotate(7deg) scale(1.15);
  pointer-events: none;
}
.drop {
  position: absolute;
  top: -12%;
  width: 2px;
  border-radius: 9999px;
  background: linear-gradient(to bottom, rgba(255, 255, 255, 0), rgba(255, 255, 255, 0.55));
  animation-name: rainFall;
  animation-timing-function: linear;
  animation-iteration-count: infinite;
  will-change: transform;
}
@keyframes rainFall {
  from { transform: translateY(-40px); }
  to { transform: translateY(720px); }
}

/* --- Petir: kilatan ganda sesekali --- */
.flash {
  position: absolute;
  inset: 0;
  background: rgba(255, 255, 255, 0.9);
  opacity: 0;
  animation: lightning 8s infinite;
  pointer-events: none;
}
@keyframes lightning {
  0%, 91% { opacity: 0; }
  92% { opacity: 0.32; }
  93% { opacity: 0.04; }
  94% { opacity: 0.28; }
  95%, 100% { opacity: 0; }
}

/* Hormati preferensi reduced-motion: efek jadi statis */
@media (prefers-reduced-motion: reduce) {
  .drop,
  .flash {
    animation: none !important;
  }
  .drop {
    display: none;
  }
}
</style>
