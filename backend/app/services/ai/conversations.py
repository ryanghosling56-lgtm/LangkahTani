"""LangkahTani Backend - Persistence Percakapan Chat AI.

Tabel existing (migrasi 038): ai_conversations + ai_messages.
Semua interaksi (chat teks + analisis foto) disimpan sebagai conversation,
agar riwayat scan lama & chat baru menyatu di satu tempat.

PERFORMANCE: judul conversation dibuat LOKAL (instan) saat buat baru;
judul via AI di-generate di BACKGROUND setelah stream — tidak pernah
menunda token pertama.
"""
import asyncio
from datetime import datetime, timezone
from typing import Any

from ..supabase import get_supabase
from ...config import get_settings
from .image_guard import owned_rel_path
from .knowledge import _exec_with_retry

# Registry task background (mencegah GC terhadap task yang berjalan)
_bg_tasks: set = set()


def _spawn_bg(coro) -> None:
    """Fire-and-forget task dengan referensi tersimpan (pola resmi asyncio)."""
    task = asyncio.create_task(coro)
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)


def spawn_bg(coro) -> None:
    """Wrapper publik _spawn_bg — untuk menyimpan jawaban parsial saat
    user menekan Stop (dipanggil dari scope yang dibatalkan, jadi kududukan
    task BARU independen, bukan await di dalam scope cancelled)."""
    _spawn_bg(coro)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def get_or_create_conversation(
    user_id: str, conversation_id: str | None, first_message: str, has_image: bool
) -> dict:
    """Ambil conversation milik user, atau buat baru (title otomatis).

    PENTING (perf): semua query DB sync dijalankan di THREAD POOL via
    asyncio.to_thread — dulu query + retry time.sleep(0.7s xN) berjalan
    LANGSUNG di event loop, MEMBLOKIR seluruh server (termasuk pengiriman
    header SSE chat lain) saat query kena error socket transien. Ini penyebab
    indikator typing 'berputar lama' padahal provider sudah cepat.

    Graceful degradation: jika persistence gagal (mis. migrasi 038 belum
    dijalankan), kembalikan conversation sementara (id=None) — chat tetap
    mengalir, hanya riwayat yang belum tersimpan.
    """
    sb = get_supabase()
    if conversation_id:
        try:
            def _q():
                return (
                    sb.table("ai_conversations")
                    .select("*")
                    .eq("id", conversation_id)
                    .eq("user_id", user_id)
                    .limit(1)
                )
            resp = await asyncio.to_thread(_exec_with_retry, _q)
            if resp.data:
                return resp.data[0]
        except Exception as e:
            print(f"[ChatAI] fetch conversation gagal: {e}")

    # Buat baru — judul LOKAL instan (tanpa panggil AI agar stream tak menunggu);
    # judul bagus via AI di-generate background setelah respons selesai.
    local_title = (first_message or "Analisis Foto Tanaman")[:48].strip() or "Chat Baru"

    payload = {
        "user_id": user_id,
        "title": local_title,
        "type": "image_analysis" if has_image else "chat",
        "message_count": 0,
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    try:
        # Retry: insert ini jalan paralel dgn query lain — klien shared kadang
        # melempar error socket transien (WinError 10035) saat burst.
        # DI THREAD POOL — jangan blokir event loop (lihat docstring atas).
        def _ins():
            return sb.table("ai_conversations").insert(payload)
        resp = await asyncio.to_thread(_exec_with_retry, _ins)
        conv = (resp.data or [None])[0]
        if conv:
            _spawn_bg(_bg_generate_title(conv["id"], first_message, has_image))
            return conv
    except Exception as e:
        print(f"[ChatAI] persistence tidak tersedia (chat tetap jalan): {e}")

    return {"id": None, "title": local_title, "type": "chat", "message_count": 0}


async def _bg_generate_title(conversation_id: str, first_message: str, has_image: bool) -> None:
    """Background: judul percakapan via AI, lalu update DB. Gagal = diam
    (judul lokal tetap dipakai). Tidak pernah memengaruhi latensi chat."""
    try:
        from .providers import generate_conversation_title

        title = await generate_conversation_title(first_message, has_image)
        if title and conversation_id:
            def _upd():
                get_supabase().table("ai_conversations").update(
                    {"title": title}
                ).eq("id", conversation_id).execute()
            await asyncio.to_thread(_upd)
    except Exception:
        pass


def _touch_conversation(user_id: str, conversation_id: str, message_count: int) -> None:
    """Update updated_at + message_count (best-effort)."""
    try:
        get_supabase().table("ai_conversations").update(
            {"updated_at": _now_iso(), "message_count": message_count}
        ).eq("id", conversation_id).eq("user_id", user_id).execute()
    except Exception:
        pass


async def save_message(
    conversation_id: str | None,
    user_id: str,
    role: str,
    content: str,
    message_type: str = "text",
    image_url: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict | None:
    """Simpan 1 pesan. image_url = public URL di bucket 'plant-scans'.
    conversation_id None (persistence belum siap) -> skip diam-diam."""
    if not conversation_id:
        return None
    payload: dict[str, Any] = {
        "conversation_id": conversation_id,
        "user_id": user_id,
        "role": role,
        "content": content,
        "message_type": message_type,
        "created_at": _now_iso(),
    }
    if image_url:
        payload["image_url"] = image_url
    if provider:
        payload["provider"] = provider
    if model:
        payload["model"] = model
    if metadata:
        payload["metadata"] = metadata

    try:
        # Retry: klien shared kadang melempar error socket transien
        # (WinError 10035) — insert tidak boleh hilang hanya karena 1 gagal.
        # DI THREAD POOL — query sync + time.sleep retry TIDAK BOLEH jalan
        # di event loop (membekukan SSE semua user).
        # CATATAN: _exec_with_retry memanggil .execute() sendiri — closure
        # hanya membangun query builder, TANPA execute.
        def _ins():
            return (
                get_supabase()
                .table("ai_messages")
                .insert(payload)
            )
        resp = await asyncio.to_thread(_exec_with_retry, _ins)
        saved = (resp.data or [None])[0]
    except Exception as e:
        print(f"[ChatAI] simpan pesan gagal (chat tetap jalan): {e}")
        return None

    # message_count berkembang — BACKGROUND (2 query COUNT+touch tidak
    # menunda alur chat; update ini best-effort)
    def _count_and_touch():
        try:
            def _cnt():
                return (
                    get_supabase()
                    .table("ai_messages")
                    .select("id", count="exact")
                    .eq("conversation_id", conversation_id)
                )
            c = _exec_with_retry(_cnt)
            _touch_conversation(user_id, conversation_id, c.count or 0)
        except Exception:
            pass

    _spawn_bg(asyncio.to_thread(_count_and_touch))
    return saved


def get_history_messages(conversation_id: str | None, user_id: str, limit: int | None = None) -> list[dict]:
    """Ambil N pesan terakhir milik user (untuk context AI lanjutan)."""
    if not conversation_id:
        return []
    settings = get_settings()
    n = limit or settings.AI_CHAT_CONTEXT_MESSAGES

    def _q():
        return (
            get_supabase()
            .table("ai_messages")
            .select("role,content,message_type,image_url,provider,model,metadata,created_at")
            .eq("conversation_id", conversation_id)
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(n)
        )

    resp = _exec_with_retry(_q)
    return list(reversed(resp.data or []))


def list_conversations(
    user_id: str, type_filter: str | None = None, search: str | None = None, limit: int = 50
) -> list[dict]:
    """Daftar riwayat chat untuk panel Riwayat (filter Semua/Chat/Analisis Foto).
    Persistence belum siap -> daftar kosong (bukan error)."""
    def _q():
        q = (
            get_supabase()
            .table("ai_conversations")
            .select(
                "id,title,type,message_count,created_at,updated_at,"
                "ai_messages(image_url,created_at)"
            )
            .eq("user_id", user_id)
            .order("updated_at", desc=True)
            .limit(limit)
        )
        if type_filter in ("chat", "image_analysis"):
            q = q.eq("type", type_filter)
        return q

    try:
        resp = _exec_with_retry(_q)
        convs = resp.data or []
    except Exception as e:
        print(f"[ChatAI] list conversations gagal: {e}")
        return []
    out = []
    for c in convs:
        msgs = c.pop("ai_messages", None) or []
        thumb = next(
            (m.get("image_url") for m in msgs if m.get("image_url")), None
        )
        out.append({**c, "thumbnail": thumb})
    if search and search.strip():
        needle = search.strip().lower()
        out = [c for c in out if needle in (c.get("title") or "").lower()]
    return out


def get_conversation_with_messages(
    user_id: str,
    conversation_id: str,
    limit: int = 200,
    before: str | None = None,
) -> dict | None:
    """Buka 1 conversation milik user — PAGINASI pesan (§5).

    Mengambil `limit` pesan TERAKHIR (default 200, bukan seluruh histori).
    `before` (created_at pesan paling lama yang sudah tampil) = kursor ke
    halaman sebelumnya; `conv["has_more"]` true = masih ada pesan lama.
    Tidak ada/tak milik user/persistence gagal -> None (404 di router).
    """
    def _cq():
        return (
            get_supabase()
            .table("ai_conversations")
            .select("*")
            .eq("id", conversation_id)
            .eq("user_id", user_id)
            .limit(1)
        )

    try:
        conv = (_exec_with_retry(_cq).data or [None])[0]
    except Exception:
        return None
    if not conv:
        return None

    def _mq():
        q = (
            get_supabase()
            .table("ai_messages")
            .select("id,role,content,message_type,image_url,provider,model,metadata,created_at")
            .eq("conversation_id", conversation_id)
            .order("created_at", desc=True)
            # +1 baris untuk men-detect halaman berikutnya tanpa COUNT query
            .limit(limit + 1)
        )
        if before:
            q = q.lt("created_at", before)
        return q

    try:
        rows = _exec_with_retry(_mq).data or []
    except Exception:
        rows = []
    has_more = len(rows) > limit
    if has_more:
        rows = rows[:limit]
    conv["messages"] = list(reversed(rows))  # kembali urut kronologis
    conv["has_more"] = has_more
    return conv


def delete_conversation(user_id: str, conversation_id: str) -> bool:
    """Hapus conversation milik user (messages ter-cascade).

    [T20 §11] File foto di storage ikut dibersihkan:
      1. kumpulkan relatif path object yang MILIK user (prefix {user_id}/,
         URL lama di bucket lain / milik user lain TIDAK disentuh),
      2. hapus baris DB lebih dulu (reference dihapus duluan),
      3. hapus object storage — best-effort; bila gagal file jadi orphan
         (non-kritis, dicatat tanpa URL/isi file).
    """
    paths: list[str] = []
    try:
        rows = (
            get_supabase()
            .table("ai_messages")
            .select("image_url")
            .eq("conversation_id", conversation_id)
            .eq("user_id", user_id)
            .not_.is_("image_url", "null")
            .execute()
            .data
            or []
        )
        paths = sorted(
            {
                rel
                for r in rows
                if (rel := owned_rel_path(r.get("image_url"), user_id)) is not None
            }
        )
    except Exception:
        paths = []  # pembersihan storage non-kritis — jangan gagalkan delete
    try:
        resp = (
            get_supabase()
            .table("ai_conversations")
            .delete()
            .eq("id", conversation_id)
            .eq("user_id", user_id)
            .execute()
        )
        ok = bool(resp.data)
    except Exception:
        return False
    if ok and paths:
        _remove_storage_files(paths)
    return ok


def _remove_storage_files(paths: list[str]) -> None:
    """Hapus object bucket 'plant-scans' (best-effort, log aman §17).

    Tidak pernah mencetak URL lengkap, path, atau isi file — hanya jumlah.
    """
    try:
        get_supabase().storage.from_("plant-scans").remove(paths)
    except Exception:
        print(f"[ChatAI] storage cleanup gagal ({len(paths)} file, non-kritis)")


def build_ai_history(conversation_id: str, user_id: str) -> list[dict]:
    """Riwayat chat dalam format messages provider — dengan BUDGET KARAKTER.

    - Maks AI_CHAT_CONTEXT_MESSAGES pesan terakhir DIAMBIL, lalu dari
      depan (terbaru) diakumulasi sampai total AI_HISTORY_MAX_CHARS.
      Pesan tertua yang melebihi budget dibuang — chat panjang tidak
      lagi membengkakkan token secara linear.
    - image_url user: diganti placeholder [Foto Tanaman] (foto tidak
      dikirim ulang — hemat token, konteks tetap utuh).
    - Pesan terakhir (paling baru) SELALU diikutkan walau sendirian
      melebihi budget, agar pertanyaan user tidak pernah hilang.
    """
    settings = get_settings()
    budget = settings.AI_HISTORY_MAX_CHARS

    msgs = get_history_messages(conversation_id, user_id)
    built: list[dict] = []
    total = 0
    # iterasi dari yang TERBARU ke terlama (msgs sudah ascending -> reversed)
    for m in reversed(msgs):
        content = m.get("content") or ""
        if m.get("image_url") and m.get("role") == "user":
            content = f"[Foto Tanaman dilampirkan]\n{content}".strip()
        if built and total + len(content) > budget:
            break
        built.append({"role": m.get("role") or "user", "content": content})
        total += len(content)
    built.reverse()  # kembalikan ke urutan kronologis
    return built
