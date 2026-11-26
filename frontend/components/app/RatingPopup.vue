<script setup lang="ts">
/**
 * LangkahTani - Rating Popup Kontekstual (Tahap 31)
 * ==================================================
 * Modal minimalis & responsif untuk mengajak user menilai aplikasi:
 *   - Judul + deskripsi singkat, rating bintang interaktif 1-5,
 *     kolom komentar opsional, tombol "Kirim Penilaian",
 *     opsi "Nanti saja" dan tombol tutup.
 *   - Tampil HANYA setelah aksi berhasil (lihat useRatingFeedback);
 *     state/cooldown/anti-duplikat ditangani backend.
 *   - Aksesibilitas: role="dialog", aria-modal, label via id,
 *     ESC menutup, fokus ke dialog saat terbuka, label aria per bintang.
 */
import { Star, X, CheckCircle, Loader2 } from '@lucide/vue'

const {
  popupOpen,
  manualMode,
  alreadySubmitted,
  lastRating,
  submitting,
  submitError,
  closePopup,
  deferPopup,
  submitFeedback,
  onPopupMounted,
} = useRatingFeedback()

const rating = ref(0)
const hoverRating = ref(0)
const comment = ref('')
const dialogEl = ref<HTMLElement | null>(null)

const RATING_LABELS = ['', 'Sangat kurang', 'Kurang', 'Cukup', 'Baik', 'Sangat baik']
const activeRating = computed(() => hoverRating.value || rating.value)
const stars = computed(() => [1, 2, 3, 4, 5])

// Komponen terpasang -> buka popup yang ditunda (mis. saat onboarding)
onMounted(() => {
  onPopupMounted()
  window.addEventListener('keydown', onKeydown)
})
onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
})

// Fokus ke dialog saat terbuka (a11y) + reset form
watch(popupOpen, async (open) => {
  if (open) {
    rating.value = 0
    hoverRating.value = 0
    comment.value = ''
    await nextTick()
    dialogEl.value?.focus()
  }
})

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && popupOpen.value) {
    e.stopPropagation()
    closePopup()
  }
}

async function handleSubmit() {
  if (!rating.value || submitting.value) return
  const ok = await submitFeedback(rating.value, comment.value)
  if (ok) comment.value = ''
}
</script>

