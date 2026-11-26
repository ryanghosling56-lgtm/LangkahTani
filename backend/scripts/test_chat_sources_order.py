"""Uji regresi BROWSER: urutan blok "Sumber Pengetahuan LangkahTani".

Kenapa skrip ini ada
--------------------
Metadata sumber (chip dokumen pengetahuan) ikut event SSE `meta` yang tiba
LEBIH DULU daripada delta teks jawaban. Tanpa penjagaan, blok rekomendasi
sudah tampil di layar saat jawaban masih berupa titik-tiga — terlihat seolah
rekomendasi muncul mendahului jawabannya. Yang diinginkan: jawaban dulu,
blok sumber baru menyusul di bawahnya.

Regresi ini tidak bisa dilihat dari uji endpoint (datanya benar); hanya
terlihat dari posisi + waktu munculnya elemen di DOM browser asli.

Yang diuji (browser asli via Playwright + Chrome):
  1. LOGIN      : user uji login lewat UI (/auth), tahan terhadap hydration
  2. JAWABAN    : teks jawaban (.chat-md) terisi dan streaming berjalan
  3. URUTAN     : blok sumber berada DI BAWAH jawaban (geometri, bukan asumsi)
  4. WAKTU      : blok sumber baru muncul SETELAH jawaban ada (tidak pernah
                  lebih dulu walau metadata sumber datang lebih awal)
  5. FOOTER     : label provider (Groq/Gemini) + tombol salin ikut di bawah
  6. NEGATIF    : sumber terkirim TANPA jawaban (mode mock, permintaan ke-2)
                  -> blok sumber HARUS tetap tidak tampil. Inilah bentuk bug
                  lama; uji ini gagal bila penjagaan "setelah jawaban"
                  dilepas.

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome
terinstal, playwright Python terpasang, user uji via Supabase service key):
    cd backend
    python -X utf8 scripts/test_chat_sources_order.py

Default = MODE MOCK: stream SSE sintetis (meta + sumber lebih dulu, lalu
delta, lalu done) yang ditanam lewat route interception. Jadi uji ini TIDAK
bergantung kuota Gemini/Groq — tetap bisa dijalankan walau provider habis
kuota (kejadian nyata: kuota harian free-tier Gemini 20 request/project).

Uji sungguhan ke provider (butuh kuota tersedia):
    cd backend
    python -X utf8 scripts/test_chat_sources_order.py --live

Env optional: FRONTEND_BASE (http://localhost:3000), HEADLESS=0 untuk
melihat browser. Data uji DIHAPUS (cascade) di akhir.
"""
import argparse
import json
import os
import sys
import time
import uuid

from dotenv import load_dotenv

load_dotenv()

FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
HEADLESS = os.getenv("HEADLESS", "1") != "0"

SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

PASS = "TestChat123!"
EMAIL = f"sourcesorder-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
# Pertanyaan dengan kata kunci yang ada di basis pengetahuan, agar retrieval
# benar-benar mengembalikan sumber (bukan jawaban tanpa rujukan).
QUESTION = (
    "Jelaskan ringkas panduan pemupukan dasar untuk tanaman tomat, dan "
    "bagaimana cara membuat pupuk kompos dari sampah organik rumah tangga."
)

SAMPLE_INTERVAL_MS = 150
MIN_ANSWER_CHARS = 200

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


