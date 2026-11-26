<script setup lang="ts">
/**
 * LocationMap - Interactive Leaflet/OpenStreetMap location picker
 * Supports: detect location, search location, click/drag to pick
 */
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { Loader2, MapPinned, Search, Crosshair, AlertCircle } from '@lucide/vue'

const props = defineProps<{
  latitude: number | null
  longitude: number | null
  locationName?: string
}>()

const emit = defineEmits<{
  (e: 'latChange', val: number | null): void
  (e: 'lngChange', val: number | null): void
  (e: 'nameChange', val: string): void
}>()

const mapContainer = ref<HTMLElement | null>(null)
const detectingLocation = ref(false)
const searchQuery = ref('')
const searching = ref(false)
const locationError = ref<string | null>(null)
const mapReady = ref(false)

let map: any = null
let marker: any = null
let L: any = null

// Reverse geocode coordinates to a name
async function reverseGeocode(lat: number, lng: number): Promise<string> {
  try {
    const res = await fetch(
      `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}&accept-language=id`,
      // Timeout 6s: koordinat tetap tampil walau Nominatim lambat/down
      { signal: AbortSignal.timeout(6000) }
    )
    const data = await res.json()
    if (data?.address) {
      const addr = data.address
      const parts = [
        addr.village || addr.suburb || addr.hamlet || addr.neighbourhood,
        addr.city || addr.town || addr.county,
        addr.state,
      ].filter(Boolean)
      if (parts.length > 0) return parts.join(', ')
    }
  } catch { /* ignore */ }
  return `${lat.toFixed(4)}, ${lng.toFixed(4)}`
}

// Set marker position and update state
function setMarkerPosition(lat: number, lng: number, skipReverseGeocode = false) {
  if (!map || !marker || !L) return
  marker.setLatLng([lat, lng])
  map.setView([lat, lng], map.getZoom())
  emit('latChange', lat)
  emit('lngChange', lng)
  // Reverse geocode in background (skip if caller will set name manually)
  if (!skipReverseGeocode) {
    reverseGeocode(lat, lng).then(name => {
      emit('nameChange', name)
    })
  }
}

// Detect user's current location via geolocation API
async function detectMyLocation() {
  if (!navigator.geolocation) {
    locationError.value = 'Browser tidak mendukung geolocation'
    return
  }
  detectingLocation.value = true
  locationError.value = null

  navigator.geolocation.getCurrentPosition(
    (position) => {
      const { latitude, longitude } = position.coords
      setMarkerPosition(latitude, longitude)
      detectingLocation.value = false
    },
    (err) => {
      detectingLocation.value = false
      switch (err.code) {
        case err.PERMISSION_DENIED:
          locationError.value = 'Izin lokasi ditolak. Anda bisa memilih lokasi dari peta.'
          break
        case err.POSITION_UNAVAILABLE:
          locationError.value = 'Lokasi tidak tersedia. Coba pilih dari peta.'
          break
        default:
          locationError.value = 'Gagal mendapatkan lokasi.'
      }
    },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 300000 }
  )
}

// Search for a location by name using Nominatim
async function searchLocation() {
  const query = searchQuery.value.trim()
  if (!query) return
  searching.value = true
  locationError.value = null

  try {
    const res = await fetch(
      `https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}&accept-language=id&limit=1`,
      { signal: AbortSignal.timeout(8000) }
    )
    const results = await res.json()
    if (results && results.length > 0) {
      const { lat, lon, display_name } = results[0]
      setMarkerPosition(parseFloat(lat), parseFloat(lon), true)
      // Use the search result name (more accurate than reverse geocode for searched locations)
      if (display_name) {
        emit('nameChange', display_name.split(',').slice(0, 3).join(','))
      }
    } else {
      locationError.value = 'Lokasi tidak ditemukan. Coba kata kunci lain.'
    }
  } catch {
    locationError.value = 'Gagal mencari lokasi.'
  } finally {
    searching.value = false
  }
}

