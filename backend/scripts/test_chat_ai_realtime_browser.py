"""Uji regresi BROWSER: jawaban realtime Chat AI harus benar-benar muncul di DOM.

Kenapa skrip ini ada
--------------------
Pernah terjadi regresi: byte SSE SUDAH sampai ke browser (terlihat di hook
fetch) tetapi bubble jawaban tidak pernah tumbuh — titik-tiga berputar
selamanya. Akar masalahnya bukan di endpoint, melainkan di frontend
(mutasi objek reaktif yang salah + blok `catch (e)` yang hilang sehingga
`streaming = false` tidak pernah jalan).

Bug jenis ini TIDAK bisa ditangkap uji endpoint (`test_chat_ai_e2e.py`
lulus walau DOM diam), karena datanya benar — yang salah adalah reaktifitas
Vue. Satu-satunya cara mendeteksinya adalah mengamati DOM di browser asli.
Skrip ini melakukan itu.

Yang diuji (browser asli via Playwright + Chrome):
  1. LOGIN     : user uji login lewat UI (/auth), tahan terhadap hydration
  2. TERIMA    : hook window.fetch -> SSE /api/v1/ai/chat (meta/delta/done)
  3. REALTIME  : teks .chat-md bertambah BERTAHAP selama streaming
  4. SELESAI   : setelah event `done`, titik-tiga (animate-bounce) hilang
  5. BERSIH    : tidak ada pageerror / ReferenceError di console

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome
terinstal, playwright Python terpasang):
    cd backend
    python -X utf8 scripts/test_chat_ai_realtime_browser.py

Uji ambang lulus tanpa server (pakai data sintetis):
    cd backend
    python -X utf8 scripts/test_chat_ai_realtime_browser.py --selftest

Uji NEGATIF end-to-end (blokir API chat -> skrip HARUS exit 1):
    cd backend
    python -X utf8 scripts/test_chat_ai_realtime_browser.py --offline

Env optional: API_BASE (http://localhost:8000), FRONTEND_BASE
(http://localhost:3000), HEADLESS=0 untuk melihat browser.
Data uji DIHAPUS (cascade) di akhir.
"""
import argparse
import os
import sys
import time
import uuid

from dotenv import load_dotenv

load_dotenv()

BASE = os.getenv("API_BASE", "http://localhost:8000")
FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
HEADLESS = os.getenv("HEADLESS", "1") != "0"

SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

PASS = "TestChat123!"
EMAIL = f"realtime-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
# Sengaja meminta jawaban agak panjang: makin banyak delta, makin banyak
# tahap pertumbuhan DOM yang bisa disampel (menghindari flaky).
QUESTION = (
    "Jelaskan ringkas: 3 tanda tanaman cabai kekurangan air, kenapa bisa "
    "terjadi, dan cara mengatasinya."
)

# Ambang lulus — sengaja konservatif supaya tidak flaky, tapi tetap
# menangkap regresi "DOM diam" (panjang unik hanya 1: nol, atau 2: muncul
# sekaligus). Sampling 150 ms dipakai agar tahap pertumbuhan tertangkap.
SAMPLE_INTERVAL_MS = 150
MIN_UNIQUE_LENGTHS = 4
MIN_NETWORK_CHARS = 200
MIN_FINAL_DOM_CHARS = 200

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def realtime_verdict(
    lens: list[int], net_chars: int, dots_after_done: int, dom_final: int
) -> list[tuple[str, bool, str]]:
    """Ambang lulus regresi realtime. Dipakai jalur browser DAN --selftest."""
    unik = len(set(lens))
    return [
        (
            f"SSE membawa teks (>{MIN_NETWORK_CHARS} chars)",
            net_chars > MIN_NETWORK_CHARS,
            f"{net_chars} chars",
        ),
        (
            f"DOM tumbuh bertahap (>={MIN_UNIQUE_LENGTHS} panjang unik)",
            unik >= MIN_UNIQUE_LENGTHS,
            f"{unik} unik / {len(lens)} sampel",
        ),
        (
            f"bubble akhir terisi (>{MIN_FINAL_DOM_CHARS} chars)",
            dom_final > MIN_FINAL_DOM_CHARS,
            f"{dom_final} chars",
        ),
        (
            "titik-tiga berhenti (animate-bounce = 0)",
            dots_after_done == 0,
            f"{dots_after_done} tersisa",
        ),
    ]