# ------------------------------------------------------------------
# Hook SSE: bungkus window.fetch, tee body, hitung event + teks delta.
# Dipakai sebagai catatan independen "apa yang diterima browser".
# ------------------------------------------------------------------
SSE_HOOK = r"""
(() => {
  const state = { status: 0, events: [], text: '', done: false, error: null };
  window.__sse = state;
  const origFetch = window.fetch;
  window.fetch = async function (...args) {
    const res = await origFetch.apply(this, args);
    try {
      const url = typeof args[0] === 'string' ? args[0] : ((args[0] && args[0].url) || '');
      if (url.indexOf('/api/v1/ai/chat') === -1) return res;
      state.status = res.status;
      if (!res.body) return res;
      const [mine, theirs] = res.body.tee();
      (async () => {
        const reader = theirs.getReader();
        const dec = new TextDecoder();
        let buf = '';
        for (;;) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += dec.decode(value, { stream: true });
          const parts = buf.split('\n');
          buf = parts.pop() || '';
          for (const line of parts) {
            const t = line.trim();
            if (t.indexOf('data: ') !== 0) continue;
            try {
              const evt = JSON.parse(t.slice(6));
              state.events.push(evt.type);
              if (evt.type === 'delta') state.text += (evt.text || '');
              if (evt.type === 'done') state.done = true;
            } catch (e) { /* baris parsial */ }
          }
        }
      })().catch((e) => { state.error = String(e); });
      return new Response(mine, { status: res.status, statusText: res.statusText, headers: res.headers });
    } catch (e) {
      state.error = String(e);
      return res;
    }
  };
})();
"""

# Snapshot: panjang jawaban, ada/tidaknya blok sumber, geometri, dan waktu.
SAMPLE_JS = r"""
() => {
  const nodes = Array.from(document.querySelectorAll('.chat-md'));
  const lens = nodes.map((n) => (n.textContent || '').length);
  const maxLen = lens.length ? Math.max(...lens) : 0;
  const last = nodes.length ? nodes[nodes.length - 1] : null;
  const lastRect = last ? last.getBoundingClientRect() : null;

  let label = null;
  for (const p of Array.from(document.querySelectorAll('p'))) {
    if ((p.textContent || '').indexOf('Sumber Pengetahuan LangkahTani') !== -1) { label = p; break; }
  }
  const block = label ? label.parentElement : null;
  const rect = block ? block.getBoundingClientRect() : null;
  const chips = block ? block.querySelectorAll('a[href*="/dashboard/knowledge/"]').length : 0;
  const lastBubble = last ? last.parentElement.parentElement : null;
  const bubbleText = lastBubble ? (lastBubble.innerText || '') : '';
  const srcIndex = bubbleText.indexOf('Sumber Pengetahuan');

  const copyBtn = document.querySelector('button[aria-label="Salin jawaban"], button[aria-label="Tersalin"]');
  const footerBar = copyBtn ? copyBtn.parentElement : null;
  let srcBlocks = 0;
  for (const p of Array.from(document.querySelectorAll('p'))) {
    if ((p.textContent || '').indexOf('Sumber Pengetahuan LangkahTani') !== -1) srcBlocks++;
  }

  return {
    maxLen: maxLen,
    chatMdCount: nodes.length,
    sourceBlocks: srcBlocks,
    dots: document.querySelectorAll('[class*="animate-bounce"]').length,
    sources: !!block,
    chips: chips,
    contentBottom: lastRect ? Math.round(lastRect.bottom) : -1,
    blockTop: rect ? Math.round(rect.top) : -1,
    belowAnswer: (rect && lastRect) ? (rect.top >= lastRect.bottom - 1) : false,
    orderOk: srcIndex === -1 ? true : srcIndex > 0,
    footerBelow: (footerBar && rect) ? (footerBar.getBoundingClientRect().top >= rect.top - 1) : false,
    footerText: footerBar ? (footerBar.innerText || '').replace(/\n/g, ' ').trim() : '',
    done: !!(window.__sse && window.__sse.done),
    events: (window.__sse && window.__sse.events) || [],
    netChars: (window.__sse && window.__sse.text) ? window.__sse.text.length : 0,
    errorBanner: !!document.querySelector('.bg-red-50'),
  };
}
"""

MOCK_SOURCES = [
    {"id": "11111111-1111-1111-1111-111111111111", "title": "Pemupukan Tomat agar Buah Lebat", "category": "pemupukan", "plant_id": None},
    {"id": "22222222-2222-2222-2222-222222222222", "title": "Panduan Pemupukan Dasar untuk Pemula", "category": "pemupukan", "plant_id": None},
    {"id": "33333333-3333-3333-3333-333333333333", "title": "Membuat Pupuk Kompos dari Sampah Organik", "category": "pemupukan", "plant_id": None},
]

