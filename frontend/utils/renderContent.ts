/**
 * LangkahTani - Article Content Renderer (shared)
 * ============================================================
 * Markdown-lite → HTML terstruktur, dipakai oleh:
 *   - Pembaca artikel (dashboard & publik)
 *   - Pratinjau live di editor admin
 * sehingga hasil pratinjau 100% sama dengan tampilan pembaca.
 *
 * Format yang dikenali:
 *   ## Judul Bagian        → <h2> besar + garis bawah
 *   ### Sub-judul          → <h3>
 *   **teks**               → tebal
 *   - item                 → bullet list
 *   1. item                → numbered list — nomor tulisan admin
 *                             DIHORMATI (list terputus tetap lanjut)
 *
 *   SUB-LIST BERTINGKAT (seperti multilevel list di Word):
 *   indentasi 2 spasi + marker apa pun → sub-list di dalam item induk.
 *   Marker yang ditulis bebas, TAMPILAN otomatis mengikuti level:
 *       level 0 : 1. 2. 3.     / •
 *       level 1 : a. b. c.     / ◦
 *       level 2 : i. ii. iii.  / ▪
 *   Contoh:
 *       1. Metode Dasar
 *         a. Campur          (atau: - Campur / 1. Campur)
 *           i. Larutkan      (atau: - Larutkan / 1. Larutkan)
 *       2. Metode Susulan
 *
 *   Baris kosong           → pemisah paragraf
 *
 * Implementasi: list BENAR-BENAR BERSARANG (sub-list berada di dalam
 * <li> induk) sehingga hierarki tampil sempurna; nomor dirender
 * browser sekali (tidak dobel).
 */
