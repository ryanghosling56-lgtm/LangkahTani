"""
LangkahTani - Admin Router
Handles admin-only endpoints: verify admin access and dashboard stats.

Authorization: every endpoint requires a valid Supabase access token
of a user whose user_profiles.role IN ('admin', 'super_admin').
Endpoint tambah pengguna membutuhkan role 'super_admin'.
"""
import asyncio
import uuid as uuid_mod
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from ..config import get_settings
from ..services.supabase import get_supabase
from ..services.gotrue import get_gotrue_client
from ..services.auth_verify import verify_token_to_user_id
from ..services import observability as obs
from ..services.rate_limit import (
    check_otp_create_composite,
    check_otp_resend_composite,
    check_admin_verify_composite,
    admin_ip_limiter,
    admin_user_limiter,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


def _is_uuid(value: str) -> bool:
    """[T25 §3] UUID valid? — cegah karakter liar merambat ke filter DB
    (cast uuid Postgres gagal -> 500 pada versi lama)."""
    try:
        uuid_mod.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False


async def get_admin_user(
    http_request: Request,
    authorization: str | None = Header(default=None),
) -> dict:
    """
    Resolve the access token to an admin user.

    Verifies the token against Supabase GoTrue (/auth/v1/user), then checks
    the user's role in user_profiles. Raises 401 if token invalid,
    403 if user is not admin.

    SECURITY FIX: fallback decode-JWT-tanpa-verifikasi dihapus — token yang
    tidak bisa diverifikasi GoTrue (token palsu/expired/kadaluarsa) sebelumnya
    masih bisa lolos hanya dengan menempatkan 'sub' di payload JWT buatan
    sendiri. Sekarang token invalid = 401 selalu.
    """
    # [T25 §9] `settings = get_settings()` dihapus — tidak pernah dipakai
    # di fungsi ini (get_settings tetap dipakai endpoint create_user di bawah).

    # [T23 §7] LAPIS 1 — rate limit IP, SEBELUM token diproses: melindungi
    # endpoint admin dari brute-force token & banjir request tanpa token
    # (bucket per IP, angka dari konfigurasi terpusat).
    if http_request is not None:
        admin_ip_limiter.check(
            http_request,
            message="Terlalu banyak permintaan admin dari perangkat ini",
        )

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Token tidak ditemukan")

    token = authorization.split(" ", 1)[1].strip()

    # Verifikasi token (JWKS lokal + fallback GoTrue — helper bersama di
    # services/auth_verify, identik dengan chat & harvest router).
    # SECURITY: token yang tidak bisa diverifikasi = 401 selalu (tidak ada
    # fallback decode-JWT-tanpa-verifikasi).
    try:
        user_id = await verify_token_to_user_id(token)
    except Exception as e:
        print(f"[Admin] resolve token error: {e}")
        user_id = None

    if not user_id:
        raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")

    # [T24 §3] ikat user_id (admin) ke context request untuk korrelasi log
    obs.set_user_context(user_id)

    # [T23 §7] LAPIS 2 — rate limit per akun admin (identitas dari token
    # tervalidasi, bukan input klien): satu admin nakal tidak menghabiskan
    # kuota admin lain, dan tetap terbatas walau ganti IP.
    if http_request is not None:
        admin_user_limiter.check(
            http_request,
            key=f"admin:{user_id}",
            message="Terlalu banyak permintaan admin untuk akun ini",
            subject="user",
        )

    # 3. Check role in user_profiles using service role client
    # OPTIMASI: query postgrest sync dilepas ke thread pool — tidak membekukan
    # event loop saat Supabase lambat (penyebab server hang sebelumnya).
    try:
        def _fetch_profile():
            c = get_supabase()
            return (
                c.table("user_profiles")
                .select("user_id, role, email, full_name")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
        result = await asyncio.to_thread(_fetch_profile)
        profile = result.data if result and result.data else None
    except Exception:
        profile = None

    if not profile:
        raise HTTPException(status_code=403, detail="Profil tidak ditemukan. Hubungi admin.")

    if profile.get("role") not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Akses ditolak: bukan admin")

    return {
        "user_id": user_id,
        "email": profile.get("email"),
        "full_name": profile.get("full_name"),
        "role": profile.get("role"),
    }


async def get_super_admin_user(admin: dict = Depends(get_admin_user)) -> dict:
    """
    Syarat tambahan: role harus 'super_admin' (bukan admin biasa).
    Dipakai endpoint yang menambah akun baru.
    """
    if admin.get("role") != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Hanya Super Admin yang dapat menambah pengguna",
        )
    return admin


# ============================================================
# Fungsi bantuan: verifikasi admin untuk feedback management
# ============================================================
async def get_current_admin(admin: dict = Depends(get_admin_user)) -> dict:
    """
    Verifikasi admin untuk endpoint feedback.

    Delegasi ke get_admin_user (satu-satunya jalur verifikasi token + role)
    supaya tidak ada implementasi duplikat yang bisa menyimpang.

    PERBAIKAN: versi sebelumnya memakai
        credentials: HTTPAuthorizationCredentials | None = Header(default=None)
    sehingga FastAPI mencari header bernama "credentials" — header
    "Authorization" tidak pernah terbaca dan SEMUA endpoint feedback admin
    selalu 401. Parameter sekarang disuntikkan lewat Depends.
    """
    return admin


@router.post("/verify")
async def verify_admin(admin: dict = Depends(get_admin_user)):
    """Check whether the current user is an admin (used by frontend middleware)."""
    return {
        "success": True,
        "is_admin": True,
        "user": admin,
    }


@router.get("/stats")
async def admin_stats(admin: dict = Depends(get_admin_user)):
    """
    Aggregate stats for the admin dashboard.

    OPTIMISASI: ±18 query PostgREST dijalankan PARALEL via asyncio.gather
    (dulu sequential — total latency = jumlah semua query). Klien postgrest
    sinkron tapi terutama menunggu network, jadi aman dilepas ke thread pool;
    hasil/response shape 100% sama seperti sebelumnya.
    """
    client = get_supabase()
    loop = asyncio.get_running_loop()

    def run_async(fn, *args):
        """Jalankan fungsi sinkron (postgrest) di thread pool agar paralel."""
        return loop.run_in_executor(None, lambda: fn(*args))

    def count_rows(table: str) -> int:
        """
        Count rows reliably.

        Catatan: TIDAK memakai head=True karena beberapa versi postgrest-py
        tidak mengisi result.count saat head=True (terlihat sebagai 0 terus).
        Kita pakai count="exact" + limit(1): body hanya 1 baris, tapi
        Content-Range header tetap memuat total count.
        """
        try:
            result = client.table(table).select("id", count="exact").limit(1).execute()
            if getattr(result, "count", None) is not None:
                return int(result.count)
            # Fallback bila count tetap None: hitung manual (tabel kecil)
            data = client.table(table).select("id", count=None).execute()
            return len(data.data or [])
        except Exception as e:
            print(f"[Admin] count({table}) error: {e}")
            return 0

    def count_all() -> tuple:
        """7 hitungan total dalam satu thread (query kecil & cepat)."""
        return tuple(count_rows(t) for t in (
            "knowledge_articles", "master_plants", "plant_tasks",
            "app_settings", "user_profiles", "user_crops", "health_scans",
        ))

    def q_article_breakdown() -> tuple:
        """Status breakdown for articles."""
        published = draft = 0
        try:
            result = client.table("knowledge_articles").select("status", count="exact").execute()
            for row in result.data or []:
                if row.get("status") == "published":
                    published += 1
                else:
                    draft += 1
        except Exception as e:
            print(f"[Admin] article breakdown error: {e}")
        return published, draft

    def q_recent_articles() -> list:
        # Recent content (untuk panel "Terbaru" di dashboard admin)
        try:
            result = (
                client.table("knowledge_articles")
                .select("id, title, category, status, created_at")
                .order("created_at", desc=True)
                .limit(5)
                .execute()
            )
            return result.data or []
        except Exception as e:
            print(f"[Admin] recent articles error: {e}")
            return []

    def q_recent_plants() -> list:
        try:
            result = (
                client.table("master_plants")
                .select("id, name, category, is_active, created_at")
                .order("created_at", desc=True)
                .limit(5)
                .execute()
            )
            return result.data or []
        except Exception as e:
            print(f"[Admin] recent plants error: {e}")
            return []

    def q_crop_breakdown() -> tuple:
        # Crop status breakdown (aktif / dijeda / panen)
        active = paused = harvested = 0
        try:
            result = client.table("user_crops").select("status", count="exact").execute()
            for row in result.data or []:
                status = row.get("status")
                if status == "paused":
                    paused += 1
                elif status == "harvested":
                    harvested += 1
                else:
                    active += 1  # planned/growing
        except Exception as e:
            print(f"[Admin] crop breakdown error: {e}")
        return active, paused, harvested

    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()

    def q_users_new_7d() -> int:
        # Aktivitas 7 hari terakhir: user baru
        try:
            result = client.table("user_profiles").select("id", count="exact").gte("created_at", week_ago).execute()
            return result.count if getattr(result, "count", None) is not None else len(result.data or [])
        except Exception as e:
            print(f"[Admin] users 7d error: {e}")
            return 0

    def q_scans_7d() -> int:
        try:
            result = client.table("health_scans").select("id", count="exact").gte("created_at", week_ago).execute()
            return result.count if getattr(result, "count", None) is not None else len(result.data or [])
        except Exception as e:
            print(f"[Admin] scans 7d error: {e}")
            return 0

    def q_announcements() -> tuple:
        # Pengumuman aktif (sedang tampil di user)
        active_count = 0
        latest = None
        try:
            now_iso = datetime.now(timezone.utc).isoformat()
            result = (
                client.table("app_announcements")
                .select("id, title, type, ends_at")
                .eq("is_active", True)
                .order("created_at", desc=True)
                .execute()
            )
            rows = result.data or []
            visible = [
                r for r in rows
                if (not r.get("starts_at") or r["starts_at"] <= now_iso)
                and (not r.get("ends_at") or r["ends_at"] >= now_iso)
            ]
            active_count = len(visible)
            if visible:
                latest = visible[0]
        except Exception as e:
            print(f"[Admin] announcements active error: {e}")
        return active_count, latest

    def q_top_plants() -> list:
        # Tanaman paling populer (top 5 by jumlah ditanam)
        try:
            result = client.table("user_crops").select("plant_id, master_plants(id, name)").execute()
            counts: dict[str, dict] = {}
            for row in result.data or []:
                pid = row.get("plant_id")
                if not pid:
                    continue
                name = (row.get("master_plants") or {}).get("name") or "Tanaman"
                if pid not in counts:
                    counts[pid] = {"plant_id": pid, "name": name, "count": 0}
                counts[pid]["count"] += 1
            return sorted(counts.values(), key=lambda x: x["count"], reverse=True)[:5]
        except Exception as e:
            print(f"[Admin] top plants error: {e}")
            return []

    def q_users_list() -> list:
        # User list (untuk halaman /admin/users) - gabungkan profiles + created_at
        try:
            result = (
                client.table("user_profiles")
                .select("user_id, email, full_name, role, auth_provider, created_at")
                .order("created_at", desc=True)
                .limit(200)
                .execute()
            )
            return result.data or []
        except Exception as e:
            print(f"[Admin] users list error: {e}")
            return []

    # Jalankan SEMUA query paralel — hasil & shape response identik dengan
    # versi sequential, hanya jauh lebih cepat.
    (
        (articles_total, plants_total, tasks_total,
         settings_total, users_total, crops_total, scans_total),
        (articles_published, articles_draft),
        recent_articles,
        recent_plants,
        (crops_active, crops_paused, crops_harvested),
        users_new_7d,
        scans_7d,
        (announcements_active, latest_announcement),
        top_plants,
        users_list,
        feedback_summary,
    ) = await asyncio.gather(
        run_async(count_all),
        run_async(q_article_breakdown),
        run_async(q_recent_articles),
        run_async(q_recent_plants),
        run_async(q_crop_breakdown),
        run_async(q_users_new_7d),
        run_async(q_scans_7d),
        run_async(q_announcements),
        run_async(q_top_plants),
        run_async(q_users_list),
        # PERBAIKAN: query ringkasan feedback sebelumnya tidak pernah
        # dijalankan, padahal hasil gather di-unpack ke 11 variabel ->
        # ValueError dan /admin/stats selalu gagal.
        # CATATAN: hasilnya WAJIB di-unpack ke nama lain (feedback_summary),
        # bukan q_feedback_summary — nama yang sama dengan fungsi membuat
        # Python memperlakukannya sebagai variabel lokal dan baris ini
        # melempar UnboundLocalError (500 di seluruh /admin/stats).
        run_async(q_feedback_summary),
    )

    return {
        "success": True,
        "stats": {
            "articles": {
                "total": articles_total,
                "published": articles_published,
                "draft": articles_draft,
            },
            "plants": {"total": plants_total},
            "tasks": {"total": tasks_total},
            "settings": {"total": settings_total},
            "users": {"total": users_total, "new_7d": users_new_7d},
            "crops": {
                "total": crops_total,
                "active": crops_active,
                "paused": crops_paused,
                "harvested": crops_harvested,
            },
            "scans": {"total": scans_total, "last_7d": scans_7d},
            "announcements": {"active": announcements_active},
        "feedback": {
            "total": feedback_summary["total"],
            "avg_rating": feedback_summary["avg_rating"],
            "rating_1": feedback_summary["rating_1"],
            "rating_2": feedback_summary["rating_2"],
            "rating_3": feedback_summary["rating_3"],
            "rating_4": feedback_summary["rating_4"],
            "rating_5": feedback_summary["rating_5"],
            "pending_review": feedback_summary["pending_review"],
            "published": feedback_summary["published"],
            "hidden": feedback_summary["hidden"],
        },
        },
        "recent": {
            "articles": recent_articles,
            "plants": recent_plants,
        },
        "top_plants": top_plants,
        "latest_announcement": latest_announcement,
        "users": users_list,
    }

# ============================================================
# Fungsi Baru: Ringkasan Statistik Feedback
# ============================================================
def q_feedback_summary() -> dict:
    # Ringkasan statistik feedback dari app_feedback table
    total = 0
    avg_rating = 0.0
    rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    status_counts = {"pending": 0, "approved": 0, "published": 0, "hidden": 0, "rejected": 0}

    try:
        # PERBAIKAN: `client` sebelumnya tidak pernah didefinisikan sehingga
        # NameError tertelan except dan semua statistik feedback tampil 0.
        client = get_supabase()
        result = client.table("app_feedback").select("rating, status").execute()
        rows = result.data or []
        total = len(rows)
        
        # Hitung rating counts dan sum
        rating_sum = 0
        count = 0
        for row in rows:
            r = row.get("rating", 0)
            if r in rating_counts:
                rating_counts[r] = rating_counts.get(r, 0) + 1
            rating_sum += r
            count += 1
        
        # Hitung status
        for row in rows:
            s = row.get("status", "pending")
            if s in status_counts:
                status_counts[s] = status_counts.get(s, 0) + 1
        
        # Rata-rata rating
        if count > 0:
            avg_rating = round(rating_sum / count, 2)
    except Exception as e:
        print(f"[Admin] feedback summary error: {e}")
    
    return {
        "total": total,
        "avg_rating": avg_rating,
        "rating_1": rating_counts[1],
        "rating_2": rating_counts[2],
        "rating_3": rating_counts[3],
        "rating_4": rating_counts[4],
        "rating_5": rating_counts[5],
        "pending_review": status_counts.get("pending", 0),
        "published": status_counts.get("published", 0),
        "hidden": status_counts.get("hidden", 0),
    }


@router.get("/users")
async def admin_users_list(
    admin: dict = Depends(get_admin_user),
    role: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 100,
) -> dict:
    """
    Daftar pengguna untuk halaman Admin CMS > Pengguna.

    Sebelumnya halaman ini membaca `users` dari /admin/stats — endpoint
    ringkasan dashboard yang mengirim 200 baris penuh SETIAP kali statistik
    dimuat dan mudah membuat daftar tampak kosong bila salah satu query
    gagal. Endpoint khusus ini:
      - terpisah dari statistik dashboard (kegagalan salah satu tidak
        menjatuhkan yang lain),
      - filter role & pencarian dikerjakan server (bukan di browser),
      - mengembalikan total per role untuk header halaman,
      - meneruskan kegagalan sebagai HTTP error yang jelas, supaya UI tidak
        menampilkan "tidak ada pengguna" padahal query gagal.
    """
    role = (role or "").strip() or None
    if role is not None and role not in ("user", "admin", "super_admin"):
        raise HTTPException(
            status_code=422,
            detail="role tidak valid (user/admin/super_admin)",
        )

    search = (search or "").strip() or None
    page = max(1, page)
    per_page = min(max(1, per_page), 500)

    client = get_supabase()

    def _fetch_rows() -> tuple:
        query = client.table("user_profiles").select(
            "user_id, email, full_name, role, auth_provider, created_at",
            count="exact",
        )
        if role is not None:
            query = query.eq("role", role)
        if search:
            # or_() tidak boleh menerima karakter pemisah dari input user.
            safe = search.replace(",", " ").replace("(", " ").replace(")", " ")
            query = query.or_(
                f"full_name.ilike.%{safe}%,email.ilike.%{safe}%"
            )
        query = query.order("created_at", desc=True)
        offset = (page - 1) * per_page
        result = query.range(offset, offset + per_page - 1).execute()
        rows = result.data or []
        total = result.count if getattr(result, "count", None) is not None else len(rows)
        return rows, int(total)

    def _count_role(value: str) -> int:
        try:
            res = (
                client.table("user_profiles")
                .select("user_id", count="exact")
                .eq("role", value)
                .limit(1)
                .execute()
            )
            if getattr(res, "count", None) is not None:
                return int(res.count)
            return len(res.data or [])
        except Exception as e:
            print(f"[Admin] count role({value}) error: {e}")
            return 0

    def _fetch_counts() -> dict:
        return {
            "super_admin": _count_role("super_admin"),
            "admin": _count_role("admin"),
            "user": _count_role("user"),
        }

    try:
        # Query sync PostgREST -> thread pool (jangan blokir event loop).
        (rows, total), counts = await asyncio.gather(
            asyncio.to_thread(_fetch_rows),
            asyncio.to_thread(_fetch_counts),
        )
    except Exception as e:
        print(f"[Admin] users list error: {e}")
        raise HTTPException(
            status_code=502,
            detail="Gagal memuat daftar pengguna dari database",
        )

    data = [
        {
            "user_id": r.get("user_id"),
            "email": r.get("email"),
            "full_name": r.get("full_name"),
            "role": r.get("role") or "user",
            "auth_provider": r.get("auth_provider"),
            "created_at": r.get("created_at"),
        }
        for r in rows
        if r.get("user_id")
    ]

    role_total = counts["super_admin"] + counts["admin"] + counts["user"]

    return {
        "success": True,
        "data": data,
        "total": total,
        "total_pages": (total + per_page - 1) // per_page,
        "counts": {
            "total": role_total,
            "super_admin": counts["super_admin"],
            "admin": counts["admin"],
            "user": counts["user"],
        },
    }


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: str,
    body: dict,
    admin: dict = Depends(get_admin_user),
):
    """
    Promote/demote role user.
    Body: { "role": "admin" } atau { "role": "user" }
    Aturan:
    - Admin tidak boleh menurunkan role dirinya sendiri (mencegah terkunci).
    - Tidak ada yang bisa mengubah role akun super_admin kecuali super_admin lain.
    - Catatan: super_admin lain TIDAK bisa didemote lewat endpoint ini (validasi
      role baru hanya admin/user) — penurunan super_admin dilakukan via SQL
      Editor oleh admin database, bukan lewat CMS.
    """
    new_role = (body or {}).get("role")
    if new_role not in ("admin", "user"):
        raise HTTPException(status_code=400, detail="Role tidak valid (admin/user)")

    # [T25 §3] user_id harus UUID — input bukan-UUID ditolak 422 SEBELUM
    # menyentuh query (dulu: cast uuid gagal -> 500, dan — pada bug
    # to_thread — endpoint ini bahkan melaporkan sukses tanpa pernah update).
    if not _is_uuid(user_id):
        raise HTTPException(status_code=422, detail="user_id tidak valid")

    if user_id == admin["user_id"] and new_role != "admin":
        raise HTTPException(status_code=400, detail="Tidak bisa menurunkan role akun sendiri")

    client = get_supabase()
    try:
        # [T21 §6] Query sync dilepas ke thread pool — jangan blokir event
        # loop (penyebab hang saat Supabase lambat).
        # [T25 §9] FIX BUG: dulu fungsi ini `async def` dipanggil lewat
        # asyncio.to_thread -> menghasilkan KOREUTIN yang tidak pernah
        # di-await (RuntimeWarning) -> tidak ada query yang jalan, tetapi
        # coroutine object truthy sehingga if not data_rows tidak pernah
        # terpicu -> endpoint SELALU 200 & role TIDAK PERNAH berubah.
        def _read_and_update() -> dict | None:
            # Cek role target saat ini (anti-modifikasi super_admin oleh admin biasa)
            target_res = (
                client.table("user_profiles")
                .select("role")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            target_role = (target_res.data or {}).get("role") if target_res else None

            if target_role == "super_admin" and admin.get("role") != "super_admin":
                raise HTTPException(
                    status_code=403,
                    detail="Admin biasa tidak dapat mengubah akun Super Admin",
                )

            result = client.table("user_profiles").update({"role": new_role}).eq("user_id", user_id).execute()
            return result.data

        data_rows = await asyncio.to_thread(_read_and_update)
        if not data_rows:
            raise HTTPException(status_code=404, detail="User tidak ditemukan")
        return {
            "success": True,
            "user_id": user_id,
            "role": new_role,
            "updated_by": admin["user_id"],
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"[Admin] update role error: {e}")
        raise HTTPException(status_code=500, detail="Gagal mengubah role user")


# =====================
# Tambah pengguna (khusus super_admin)
# =====================
class CreateUserRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=120)
    send_otp: bool = True