MOCK_CHUNKS = [
    "## Cara Memupuk Tomat\n\n",
    "1. Siapkan kompos matang ",
    "dan pupuk kandang. ",
    "2. Berikan setiap 10 hari ",
    "agar buah lebat. ",
    "3. Hindari pupuk ",
    "berlebih karena akar bisa terbakar. ",
    "4. Siram setelah memupuk ",
    "supaya unsur hara larut. ",
]


def mock_sse_body() -> str:
    """SSE sintetis meniru urutan backend nyata: meta (berisi sumber) DULU,
    lalu delta, lalu done. Ini yang membuktikan blok sumber tidak mendahului
    jawaban walau metadatanya sudah diterima lebih awal."""
    def evt(d):
        return "data: " + json.dumps(d) + "\n\n"

    out = evt({
        "type": "meta",
        "conversation_id": "mock-conv-1",
        "provider": "groq",
        "reason": "mock",
        "marked_ai_generated": False,
        "sources": MOCK_SOURCES,
    })
    for c in MOCK_CHUNKS:
        out += evt({"type": "delta", "text": c})
    out += evt({"type": "done", "provider": "groq"})
    return out


def mock_sources_only_body() -> str:
    """SKENARIO NEGATIF: metadata sumber terkirim, tapi TIDAK ADA teks
    jawaban sama sekali (mis. provider gagal setelah tahap retrieval) dan
    stream langsung tertutup.

    Perilaku benar: TIDAK ada blok sumber di layar — rujukan tanpa jawaban
    tidak ada artinya dan itulah bentuk bug lama (blok rekomendasi muncul
    mendahului jawaban)."""
    return "data: " + json.dumps({
        "type": "meta",
        "conversation_id": "mock-conv-2",
        "provider": "groq",
        "reason": "mock-empty",
        "marked_ai_generated": False,
        "sources": MOCK_SOURCES,
    }) + "\n\n"


