<script setup lang="ts">
/**
 * ChatMessage - Satu bubble pesan di Chat AI.
 * - user   : bubble hijau kanan, thumbnail foto jika ada
 * - assistant: markdown via renderContent existing + sumber pengetahuan +
 *              badge provider (Gemini/Groq) — tanpa mengubah komponen lain
 */
import { Bot, User, BookOpen, FileText, Sparkles, Sprout, Copy, Check, Info } from '@lucide/vue'
import { renderContent } from '~/utils/renderContent'
import type { ChatMessage as Msg } from '~/composables/useChatAI'

const props = defineProps<{ message: Msg }>()

const copied = ref(false)
async function copyContent() {
  try {
    await navigator.clipboard.writeText(props.message.content || '')
    copied.value = true
    setTimeout(() => (copied.value = false), 1500)
  } catch {
    /* clipboard tidak tersedia (mis. tanpa HTTPS) — abaikan */
  }
}

const isUser = computed(() => props.message.role === 'user')
// Pesan assistant hasil analisis foto (live saat kirim + saat riwayat dibuka)
const isAnalysis = computed(
  () => !isUser.value && props.message.message_type === 'image_analysis',
)
const rendered = computed(() =>
  isUser.value ? '' : renderContent(props.message.content || ''),
)
const sources = computed(() => props.message.metadata?.sources ?? [])

const providerLabel = computed(() => {
  const p = props.message.provider || ''
  if (p === 'gemini') return 'Gemini'
  if (p === 'groq') return 'Groq'
  return ''
})
</script>

<template>
  <div class="flex gap-2.5" :class="isUser ? 'flex-row-reverse' : 'flex-row'">
    <!-- Avatar -->
    <div
      class="w-8 h-8 rounded-full flex items-center justify-center shrink-0 mt-0.5"
      :class="isUser ? 'bg-slate-200 text-slate-600' : 'bg-forest-600 text-white'"
    >
      <User v-if="isUser" class="w-4 h-4" />
      <Bot v-else class="w-4 h-4" />
    </div>

    <div class="max-w-[85%] md:max-w-[75%] min-w-0" :class="isUser ? 'items-end' : ''">
      <!-- Thumbnail foto user -->
      <div v-if="message.image_url" class="mb-1.5 flex" :class="isUser ? 'justify-end' : ''">
        <img
          :src="message.image_url"
          alt="Foto tanaman"
          class="max-w-[220px] max-h-[180px] rounded-xl border border-slate-200 object-cover cursor-zoom-in"
          loading="lazy"
          @click="$emit('open-image', message.image_url)"
        />
      </div>

      <!-- Bubble -->
      <div
        class="px-4 py-2.5 rounded-2xl text-sm leading-relaxed"
        :class="
          isUser
            ? 'bg-forest-600 text-white rounded-tr-sm'
            : 'bg-white border border-slate-200 rounded-tl-sm'
        "
      >
        <!-- user: teks polos -->
        <p v-if="isUser" class="whitespace-pre-wrap break-words">{{ message.content }}</p>

        <!-- assistant: markdown + cursor streaming -->
        <template v-else>
          <!-- Header khusus hasil analisis foto -->
          <div v-if="isAnalysis && (message.content || message.streaming)" class="flex items-center gap-1.5 pb-1.5 mb-1 border-b border-slate-100">
            <Sprout class="w-4 h-4 text-forest-600 shrink-0" />
            <span class="text-xs font-bold text-forest-700">Hasil Analisis Tanaman</span>
          </div>

          <div v-if="message.content" class="chat-md space-y-1.5 [&_h2]:text-base [&_h2]:font-bold [&_h2]:text-gray-900 [&_h3]:text-sm [&_h3]:font-semibold [&_h3]:text-gray-900 [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_p]:text-slate-700 [&_strong]:text-gray-900" v-html="rendered" />

          <!-- Indikator menunggu: analisis foto vs chat biasa -->
          <div v-else-if="message.streaming" class="flex items-center gap-2 py-1">
            <template v-if="isAnalysis">
              <span class="w-2 h-2 rounded-full bg-forest-400 animate-bounce [animation-delay:0ms]" />
              <span class="w-2 h-2 rounded-full bg-forest-400 animate-bounce [animation-delay:150ms]" />
              <span class="w-2 h-2 rounded-full bg-forest-400 animate-bounce [animation-delay:300ms]" />
              <span class="text-xs text-slate-500">Menganalisis tanaman…</span>
            </template>
            <template v-else>
              <span class="w-2 h-2 rounded-full bg-forest-400 animate-bounce [animation-delay:0ms]" />
              <span class="w-2 h-2 rounded-full bg-forest-400 animate-bounce [animation-delay:150ms]" />
              <span class="w-2 h-2 rounded-full bg-forest-400 animate-bounce [animation-delay:300ms]" />
            </template>
          </div>

          <!-- Sumber pengetahuan — SELALU di bawah jawaban, dan baru tampil
               SETELAH jawaban muncul. Metadata sumber ikut event SSE "meta"
               yang datang lebih dulu dari delta teks, jadi tanpa syarat ini
               blok rekomendasi terlihat mendahului pesan jawabannya. -->
          <div
            v-if="sources.length && message.content && !message.streaming"
            class="mt-2.5 pt-2.5 border-t border-slate-100"
          >
            <p class="text-[11px] font-semibold text-slate-500 mb-1.5 flex items-center gap-1">
              <BookOpen class="w-3 h-3" /> Sumber Pengetahuan LangkahTani
            </p>
            <div class="flex flex-wrap gap-1.5">
              <NuxtLink
                v-for="s in sources"
                :key="s.id"
                :to="`/dashboard/knowledge/${s.id}`"
                class="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-mint-light text-forest-700 text-[11px] font-medium hover:bg-forest-50 transition-colors"
              >
                <FileText class="w-3 h-3 shrink-0" />
                <span class="truncate max-w-[180px]">{{ s.title }}</span>
              </NuxtLink>
            </div>
          </div>

          <!-- Footer: provider + penanda AI-generated + copy -->
          <div v-if="!message.streaming && (providerLabel || message.metadata?.marked_ai_generated || message.content)" class="mt-1.5 flex items-center gap-2 text-[10px] text-slate-400">
            <span v-if="providerLabel" class="inline-flex items-center gap-0.5">
              <Sparkles class="w-3 h-3" /> {{ providerLabel }}
            </span>
            <span v-if="message.metadata?.marked_ai_generated">hasil generasi AI</span>
            <!-- Jawaban parsial: user menekan Stop / koneksi terputus -->
            <span
              v-if="message.metadata?.partial"
              class="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-full bg-amber-50 text-amber-700 font-medium"
              title="Jawaban dihentikan sebelum selesai — tekan chat lanjutan bila perlu"
            >
              <Info class="w-3 h-3" /> tidak lengkap
            </span>
            <button
              v-if="message.content"
              type="button"
              class="ml-auto inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md hover:bg-slate-100 hover:text-slate-600 transition-colors"
              :aria-label="copied ? 'Tersalin' : 'Salin jawaban'"
              @click="copyContent"
            >
              <Check v-if="copied" class="w-3 h-3 text-forest-600" />
              <Copy v-else class="w-3 h-3" />
              <span v-if="copied" class="text-forest-600">Tersalin</span>
            </button>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>