@router.post("/users")
async def create_user(
    body: CreateUserRequest,
    http_request: Request,
    admin: dict = Depends(get_super_admin_user),
):
    """Rate limit komposit (IP + email target) dicek di awal handler."""
    check_otp_create_composite(http_request, body.email)
    """
    Buat akun pengguna baru secara manual (email + password), khusus super_admin.
    Akun dibuat via GoTrue Admin API; jika send_otp=True, email verifikasi
    OTP dikirim seperti pendaftaran mandiri (bukan via Google).
    """
    settings = get_settings()
    email = body.email.strip().lower()
    client = get_supabase()

    # Cegah dobel: email sudah terdaftar?
    # Khusus: kalau sudah terdaftar TAPI belum verifikasi email, jangan ditolak —
    # kirim ulang OTP dan biarkan super_admin menyelesaikan verifikasi.
    # [T21 §6] query sync Postgrest -> thread pool (tidak blokir event loop).
    def _find_existing_profile() -> dict | None:
        try:
            existing = (
                client.table("user_profiles")
                .select("user_id, email")
                # [T25 §9] postgrest-py 0.17.2 tidak meng-encode % pada pola
                # ilike (URL tidak valid -> Cloudflare 1101). Email ber-%
                # langka, tetapi karakter wildcard disingkirkan agar aman.
                .ilike("email", email.replace("%", "").replace("*", ""))
                .maybe_single()
                .execute()
            )
            if existing and existing.data:
                return existing.data
        except Exception as e:
            print(f"[Admin] create_user duplicate check error: {e}")
        return None

    try:
        existing = await asyncio.to_thread(_find_existing_profile)
        if existing:
            dup_id = existing["user_id"]
            service_key = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY
            http = get_gotrue_client()
            auth_resp = await http.get(
                f"{settings.SUPABASE_URL}/auth/v1/admin/users/{dup_id}",
                headers={
                    "apikey": service_key,
                    "Authorization": f"Bearer {service_key}",
                },
            )
            confirmed = False
            if auth_resp.status_code == 200:
                auth_user = auth_resp.json()
                confirmed = bool(auth_user.get("email_confirmed_at") or auth_user.get("confirmed_at"))
            if not confirmed:
                otp_resp = await http.post(
                    f"{settings.SUPABASE_URL}/auth/v1/otp",
                    headers={
                        "apikey": settings.SUPABASE_KEY,
                        "Content-Type": "application/json",
                    },
                    json={"email": email},
                )
                otp_ok = otp_resp.status_code in (200, 201)
                if not otp_ok:
                    print(f"[Admin] resend OTP for unconfirmed dup failed: {otp_resp.status_code} {otp_resp.text[:200]}")
                return {
                    "success": True,
                    "user_id": dup_id,
                    "email": email,
                    "resumed": True,
                    "otp_sent": otp_ok,
                    "message": (
                        "Email sudah terdaftar tapi belum terverifikasi — kode verifikasi baru dikirim."
                        if otp_ok
                        else "Email sudah terdaftar tapi belum terverifikasi; gagal kirim kode. Coba lagi nanti."
                    ),
                }
            raise HTTPException(status_code=409, detail="Email sudah terdaftar")
    except HTTPException:
        raise
    except Exception as e:
        print(f"[Admin] create_user duplicate check error: {e}")

    # 1. Buat user di GoTrue via Admin API
    try:
        http = get_gotrue_client()
        resp = await http.post(
            f"{settings.SUPABASE_URL}/auth/v1/admin/users",
            headers={
                "apikey": settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY,
                "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "email": email,
                "password": body.password,
                "email_confirm": False,  # wajib verifikasi OTP dulu
                "user_metadata": {"full_name": body.full_name.strip()},
            },
        )
        if resp.status_code not in (200, 201):
            detail = "Gagal membuat akun"
            try:
                msg = resp.json().get("msg") or resp.json().get("message")
                if msg:
                    detail = msg
            except Exception:
                pass
            raise HTTPException(status_code=400, detail=detail)
        new_user = resp.json()
    except HTTPException:
        raise
    except Exception as e:
        print(f"[Admin] create_user gotrue error: {e}")
        raise HTTPException(status_code=500, detail="Gagal membuat akun di layanan autentikasi")

    user_id = new_user.get("id")

    # 1b. Quirk GoTrue: user yang dibuat via Admin API dengan email_confirm=False
    # kadang TIDAK mendapat identitas email/password (identities kosong) —
    # password yang dikirim tidak tersimpan sebagai kredensial dan login selalu
    # gagal "Invalid credentials". Solusi: cek identities, kalau kosong,
    # PUT password sekali lagi untuk memaksa pembentukan identity.
    try:
        identities = new_user.get("identities") or []
        if not identities:
            service_key = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY
            http = get_gotrue_client()
            fix_resp = await http.put(
                f"{settings.SUPABASE_URL}/auth/v1/admin/users/{user_id}",
                headers={
                    "apikey": service_key,
                    "Authorization": f"Bearer {service_key}",
                    "Content-Type": "application/json",
                },
                json={"password": body.password},
            )
            if fix_resp.status_code == 200:
                fixed = fix_resp.json()
                print(f"[Admin] create_user: identity email dibentuk via PUT password ({[i.get('provider') for i in (fixed.get('identities') or [])]})")
            else:
                print(f"[Admin] create_user: gagal memperbaiki identity: {fix_resp.status_code}")
    except Exception as e:
        print(f"[Admin] create_user identity fix error: {e}")

    # 2. Trigger handle_new_user_profile() membuat user_profiles otomatis;
    #    pastikan ada (backfill kalau trigger tidak aktif).
    #    [T21 §6] query sync -> thread pool.
    def _ensure_profile() -> None:
        try:
            prof = (
                client.table("user_profiles")
                .select("user_id")
                .eq("user_id", user_id)
                .maybe_single()
                .execute()
            )
            if not prof or not prof.data:
                client.table("user_profiles").insert(
                    {
                        "user_id": user_id,
                        "email": email,
                        "full_name": body.full_name.strip(),
                        "auth_provider": "email",
                        "role": "user",
                    }
                ).execute()
        except Exception as e:
            print(f"[Admin] create_user profile ensure error: {e}")

    await asyncio.to_thread(_ensure_profile)

    # 3. Kirim OTP verifikasi email (kecuali diminta tidak)
    otp_sent = False
    if body.send_otp:
        try:
            http = get_gotrue_client()
            resp = await http.post(
                f"{settings.SUPABASE_URL}/auth/v1/otp",
                headers={
                    "apikey": settings.SUPABASE_KEY,
                    "Content-Type": "application/json",
                },
                json={"email": email},
            )
            otp_sent = resp.status_code in (200, 201)
            if not otp_sent:
                print(f"[Admin] OTP send failed: {resp.status_code} {resp.text[:200]}")
        except Exception as e:
            print(f"[Admin] OTP send error: {e}")

    return {
        "success": True,
        "user_id": user_id,
        "email": email,
        "full_name": body.full_name.strip(),
        "otp_sent": otp_sent,
        "created_by": admin["user_id"],
        "message": (
            "Akun dibuat. Kode verifikasi dikirim ke email."
            if otp_sent
            # Jangan klaim "gagal dikirim" kalau admin memang tidak memintanya
            else "Akun dibuat tanpa kode verifikasi (kirim OTP tidak diminta). Centang 'Kirim kode verifikasi' saat menambah akun, atau minta user pakai 'Lupa Password'."
        ),
    }


class VerifyOtpRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    token: str = Field(min_length=6, max_length=10)


@router.post("/users/verify-otp")
async def verify_user_otp(
    body: VerifyOtpRequest,
    http_request: Request,
    admin: dict = Depends(get_super_admin_user),
):
    """Rate limit komposit (IP + email target) dicek di awal handler."""
    check_admin_verify_composite(http_request, body.email)
    """
    Verifikasi kode OTP email untuk akun yang dibuat super_admin.
    Relay ke GoTrue /auth/v1/verify SECARA SERVER-SIDE: sesi admin di browser
    tidak tertimpa sesi user baru (respons session dari GoTrue dibuang).
    """
    settings = get_settings()
    email = body.email.strip().lower()
    token = body.token.strip()
    try:
        http = get_gotrue_client()
        resp = await http.post(
            f"{settings.SUPABASE_URL}/auth/v1/verify",
            headers={
                "apikey": settings.SUPABASE_KEY,
                "Content-Type": "application/json",
            },
            json={"type": "email", "email": email, "token": token},
        )
        if resp.status_code in (200, 201):
            return {"success": True, "message": "Email terverifikasi"}
        detail = "Kode OTP tidak valid atau telah kedaluwarsa"
        try:
            msg = resp.json().get("msg") or resp.json().get("message") or resp.json().get("error_description")
            if msg:
                detail = msg
        except Exception:
            pass
        raise HTTPException(status_code=400, detail=detail)
    except HTTPException:
        raise
    except Exception as e:
        print(f"[Admin] verify_user_otp error: {e}")
        raise HTTPException(status_code=500, detail="Gagal memverifikasi kode")