export function renderContent(content: string): string {
  // [T25 §2/§9] ESCAPE HTML sebelum rendering — konten (artikel admin /
  // jawaban AI / riwayat chat) diperlakukan sebagai TEKS, bukan HTML mentah.
  // Sebelumnya teks langsung disuntik ke v-html sehingga payload seperti
  // <img onerror=...> ikut tereksekusi (stored XSS bila konten pernah
  // berisi tag). Format markdown-lite TIDAK mengenali tag HTML, jadi tidak
  // ada fitur yang hilang — tag buatan sendiri (<strong>, <h2>, dst.) tetap
  // utuh karena escape dilakukan SEBELUM pola **bold** diproses.
  const escapeHtml = (s: string) =>
    s
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;')

  const inline = (s: string) =>
    escapeHtml(s).replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold text-gray-900">$1</strong>')

  // Marker penomoran per level kedalaman (seperti multilevel list Word)
  const OL_TYPES = ['decimal', 'lower-alpha', 'lower-roman'] // 1. → a. → i.
  const UL_TYPES = ['disc', 'circle', 'square'] // • → ◦ → ▪
  const MAX_LEVEL = 3

  // Nilai angka romawi kecil (cukup untuk list realistis)
  const ROMAN: Record<string, number> = {
    i: 1, ii: 2, iii: 3, iv: 4, v: 5, vi: 6, vii: 7, viii: 8, ix: 9, x: 10,
    xi: 11, xii: 12, xiii: 13, xiv: 14, xv: 15,
  }

  /**
   * Kenali baris list & nomornya.
   * - `1. ` digit → selalu list bernomor
   * - `- `       → bullet
   * - `a. ` huruf kecil & `i. / ii. / ...` romawi → hanya saat TERINDENTASI
   *   (level ≥ 1) agar konten lama yang kebetulan diawali huruf tidak berubah.
   * 'i.' ambigu (huruf ke-9 vs romawi 1): level ≥ 2 → romawi, level 1 → huruf.
   */
  function parseList(line: string, level: number): { type: 'ul' | 'ol'; text: string; num?: number } | null {
    const ul = line.match(/^- (.+)$/)
    if (ul) return { type: 'ul', text: ul[1] }

    const dig = line.match(/^(\d+)\. (.+)$/)
    if (dig) return { type: 'ol', text: dig[2], num: parseInt(dig[1]!, 10) }

    if (level >= 1) {
      const rom = line.match(/^([ivxlcdm]{1,5})\. (.+)$/)
      if (rom && ROMAN[rom[1]!] !== undefined && (level >= 2 || rom[1]!.length > 1)) {
        return { type: 'ol', text: rom[2]!, num: ROMAN[rom[1]!] }
      }
      const al = line.match(/^([a-z])\. (.+)$/)
      if (al) return { type: 'ol', text: al[2]!, num: al[1]!.charCodeAt(0) - 96 }
    }
    return null
  }

  const lines = (content || '').split('\n')
  const out: string[] = []

  // Stack list yang sedang terbuka. liOpen = <li> terakhir belum ditutup
  // (sub-list yang lebih dalam dibuka DI DALAM li tersebut).
  type Frame = { type: 'ul' | 'ol'; level: number; liOpen: boolean }
  const stack: Frame[] = []
  // Counter penomoran per level — untuk menghormati nomor tulisan admin
  const olCounters: number[] = [1, 1, 1]

  const closeOpenLi = () => {
    const top = stack[stack.length - 1]
    if (top?.liOpen) {
      out.push('</li>')
      top.liOpen = false
    }
  }

  /** Tutup semua list hingga kedalaman `depth` (dari paling dalam) */
  const closeTo = (depth: number) => {
    while (stack.length > depth) {
      closeOpenLi()
      const f = stack.pop()!
      out.push(f.type === 'ul' ? '</ul>' : '</ol>')
      if (f.type === 'ol') olCounters[f.level] = 1
    }
  }

  for (const raw of lines) {
    // Indentasi = penanda level sub-list (2 spasi per level)
    const indent = raw.match(/^ */)?.[0].length ?? 0
    const line = raw.trim()
    if (!line) continue // baris kosong tidak memutus list

    const h2 = line.match(/^## (.+)$/)
    const h3 = line.match(/^### (.+)$/)
    const level = Math.min(MAX_LEVEL - 1, Math.floor(indent / 2))

    if (h2 || h3) {
      closeTo(0)
      if (h2) {
        out.push(`<h2 class="text-xl font-display font-bold text-gray-900 mt-8 mb-3 pb-2 border-b border-gray-100">${inline(h2[1])}</h2>`)
      } else {
        out.push(`<h3 class="text-lg font-bold text-gray-900 mt-6 mb-2">${inline(h3![1])}</h3>`)
      }
      continue
    }

    const item = parseList(line, level)

    if (item) {
      const top = stack[stack.length - 1]

      if (top && top.type === item.type && top.level === level) {
        // Item berikutnya di list yang sama
        closeOpenLi()
      } else if (stack.some((f) => f.type === item.type && f.level === level)) {
        // Kembali ke list luar yang masih terbuka — tutup level lebih dalam
        closeTo(level + 1)
        closeOpenLi()
      } else {
        // List baru — bila lebih dalam, TERBUKA DI DALAM <li> induk
        closeTo(level)
        const marker = item.type === 'ol' ? OL_TYPES[level] : UL_TYPES[level]
        out.push(`<${item.type} class="space-y-1.5 mb-3 ml-5" style="list-style-type:${marker}">`)
        stack.push({ type: item.type, level, liOpen: false })
      }

      if (item.type === 'ul') {
        out.push(`<li class="text-[15px] text-gray-700 leading-relaxed">${inline(item.text)}`)
        stack[stack.length - 1].liOpen = true
      } else {
        const n = item.num ?? olCounters[level]
        // Hormati nomor tulisan admin bila ≠ nomor otomatis (list lanjutan)
        const expected = olCounters[level]
        const valueAttr = n === expected ? '' : ` value="${n}"`
        out.push(`<li${valueAttr} class="text-[15px] text-gray-700 leading-relaxed pl-1">${inline(item.text)}`)
        stack[stack.length - 1].liOpen = true
        olCounters[level] = n + 1
      }
      continue
    }

    // Paragraf biasa
    closeTo(0)
    out.push(`<p class="text-[15px] text-gray-700 leading-relaxed mb-3">${inline(line)}</p>`)
  }
  closeTo(0)
  return out.join('')
}