// Initialize Leaflet map
function initMap() {
  if (!mapContainer.value || !window.L) return

  L = window.L
  const defaultLat = props.latitude || -7.7956 // Default: Indonesia
  const defaultLng = props.longitude || 110.3695

  map = L.map(mapContainer.value, {
    center: [defaultLat, defaultLng],
    zoom: props.latitude ? 14 : 10,
    zoomControl: false,
    attributionControl: false,
  })

  // Add tile layer (OpenStreetMap)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
  }).addTo(map)

  // Add zoom control to bottom-right
  L.control.zoom({ position: 'bottomright' }).addTo(map)

  // Add attribution
  L.control.attribution({ position: 'bottomleft', prefix: false })
    .addAttribution('&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>')
    .addTo(map)

  // Custom marker icon
  const markerIcon = L.divIcon({
    className: 'location-map-marker',
    html: `<div style="width:32px;height:32px;display:flex;align-items:center;justify-content:center;">
      <div style="width:24px;height:24px;background:#1E4620;border:3px solid white;border-radius:50%;box-shadow:0 2px 8px rgba(0,0,0,0.3);"></div>
    </div>`,
    iconSize: [32, 32],
    iconAnchor: [16, 32],
  })

  // Create marker
  marker = L.marker([defaultLat, defaultLng], {
    icon: markerIcon,
    draggable: true,
  }).addTo(map)

  // On marker drag
  marker.on('dragend', () => {
    const pos = marker.getLatLng()
    setMarkerPosition(pos.lat, pos.lng)
  })

  // On map click → move marker
  map.on('click', (e: any) => {
    setMarkerPosition(e.latlng.lat, e.latlng.lng)
  })

  mapReady.value = true

  // If initial coordinates provided, center map there
  if (props.latitude && props.longitude) {
    setMarkerPosition(props.latitude, props.longitude)
  }
}

// [T22 §4] CSS Leaflet dimuat LAZY bersama JS-nya. Sebelumnya stylesheet
// ini dipasang global di nuxt.config -> render-blocking eksternal (unpkg)
// di SETIAP halaman, padahal hanya komponen peta yang membutuhkan.
function loadLeafletCss(): Promise<void> {
  if (document.querySelector('link[data-leaflet-css]')) return Promise.resolve()
  return new Promise<void>((resolve) => {
    const link = document.createElement('link')
    link.rel = 'stylesheet'
    link.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css'
    link.integrity = 'sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY='
    link.crossOrigin = ''
    link.setAttribute('data-leaflet-css', '1')
    // CSS gagal muat TIDAK menggagalkan peta — cukup resolve
    link.onload = () => resolve()
    link.onerror = () => resolve()
    document.head.appendChild(link)
  })
}

// Load Leaflet JS from CDN and initialize
async function loadLeafletAndInit() {
  await loadLeafletCss()

  if (window.L) {
    initMap()
    return
  }

  const script = document.createElement('script')
  script.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'
  script.integrity = 'sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo='
  script.crossOrigin = ''

  await new Promise<void>((resolve, reject) => {
    script.onload = () => resolve()
    script.onerror = () => reject(new Error('Gagal memuat peta'))
    document.head.appendChild(script)
  })

  initMap()
}

onMounted(async () => {
  try {
    await loadLeafletAndInit()
  } catch (e: any) {
    locationError.value = e?.message || 'Gagal memuat peta'
  }
})

onUnmounted(() => {
  if (map) {
    // Lepas listener drag SEBELUM map.remove() — kalau drag sedang berjalan
    // saat komponen dibongkar (user klik Lanjut di tengah geser peta),
    // handler internal Leaflet masih memegang referensi DOM yang sudah
    // dihapus dan melempar "Cannot read properties of undefined (reading
    // 'classList')" di DomUtil/Map.Drag.
    map.off('dragend')
    marker?.off('dragend')
    marker?.off('drag')
    map.off('click')
    map.remove()
    map = null
    marker = null
  }
})