class ResendOtpRequest(BaseModel):
    email: str = Field(min_length=5, max_length=320)


@router.post("/users/resend-otp")
async def resend_user_otp(
    body: ResendOtpRequest,
    http_request: Request,
    admin: dict = Depends(get_super_admin_user),
):
    """Kirim ulang kode verifikasi OTP ke email akun (khusus super_admin).
    Rate limit komposit (IP + email target) dicek di awal handler."""
    check_otp_resend_composite(http_request, body.email)
    settings = get_settings()
    email = body.email.strip().lower()
    try:
        http = get_gotrue_client()
        resp = await http.post(
            f"{settings.SUPABASE_URL}/auth/v1/otp",
            headers={
                "apikey": settings.SUPABASE_KEY,
                "Content-Type": "application/json",
            },
            json={"email": email},
        )
        if resp.status_code in (200, 201):
            return {"success": True, "message": "Kode verifikasi dikirim ulang"}
        raise HTTPException(status_code=400, detail="Gagal mengirim ulang kode. Coba beberapa saat lagi.")
    except HTTPException:
        raise
    except Exception as e:
        print(f"[Admin] resend_user_otp error: {e}")
        raise HTTPException(status_code=500, detail="Gagal mengirim ulang kode")


# ============================================================
# Baru: Endpoint Admin Feedback Management
# ============================================================

