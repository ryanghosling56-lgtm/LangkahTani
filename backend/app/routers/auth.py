"""
LangkahTani - Auth Router
Handles forgot password with OTP via Resend email.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr
from ..services.email import generate_otp, store_otp, verify_otp, send_otp_email
from ..services.rate_limit import (
    check_forgot_composite,
    check_otp_verify_composite,
    check_exists_limit,
)
from ..config import get_settings
from ..services.gotrue import get_gotrue_client

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    code: str


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str
    new_password: str


async def find_user_by_email(email: str) -> dict | None:
    """Find Supabase auth user by email using admin API.

    [T21 §5] Dulu: ambil HALAMAN PERTAMA 100 user lalu scan manual —
    user ke-101+ TIDAK PERNAH ditemukan (lupa-password gagal diam-diam),
    dan tiap request membaca 100 user penuh (~400ms).
    Sekarang: pakai parameter `filter` GoTrue (server-side pencarian per
    email) — balas maksimal 1 user, tetap ~400ms tapi akurat tanpa batas
    jumlah user. Fallback scan halaman bila filter tidak didukung.
    """
    settings = get_settings()
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
        return None

    headers = {
        "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
        "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
    }

    try:
        # OPTIMASI: klien keep-alive bersama (tanpa TLS handshake ulang)
        client = get_gotrue_client()
        resp = await client.get(
            f"{settings.SUPABASE_URL}/auth/v1/admin/users",
            headers=headers,
            params={"page": 1, "per_page": 100, "filter": email},
        )
        if resp.status_code == 200:
            users = resp.json().get("users", [])
            for user in users:
                if (user.get("email") or "").lower() == email.lower():
                    return user
        # Fallback: respons filter tidak berisi target — pastikan tetap
        # akurat BILA filter tidak didukung versi GoTrue tertentu (scan
        # halaman lama, maks 10 halaman = 1.000 user). Email tak
        # terdaftar = kedua jalur kosong -> None seperti perilaku lama.
        for page in range(1, 11):
            resp = await client.get(
                f"{settings.SUPABASE_URL}/auth/v1/admin/users",
                headers=headers,
                params={"page": page, "per_page": 100},
            )
            if resp.status_code != 200:
                break
            users = resp.json().get("users", [])
            if not users:
                break
            for user in users:
                if (user.get("email") or "").lower() == email.lower():
                    return user
            if len(users) < 100:
                break
    except Exception as e:
        print(f"[Auth] find_user_by_email error: {e}")

    return None


async def update_user_password(user_id: str, new_password: str) -> bool:
    """Update user password using Supabase admin API."""
    settings = get_settings()
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
        return False

    headers = {
        "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
        "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
        "Content-Type": "application/json",
    }

    try:
        # OPTIMASI: klien keep-alive bersama (tanpa TLS handshake ulang)
        client = get_gotrue_client()
        resp = await client.put(
            f"{settings.SUPABASE_URL}/auth/v1/admin/users/{user_id}",
            headers=headers,
            json={"password": new_password},
        )
        return resp.status_code == 200
    except Exception as e:
        print(f"[Auth] update_user_password error: {e}")
        return False


@router.post("/exists")
async def email_exists(
    request: ForgotPasswordRequest,
    _rl: None = Depends(check_exists_limit),
):
    """
    Check whether an email is already registered and via which provider.
    Used by the register flow so we don't show the OTP page for an email
    that already has an account (Supabase silently returns a fake user there).
    """
    email = request.email.lower()

    user = await find_user_by_email(email)

    if not user:
        return {"exists": False, "provider": None}

    app_metadata = user.get("app_metadata", {})
    provider = app_metadata.get("provider", "email")

    return {
        "exists": True,
        "provider": provider,
        "user_id": user.get("id"),
    }


@router.post("/forgot-password")
async def forgot_password(
    request: ForgotPasswordRequest,
    http_request: Request,
):
    """Rate limit KOMPOSIT: lapis IP + lapis email target."""
    check_forgot_composite(http_request, request.email)
    """
    Send OTP code to user's email for password reset.
    """
    email = request.email.lower()

    # Check if user exists
    user = await find_user_by_email(email)

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Email tidak terdaftar di LangkahTani"
        )

    # Check if user registered via Google OAuth
    app_metadata = user.get("app_metadata", {})
    if app_metadata.get("provider") == "google":
        raise HTTPException(
            status_code=400,
            detail="Akun ini menggunakan login Google. Silakan login dengan Google."
        )

    # Generate and store OTP
    otp_code = generate_otp()
    store_otp(email, otp_code)

    # Send OTP via Resend
    send_result = await send_otp_email(email, otp_code)

    if not send_result["success"]:
        raise HTTPException(
            status_code=500,
            detail=send_result["message"]
        )

    return {
        "success": True,
        "message": f"Kode OTP telah dikirim ke {email}",
        "email": email,
    }


@router.post("/verify-otp")
async def verify_otp_code(
    request: VerifyOtpRequest,
    http_request: Request,
):
    """Rate limit KOMPOSIT: lapis IP + lapis email target."""
    check_otp_verify_composite(http_request, request.email)
    """
    Verify OTP code for password reset.

    Catatan: ini PRE-CHECK saja — kode BENAR belum dihapus dari store,
    karena langkah final (reset-password) yang memverifikasi + mengonsumsi.
    Upaya salah tetap dihitung (batas MAX_OTP_ATTEMPTS).
    """
    email = request.email.lower()
    code = request.code.strip()

    if len(code) != 6 or not code.isdigit():
        raise HTTPException(
            status_code=400,
            detail="Kode OTP harus 6 digit angka"
        )

    if not verify_otp(email, code, consume=False):
        raise HTTPException(
            status_code=400,
            detail="Kode OTP salah atau sudah kedaluwarsa"
        )

    return {
        "success": True,
        "message": "Kode OTP valid. Silakan masukkan password baru.",
    }


@router.post("/reset-password")
async def reset_password(
    request: ResetPasswordRequest,
    http_request: Request,
):
    """Rate limit KOMPOSIT: lapis IP + lapis email target."""
    check_otp_verify_composite(http_request, request.email)
    """
    Reset user password after OTP verification.
    """
    email = request.email.lower()
    new_password = request.new_password

    # Validate password
    if len(new_password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password baru minimal 6 karakter"
        )

    # SECURITY FIX: kode OTP WAJIB diverifikasi di sini (langkah final).
    # Sebelumnya field 'code' diterima tapi tidak pernah dicek — siapa pun
    # bisa reset password akun siapa saja tanpa kode yang valid.
    code = request.code.strip()
    if len(code) != 6 or not code.isdigit():
        raise HTTPException(
            status_code=400,
            detail="Kode OTP harus 6 digit angka"
        )
    if not verify_otp(email, code, consume=True):
        raise HTTPException(
            status_code=400,
            detail="Kode OTP salah atau sudah kedaluwarsa"
        )

    # Find user
    user = await find_user_by_email(email)
    if not user:
        raise HTTPException(
            status_code=404,
            detail="User tidak ditemukan"
        )

    # Update password
    success = await update_user_password(user["id"], new_password)
    if not success:
        raise HTTPException(
            status_code=500,
            detail="Gagal mengubah password. Silakan coba lagi."
        )

    return {
        "success": True,
        "message": "Password berhasil diubah. Silakan login dengan password baru.",
    }