# ------------------------------------------------------------------
# Hook SSE: bungkus window.fetch, tee body, parse `data: {...}` hanya
# untuk stream chat. Ini pemisah paling andal antara "data tidak sampai"
# (masalah jaringan/backend) dan "data sampai tapi DOM tidak update"
# (masalah reaktifitas frontend = regresi yang kita jaga).
# ------------------------------------------------------------------
SSE_HOOK = r"""
(() => {
  const state = { url: '', status: 0, events: [], text: '', done: false, error: null };
  window.__sse = state;
  const origFetch = window.fetch;
  window.fetch = async function (...args) {
    const res = await origFetch.apply(this, args);
    try {
      const url = typeof args[0] === 'string' ? args[0] : ((args[0] && args[0].url) || '');
      if (url.indexOf('/api/v1/ai/chat') === -1) return res;
      state.url = url;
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
            } catch (e) { /* baris parsial / heartbeat */ }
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

SAMPLE_JS = """
() => {
  const nodes = Array.from(document.querySelectorAll('.chat-md'));
  const lens = nodes.map((n) => (n.textContent || '').length);
  return {
    maxLen: lens.length ? Math.max(...lens) : 0,
    dots: document.querySelectorAll('[class*="animate-bounce"]').length,
    body: (document.body.innerText || ''),
    done: !!(window.__sse && window.__sse.done),
    events: (window.__sse && window.__sse.events) || [],
    netChars: (window.__sse && window.__sse.text) ? window.__sse.text.length : 0,
    err: (window.__sse && window.__sse.error) || null,
    errorBanner: !!document.querySelector('.bg-red-50'),
  };
}
"""


def selftest() -> int:
    """Buktikan ambang lulus benar-benar menangkap bug lama (DOM diam)."""
    print("Self-test ambang lulus (data sintetis, tanpa server)\n")

    # Bug lama: SSE menerima 1814 karakter, DOM tetap 0, titik-tiga tersisa 3.
    frozen = realtime_verdict([0] * 25, 1814, 3, 0)
    check("BUKTI: bug lama (SSE ada, DOM diam) DITOLAK", not all(ok for _, ok, _ in frozen))
    check("  -> penyebab terdeteksi: DOM tidak tumbuh", not frozen[1][1])
    check("  -> penyebab terdeteksi: bubble akhir kosong", not frozen[2][1])
    check("  -> penyebab terdeteksi: titik-tiga tidak berhenti", not frozen[3][1])

    # Jawaban non-stream (muncul sekaligus) juga harus ditolak.
    onestep = realtime_verdict([0, 0, 0, 2191, 2191, 2191, 2191, 2191], 2344, 0, 2191)
    check("jawaban muncul sekaligus (non-stream) DITOLAK", not onestep[1][1])

    # Kondisi sehat (hasil verifikasi nyata di browser).
    healthy = realtime_verdict([0, 277, 1016, 2167, 2191, 2191, 2191], 2344, 0, 2191)
    check("jawaban realtime sehat DITERIMA", all(ok for _, ok, _ in healthy))

    # Server menjawab sangat singkat -> bukan regresi, tapi memang gagal ambang.
    tiny = realtime_verdict([0, 12, 30, 44, 44], 44, 0, 44)
    check("jawaban terlalu pendek ditandai gagal ambang", not tiny[0][1] and not tiny[2][1])

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n===== SELFTEST: {passed}/{len(results)} PASS =====")
    return 0 if passed == len(results) else 1


def main(offline: bool = False) -> int:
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
        # ============================================================
        # [0] User uji (email dikonfirmasi agar bisa login lewat UI)
        # ============================================================
        print("\n[0] Setup user uji")
        anon = create_client(SUPABASE_URL, ANON_KEY)
        signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
        assert signup.user and signup.user.id, "signup gagal"
        user_id = signup.user.id
        admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
        check("user uji siap", True, EMAIL[:28])

        console_errors: list[str] = []

        if offline:
            # Uji negatif: API chat diblokir total -> tidak ada SSE sama
            # sekali. Harapan: skrip GAGAL dengan alasan yang jelas.
            print("\n[!] MODE OFFLINE: semua request /api/v1/ai/chat diblokir")

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=HEADLESS)
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
            ctx.add_init_script(SSE_HOOK)
            page = ctx.new_page()
            if offline:
                ctx.route("**/api/v1/ai/chat", lambda route: route.abort())
            page.on("console", lambda m: m.type == "error" and console_errors.append(m.text[:300]))
            page.on("pageerror", lambda e: console_errors.append(f"pageerror: {str(e)[:300]}"))

            # ========================================================
            # [1] LOGIN lewat UI — hydration Vue me-reset input yang
            # di-fill terlalu cepat, jadi pakai pola cek-ulang.
            # ========================================================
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

            # ========================================================
            # [2] Kirim pertanyaan di halaman chat
            # ========================================================
            print("\n[2] Kirim pertanyaan dari UI chat")
            page.goto(f"{FRONT}/dashboard/chat", wait_until="domcontentloaded")
            page.wait_for_selector("textarea", timeout=30000)
            page.fill("textarea", QUESTION)
            page.wait_for_timeout(300)
            page.click('button[aria-label="Kirim"]')

            # ========================================================
            # [3] Sampling DOM sampai stream selesai
            # ========================================================
            print("\n[3] Sampling DOM selama streaming")
            lens: list[int] = []
            snapshot: dict = {}
            deadline = time.time() + 150
            last_change = time.time()
            prev = -1
            while time.time() < deadline:
                try:
                    snapshot = page.evaluate(SAMPLE_JS)
                except Exception:
                    break
                lens.append(snapshot["maxLen"])
                if snapshot["maxLen"] != prev:
                    prev = snapshot["maxLen"]
                    last_change = time.time()
                if snapshot["done"] and time.time() - last_change > 2.0:
                    break
                # Permintaan gagal (banner error muncul) -> tidak akan ada
                # delta lagi, hentikan sampling lebih awal.
                if snapshot["errorBanner"] and time.time() - last_change > 3.0:
                    break
                page.wait_for_timeout(SAMPLE_INTERVAL_MS)

            dots_after = snapshot.get("dots", -1)
            dom_final = snapshot.get("maxLen", 0)
            net_chars = snapshot.get("netChars", 0)
            events = snapshot.get("events", []) or []
            body = snapshot.get("body", "")
            sse_err = snapshot.get("err")

            stages = sorted(set(lens))
            print(f"      sampling   : {len(lens)} titik (setiap {SAMPLE_INTERVAL_MS} ms)")
            print(f"      tahap DOM  : {stages[:12]}" + (" …" if len(stages) > 12 else ""))
            print(f"      event SSE  : meta={events.count('meta')} delta={events.count('delta')} done={events.count('done')}")

            # ========================================================
            # [4] Penilaian
            # ========================================================
            print("\n[4] Penilaian regresi realtime")
            check("stream SSE diterima (event done)", "done" in events, f"{len(events)} event")
            check("delta streaming > 0", events.count("delta") > 0, f"{events.count('delta')} delta")
            check("SSE tidak error di browser", sse_err is None, str(sse_err)[:120])
            check("pertanyaan user tampil di layar", QUESTION[:20] in body)
            check("tidak ada banner error merah", not snapshot.get("errorBanner"))
            for name, ok, detail in realtime_verdict(lens, net_chars, dots_after, dom_final):
                check(name, ok, detail)

            realtime_errors = [e for e in console_errors if "is not defined" in e or "pageerror" in e]
            check("tidak ada ReferenceError / pageerror", not realtime_errors, str(realtime_errors)[:150])

            if any(not ok for _, ok, _ in results):
                shot = os.path.join(os.path.dirname(os.path.abspath(__file__)), "realtime_fail.png")
                try:
                    page.screenshot(path=shot, full_page=True)
                    print(f"      screenshot kegagalan: {shot}")
                except Exception:
                    pass

            if console_errors:
                print("\n      [console error tercatat]")
                for e in console_errors[:5]:
                    print(f"        - {e}")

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

    report = "" if not offline else "[MODE OFFLINE] "
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n===== HASIL: {passed}/{total} PASS =====")
    if passed < total:
        print(f"  {report}VERDICT: REGRESI REALTIME TERDETEKSI")
        for name, ok, detail in results:
            if not ok:
                print(f"    FAIL: {name} {detail}")
        return 1
    if offline:
        print("  VERDICT: TIDAK TERDUGA — mode offline seharusnya gagal")
        return 1
    print("  VERDICT: REALTIME CHAT AI OK")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Uji regresi browser realtime Chat AI")
    ap.add_argument("--selftest", action="store_true", help="uji ambang lulus saja (tanpa server)")
    ap.add_argument("--offline", action="store_true", help="uji negatif: blokir API chat, skrip harus gagal")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(selftest())
    sys.exit(main(offline=args.offline))