@router.get("/feedback", response_model=dict)
async def admin_feedback_list(
    admin: dict = Depends(get_current_admin),
    status: str | None = None,
    rating: int | None = None,
    category: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """
    Daftar feedback untuk admin dengan filter, pencarian, dan pagination.
    """
    supabase = get_supabase()

    # Normalisasi input: query string kosong (mis. status=) dari klien
    # diperlakukan sebagai "tanpa filter" — sebelumnya status='' mencocokkan
    # nol baris dan rating='' menghasilkan 422.
    status = (status or '').strip() or None
    category = (category or '').strip() or None
    search = (search or '').strip() or None
    page = max(1, page)
    per_page = min(max(1, per_page), 100)

    # Catatan: app_feedback.user_id dan user_profiles.user_id sama-sama
    # mereferensikan auth.users; TIDAK ada foreign key langsung di antara
    # kedua tabel, sehingga embedded select user_profiles(...) ditolak
    # PostgREST. Nama diambil lewat query terpisah di bawah.
    query = supabase.from_('app_feedback').select('*', count='exact')

    if status is not None:
      query = query.eq('status', status)

    if rating is not None:
      query = query.eq('rating', rating)

    if category is not None:
      query = query.eq('category', category)

    if search:
      # Cari komentar ATAU nama pemilik komentar. Filter PostgREST di dalam
      # or_() tidak boleh mengandung karakter pemisah (,) dari input user.
      safe = search.replace(',', ' ').replace('(', ' ').replace(')', ' ')
      try:
        name_rows = (
          supabase.from_('user_profiles')
          .select('user_id')
          .ilike('full_name', f'%{safe}%')
          .limit(200)
          .execute()
        ).data or []
        matched_ids = [r['user_id'] for r in name_rows if r.get('user_id')]
      except Exception as e:
        print(f"[Admin] feedback name search error: {e}")
        matched_ids = []

      if matched_ids:
        query = query.or_(
          f"comment.ilike.%{safe}%,user_id.in.({','.join(matched_ids)})"
        )
      else:
        query = query.ilike('comment', f'%{safe}%')

    # Order by created_at descending
    # Catatan: postgrest-py memakai `desc=True`, BUKAN `ascending=False`
    # (versi terpasang melempar TypeError untuk kwarg `ascending`).
    query = query.order('created_at', desc=True)

    # Pagination
    offset = (page - 1) * per_page
    query = query.range(offset, offset + per_page - 1)

    result = query.execute()
    rows = result.data or []

    # Hitung total untuk pagination
    total = result.count if result and result.count is not None else len(rows)

    # Ambil nama tampil sekali untuk semua baris di halaman ini
    profiles: dict[str, dict] = {}
    user_ids = [r.get('user_id') for r in rows if r.get('user_id')]
    if user_ids:
      try:
        prof_res = (
          supabase.from_('user_profiles')
          .select('user_id, full_name, email')
          .in_('user_id', user_ids)
          .execute()
        )
        for p in prof_res.data or []:
          profiles[p.get('user_id')] = p
      except Exception as e:
        print(f"[Admin] feedback profile lookup error: {e}")

    feedbacks = []
    for row in rows:
      up = profiles.get(row.get('user_id'), {})
      display_name = up.get('full_name') or up.get('email') or 'Anonim'

      feedbacks.append({
        'id': row.get('id', ''),
        'user_id': row.get('user_id', ''),
        'display_name': display_name,
        'rating': row.get('rating', 0),
        'category': row.get('category', 'umum'),
        'comment': row.get('comment'),
        'status': row.get('status', 'pending'),
        'published_at': row.get('published_at'),
        'created_at': row.get('created_at'),
      })

    # Ringkasan jumlah per status untuk kartu statistik halaman admin.
    # Dihitung dari SELURUH feedback (bukan hanya halaman yang tampil),
    # supaya angka di kartu tidak menyesatkan saat ada pagination/filter.
    summary = {'pending': 0, 'approved': 0, 'published': 0, 'hidden': 0, 'rejected': 0}
    try:
      summary_rows = (
        supabase.from_('app_feedback').select('status').execute()
      ).data or []
      for r in summary_rows:
        s = r.get('status') or 'pending'
        if s in summary:
          summary[s] += 1
    except Exception as e:
      print(f"[Admin] feedback summary error: {e}")

    return {
      'success': True,
      'data': feedbacks,
      'total': total,
      'total_pages': (total + per_page - 1) // per_page,
      'summary': summary,
    }


@router.patch("/feedback/{feedback_id}")
async def admin_update_feedback_status(
    feedback_id: str,
    body: dict,
    admin: dict = Depends(get_current_admin),
) -> dict:
    """
    Update status feedback oleh admin.
    
    Tindakan yang dapat dilakukan:
    - approved: menyetujui ulasan
    - published: memublikasikan ulasan (harus sudah approved lebih dulu)
    - hidden: menyembunyikan ulasan dari landing page
    - rejected: menandai ulasan tidak layak dipublikasikan
    """
    supabase = get_supabase()
    
    # Validasi status yang diterima
    new_status = body.get('status')
    valid_statuses = ['approved', 'published', 'hidden', 'rejected']
    if new_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Status tidak valid. Pilih dari: {', '.join(valid_statuses)}")
    
    # Cek feedback apakah ada
    existing = (
      supabase.from_('app_feedback')
      .select('id, status, published_at, comment, rating')
      .eq('id', feedback_id)
      .maybe_single()
      .execute()
    )
    
    if not existing or not existing.data:
        raise HTTPException(status_code=404, detail="Feedback tidak ditemukan")
    
    feedback = existing.data
    current_status = feedback.get('status', 'pending')
    
    # Logika validasi transisi status
    if new_status == 'published':
        if current_status != 'approved':
            raise HTTPException(
                status_code=400, 
                detail='Feedback harus disetujui admin terlebih dahulu sebelum dipublikasikan'
            )
        # Ulasan tanpa komentar tidak berguna di landing page.
        if not (feedback.get('comment') or '').strip():
            raise HTTPException(
                status_code=400,
                detail='Feedback tanpa komentar tidak dapat dipublikasikan'
            )
    
    # Update status dan published_at jika relevant
    update_data = {
      'status': new_status,
    }

    # Simpan TIMESTAMP sungguhan. Sebelumnya ditulis string 'now()'
    # sehingga Postgres menolak update (invalid input syntax) dan
    # publikasi selalu gagal 500.
    if new_status == 'published':
      update_data['published_at'] = datetime.now(timezone.utc).isoformat()

    # Lakukan update
    result = (
      supabase.from_('app_feedback')
      .update(update_data)
      .eq('id', feedback_id)
      .execute()
    )
    
    return {
      'success': True,
      'feedback_id': feedback_id,
      'previous_status': current_status,
      'new_status': new_status,
      'message': f'Feedback berhasil diupdate menjadi status: {new_status}',
    }
@router.get("/metrics")
async def admin_metrics(admin: dict = Depends(get_admin_user)):
    """
    Snapshot metrik in-memory proses ini (§19): request API, error/slow,
    penggunaan AI per provider/model, token, fallback, upload ditolak,
    rate limit, dan kegagalan auth — semua berasal dari event logging
    sungguhan, bukan statistik palsu. Reset saat proses restart.

    Tidak menampilkan secret/API key/token apa pun.
    """
    from ..services import observability as obs

    return {
        "success": True,
        "metrics": obs.metrics.snapshot(),
        "note": "counter in-memory per proses (reset saat restart)",
    }