<template>
  <Transition
    enter-active-class="transition-opacity duration-200 ease-out"
    enter-from-class="opacity-0"
    leave-active-class="transition-opacity duration-150 ease-in"
    leave-to-class="opacity-0"
  >
    <div
      v-if="popupOpen"
      class="fixed inset-0 z-[70] bg-black/40 backdrop-blur-sm flex items-end sm:items-center justify-center p-4"
      @click.self="closePopup"
    >
      <div
        ref="dialogEl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="rating-popup-title"
        aria-describedby="rating-popup-desc"
        tabindex="-1"
        class="relative w-full max-w-md bg-white rounded-3xl shadow-eco-xl p-6 transition-transform duration-200 outline-none"
      >
        <!-- Tombol tutup -->
        <button
          type="button"
          aria-label="Tutup"
          class="absolute top-4 right-4 w-8 h-8 flex items-center justify-center rounded-full text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
          @click="closePopup"
        >
          <X :size="18" />
        </button>

        <!-- ===== Sudah pernah memberi rating (akses manual) ===== -->
        <template v-if="alreadySubmitted">
          <div class="text-center pt-2">
            <div class="w-14 h-14 bg-forest-50 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <CheckCircle :size="28" class="text-forest-600" />
            </div>
            <h2 id="rating-popup-title" class="text-lg font-bold text-gray-900 mb-2">
              Terima Kasih!
            </h2>
            <p id="rating-popup-desc" class="text-sm text-slate mb-4">
              Penilaian Anda sudah tersimpan. Masukanmu membantu LangkahTani menjadi lebih baik.
            </p>
            <div v-if="lastRating" class="flex justify-center gap-1 mb-5" aria-label="Penilaian Anda">
              <Star
                v-for="s in stars"
                :key="s"
                :size="20"
                class="text-mustard-400"
                :class="s <= (lastRating || 0) ? 'fill-mustard-400' : 'fill-gray-200 text-gray-200'"
              />
            </div>
            <button
              type="button"
              class="w-full px-4 py-3 bg-gray-100 hover:bg-gray-200 text-gray-700 text-sm font-semibold rounded-xl transition-colors"
              @click="closePopup"
            >
              Tutup
            </button>
          </div>
        </template>

        <!-- ===== Form penilaian ===== -->
        <template v-else>
          <div class="text-center mb-5 pt-2">
            <div class="w-14 h-14 bg-forest-50 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <Star :size="26" class="text-mustard-400 fill-mustard-400" />
            </div>
            <h2 id="rating-popup-title" class="text-lg font-bold text-gray-900 mb-1.5">
              Apakah Anda menyukai LangkahTani?
            </h2>
            <p id="rating-popup-desc" class="text-sm text-slate">
              Berikan penilaian dan masukanmu — bantu kami tumbuh bersama kebunmu.
            </p>
          </div>

          <!-- Rating bintang interaktif -->
          <div class="flex justify-center gap-2 mb-1" role="radiogroup" aria-label="Rating 1 sampai 5 bintang">
            <button
              v-for="s in stars"
              :key="s"
              type="button"
              role="radio"
              :aria-checked="rating === s"
              :aria-label="`${s} bintang — ${RATING_LABELS[s]}`"
              class="p-1.5 rounded-lg transition-transform focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-500"
              :class="s <= activeRating ? 'scale-110' : 'scale-100'"
              @click="rating = s"
              @mouseenter="hoverRating = s"
              @mouseleave="hoverRating = 0"
            >
              <Star
                :size="30"
                :class="s <= activeRating ? 'text-mustard-400 fill-mustard-400' : 'text-gray-300 fill-gray-100'"
              />
            </button>
          </div>
          <p class="text-center text-xs font-semibold text-slate h-4 mb-3" aria-live="polite">
            {{ activeRating ? RATING_LABELS[activeRating] : '' }}
          </p>

          <!-- Komentar opsional -->
          <label for="rating-comment" class="sr-only">Komentar (opsional)</label>
          <textarea
            id="rating-comment"
            v-model="comment"
            rows="3"
            maxlength="1000"
            placeholder="Komentar (opsional)"
            class="w-full px-4 py-3 bg-surface-secondary border border-gray-200 rounded-xl text-sm text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500/40 focus:border-forest-500 resize-none transition-colors"
          />

          <p
            v-if="submitError"
            role="alert"
            class="mt-3 text-xs font-medium text-red-500"
          >
            {{ submitError }}
          </p>

          <!-- Aksi -->
          <div class="flex flex-col sm:flex-row gap-2.5 mt-4">
            <button
              type="button"
              class="flex-1 inline-flex items-center justify-center gap-2 px-4 py-3 bg-forest-600 hover:bg-forest-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold rounded-xl transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-500"
              :disabled="!rating || submitting"
              @click="handleSubmit"
            >
              <Loader2 v-if="submitting" :size="16" class="animate-spin" />
              Kirim Penilaian
            </button>
            <button
              type="button"
              class="flex-1 px-4 py-3 bg-gray-100 hover:bg-gray-200 text-gray-700 text-sm font-semibold rounded-xl transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-gray-300"
              :disabled="submitting"
              @click="deferPopup"
            >
              Nanti saja
            </button>
          </div>

          <p
            v-if="manualMode"
            class="text-center text-[11px] text-gray-400 mt-3"
          >
            Penilaian hanya dikirim satu kali per akun.
          </p>
        </template>
      </div>
    </div>
  </Transition>
</template>