// Watch for external coordinate changes (e.g. from detect button in parent)
watch(
  () => [props.latitude, props.longitude],
  ([lat, lng]) => {
    if (lat && lng && marker && map) {
      marker.setLatLng([lat, lng])
      map.setView([lat, lng], Math.max(map.getZoom(), 14))
    }
  }
)
</script>

<template>
  <div class="space-y-3">

  
    <!-- Search -->
    <div class="flex gap-2">
      <div class="flex-1 relative">
        <Search :size="14" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          v-model="searchQuery"
          type="text"
          class="w-full pl-9 pr-3 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-xs text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 focus:bg-white transition-all"
          placeholder="Cari kota atau alamat..."
          @keyup.enter="searchLocation"
        />
      </div>
      <button
        type="button"
        :disabled="searching || !searchQuery.trim()"
        class="flex items-center gap-1.5 px-3 py-2.5 bg-forest-600 text-white text-xs font-semibold rounded-xl hover:bg-forest-500 transition-colors disabled:opacity-50"
      @click="searchLocation"
      >
        <Loader2 v-if="searching" :size="12" class="animate-spin" />
        <Search v-else :size="12" />
        Cari
      </button>
    </div>

     <!-- Error -->
    <p v-if="locationError" class="text-[10px] text-amber-600 flex items-center gap-1">
      <AlertCircle :size="10" class="shrink-0" />
      {{ locationError }}
    </p>

    <!-- Map Container -->
    <!-- isolate: buat stacking context sendiri supaya z-index internal Leaflet
         (pane marker 600, control 800+) tidak "keluar" dan menimpa header
         halaman saat halaman di-scroll. -->
    <div class="relative isolate z-0 w-full rounded-xl overflow-hidden border border-gray-200" style="height: 280px;">
      <div ref="mapContainer" class="w-full h-full" />

      <!-- Loading overlay -->
      <div v-if="!mapReady" class="absolute inset-0 bg-gray-100 flex items-center justify-center">
        <div class="text-center">
          <Loader2 :size="24" class="text-forest-500 animate-spin mx-auto mb-2" />
          <p class="text-xs text-gray-500">Memuat peta...</p>
        </div>
      </div>
    </div>

    <!-- Location Info -->
    <div v-if="latitude && longitude" class="flex items-start gap-2 p-3 bg-forest-50 rounded-xl">
      <MapPinned :size="14" class="text-forest-600 mt-0.5 shrink-0" />
      <div class="min-w-0">
        <p class="text-xs font-medium text-gray-800 break-words">{{ locationName || 'Lokasi dipilih' }}</p>
        <p class="text-[10px] text-gray-500 mt-0.5">
          Latitude: {{ latitude.toFixed(5) }} · Longitude: {{ longitude.toFixed(5) }}
        </p>
      </div>
    </div>

    <!-- Action Buttons -->
    <div class="flex gap-2">
      <button
        type="button"
        :disabled="detectingLocation"
        class="flex-1 flex items-center justify-center gap-1.5 px-3 py-2.5 bg-forest-600 text-white text-xs font-semibold rounded-xl hover:bg-forest-500 transition-colors disabled:opacity-50"
        @click="detectMyLocation"
      >
        <Loader2 v-if="detectingLocation" :size="12" class="animate-spin" />
        <Crosshair v-else :size="12" />
        {{ detectingLocation ? 'Mencari...' : 'Deteksi Lokasi Saya' }}
      </button>
    </div>

    <!-- Hint -->
    <p class="text-[10px] text-gray-400">Klik pada peta atau seret penanda untuk memilih lokasi secara manual.</p>
  </div>
</template>

<style>
/* Leaflet map marker override */
.location-map-marker {
  background: transparent !important;
  border: none !important;
}
.leaflet-container {
  font-family: inherit;
  border-radius: 0.75rem;
  /* Pastikan pane Leaflet anchor ke container ini, bukan ancestor lain */
  position: relative;
}
</style>