def main(live: bool = False) -> int:
    if not (SUPABASE_URL and ANON_KEY and SERVICE_KEY):
        print("Env Supabase tidak lengkap (SUPABASE_URL / SUPABASE_KEY / SUPABASE_SERVICE_ROLE_KEY).")
        return 1

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright Python belum terpasang. Jalankan: pip install playwright")
        return 1

    from supabase import create_client

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    user_id = None

    try:
        print("\n[0] Setup user uji")
        anon = create_client(SUPABASE_URL, ANON_KEY)
        signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
        assert signup.user and signup.user.id, "signup gagal"
        user_id = signup.user.id
        admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
        check("user uji siap", True, EMAIL[:28])

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=HEADLESS)
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
            ctx.add_init_script(SSE_HOOK)
            page = ctx.new_page()
            if live:
                print("      MODE LIVE: memakai provider AI sungguhan")
            else:
                print("      MODE MOCK: stream SSE sintetis (tanpa kuota provider)")
                # Permintaan ke-1: stream normal; ke-2: metadata sumber tanpa
                # jawaban (skenario negatif yang menangkap bug lama).
                bodies = [mock_sse_body(), mock_sources_only_body()]
                call = {"n": 0}

                def _handler(route):
                    # Playwright mengirim (route, request) bila handler
                    # menerima 2 parameter -> cukup 1 parameter di sini.
                    call["n"] += 1
                    route.fulfill(
                        status=200,
                        headers={"Content-Type": "text/event-stream"},
                        body=bodies[min(call["n"] - 1, len(bodies) - 1)],
                    )

                ctx.route("**/api/v1/ai/chat", _handler)

            # [1] LOGIN lewat UI — hydration Vue me-reset input yang di-fill
            # terlalu cepat, jadi pakai pola cek-ulang.
            print("\n[1] LOGIN lewat UI (/auth)")
            page.goto(f"{FRONT}/auth", wait_until="domcontentloaded")
            page.wait_for_selector("#login-email", timeout=30000)
            submit = page.locator("form:has(#login-email) button[type=submit]").first
            filled = False
            for _ in range(15):
                page.fill("#login-email", EMAIL)
                page.fill("#login-password", PASS)
                page.wait_for_timeout(700)
                if page.input_value("#login-email") == EMAIL and not submit.is_disabled():
                    filled = True
                    break
            check("form login terisi & tombol aktif", filled, f"email={page.input_value('#login-email')[:28]}")
            submit.click()
            try:
                page.wait_for_url(lambda u: "/auth" not in u, timeout=45000)
                check("login berhasil (keluar dari /auth)", True, page.url.split(FRONT)[-1])
            except Exception as e:
                check("login berhasil (keluar dari /auth)", False, str(e)[:120])

            # [2] Kirim pertanyaan
            print("\n[2] Kirim pertanyaan dari UI chat")
            page.goto(f"{FRONT}/dashboard/chat", wait_until="domcontentloaded")
            page.wait_for_selector("textarea", timeout=30000)
            page.fill("textarea", QUESTION)
            page.wait_for_timeout(300)
            page.click('button[aria-label="Kirim"]')

            # [3] Sampling: rekam (panjang jawaban, blok sumber ada?) tiap 150 ms
            print("\n[3] Sampling DOM selama streaming")
            timeline: list[tuple[int, bool]] = []
            snap: dict = {}
            deadline = time.time() + 150
            last_change = time.time()
            prev = -1
            while time.time() < deadline:
                try:
                    snap = page.evaluate(SAMPLE_JS)
                except Exception:
                    break
                timeline.append((snap["maxLen"], snap["sources"]))
                if snap["maxLen"] != prev:
                    prev = snap["maxLen"]
                    last_change = time.time()
                if snap["done"] and time.time() - last_change > 2.0:
                    break
                if snap["errorBanner"] and time.time() - last_change > 3.0:
                    break
                page.wait_for_timeout(SAMPLE_INTERVAL_MS)

            events = snap.get("events", []) or []
            print(f"      event SSE  : meta={events.count('meta')} delta={events.count('delta')} done={events.count('done')}")
            first_src = next((i for i, (_, s) in enumerate(timeline) if s), None)
            if first_src is None:
                print("      timeline   : blok sumber TIDAK pernah muncul")
            else:
                print(
                    f"      timeline   : blok sumber pertama tampil pada sampel #{first_src} "
                    f"(panjang jawaban saat itu = {timeline[first_src][0]} chars)"
                )
            print(
                f"      geometri   : jawaban bottom={snap.get('contentBottom')}px, "
                f"blok sumber top={snap.get('blockTop')}px"
            )

            # [4] Penilaian
            print("\n[4] Penilaian urutan jawaban -> sumber")
            check(f"jawaban tampil (>{MIN_ANSWER_CHARS} chars)", snap.get("maxLen", 0) > MIN_ANSWER_CHARS, f"{snap.get('maxLen')} chars")
            check("metadata sumber terkirim (event meta)", "meta" in events, f"{len(events)} event")
            check("stream selesai (event done)", "done" in events)
            check("tidak ada banner error merah", not snap.get("errorBanner"))
            check("blok sumber tampil", snap.get("sources"))
            check("chip sumber terisi", snap.get("chips", 0) >= 1, f"{snap.get('chips')} chip")
            check("blok sumber DI BAWAH jawaban", snap.get("belowAnswer"), f"top={snap.get('blockTop')}px vs bottom={snap.get('contentBottom')}px")
            check("urutan dalam bubble: jawaban -> sumber", snap.get("orderOk"))
            check("footer provider + tombol salin di bawah blok sumber", snap.get("footerBelow"), str(snap.get("footerText"))[:60])
            early = [i for i, (ln, s) in enumerate(timeline) if s and ln == 0]
            check("blok sumber TIDAK pernah tampil sebelum jawaban ada", not early, f"pelanggaran di sampel {early[:3]}")
            check("titik-tiga berhenti (animate-bounce = 0)", snap.get("dots") == 0, f"{snap.get('dots')} tersisa")

            # ========================================================
            # [5] SKENARIO NEGATIF (khusus mode mock): metadata sumber tiba
            #     tetapi jawaban TIDAK pernah ada -> blok sumber harus tetap
            #     tidak tampil. Ini bentuk bug lama (rekomendasi mendahului
            #     jawaban) dan akan GAGAL bila penjagaan dilepas.
            # ============================================================
            if not live:
                print("\n[5] Skenario negatif: sumber tanpa jawaban")
                md_before = snap.get("chatMdCount", 0)
                src_before = snap.get("sourceBlocks", 0)
                # Nol-kan catatan SSE agar hanya permintaan ke-2 yang terhitung.
                page.evaluate(
                    "() => { window.__sse.events = []; window.__sse.text = ''; "
                    "window.__sse.done = false; window.__sse.error = null; }"
                )
                page.fill("textarea", "Kenapa daun tanaman saya menguning?")
                page.wait_for_timeout(300)
                page.click('button[aria-label="Kirim"]')
                deadline = time.time() + 25
                stalled = page.evaluate(SAMPLE_JS)
                while time.time() < deadline:
                    stalled = page.evaluate(SAMPLE_JS)
                    if stalled.get("dots", 1) == 0 and stalled.get("events"):
                        page.wait_for_timeout(1500)  # beri waktu render
                        stalled = page.evaluate(SAMPLE_JS)
                        break
                    page.wait_for_timeout(SAMPLE_INTERVAL_MS)
                ev2 = stalled.get("events", []) or []
                print(f"      event SSE  : meta={ev2.count('meta')} delta={ev2.count('delta')} done={ev2.count('done')}")
                print(
                    f"      keadaan    : jawaban kosong, bubble .chat-md {md_before} -> "
                    f"{stalled.get('chatMdCount')}, blok sumber {src_before} -> {stalled.get('sourceBlocks')}"
                )
                check("sumber tanpa jawaban: TIDAK ada blok sumber baru", stalled.get("sourceBlocks", 0) <= src_before)
                check("sumber tanpa jawaban: tidak ada bubble jawaban kosong", stalled.get("chatMdCount", 0) <= md_before)
                check("sumber tanpa jawaban: titik-tiga berhenti", stalled.get("dots") == 0, f"{stalled.get('dots')} tersisa")

            if any(not ok for _, ok, _ in results):
                shot = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources_order_fail.png")
                try:
                    page.screenshot(path=shot, full_page=True)
                    print(f"      screenshot kegagalan: {shot}")
                except Exception:
                    pass

            ctx.close()
            browser.close()

    except Exception as e:
        check(f"EXCEPTION: {type(e).__name__}", False, str(e)[:300])
    finally:
        print("\n[Cleanup]")
        try:
            if user_id:
                admin.auth.admin.delete_user(user_id)
                print("  user uji dihapus (cascade conversation)")
        except Exception as e:
            print("  cleanup gagal:", e)

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n===== HASIL: {passed}/{total} PASS =====")
    if passed < total:
        print(f"  VERDICT: URUTAN/BLOK SUMBER BERMASALAH ({'mode live' if live else 'mode mock'})")
        for name, ok, detail in results:
            if not ok:
                print(f"    FAIL: {name} {detail}")
        return 1
    print("  VERDICT: URUTAN JAWABAN -> SUMBER OK")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Uji regresi browser urutan jawaban vs blok sumber")
    ap.add_argument("--live", action="store_true", help="pakai provider AI sungguhan (butuh kuota)")
    sys.exit(main(live=ap.parse_args().live))
